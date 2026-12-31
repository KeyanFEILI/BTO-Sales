"""Every rule that can be checked is checked here, at the moment a finding is recorded.

The researcher reports what it saw. This file decides whether that is enough. A finding
that breaks a rule is refused with the one thing to fix, and nothing is saved for it.
A company that is valid but fails a requirement is saved as left out, with the reason,
so the person can be told why it is missing.
"""
import re
from datetime import date

from . import sources
from .core import Refused, catalog, contains_term, employer_key, https_url, money, norm, now_iso, profile_key, setting, today

TIERS = {"direct": 3, "bridge": 2, "sponsor": 1}
PMO = "PMO / Project & Programme Management"
PMO_SCOPES = ["IT", "Business", "IT-business bridge"]
SENIOR = ["head", "director", "directora", "leiter", "leiterin", "leitung", "responsable", "chief", "VP"]
PERSONAL_DOMAINS = {"gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "yahoo.com", "icloud.com", "proton.me",
                    "protonmail.com", "gmx.de", "gmx.net", "web.de", "aol.com", "live.com"}
SHARED_MAILBOXES = {"info", "contact", "sales", "support", "hello", "office", "admin", "press", "presse", "privacy", "dpo",
                    "compliance", "security", "careers", "jobs", "recruitment", "marketing", "service", "webmaster",
                    "noreply", "no-reply"}
EMAIL_FORMATS = ["{first}.{last}", "{first}{last}", "{f}{last}", "{first}_{last}"]
PLACEHOLDERS = {"", "unknown", "n/a", "na", "tbd", "none", "-", "?", "not found"}
SECOND_LEVEL = {"N-2", "N-3"}


def text(row, key, label, minimum=1):
    value = str(row.get(key) or "").strip()
    if norm(value) in PLACEHOLDERS or len(value) < minimum:
        raise Refused(f"{label} is missing.", f"Fill in \"{key}\", or leave this row out if you do not have it.")
    return value


def service_of(row, brief):
    service = str(row.get("service") or "").strip()
    if not service and len(brief["services"]) == 1:
        return brief["services"][0]
    if service not in brief["services"]:
        raise Refused(f"\"service\" must be one of the services of this request, and '{service}' is not.",
                      "The services are: " + "; ".join(brief["services"]) + ".")
    return service


def buyer_priority(title, evidence, tier, service, requested_roles=()):
    """How well a person fits as the buyer for a service. 0 means the record shows no fit.

    Ownership comes first: the title or the quoted evidence must mention the service's work.
    Within that, a named head of the function ranks above a senior generalist.
    """
    profile = catalog()["services"][service]
    specialist = contains_term(title, profile["signals"])
    requested = bool(requested_roles) and contains_term(title, requested_roles)
    if not specialist and not contains_term(evidence, profile["signals"]) and not requested:
        return 0
    level = TIERS[tier] if specialist else min(TIERS[tier], TIERS["bridge"])
    local = [role for roles in profile["local_roles"].values() for role in roles]
    owner = contains_term(title, profile["roles"] + local)
    return 4 * level + (3 if owner else 2 if specialist and contains_term(title, SENIOR) else int(specialist or requested))


def email_address(address):
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", str(address or "")):
        raise Refused(f"'{address}' is not an email address.")
    local, domain = address.lower().rsplit("@", 1)
    if domain in PERSONAL_DOMAINS:
        raise Refused(f"{address} is a private mailbox.", "Only a person's business address is recorded. Leave the email out.")
    if local in SHARED_MAILBOXES:
        raise Refused(f"{address} is a shared mailbox, not this person's own.", "Leave the email out.")
    return address


def pattern_address(pattern, first, last):
    if not re.fullmatch(r"[A-Za-z]+", first) or not re.fullmatch(r"[A-Za-z]+", last):
        raise Refused(f"The name '{first} {last}' cannot be turned into an address without guessing.",
                      "Names with accents, hyphens or several parts get no inferred email. Leave the email out.")
    return pattern["format"].format(first=first.lower(), last=last.lower(), f=first[0].lower()) + "@" + pattern["domain"].lower()


def requested_roles(brief):
    return [role.strip() for role in brief["specific_roles"].split(",") if role.strip()]


def contact(run, row):
    """Check one reported person. Returns the record to save."""
    brief = run.brief
    number, company = run.company(row.get("company"))
    name = text(row, "name", "The person's name", 3)
    title = text(row, "title", "The person's job title", 2)
    profile = profile_key(text(row, "linkedin", "The LinkedIn profile address"))
    linkedin = str(row["linkedin"]).strip()
    source = str(row.get("source") or "").strip()
    source = linkedin if source in ("", "same", "=") else https_url(source, "The source of the role")
    evidence = text(row, "evidence", "What the source says about this person's role", 15)
    service = service_of(row, brief)
    tier = str(row.get("tier") or "").strip()
    if tier not in TIERS:
        raise Refused("\"tier\" must be direct, bridge or sponsor.",
                      "direct: owns the function. bridge: runs the work across functions. sponsor: an executive with an explicit mandate for it.")
    angle = text(row, "angle", "The sales angle", 5)
    if len(angle.split()) > 25:
        raise Refused("The sales angle is longer than 25 words.", "Shorten it to one plain phrase.")
    roles = requested_roles(brief)
    priority = buyer_priority(title, evidence, tier, service, roles)
    if not priority:
        looked = ", ".join(catalog()["services"][service]["signals"][:8])
        raise Refused(f"Neither the title nor the evidence shows that {name} works on {service}.",
                      f"Quote what the source says about that work (words such as: {looked}). "
                      "If the source says nothing about it, this is not the right person: leave the row out.")
    scope = str(row.get("scope") or "").strip()
    if service == PMO and scope not in PMO_SCOPES:
        raise Refused("A PMO contact needs \"scope\": IT, Business or IT-business bridge.",
                      "It says which projects the person runs. Construction, plant and investment-portfolio roles do not qualify: leave those out.")
    level = str(row.get("level") or "").strip()
    level_evidence = str(row.get("level_evidence") or "").strip()
    if level and level not in catalog()["web"]["contact_levels"]:
        raise Refused(f"'{level}' is not a level.", "Use C-suite, N-1, N-2 or N-3, or leave it out.")
    if level in SECOND_LEVEL and len(level_evidence) < 15:
        raise Refused(f"{level} needs \"level_evidence\": who this person reports to, as the source states it.",
                      "A title alone does not show how far someone is from the CEO. Without it, leave the level out.")
    wanted = brief["contact_levels"]
    if wanted and level not in wanted and not (roles and contains_term(title, roles)):
        raise Refused(f"This request asks for contacts at {', '.join(wanted)}, and the row does not show {name} is at one of them.",
                      "Add \"level\" (with \"level_evidence\" for N-2 and N-3), or leave the row out.")

    for other in run.contacts():
        if other["profile"] == profile and other["company"] != number:
            raise Refused(f"This LinkedIn profile is already recorded for {other['company_name']} (company {other['company']}).",
                          "One person belongs to one company. Record them only where the source shows they work now.")
        if other["company"] == number and other["profile"] != profile and norm(other["name"]) == norm(name) and not row.get("replace"):
            raise Refused(f"{name} is already recorded for {company['name']} with another profile address.",
                          "Keep one. To replace it, record the row again with \"replace\": true.")

    seen = sources.observed(profile, run.state["created"])
    seen_on = str(row.get("seen_on") or "").strip()
    if seen is False and not seen_on:
        raise Refused("This LinkedIn address is not in any search result or page saved during this run.",
                      "Only an address that was actually seen may be recorded. Search for the person and copy the address from the result. "
                      "If you did see it with a tool whose results are not saved, add \"seen_on\" with the address of the page or search "
                      "where the link appeared; the row is then saved and marked as not machine-checked.")
    if seen_on:
        https_url(seen_on, "\"seen_on\"")

    record = {
        "kind": "contact", "company": number, "company_id": company["id"], "company_name": company["name"],
        "name": name, "title": title, "linkedin_url": linkedin, "profile": profile, "source_url": source,
        "evidence": evidence, "service": service, "tier": tier, "scope": scope if service == PMO else "",
        "angle": angle, "level": level, "level_evidence": level_evidence, "priority": priority,
        "link_seen": bool(seen), "seen_on": seen_on, "email": None,
        "checked_on": today().isoformat(), "recorded_at": now_iso(), "origin": "research",
    }
    record["email"] = _email(run, row, number, name)
    return record


def _email(run, row, number, name):
    address = str(row.get("email") or "").strip()
    if address:
        email_address(address)
        if not str(row.get("email_source") or "").strip():
            raise Refused("An email needs \"email_source\": the page that shows this address for this person.",
                          "Without that page, leave the email out. Never enter a guessed address.")
        return {"address": address, "status": "public", "source_url": https_url(row["email_source"], "The email source")}
    if row.get("email_from_pattern"):
        pattern = next((p for p in run.patterns() if p["company"] == number), None)
        if not pattern:
            raise Refused("There is no proven email pattern for this company.",
                          "Record a row of kind \"email-pattern\" with two published examples first, or leave the email out.")
        parts = name.split()
        if len(parts) != 2:
            raise Refused(f"The name '{name}' cannot be turned into an address without guessing.", "Leave the email out.")
        return {"address": pattern_address(pattern, parts[0], parts[1]), "status": "inferred", "source_url": pattern["domain_source"]}
    return None


def email_pattern(run, row):
    """A company's address pattern counts only when two published addresses of named people follow it."""
    number, company = run.company(row.get("company"))
    domain = text(row, "domain", "The company's email domain", 4).lower()
    form = str(row.get("format") or "")
    if form not in EMAIL_FORMATS:
        raise Refused("\"format\" must be one of: " + ", ".join(EMAIL_FORMATS) + ".")
    pattern = {"kind": "email-pattern", "company": number, "company_id": company["id"], "domain": domain, "format": form,
               "domain_source": https_url(row.get("domain_source"), "The source for the domain"), "examples": [],
               "checked_on": today().isoformat(), "recorded_at": now_iso()}
    people = set()
    for example in row.get("examples") or []:
        address = email_address(str(example.get("address") or ""))
        if pattern_address(pattern, str(example.get("first") or ""), str(example.get("last") or "")) != address.lower():
            raise Refused(f"{address} does not follow the pattern {form}@{domain}.")
        people.add(norm(f"{example['first']} {example['last']}"))
        pattern["examples"].append({"first": example["first"], "last": example["last"], "address": address,
                                    "source_url": https_url(example.get("source"), "The source of an example address")})
    if len(people) < 2:
        raise Refused("An email pattern needs two published addresses of two different named people.",
                      "With fewer, no address is inferred. Leave emails out for this company.")
    return pattern


def miss(run, row):
    number, company = run.company(row.get("company"))
    reason = str(row.get("reason") or "").strip()
    if reason not in ("not_found", "blocked", "no_search"):
        raise Refused("\"reason\" must be not_found, blocked or no_search.",
                      "not_found: you searched and no one could be verified. blocked: the pages could not be opened. "
                      "no_search: your search tool refused to search (a usage limit, a used-up budget, too many requests).")
    return {"kind": "miss", "company": number, "company_id": company["id"], "company_name": company["name"],
            "reason": reason, "note": text(row, "note", "A note on what was tried", 8),
            "checked_on": today().isoformat(), "recorded_at": now_iso()}


# --- companies found on the open web ----------------------------------------

def _number(row, key, label):
    value = row.get(key)
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace(" ", "")
        value = float(cleaned) if re.fullmatch(r"\d+(\.\d+)?", cleaned) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise Refused(f"{label} must be a plain number, and '{row.get(key)}' is not.", "Write it in full, for example 150000000.")
    return value


def _months_old(stamp):
    match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", stamp)
    if not match:
        raise Refused(f"'{stamp}' is not a date.", "Write the date as 2026, 2026-05 or 2026-05-17, or write undated.")
    year, month = int(match.group(1)), int(match.group(2) or 6)
    now = today()
    return (now.year - year) * 12 + now.month - month


def in_bands(count, bands):
    table = catalog()["web"]["employee_bands"]
    return any(table[band][0] <= count and (table[band][1] is None or count <= table[band][1]) for band in bands)


def company(run, row):
    """Check one company found on the open web against the request. Returns the record to save.

    The record always carries the facts and their sources. `qualified` and `reason` are
    decided here, from those facts, and never by the researcher.
    """
    brief = run.brief
    name = text(row, "name", "The company's legal name", 2)
    identifier = text(row, "identifier", "A register number or the official web domain", 3)
    country = text(row, "country", "The country", 2)
    city = text(row, "city", "The city", 2)
    presence = str(row.get("presence") or "").strip().lower()
    if presence not in ("headquarters", "office"):
        raise Refused("\"presence\" must be headquarters or office.",
                      "It says what the company has in the requested place: its head office, or a local office.")
    record = {
        "kind": "company", "name": name, "identifier": identifier, "country": country, "city": city,
        "presence": presence, "presence_source": https_url(row.get("presence_source"), "The source for the address"),
        "sector": str(row.get("sector") or "").strip() or "unverified",
        "scope_note": str(row.get("scope_note") or "").strip(),
        "checked_on": today().isoformat(), "recorded_at": now_iso(), "qualified": False, "reason": "",
    }
    asked = brief["geography"] or ", ".join(brief["locations"])
    place = norm(asked)
    if norm(country) not in place and norm(city) not in place and not record["scope_note"]:
        raise Refused(f"Neither {city} nor {country} is named in the requested places ({asked}).",
                      "If it lies inside one of them, say so in \"scope_note\" (for example: Frankfurt is in Hesse). "
                      "If it does not, record the company with kind \"exclude\" and reason geography.")

    revenue = _number(row, "revenue", "The revenue")
    currency = text(row, "currency", "The currency of the revenue", 3).upper()
    year = int(_number(row, "year", "The financial year"))
    if not today().year - 4 <= year <= today().year:
        raise Refused(f"A revenue figure for {year} is too old to qualify a company today.",
                      "Find the latest published annual revenue. If there is none, record the company with kind \"exclude\" and reason revenue.")
    perimeter = str(row.get("perimeter") or "").strip().lower()
    if perimeter not in ("company", "group"):
        raise Refused("\"perimeter\" must be company or group.",
                      "company: the figure covers exactly this legal company. group: it covers a wider group this company belongs to.")
    record.update(revenue=revenue, currency=currency, year=year, perimeter=perimeter,
                  revenue_source=https_url(row.get("revenue_source"), "The source for the revenue"))
    if currency == "EUR":
        record["revenue_eur"] = revenue
    else:
        rate = _number(row, "fx_rate", "The exchange rate (\"fx_rate\": euros for one unit of the currency)")
        if not rate:
            raise Refused("The exchange rate cannot be zero.")
        record.update(fx_rate=rate, fx_period=text(row, "fx_period", "The period the exchange rate covers", 4),
                      fx_source=https_url(row.get("fx_source"), "The source for the exchange rate"),
                      revenue_eur=round(revenue * rate))

    restricted = brief["employee_bands"] != ["Any"]
    if restricted:
        record.update(employees=int(_number(row, "employees", "The number of employees")),
                      employees_date=text(row, "employees_date", "The date of the employee count", 4),
                      employees_perimeter=str(row.get("employees_perimeter") or "").strip().lower(),
                      employees_source=https_url(row.get("employees_source"), "The source for the employee count"))
        if record["employees_perimeter"] not in ("company", "group"):
            raise Refused("\"employees_perimeter\" must be company or group.")

    service = service_of(row, brief)
    signal = text(row, "signal", "The signal: what shows this company may need the service", 15)
    limit = setting("signal_max_words")
    if len(signal.split()) > limit:
        raise Refused(f"The signal is longer than {limit} words.", "Keep the one strongest dated fact.")
    signal_date = str(row.get("signal_date") or "").strip().lower()
    if signal_date != "undated":
        if _months_old(text(row, "signal_date", "The date of the signal", 4)) > 12 and len(str(row.get("still_current") or "").strip()) < 15:
            raise Refused(f"The signal is from {signal_date}, more than a year ago.",
                          "Say in \"still_current\" what shows the initiative is still running, or find a newer signal. "
                          "With neither, record the company with kind \"exclude\" and reason signal.")
    record.update(service=service, signal=signal, signal_date=signal_date or "undated",
                  signal_source=https_url(row.get("signal_source"), "The source for the signal"),
                  still_current=str(row.get("still_current") or "").strip())

    low, high, wanted = brief["min_revenue_eur"], brief["max_revenue_eur"], brief["presence"]
    eur = record["revenue_eur"]
    if perimeter == "group":
        record["reason"] = "its own revenue is not verified: the figure found covers the wider group"
    elif eur < low:
        record["reason"] = f"its revenue {money(eur)} ({year}) is below {money(low)}"
    elif high is not None and eur > high:
        record["reason"] = f"its revenue {money(eur)} ({year}) is above {money(high)}"
    elif wanted == "Headquarters" and presence != "headquarters":
        record["reason"] = "it has an office in the requested place, and the request asks for the head office"
    elif wanted == "Local office" and presence != "office":
        record["reason"] = "it has its head office in the requested place, and the request asks for a local office"
    elif restricted and record["employees_perimeter"] == "group":
        record["reason"] = "its own employee count is not verified: the figure found covers the wider group"
    elif restricted and not in_bands(record["employees"], brief["employee_bands"]):
        record["reason"] = f"it has {record['employees']:,} employees, outside {' or '.join(brief['employee_bands'])}"
    else:
        record["qualified"] = True
    return record


EXCLUDE_REASONS = {
    "revenue": "its own annual revenue could not be verified in range",
    "geography": "no head office or office in the requested places could be verified",
    "size": "its own employee count could not be verified in range",
    "identity": "it is not clear which legal company the name means",
    "signal": "no current sign of a need for the selected services was found",
}


def exclusion(run, row):
    name = text(row, "name", "The company's name", 2)
    reason = str(row.get("reason") or "").strip()
    if reason not in EXCLUDE_REASONS:
        raise Refused("\"reason\" must be one of: " + ", ".join(EXCLUDE_REASONS) + ".")
    note = str(row.get("note") or "").strip()
    return {"kind": "company", "name": name, "qualified": False,
            "reason": EXCLUDE_REASONS[reason] + (f" ({note})" if note else ""),
            "checked_on": today().isoformat(), "recorded_at": now_iso()}


def company_key(name):
    return employer_key(name) or norm(name)


def is_fresh(record, days=None):
    stamp = record.get("checked_on")
    if not stamp:
        return False
    return 0 <= (today() - date.fromisoformat(stamp)).days <= (days or setting("contact_fresh_days"))
