"""The bundled company database: filtering, ordering and name lookup. Nothing here goes online.

The filter and ordering rules are carried over unchanged from BTO Prospect Finder 1.5.0.
"""
import hashlib
import math
from functools import lru_cache

from .core import DATA, catalog, employer_key, money, norm, read_json


def _keywords():
    return [(name, tuple(map(norm, terms))) for name, terms in catalog()["industries"].items()]


def industry_group(industry, keywords=None):
    text = norm(industry).replace("datenbanken", "").replace("biotechnolog", "biotech")
    if text == "it":
        return "Technology & Telecom"
    for name, terms in keywords or _keywords():
        if any(term in text for term in terms):
            return name
    return "Other / Not specified"


@lru_cache(maxsize=1)
def companies():
    """Every company once, with a stable id and its industry group."""
    result, seen, ids = [], set(), set()
    keywords = _keywords()
    for raw in read_json(DATA / "companies.json"):
        key = norm(raw["country"]) + "|" + norm(raw["company_name"])
        if key in seen:
            continue
        seen.add(key)
        suffix = str(raw.get("company_id") or hashlib.sha256(key.encode()).hexdigest()[:20])
        company_id = norm(raw["country"]).replace(" ", "-") + "-" + suffix
        if company_id in ids:
            raise ValueError("Two companies in the database share one id: " + company_id)
        ids.add(company_id)
        revenue = raw.get("annual_revenue_eur")
        usable = isinstance(revenue, (int, float)) and not isinstance(revenue, bool) and math.isfinite(revenue)
        result.append({
            "id": company_id, "name": raw["company_name"], "country": raw["country"],
            "city": raw.get("city") or "", "sector": industry_group(raw.get("industry", ""), keywords),
            "industry": raw.get("industry") or "", "revenue_eur": revenue if usable else None,
            "year": raw.get("financial_year"), "revenue_status": raw.get("revenue_verification_status") or "estimated",
            "website": raw.get("website") or "", "revenue_source": raw.get("source") or "",
            "key": employer_key(raw["company_name"]),
        })
    return result


def in_location(company, location):
    if location == "Barcelona":
        return company["country"] == "Spain" and norm(company["city"]) == "barcelona"
    return company["country"] == location


def why_not(company, brief):
    """The first rule a database company fails, in words a person can read. None when it passes."""
    if not any(in_location(company, place) for place in brief["locations"]):
        where = ", ".join(part for part in (company["city"], company["country"]) if part)
        return f"is in {where}, outside {', '.join(brief['locations'])}"
    if brief["industries"] != ["All industries"] and company["sector"] not in brief["industries"]:
        return f"is in {company['sector']}, not in {', '.join(brief['industries'])}"
    revenue, low, high = company["revenue_eur"], brief["min_revenue_eur"], brief["max_revenue_eur"]
    if revenue is None:
        return "has no recorded revenue"
    if revenue < low:
        return f"has revenue {money(revenue)}, below {money(low)}"
    if high is not None and revenue > high:
        return f"has revenue {money(revenue)}, above {money(high)}"
    return None


def ordered(candidates, brief):
    """Verified revenue first, newest year first, larger first. A company in a sector with a
    known buyer for the service may move up by at most half its rank. Then one company per
    location in turn, so several locations share the top of the list."""
    services = catalog()["services"]
    sectors = {sector for service in brief["services"] for sector in services[service]["industry_roles"]}
    candidates = sorted(candidates, key=lambda c: (-(c["year"] or 0), -c["revenue_eur"], c["id"]))
    positions, priority = {}, {}
    for company in candidates:
        estimated = company["revenue_status"] != "verified"
        rank = positions[estimated] = positions.get(estimated, 0) + 1
        priority[company["id"]] = (estimated, rank if company["sector"] in sectors else 2 * rank)
    candidates.sort(key=lambda c: priority[c["id"]])
    groups = [[c for c in candidates if in_location(c, place)] for place in brief["locations"]]
    spread, seen = [], set()
    for index in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if index < len(group) and group[index]["id"] not in seen:
                seen.add(group[index]["id"])
                spread.append(group[index])
    return spread


def lookup(name, among=None):
    """Database companies a written name could mean: exact name first, then names containing it."""
    key = employer_key(name)
    pool = companies() if among is None else among
    exact = [c for c in pool if key and c["key"] == key]
    if exact or len(key) < 3:
        return exact
    return [c for c in pool if f" {key} " in f" {c['key']} "][:8]


def entry(company):
    """What a run keeps about a pool company: enough to research and to render, nothing more."""
    return {k: company[k] for k in ("id", "name", "country", "city", "sector", "revenue_eur", "year", "revenue_status", "website", "revenue_source")} | {"origin": "database"}


def build_pool(brief, delivered=()):
    """Turn a request into the numbered list of companies the run may research.

    Returns the pool, how many companies matched, how many were left out because they
    were delivered recently, and what happened to each named company.
    """
    delivered = set(delivered)
    named = []
    if brief["source"] == "web":
        return {"pool": [], "matched": 0, "left_out_delivered": 0,
                "named": [{"name": name, "outcome": "check"} for name in brief["company_names"]]}
    if brief["company_names"]:
        pool, taken = [], set()
        for name in brief["company_names"]:
            hits = lookup(name)
            if not hits:
                named.append({"name": name, "outcome": "check"})
            elif len(hits) > 1:
                named.append({"name": name, "outcome": "ambiguous", "candidates": [f"{c['name']} ({c['city'] or c['country']})" for c in hits]})
            elif hits[0]["id"] in taken:
                named.append({"name": name, "outcome": "duplicate", "company": hits[0]["name"]})
            else:
                reason = why_not(hits[0], brief)
                if reason:
                    named.append({"name": name, "outcome": "excluded", "company": hits[0]["name"], "reason": reason})
                else:
                    taken.add(hits[0]["id"])
                    pool.append(entry(hits[0]))
                    named.append({"name": name, "outcome": "included", "company": hits[0]["name"]})
        return {"pool": pool, "matched": len(pool), "left_out_delivered": 0, "named": named}
    matching = [c for c in companies() if why_not(c, brief) is None]
    fresh = [c for c in matching if not (brief["skip_delivered"] and c["id"] in delivered)]
    return {"pool": [entry(c) for c in ordered(fresh, brief)], "matched": len(matching),
            "left_out_delivered": len(matching) - len(fresh), "named": named}


def preview(brief, delivered=()):
    """The numbers the form shows while the person is still choosing."""
    if brief["source"] == "web":
        return {"source": "web", "matched": None}
    if not brief["locations"] or not brief["industries"]:
        return {"source": "database", "matched": 0, "verified": 0, "left_out_delivered": 0, "top": []}
    built = build_pool(brief, delivered)
    pool = built["pool"]
    return {"source": "database", "matched": built["matched"], "available": len(pool),
            "verified": sum(1 for c in pool if c["revenue_status"] == "verified"),
            "left_out_delivered": built["left_out_delivered"],
            "top": [c["name"] for c in pool[:5]], "named": built["named"]}
