"""The request: one canonical shape, whatever form it arrived in.

A request comes from the form page, from an assistant that filled it from a chat message,
or from a brief written for an earlier version. All of them pass through `normalise`, so
there is exactly one set of rules for what a valid request is.
"""
from .core import Refused, catalog, employer_key, fields, money

OLD_NAMES = {
    "geographyOverride": "geography", "minRevenueEUR": "min_revenue_eur",
    "maxRevenueEUR": "max_revenue_eur", "employeeBands": "employee_bands",
    "companyNames": "company_names", "contactLevels": "contact_levels",
    "specificRoles": "specific_roles",
}
IGNORED = {"kind", "schema_version"}


def _whole(value, label, allow_none=False):
    if value is None and allow_none:
        return None
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise Refused(f"{label} must be a whole number of euros, and '{value}' is not.")
    return value


def _list(value, label):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise Refused(f"{label} must be a list of choices.")
    return list(dict.fromkeys(item.strip() for item in value if item.strip()))


def _names(value):
    if isinstance(value, str):
        value = value.replace(";", "\n").splitlines()
    names, seen = [], set()
    for name in _list(value, "Company names"):
        key = employer_key(name) or name.casefold()
        if key not in seen:
            seen.add(key)
            names.append(name)
    return names


def _old_shapes(raw):
    """Map briefs written for the two earlier tools onto today's field names."""
    value = dict(raw.get("bto_prospect_finder", raw))
    for old, new in OLD_NAMES.items():
        if old in value:
            value.setdefault(new, value.pop(old))
    if "service" in value:
        value.setdefault("services", value.pop("service"))
    if "country" in value:
        value.setdefault("locations", value.pop("country"))
    if "industry" in value:
        value.setdefault("industries", value.pop("industry"))
    if "revenue_range" in value:
        ranges = catalog()["legacy_revenue_ranges"]
        name = value.pop("revenue_range")
        if name not in ranges:
            raise Refused(f"'{name}' is not a known revenue range.", "Give a minimum and a maximum in euros instead.")
        low, high = ranges[name]
        if value.get("min_revenue_eur", low) != low or value.get("max_revenue_eur", high) != high:
            raise Refused("The revenue range and the separate minimum and maximum disagree.", "Keep one of them.")
        value["min_revenue_eur"], value["max_revenue_eur"] = low, high
    levels = value.get("contact_levels")
    if isinstance(levels, list):
        value["contact_levels"] = [str(level).split(":")[0].split(",")[0].strip() for level in levels]
    return value


def provided(raw):
    """The answers a raw request actually carries, by today's field names."""
    known = {field["key"] for field in fields()}
    return {key for key in _old_shapes(raw) if key in known}


def normalise(raw, lenient=False):
    """Return the canonical request, or refuse with the one thing that is wrong.

    `lenient` is for the form's live count while the person is still choosing: a missing
    service or location is then not an error, it just counts nothing yet.
    """
    if not isinstance(raw, dict):
        raise Refused("A request must be a set of named answers.")
    cat = catalog()
    value = _old_shapes(raw)
    known = {field["key"] for field in fields()}
    unknown = sorted(set(value) - known - IGNORED)
    if unknown:
        raise Refused("Unknown answer: " + ", ".join(unknown) + ".", "The answers a request can hold are: " + ", ".join(sorted(known)) + ".")
    wide = bool(str(value.get("geography") or "").strip()) or value.get("presence", "Both") != "Both" \
        or any(band != "Any" for band in value.get("employee_bands") or []) or raw.get("kind") == "bto_prospecting_brief"
    out = dict(cat["defaults"])
    out.update({key: value[key] for key in value if key in known})
    source = value.get("source") or ("web" if wide else "database")
    if source not in ("database", "web"):
        raise Refused(f"'{source}' is not a place to look.", "Choose database or web.")
    out["source"] = source

    out["services"] = _list(out["services"], "Service")
    wrong = [s for s in out["services"] if s not in cat["services"]]
    if wrong:
        raise Refused(f"'{wrong[0]}' is not a BTO service.", "The services are: " + "; ".join(cat["services"]) + ".")
    if not out["services"] and not lenient:
        raise Refused("No service is chosen.", "Choose at least one service.")

    low = _whole(out["min_revenue_eur"], "The revenue minimum")
    high = _whole(out["max_revenue_eur"], "The revenue maximum", allow_none=True)
    if high is not None and high < low:
        raise Refused(f"The revenue maximum ({money(high)}) is below the minimum ({money(low)}).",
                      "Change one of them. Nothing is swapped or widened for you.")
    out["min_revenue_eur"], out["max_revenue_eur"] = low, high

    out["company_names"] = _names(out["company_names"])
    count = out["company_count"]
    if isinstance(count, str) and count.strip().isdigit():
        count = int(count)
    top = cat["settings"]["max_company_count"]
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= top:
        raise Refused(f"The number of companies must be a whole number from 1 to {top}.")
    out["company_count"] = len(out["company_names"]) or count

    if source == "database":
        out["locations"] = _list(out["locations"], "Location")
        outside = [place for place in out["locations"] if place not in cat["countries"]]
        if outside:
            raise Refused(f"'{outside[0]}' is not in the company database, which covers " + ", ".join(cat["countries"]) + ".",
                          "Send the request with source web and that place as geography.")
        out["industries"] = _list(out["industries"], "Industry")
        groups = ["All industries", *cat["industries"]]
        wrong = [name for name in out["industries"] if name not in groups]
        if wrong:
            raise Refused(f"'{wrong[0]}' is not an industry group.", "The groups are: " + "; ".join(groups) + ".")
        if "All industries" in out["industries"]:
            out["industries"] = ["All industries"]
        if not lenient and not out["locations"]:
            raise Refused("No location is chosen.", "Choose at least one location.")
        if not lenient and not out["industries"]:
            raise Refused("No industry is chosen.", "Choose at least one industry, or All industries.")
        out["geography"], out["presence"], out["employee_bands"] = "", "Both", ["Any"]
    else:
        out["geography"] = str(out["geography"] or "").strip() or cat["web"]["default_geography"]
        if out["presence"] not in cat["web"]["presence"]:
            raise Refused(f"'{out['presence']}' is not a presence choice.", "Choose Headquarters, Local office or Both.")
        bands = _list(out["employee_bands"], "Employees")
        wrong = [band for band in bands if band != "Any" and band not in cat["web"]["employee_bands"]]
        if wrong:
            raise Refused(f"'{wrong[0]}' is not an employee band.", "The bands are: " + "; ".join(cat["web"]["employee_bands"]) + ".")
        out["employee_bands"] = ["Any"] if not bands or "Any" in bands else bands
        out["locations"], out["industries"], out["skip_delivered"] = [], ["All industries"], False

    out["contact_levels"] = _list(out["contact_levels"], "Contact level")
    wrong = [level for level in out["contact_levels"] if level not in cat["web"]["contact_levels"]]
    if wrong:
        raise Refused(f"'{wrong[0]}' is not a contact level.", "The levels are: " + ", ".join(cat["web"]["contact_levels"]) + ".")
    out["specific_roles"] = str(out["specific_roles"] or "").strip()
    out["skip_delivered"] = bool(out["skip_delivered"])
    if out["stop_after"] not in ("contacts", "companies"):
        raise Refused(f"'{out['stop_after']}' is not a delivery choice.", "Choose contacts or companies.")
    return out


def summary(brief):
    """One line a person recognises as their request."""
    parts = [" + ".join(brief["services"]) or "no service yet"]
    if brief["company_names"]:
        parts.append(f"{len(brief['company_names'])} named companies")
    elif brief["source"] == "database":
        parts.append(", ".join(brief["locations"]) or "no location yet")
        if brief["industries"] != ["All industries"]:
            parts.append(", ".join(brief["industries"]))
    else:
        parts.append(brief["geography"])
        if brief["presence"] != "Both":
            parts.append(brief["presence"].lower() + " there")
        if brief["employee_bands"] != ["Any"]:
            parts.append("employees " + " or ".join(brief["employee_bands"]))
    high = brief["max_revenue_eur"]
    parts.append("revenue " + (f"from {money(brief['min_revenue_eur'])}" if high is None else f"{money(brief['min_revenue_eur'])} to {money(high)}"))
    if not brief["company_names"]:
        parts.append(f"{brief['company_count']} companies")
    if brief["stop_after"] == "companies":
        parts.append("companies only")
    return " · ".join(parts)


def questions():
    """The request as plain questions, for a host that can show neither the page nor a browser."""
    cat, lines = catalog(), []
    for field in fields():
        choices = field.get("choices")
        if isinstance(choices, str):
            node = cat
            for part in choices.split(":", 1)[1].split("."):
                node = node[part]
            choices = [money(c) if field["type"] == "money" else str(c) for c in (node if isinstance(node, list) else list(node))]
            if field.get("all"):
                choices = [field["all"], *[c for c in choices if c != field["all"]]]
        elif isinstance(choices, list):
            choices = [choice["value"] for choice in choices]
        default = cat["defaults"].get(field["key"])
        line = f"{field['key']} — {field['label']}"
        if field["applies"] != "both":
            line += f" (only when source is {field['applies']})"
        if choices:
            line += "\n    choices: " + " | ".join(choices)
        line += f"\n    default: {money(default) if field['type'] == 'money' else default!r}"
        line += "\n    " + field["forAgents"]
        lines.append(line)
    return "\n".join(lines)
