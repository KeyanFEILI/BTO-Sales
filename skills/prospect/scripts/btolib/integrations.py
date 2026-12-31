"""Explicit, single-contact actions. Credentials stay in the local server process."""
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import checks, plan
from .core import Refused, norm, profile_key, read_json

KEYS = {"apollo": "BTO_APOLLO_API_KEY", "hubspot": "BTO_HUBSPOT_TOKEN"}
CONTACTS = "https://api.hubapi.com/crm/v3/objects/contacts"
LINK = "bto_linkedin_url"


def connections():
    return {name: bool(os.getenv(key, "").strip()) for name, key in KEYS.items()}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, headers, body, method="POST"):
    req = Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers}, method=method)
    try:
        with build_opener(NoRedirect).open(req, timeout=15) as response:
            return json.load(response)
    except HTTPError as error:
        raise Refused({
            401: "Check the account credential.", 403: "Check API access and permissions.",
            402: "Check available credits.", 429: "Rate limit reached. Try later.",
            409: "Possible duplicate. Review the contact before retrying."
        }.get(error.code, "Request failed. Check the account and field setup before retrying.")) from None
    except (OSError, ValueError):
        raise Refused("Outcome unknown. Check the provider before retrying.") from None


def enrich(key, url, domain, company):
    query = urlencode({"linkedin_url": url, "reveal_personal_emails": "false", "reveal_phone_number": "false"})
    result = request("https://api.apollo.io/api/v1/people/match?" + query, {"X-Api-Key": key}, {})
    person = result.get("person") or {}
    email = person.get("email")
    if person.get("email_status") != "verified" or not email:
        return None
    employer = person.get("organization") or {}
    reported = (employer.get("primary_domain") or "").lower()
    if not domain and company and norm(employer.get("name") or "") == norm(company):
        domain = reported
    try:
        if (domain and profile_key(person.get("linkedin_url")) == profile_key(url)
                and checks.email_address(email).lower().endswith("@" + domain)
                and (not reported or reported == domain)):
            return email
    except Refused:
        pass
    return None


def sync(key, row, email):
    headers = {"Authorization": "Bearer " + key}
    name = re.sub(r"^(?:(?:Dr|Prof|Mr|Mrs|Ms)\.?\s+)+", "", row["Contact"], flags=re.I)
    first, _, last = name.strip().partition(" ")
    if not last or not row["Company"]:
        return "Review incomplete name or employer"
    profile = "https://www.linkedin.com/in/" + quote(profile_key(row["LinkedIn"]), safe="")
    values = {LINK: profile, "firstname": first, "lastname": last, "company": row["Company"],
              "jobtitle": row["Role"], "email": email}
    groups = [[LINK], ["firstname", "lastname", "company"]]
    if email:
        groups.append(["email"])
    query = {"properties": list(values), "limit": 2, "filterGroups": [
        {"filters": [{"propertyName": k, "operator": "EQ", "value": values[k]} for k in group]}
        for group in groups]}
    result = request(CONTACTS + "/search", headers, query)
    hits = result["results"]
    if result["total"] != len(hits) or len(hits) > 1:
        return "Multiple matches - review in HubSpot"
    fields = {k: v for k, v in values.items() if v}
    if not hits:
        created = request(CONTACTS, headers, {"properties": fields})
        if not created.get("id"):
            raise Refused("Check HubSpot before retrying.")
        return "Created"
    hit = hits[0]
    old = hit["properties"]
    same_email = email and (old.get("email") or "").casefold() == email.casefold()
    if not (old.get(LINK) == profile or same_email) or any(
            old.get(k) and old[k].strip().casefold() != v.casefold()
            for k, v in fields.items() if k != "jobtitle"):
        return "Conflicting match - review in HubSpot"
    missing = {k: v for k, v in fields.items() if not old.get(k)}
    if not missing:
        return "Already up to date"
    request(CONTACTS + "/" + str(int(hit["id"])), headers, {"properties": missing}, "PATCH")
    return "Filled blank fields"


def act(run, service, url):
    key = os.getenv(KEYS[service], "").strip()
    if not key:
        raise Refused("Account not configured.")
    if run.state["status"] != "done":
        raise Refused("Wait for the search to finish.")
    path = run.folder / "results.json"
    data = read_json(path)
    headers = data["headers"]
    rows = [dict(zip(headers, r)) for r in data["rows"] if r[headers.index("LinkedIn")] == url]
    if not url or len(rows) != 1:
        raise Refused("Results changed. Refresh the page.")
    row = rows[0]
    email = row["Email"].strip()
    if " (unverified" in email:
        email = ""
    if email:
        checks.email_address(email)
    domain = data["domains"].get(url)
    if service == "apollo":
        if email:
            return {"message": "Existing email"}
        people = [p for p in run.contacts() if p["linkedin_url"] == url and not p.get("rejected")]
        if len(people) != 1:
            raise Refused("Refresh the results before continuing.")
        email = enrich(key, url, domain, row["Company"])
        if not email:
            return {"message": "No verified work email matched"}
    if email and any(r[headers.index("LinkedIn")] != url and r[headers.index("Email")].strip().casefold()
                     == email.casefold() for r in data["rows"]):
        return {"message": "Repeated email - review"}
    if service == "hubspot":
        return {"message": sync(key, row, email)}
    person = people[0]
    person["email"] = {"address": email, "status": "apollo", "source_url": "https://app.apollo.io/"}
    run.put("contacts", f"{person['company']}-{person['profile']}", person)
    plan.render_again(run)
    return {"message": "Verified work email added", "data": read_json(path)}
