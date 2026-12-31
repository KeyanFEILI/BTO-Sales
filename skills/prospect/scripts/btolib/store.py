"""What earlier runs learned, kept between runs without anyone passing a file.

Two things are kept, in the BTO-Sales folder in the person's home (or the folder named by
BTO_SALES_HOME, which a team can point at a shared drive):
  contacts.json   every verified person, reused while the check is younger than 90 days
  delivered.json  which company was delivered for which service and when, so the same
                  companies are not handed out again and again
  rates.json      how many of the companies a run checked ended with a verified contact,
                  so the next run of the same kind can send enough companies in its first round
"""
from datetime import date

from .core import home, read_json, setting, today, write_json


def _path(name):
    return home() / "store" / name


def _load(name, empty):
    path = _path(name)
    try:
        return read_json(path) if path.exists() else empty
    except ValueError:
        return empty


def contacts():
    return _load("contacts.json", [])


def reusable(company_id, services):
    """Fresh, not rejected contacts for a company and any of the requested services, best first."""
    limit = setting("contact_fresh_days")
    found = [c for c in contacts()
             if c["company_id"] == company_id and c["service"] in services and not c.get("rejected")
             and 0 <= (today() - date.fromisoformat(c["checked_on"])).days <= limit]
    return sorted(found, key=lambda c: (-c["priority"], c["name"]))


def delivered_ids(services):
    """Companies delivered for any of these services within the skip window."""
    limit = setting("skip_delivered_days")
    ids = set()
    for item in _load("delivered.json", []):
        if item["service"] in services and 0 <= (today() - date.fromisoformat(item["on"])).days <= limit:
            ids.add(item["company_id"])
    return ids


def remember(run_id, people, companies):
    """Add a finished run's verified people and delivered companies. Newer checks win."""
    kept = {(c["company_id"], c["profile"]): c for c in contacts()}
    for person in people:
        key = (person["company_id"], person["profile"])
        old = kept.get(key)
        if old and old["checked_on"] > person["checked_on"]:
            continue
        kept[key] = {k: v for k, v in person.items() if k not in ("company", "origin")} | {"run": run_id}
    write_json(_path("contacts.json"), sorted(kept.values(), key=lambda c: (c["company_id"], c["name"])))
    log = [item for item in _load("delivered.json", []) if item.get("run") != run_id]
    log += [{"company_id": company_id, "service": service, "on": today().isoformat(), "run": run_id}
            for company_id, service in companies]
    write_json(_path("delivered.json"), log)


def reject(profile, reason):
    """Mark a person as wrong, so no later run offers them again."""
    people, hit = contacts(), 0
    for person in people:
        if person["profile"] == profile:
            person["rejected"] = reason
            hit += 1
    if hit:
        write_json(_path("contacts.json"), people)
    return hit


def restore(profile):
    """Take back a mark made by mistake."""
    people, hit = contacts(), 0
    for person in people:
        if person["profile"] == profile and person.pop("rejected", None) is not None:
            hit += 1
    if hit:
        write_json(_path("contacts.json"), people)
    return hit


def _kind(brief, wide=False):
    return {"services": sorted(brief["services"]), "locations": sorted(brief["locations"]), "wide": bool(wide)}


def note_rate(run_id, brief, checked, covered, wide=False):
    """Keep how many checked companies ended with a verified contact. Small runs say too little to keep."""
    if checked < 10:
        return
    rates = [item for item in _load("rates.json", []) if item.get("run") != run_id]
    rates.append(_kind(brief, wide) | {"checked": checked, "covered": covered, "on": today().isoformat(), "run": run_id})
    write_json(_path("rates.json"), rates[-200:])


def hit_rate(brief, wide=False, runs=5):
    """The share of checked companies that ended with a contact in the last runs of this kind.
    None until those runs checked 30 companies between them."""
    kind = _kind(brief, wide)
    same = [item for item in _load("rates.json", []) if {k: item.get(k, False) for k in kind} == kind][-runs:]
    checked = sum(item["checked"] for item in same)
    if checked < 30:
        return None
    return max(0.05, sum(item["covered"] for item in same) / checked)
