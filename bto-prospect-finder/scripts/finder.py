#!/usr/bin/env python3
"""Local BTO filtering, evidence-ranked prospect selection and chat exports. No network calls."""
import argparse
import csv
import hashlib
import json
import math
import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CONTACTS_PER_COMPANY = 2
HEADERS = ["Company", "Contact Name", "Job Title", "LinkedIn Profile", "Business Email", "Primary Sales Angle"]
FIT_TIERS = {"direct": 3, "bridge": 2, "sponsor": 1}
PMO_SERVICE = "PMO / Project & Programme Management"
PMO_SCOPES = {"IT", "Business", "IT-business bridge"}
PERSONAL_DOMAINS = {"gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com", "gmx.de", "gmx.net", "web.de", "aol.com", "live.com"}
GENERIC_MAILBOXES = {"info", "contact", "sales", "support", "hello", "office", "admin", "press", "presse", "privacy", "dpo", "compliance", "security", "careers", "jobs", "recruitment", "marketing", "service", "webmaster", "noreply", "no-reply"}
FORMATS = {"{first}.{last}", "{first}{last}", "{f}{last}", "{first}_{last}"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_cache(path=None):
    """An optional cache never has to exist before the first live research run."""
    empty = {"schema_version": 1, "contacts": [], "email_patterns": [], "research_attempts": []}
    if path is None:
        return empty
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return empty
    value = json.loads(text) if text.strip() else None
    return empty if value in (None, {}, []) else value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value)).casefold() if not unicodedata.combining(c)).split())


def profile_key(url):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    match = re.fullmatch(r"/in/([^/]+)(?:/[a-z]{2})?/?", parts.path)
    if parts.scheme != "https" or not (host == "linkedin.com" or host.endswith(".linkedin.com")) or not match:
        raise ValueError("LinkedIn must be an observed HTTPS /in/ person profile")
    return unicodedata.normalize("NFC", unquote(match.group(1))).casefold()


def contact_key(contact):
    return "profile:" + profile_key(contact["linkedin_url"]) if contact.get("linkedin_url") else "name:" + norm(contact["name"])


def web_url(url):
    parts = urlsplit(str(url))
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Evidence requires an HTTPS public source URL")


def age(value, as_of):
    days = (as_of - date.fromisoformat(value)).days
    if days < 0:
        raise ValueError("Evidence check date is in the future")
    return days


def category(industry, catalog, keywords=None):
    text = norm(industry).replace("datenbanken", "").replace("biotechnolog", "biotech")
    if text == "it":
        return "Technology & Telecom"
    if keywords is None:
        keywords = industry_keywords(catalog)
    return next((name for name, words in keywords if any(w in text for w in words)), "Other / Not specified")


def industry_keywords(catalog):
    return [(name, tuple(map(norm, words))) for name, words in catalog["industries"].items()]


def companies(catalog, path=None):
    result, seen, ids = [], set(), set()
    keywords = industry_keywords(catalog)
    for raw in read_json(path or ROOT / "data/companies.json"):
        company = dict(raw)
        key = norm(company["country"]) + "|" + norm(company["company_name"])
        if key in seen:
            continue
        seen.add(key)
        suffix = str(company.get("company_id") or hashlib.sha256(key.encode()).hexdigest()[:20])
        company["company_id"] = norm(company["country"]).replace(" ", "-") + "-" + suffix
        if company["company_id"] in ids:
            raise ValueError("Conflicting stable company IDs in database")
        ids.add(company["company_id"])
        company["industry_group"] = category(company.get("industry", ""), catalog, keywords)
        result.append(company)
    return result


def revenue_bounds(value, catalog):
    if "min_revenue_eur" in value or "max_revenue_eur" in value:
        if "min_revenue_eur" not in value or "max_revenue_eur" not in value:
            raise ValueError("Supply both minimum and maximum revenue; use null for no upper limit")
        low, high = value["min_revenue_eur"], value["max_revenue_eur"]
        if "revenue_range" in value and catalog["revenue_ranges"].get(value["revenue_range"]) != [low, high]:
            raise ValueError("Conflicting revenue bounds and legacy range")
    else:
        if value.get("revenue_range") not in catalog["revenue_ranges"]:
            raise ValueError("Select minimum and maximum revenue")
        low, high = catalog["revenue_ranges"][value["revenue_range"]]
    if isinstance(low, bool) or not isinstance(low, int) or low < 0:
        raise ValueError("Revenue minimum must be a nonnegative whole-euro amount")
    if high is not None and (isinstance(high, bool) or not isinstance(high, int) or high < low):
        raise ValueError("Revenue maximum must be at least the minimum, or null for no upper limit")
    return low, high


def selection_values(value, plural, singular, allowed):
    raw = value.get(plural, value.get(singular, []))
    if plural not in value and isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or not raw or any(not isinstance(item, str) or item not in allowed for item in raw):
        raise ValueError("Select one or more valid " + plural)
    selected = list(dict.fromkeys(raw))
    if plural in value and singular in value:
        legacy = value[singular] if isinstance(value[singular], list) else [value[singular]]
        if set(legacy) != set(selected):
            raise ValueError("Conflicting " + plural + " and legacy " + singular)
    return ["All industries"] if plural == "industries" and "All industries" in selected else selected


def brief(value, catalog):
    value = value.get("bto_prospect_finder", value)
    for key in ["service", "company_count"]:
        if key not in value:
            raise ValueError("Missing choice: " + key)
    locations = selection_values(value, "locations", "country", catalog["countries"])
    industries = selection_values(value, "industries", "industry", ["All industries", *catalog["industries"]])
    if value["service"] not in catalog["services"]:
        raise ValueError("Unknown BTO service")
    count = value["company_count"]
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 200:
        raise ValueError("Company count must be an integer from 1 to 200")
    low, high = revenue_bounds(value, catalog)
    return {"locations": locations, "industries": industries, "service": value["service"], "company_count": count, "min_revenue_eur": low, "max_revenue_eur": high}


def eligible(company, choices, catalog):
    locations = selection_values(choices, "locations", "country", catalog["countries"])
    industries = selection_values(choices, "industries", "industry", ["All industries", *catalog["industries"]])
    if not any((company["country"] == "Spain" and norm(company.get("city", "")) == "barcelona") if location == "Barcelona" else company["country"] == location for location in locations):
        return False
    if "All industries" not in industries and company["industry_group"] not in industries:
        return False
    revenue = company.get("annual_revenue_eur")
    low, high = revenue_bounds(choices, catalog)
    return isinstance(revenue, (int, float)) and not isinstance(revenue, bool) and math.isfinite(revenue) and revenue >= low and (high is None or revenue <= high)


def buyer_roles(company, service, catalog):
    config = catalog["services"][service]
    return list(dict.fromkeys(config.get("industry_roles", {}).get(company["industry_group"], []) + config["roles"]))[:5]


def email_address(address):
    if not isinstance(address, str) or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", address):
        raise ValueError("Invalid business email")
    local, domain = address.lower().rsplit("@", 1)
    if domain in PERSONAL_DOMAINS or local in GENERIC_MAILBOXES:
        raise ValueError("Only person-specific professional emails are supported")


def pattern_address(pattern, person):
    first, last = person["first"], person["last"]
    if not re.fullmatch(r"[A-Za-z]+", first) or not re.fullmatch(r"[A-Za-z]+", last):
        raise ValueError("Ambiguous name: do not infer an email")
    return pattern["format"].format(first=first.lower(), last=last.lower(), f=first[0].lower()) + "@" + pattern["domain"].lower()


def validate_cache(cache, catalog, known_ids, as_of):
    if not isinstance(cache, dict):
        raise ValueError("Contact findings require a JSON object with schema_version and three arrays")
    if cache.get("schema_version") != 1:
        raise ValueError("Unsupported contact cache schema")
    for field in ["contacts", "email_patterns", "research_attempts"]:
        if not isinstance(cache.get(field), list):
            raise ValueError("Cache requires array: " + field)
    patterns = {}
    for p in cache["email_patterns"]:
        if p["id"] in patterns or p["company_id"] not in known_ids or p["format"] not in FORMATS:
            raise ValueError("Invalid or duplicate company email pattern")
        web_url(p["domain_source_url"])
        samples = set()
        for example in p["examples"]:
            web_url(example["source_url"])
            age(example["checked_on"], as_of)
            email_address(example["address"])
            if pattern_address(p, example) != example["address"].lower():
                raise ValueError("Email pattern does not match public examples")
            samples.add(norm(example["first"] + " " + example["last"]))
        if len(samples) < 2:
            raise ValueError("Email inference requires two named public examples")
        patterns[p["id"]] = p
    for contact in cache["contacts"]:
        if contact["company_id"] not in known_ids:
            raise ValueError("Unknown contact company ID")
        for field in ["name", "title", "role_evidence"]:
            if not isinstance(contact.get(field), str) or not contact[field].strip():
                raise ValueError("Contact requires " + field)
        if contact.get("linkedin_url"):
            profile_key(contact["linkedin_url"])
        web_url(contact["role_source_url"])
        age(contact["checked_on"], as_of)
        if "fit_tier" in contact:
            if contact["fit_tier"] not in FIT_TIERS:
                raise ValueError("Invalid service fit tier")
            for field in ["fit_evidence", "sales_angle"]:
                if not isinstance(contact.get(field), str) or not contact[field].strip():
                    raise ValueError("Service fit requires " + field)
        if not contact.get("services") or any(s not in catalog["services"] for s in contact["services"]):
            raise ValueError("Contact requires supported service responsibilities")
        email = contact.get("email")
        if email:
            email_address(email["address"])
            age(email["checked_on"], as_of)
            if email["status"] == "public":
                web_url(email["source_url"])
            elif email["status"] == "inferred":
                p = patterns.get(email.get("pattern_id"))
                if not p or p["company_id"] != contact["company_id"] or pattern_address(p, email) != email["address"].lower():
                    raise ValueError("Unsupported company-specific email inference")
                if norm(email["first"] + " " + email["last"]) != norm(contact["name"]):
                    raise ValueError("Inferred email name does not match contact")
            else:
                raise ValueError("Unsupported email provenance")
    for attempt in cache["research_attempts"]:
        if attempt["company_id"] not in known_ids or attempt["service"] not in catalog["services"]:
            raise ValueError("Unknown company/service research attempt")
        age(attempt["checked_on"], as_of)
        if attempt["outcome"] not in ["complete", "partial", "not_found", "blocked"] or not attempt.get("note"):
            raise ValueError("Research attempt requires outcome and limitation")
    return cache


def cache_contacts(cache, company_id, service, as_of):
    found, seen = [], set()
    records = sorted((c for c in cache["contacts"] if c["company_id"] == company_id), key=lambda c: (bool(c.get("linkedin_url")), c["checked_on"], c.get("email", {}).get("status", "") if c.get("email") else ""), reverse=True)
    for contact in records:
        if service not in contact["services"] or age(contact["checked_on"], as_of) > 90:
            continue
        identity = contact_key(contact)
        name = norm(contact["name"])
        if identity in seen or name in seen:
            continue
        seen.update([identity, name])
        found.append(contact)
    return found


def select(all_companies, choices, cache, catalog, as_of, refresh=False, research_pool=False):
    choices = brief(choices, catalog)
    candidates = [c for c in all_companies if eligible(c, choices, catalog)]
    # Sector-specific buyer hypotheses are a search prior, never evidence of demand.
    sectors = catalog["services"][choices["service"]]["industry_roles"]
    candidates.sort(key=lambda c: (-(c.get("financial_year") or 0), -c["annual_revenue_eur"], c["company_id"]))
    # Within each evidence tier, a specialist match may advance by at most half its rank.
    positions, priority = {}, {}
    for c in candidates:
        estimated = c.get("revenue_verification_status") != "verified"
        rank = positions[estimated] = positions.get(estimated, 0) + 1
        priority[c["company_id"]] = (estimated, rank if c["industry_group"] in sectors else 2 * rank)
    candidates.sort(key=lambda c: priority[c["company_id"]])
    if research_pool:
        # Spread discovery across requested locations; this is not a final quota.
        groups = [[c for c in candidates if c["country"] == ("Spain" if location == "Barcelona" else location)] for location in choices["locations"]]
        candidates = [group[i] for i in range(max((len(g) for g in groups), default=0)) for group in groups if i < len(group)]
    selected, queue = [], []
    for company in candidates[:min(len(candidates), choices["company_count"] * 3) if research_pool else choices["company_count"]]:
        entry = dict(company)
        entry["buyer_roles"] = buyer_roles(company, choices["service"], catalog)
        entry["cached_contacts"] = [c for c in cache_contacts(cache, company["company_id"], choices["service"], as_of) if c.get("linkedin_url")][:CONTACTS_PER_COMPANY]
        if research_pool:
            entry["cached_contacts"] = fitted_contacts(cache, company["company_id"], choices["service"], as_of)[:CONTACTS_PER_COMPANY]
        selected.append(entry)
        checked = bool(entry["cached_contacts"]) and any(a["company_id"] == company["company_id"] and a["service"] == choices["service"] and age(a["checked_on"], as_of) <= 14 for a in cache["research_attempts"])
        expired = any(c["company_id"] == company["company_id"] and choices["service"] in c["services"] and age(c["checked_on"], as_of) > 90 for c in cache["contacts"])
        if len(entry["cached_contacts"]) < CONTACTS_PER_COMPANY and (refresh or expired or not checked):
            queue.append({"company_id": company["company_id"], "company_name": company["company_name"], "roles": entry["buyer_roles"], "existing_profile_keys": [profile_key(c["linkedin_url"]) for c in entry["cached_contacts"] if c.get("linkedin_url")], "existing_names": [c["name"] for c in entry["cached_contacts"]], "remaining_slots": CONTACTS_PER_COMPANY - len(entry["cached_contacts"])})
    result = {"schema_version": 1, "as_of": as_of.isoformat(), "brief": choices, "eligible_count": len(candidates), "companies": selected[:choices["company_count"]], "research_queue": queue}
    if research_pool:
        result.update(candidate_pool=selected, reserve_candidates=candidates[len(selected):], selection_stage="research")
    return result


@lru_cache(maxsize=1)
def service_profiles():
    return read_json(ROOT / "data/catalog.json")["services"]


def contains_term(text, terms):
    text = " " + re.sub(r"[^\w]+", " ", norm(text)) + " "
    return any(" " + re.sub(r"[^\w]+", " ", norm(term)) + " " in text for term in terms)


def buyer_priority(person, service):
    """Responsibility comes first. Prefer named functional owners within a fit tier."""
    cfg = service_profiles()[service]
    title = person["title"]
    specialist = contains_term(title, cfg["signals"])
    if not specialist and not contains_term(person["fit_evidence"], cfg["signals"]):
        return 0
    tier = FIT_TIERS[person["fit_tier"]]
    owner = contains_term(title, cfg["roles"] + sum(cfg["local_roles"].values(), []))
    if not specialist:
        tier = min(tier, FIT_TIERS["bridge"])
    return 4 * tier + (3 if owner else 2 if specialist and contains_term(title,
        ["head", "director", "directora", "leiter", "leitung", "responsable", "chief", "VP"]) else int(specialist))


def fitted_contacts(cache, company_id, service, as_of):
    contacts = [c for c in cache_contacts(cache, company_id, service, as_of)
                if c.get("linkedin_url") and c.get("fit_tier") in FIT_TIERS
                and c.get("fit_evidence", "").strip() and c.get("sales_angle", "").strip()
                and (service != PMO_SERVICE or c.get("responsibility_scope") in PMO_SCOPES)
                and buyer_priority(c, service)]
    return sorted(contacts, key=lambda c: (-buyer_priority(c, service), c["name"]))


def pool_companies(selection):
    return selection.get("candidate_pool", selection["companies"]) + selection.get("reserve_candidates", [])


def employer_key(name):
    """Normalize legal endings for lookup only. Never infer a subsidiary from a brand."""
    value = re.sub(r"[^\w]+", " ", norm(name).replace(".", "")).strip()
    return re.sub(r"(?: (?:gmbh|ag|sa|sl|slu|sau|se|kg|sarl|sociedad anonima|sociedad limitada))+$", "", value)


def match_employers(selection, names):
    pool = [(i, c["company_name"], employer_key(c["company_name"]))
            for i, c in enumerate(pool_companies(selection), 1)]
    for name in names:
        key = employer_key(name)
        hits = [(i, label) for i, label, value in pool if key and key == value]
        if not hits and len(key) >= 3:
            hits = [(i, label) for i, label, value in pool if f" {key} " in f" {value} "]
        yield {"input": name, "candidates": hits[:5], "count": len(hits)}


def search_plan(selection, cache, catalog, as_of):
    """Generate market searches and compact employer groups without sending data anywhere."""
    result = finalize(selection, cache, catalog, as_of)
    brief_data = selection["brief"]
    config = catalog["services"][brief_data["service"]]
    gap = result["shortfall"]
    print(f"Covered {len(result['companies'])}/{brief_data['company_count']}. {config['scope']}")
    if not gap:
        return
    print("Discovery query guide:", max(3, math.ceil(gap / 4)), "+ up to 5 targeted follow-ups")
    print("Primary:", " | ".join(config["roles"]))
    print("Secondary:", " | ".join(config["secondary"]))
    print("Check evidence for:", ", ".join(config["signals"]))
    languages = {"Barcelona": ["es"], "Switzerland": ["de", "fr", "it"]}
    for location in brief_data["locations"]:
        local = [role for language in languages.get(location, ["de"]) for role in config["local_roles"][language]]
        print(location, " | ".join(local))
        for titles in (config["roles"][:3], local[:3]):
            query = " OR ".join(f'"{title}"' for title in titles)
            print(f"site:linkedin.com/in/ ({query}) {location}")
    pending = set(result["unresearched_company_ids"])
    groups = {}
    count = 0
    for i, c in enumerate(pool_companies(selection), 1):
        if c["company_id"] not in pending:
            continue
        key = (c["country"], c["industry_group"])
        groups.setdefault(key, []).append(f'{i} {c["company_name"]}')
        count += 1
        if count >= gap:
            break
    for (country, sector), entries in groups.items():
        print(country, sector, *config["industry_roles"].get(sector, []))
        for start in range(0, len(entries), 5):
            print(" | ".join(entries[start:start+5]))


def finalize(selection, cache, catalog, as_of):
    choices = brief(selection["brief"], catalog)
    pool = pool_companies(selection)
    ranked, seen_ids = [], set()
    by_company = {}
    for person in cache["contacts"]:
        by_company.setdefault(person["company_id"], []).append(person)
    matches = {}
    for company in pool:
        cid = company["company_id"]
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        if not eligible(company, choices, catalog):
            raise ValueError("Candidate violates the submitted filters")
        if cid not in by_company:
            continue
        matches[cid] = fitted_contacts({"contacts": by_company[cid]}, cid, choices["service"], as_of)
        people = matches[cid][:CONTACTS_PER_COMPANY]
        if not people:
            continue
        tiers = [buyer_priority(c, choices["service"]) for c in people]
        ranked.append(((-max(tiers), -len(people), -sum(tiers), cid), company))
    ranked.sort(key=lambda item: item[0])
    # Assign one profile per employer first. Move a shared profile to another
    # employer only if its current owner has a qualified alternative.
    profiles = {cid: [profile_key(p["linkedin_url"]) for p in people] for cid, people in matches.items()}
    owners = {}
    def assign(cid, visited):
        for key in profiles[cid]:
            if key in visited:
                continue
            visited.add(key)
            if key not in owners or assign(owners[key], visited):
                owners[key] = cid
                return True
        return False

    selected = []
    for _, company in ranked:
        if assign(company["company_id"], set()):
            selected.append({**company, "accepted_profile_keys": []})
        if len(selected) == choices["company_count"]:
            break
    for company in selected:
        cid = company["company_id"]
        accepted = company["accepted_profile_keys"]
        accepted.extend(key for key in profiles[cid] if owners.get(key) == cid)
        for key in profiles[cid]:
            if len(accepted) >= CONTACTS_PER_COMPANY:
                break
            if key not in owners:
                owners[key] = cid
                accepted.append(key)
    covered = {c["company_id"] for c in selected}
    attempted = {a["company_id"] for a in cache["research_attempts"]
                 if a["service"] == choices["service"] and a["checked_on"] == as_of.isoformat()
                 and a["outcome"] in ("blocked", "not_found")}
    gap = choices["company_count"] - len(selected)
    done = covered | attempted
    remaining = [c["company_id"] for c in pool if c["company_id"] not in done]
    unresearched = [cid for cid in remaining if not matches.get(cid)]
    # Keep the original numbering even when advancing into the reserves.
    pending = set(remaining[:min(10, gap)])
    queue = [{"number": i, "company": c["company_name"], "country": c["country"],
              "roles": buyer_roles(c, choices["service"], catalog)[:3]}
             for i, c in enumerate(pool, 1) if c["company_id"] in pending]
    return {**selection, "companies": selected, "selection_stage": "research" if gap else "final",
            "as_of": as_of.isoformat(), "research_queue": queue, "unresearched_company_ids": unresearched,
            "shortfall": gap, "coverage": "complete" if not gap else "continue" if queue else "exhausted"}


def worklist(selection):
    """Keep the agent context small. Reference numbers belong to this selection only."""
    pending = {q["company_id"]: q for q in selection["research_queue"]}
    groups = {}
    for number, company in enumerate(selection.get("candidate_pool", selection["companies"]), 1):
        q = pending.get(company["company_id"])
        if not q:
            continue
        key = (company["country"], company["industry_group"], tuple(q["roles"]))
        line = f'{number} {company["company_name"]} ({company.get("city") or "?"})'
        if q["existing_names"]:
            line += " skip " + ", ".join(q["existing_names"])
        groups.setdefault(key, []).append(line)
    lines = []
    for (country, sector, roles), names in groups.items():
        lines.append(f'{country} / {sector}: {" | ".join(roles)}')
        lines.extend(names)
    return "\n".join(lines)


def live_rows(selection, path, as_of):
    """Expand numbered research notes into the usual evidence format."""
    data = load_cache()
    sources = {}
    pool = pool_companies(selection)
    service = selection["brief"]["service"]
    with open(path, encoding="utf-8-sig") as handle:
        for i, row in enumerate(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE), 1):
            if not row:
                continue
            try:
                if row[0].startswith("@"):
                    key, url = row
                    if key in sources:
                        raise ValueError("Repeated source key")
                    web_url(url)
                    sources[key] = url
                    continue
                if not 1 <= int(row[0]) <= len(pool):
                    raise ValueError("Invalid company number")
                company = pool[int(row[0])-1]
                if len(row) == 3 and row[1] in ("not_found", "blocked"):
                    data["research_attempts"].append(dict(company_id=company["company_id"], service=service,
                        outcome=row[1], note=row[2], checked_on=as_of.isoformat()))
                    continue
                number, name, title, profile, source, evidence, *mail = row
                fit = {}
                if selection.get("selection_stage") == "research":
                    tier, scope, angle, *mail = mail
                    if service == PMO_SERVICE and scope not in PMO_SCOPES:
                        raise ValueError("Missing or invalid PMO scope")
                    fit = dict(fit_tier=tier, responsibility_scope=scope, fit_evidence=evidence, sales_angle=angle)
                if len(mail) not in (0, 2):
                    raise ValueError("Invalid email fields")
                profile_key(profile)
                person = dict(company_id=company["company_id"], name=name, title=title,
                              linkedin_url=profile, role_source_url=profile if source == "=" else sources.get(source, source),
                              role_evidence=evidence, checked_on=as_of.isoformat(), services=[service], **fit)
                if mail:
                    person["email"] = dict(address=mail[0], status="public", checked_on=as_of.isoformat(),
                                           source_url=sources.get(mail[1], mail[1]))
                data["contacts"].append(person)
            except ValueError as exc:
                raise ValueError(f"Research row {i}: {exc}") from exc
    return data


def merge_cache(previous, incoming):
    merged = {"schema_version": 1}
    specs = {"contacts": lambda c: (c["company_id"], contact_key(c)), "email_patterns": lambda p: p["id"], "research_attempts": lambda a: (a["company_id"], a["service"])}
    for field, key in specs.items():
        records = {}
        for record in previous[field] + incoming[field]:
            identity = key(record)
            old = records.get(identity)
            if old and field != "email_patterns" and old["checked_on"] > record["checked_on"]:
                continue
            if old and field == "contacts" and old["checked_on"] == record["checked_on"] and norm(old["title"]) == norm(record["title"]):
                record = {**record, "services": sorted(set(old["services"] + record["services"]))}
            if old and field == "contacts" and not record.get("email") and old.get("email"):
                record = {**record, "email": old["email"]}
            records[identity] = record
        merged[field] = list(records.values())
    return merged


def email_display(contact, cache, as_of):
    email = contact.get("email")
    if not email or age(email["checked_on"], as_of) > 90:
        return ""
    if email["status"] == "inferred":
        pattern = next(p for p in cache["email_patterns"] if p["id"] == email["pattern_id"])
        if any(age(e["checked_on"], as_of) > 90 for e in pattern["examples"]):
            return ""
        return email["address"] + " - unverified (pattern inferred)"
    return email["address"]


def output_rows(selection, cache, as_of):
    rows, seen = [], set()
    for company in selection["companies"]:
        emitted = 0
        people = fitted_contacts(cache, company["company_id"], selection["brief"]["service"], as_of) if selection.get("selection_stage") == "final" else cache_contacts(cache, company["company_id"], selection["brief"]["service"], as_of)
        for contact in people:
            if "accepted_profile_keys" in company and profile_key(contact["linkedin_url"]) not in company["accepted_profile_keys"]:
                continue
            identity = contact_key(contact) if contact.get("linkedin_url") else company["company_id"] + ":" + contact_key(contact)
            if not contact.get("linkedin_url") or identity in seen:
                continue
            seen.add(identity)
            rows.append([company["company_name"], contact["name"], contact["title"], contact.get("linkedin_url", ""), email_display(contact, cache, as_of), contact.get("sales_angle", "")])
            emitted += 1
            if emitted == CONTACTS_PER_COMPANY:
                break
    return rows


def markdown(rows):
    def safe(value):
        return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;").replace("\n", " ").replace("\r", " ").replace("[", "\\[").replace("]", "\\]")
    lines = [" | ".join(HEADERS), " | ".join(["---"] * len(HEADERS))]
    for row in rows:
        cells = [safe(v) for v in row]
        if row[3]:
            cells[3] = "[" + safe(row[3]) + "](" + row[3].replace(")", "%29").replace("(", "%28") + ")"
        lines.append(" | ".join(cells))
    return "\n".join(lines) + "\n"


def prepare_form(catalog, all_companies, output, answers=None, inline=False):
    # all_companies is retained for existing callers; opening the form never uses it.
    from forms import render_form
    html = render_form(catalog, answers, inline=inline)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    sub = parser.add_subparsers(dest="command", required=True)
    form = sub.add_parser("form")
    form.add_argument("--output", required=True)
    form.add_argument("--answers")
    form.add_argument("--inline", action="store_true")
    pick = sub.add_parser("select")
    pick.add_argument("--worklist", action="store_true")
    pick.add_argument("--brief", required=True)
    pick.add_argument("--cache", help="Optional previous research; omitted or missing means a cold start")
    pick.add_argument("--output", required=True)
    pick.add_argument("--refresh", action="store_true")
    pick.add_argument("--research-pool", action="store_true", help="Prepare a broader provisional pool; finalize after online research")
    pick.add_argument("--plan", action="store_true", help="Prepare role-first research and eligible reserves")
    lookup = sub.add_parser("match", help="Resolve public employer names against the filtered pool")
    lookup.add_argument("--selection", required=True)
    lookup.add_argument("names", nargs="+")
    final = sub.add_parser("finalize")
    final.add_argument("--selection", required=True)
    final.add_argument("--contacts", dest="cache")
    final.add_argument("--rows", help="Cumulative verified research TSV for the original pool")
    final.add_argument("--partial-reason", help="Document a real interruption or exhausted search")
    final.add_argument("--output", required=True)
    merge = sub.add_parser("merge")
    merge.add_argument("--cache", help="Optional previous research to extend")
    merge.add_argument("--incoming", required=True)
    merge.add_argument("--output", required=True)
    export = sub.add_parser("export")
    export.add_argument("--rows", help="Compact live research TSV for this selection")
    export.add_argument("--selection", required=True)
    export.add_argument("--contacts", "--cache", dest="cache", help="Current session findings, optionally including reusable contacts")
    export.add_argument("--output-dir", required=True)
    export.add_argument("--files", nargs="+", choices=["xlsx", "csv"], default=[], help="Create requested file formats only; default is the copyable chat table")
    validate = sub.add_parser("validate")
    validate.add_argument("--cache", help="Optionally validate an existing contact file too")
    args = parser.parse_args()
    catalog = read_json(ROOT / "data/catalog.json")
    if args.command == "form":
        prepare_form(catalog, None, args.output, read_json(args.answers) if args.answers else None, inline=args.inline)
        print(json.dumps({"path": Path(args.output).resolve().as_posix()}))
        return
    if args.command == "match":
        for hit in match_employers(read_json(args.selection), args.names):
            print(json.dumps(hit, ensure_ascii=False))
        return
    all_companies = companies(catalog)
    known_ids = {c["company_id"] for c in all_companies}
    cache = validate_cache(load_cache(args.cache), catalog, known_ids, args.as_of)
    if args.command == "select":
        selection = select(all_companies, brief(read_json(args.brief), catalog), cache, catalog, args.as_of, args.refresh, args.research_pool or args.plan)
        write_json(args.output, selection)
        if args.plan:
            search_plan(selection, cache, catalog, args.as_of)
            return
        if args.worklist and args.research_pool:
            initial = finalize(selection, cache, catalog, args.as_of)
            print(json.dumps({"coverage": initial["coverage"], "covered": len(initial["companies"]),
                              "next": initial["research_queue"]}))
        elif args.worklist:
            print(worklist(selection))
        print(json.dumps({"selected": len(selection["companies"]), "eligible": selection["eligible_count"], "research_queue": len(selection["research_queue"])}))
    elif args.command == "finalize":
        selection = read_json(args.selection)
        if any(c["company_id"] not in known_ids for c in pool_companies(selection)):
            raise ValueError("Unknown candidate company ID")
        if args.rows:
            if selection.get("selection_stage") != "research":
                raise ValueError("Use the original research pool with --rows")
            incoming = live_rows(selection, args.rows, args.as_of)
            validate_cache(incoming, catalog, known_ids, args.as_of)
            cache = validate_cache(merge_cache(cache, incoming), catalog, known_ids, args.as_of)
            write_json(Path(args.output).with_suffix(".findings.json"), cache)
        result = finalize(selection, cache, catalog, args.as_of)
        if result["shortfall"] and (args.partial_reason or "").strip():
            result.update(selection_stage="final", coverage="partial", partial_reason=args.partial_reason)
        write_json(args.output, result)
        print(json.dumps({"coverage": result["coverage"], "covered": len(result["companies"]),
                          "requested": result["brief"]["company_count"], "shortfall": result["shortfall"],
                          "contacts": sum(len(c["accepted_profile_keys"]) for c in result["companies"]),
                          "next": result["research_queue"]}))
    elif args.command == "merge":
        incoming = validate_cache(read_json(args.incoming), catalog, known_ids, args.as_of)
        merged = validate_cache(merge_cache(cache, incoming), catalog, known_ids, args.as_of)
        write_json(args.output, merged)
        print(json.dumps({"contacts": len(merged["contacts"]), "attempts": len(merged["research_attempts"])}))
    elif args.command == "export":
        selection = read_json(args.selection)
        if selection.get("selection_stage") == "research":
            raise ValueError("Finalize the researched candidate pool before export")
        brief(selection["brief"], catalog)
        if len(selection["companies"]) > 200 or any(c["company_id"] not in known_ids for c in selection["companies"]):
            raise ValueError("Invalid fixed company selection")
        if args.rows:
            incoming = live_rows(selection, args.rows, args.as_of)
            validate_cache(incoming, catalog, known_ids, args.as_of)
            cache = validate_cache(merge_cache(cache, incoming), catalog, known_ids, args.as_of)
        rows = output_rows(selection, cache, args.as_of)
        if selection.get("selection_stage") == "final":
            expected = sum(len(c["accepted_profile_keys"]) for c in selection["companies"])
            if len(rows) != expected:
                raise ValueError("Contact evidence changed or missing. Finalize again with the matching findings.")
        target = Path(args.output_dir)
        target.mkdir(parents=True, exist_ok=True)
        if args.rows:
            write_json(target / "findings.json", cache)
        (target / "results.md").write_text(markdown(rows), encoding="utf-8")
        if "csv" in args.files:
            with (target / "results.csv").open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(HEADERS)
                writer.writerows([["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row] for row in rows])
        if "xlsx" in args.files:
            from xlsx_table import write_xlsx
            write_xlsx(target / "results.xlsx", HEADERS, rows)
        write_json(target / "research-log.json", {"as_of": args.as_of.isoformat(), "brief": selection["brief"], "shortfall": selection.get("shortfall"), "unresearched_company_ids": selection.get("unresearched_company_ids", []), "companies": [{k: v for k, v in c.items() if k != "cached_contacts"} for c in selection["companies"]], "research_attempts": [a for a in cache["research_attempts"] if a["service"] == selection["brief"]["service"]]})
        print(json.dumps({"companies": len(selection["companies"]), "contacts": len(rows), "markdown": (target / "results.md").resolve().as_posix(), **{kind: (target / ("results." + kind)).resolve().as_posix() for kind in set(args.files)}}))
    else:
        print(json.dumps({"companies": len(all_companies), "contacts": len(cache["contacts"]), "status": "valid"}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
