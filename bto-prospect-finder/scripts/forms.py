"""Build small ready-to-display forms from the catalog, without company/contact data."""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def amount(value):
    if value is None:
        return "No upper limit"
    if value == 0:
        return "Any revenue"
    return "€" + (f"{value / 1e9:g}bn" if value >= 1e9 else f"{value / 1e6:g}m")


def render_form(catalog, answers=None, inline=False):
    from finder import brief, revenue_bounds
    initial = dict(catalog["defaults"])
    provided = (answers or {}).get("bto_prospect_finder", answers or {})
    initial.update(provided)
    for plural, legacy in [("locations", "country"), ("industries", "industry")]:
        if legacy in provided and plural not in provided:
            initial.pop(plural, None)
    if "revenue_range" in provided and not any(k in provided for k in ["min_revenue_eur", "max_revenue_eur"]):
        initial["min_revenue_eur"], initial["max_revenue_eur"] = revenue_bounds(provided, catalog)
    initial.pop("revenue_range", None)
    initial = brief(initial, catalog)

    def choices(field, values, multiple=False):
        selected = initial[field] if multiple else [initial[field]]
        kind = "checkbox" if multiple else "radio"
        return "".join(f'<label class="bpf-choice"><input type="{kind}" name="{field}" value="{escape(str(value), quote=True)}"{" checked" if value in selected else ""}><span>{escape(str(value))}</span></label>' for value in values)

    def options(field, values, money=False):
        values = list(values)
        if initial[field] not in values:
            values.append(initial[field])
        return "".join(f'<option value="{escape(str(value) if value is not None else "", quote=True)}"{" selected" if value == initial[field] else ""}>{escape(amount(value) if money else str(value))}</option>' for value in values)

    fragment = (ROOT / "assets/questionnaire.template.html").read_text(encoding="utf-8")
    substitutions = {
        "COUNTRIES": choices("locations", catalog["countries"], True),
        "SERVICES": choices("service", list(catalog["services"])),
        "INDUSTRIES": choices("industries", ["All industries", *catalog["industries"]], True),
        "INDUSTRY_SUMMARY": escape(", ".join(initial["industries"]) if len(initial["industries"]) <= 2 else f'{len(initial["industries"])} industries selected'),
        "COUNTS": choices("company_count", list(dict.fromkeys([*catalog["company_counts"], initial["company_count"]]))),
        "MINIMUMS": options("min_revenue_eur", catalog["revenue_minimums"], True),
        "MAXIMUMS": options("max_revenue_eur", catalog["revenue_maximums"], True),
    }
    for token, value in substitutions.items():
        fragment = fragment.replace("{{" + token + "}}", value)
    if inline:
        return fragment
    return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; connect-src \'none\'; base-uri \'none\'; form-action \'none\'"><title>BTO Prospect Finder</title><style>html{color-scheme:light dark}body{margin:0;padding:24px;font:15px system-ui,sans-serif;background:light-dark(#f4f6f7,#171a1c)}body>div{max-width:760px;margin:auto}@media(max-width:480px){body{padding:10px}}</style></head><body>\n' + fragment + '\n</body></html>\n'


def build_assets():
    catalog = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
    for name, inline in [("questionnaire.html", False), ("questionnaire-inline.html", True)]:
        (ROOT / "assets" / name).write_text(render_form(catalog, inline=inline), encoding="utf-8")


if __name__ == "__main__":
    build_assets()
