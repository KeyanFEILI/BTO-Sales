"""The result is rendered from the run's files by code, never retyped by the assistant.

`final` decides which companies and people make the table. The table functions turn that
into the chat table, a spreadsheet and the data for the results page.
"""
from collections import Counter
import csv
import io
import re
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

from .core import money, norm, setting

CHAT = ["Company", "Contact", "Role", "LinkedIn", "Email", "Sales angle"]
CHAT_WEB = ["Company", "Sector", "HQ / office", "Own revenue (year)", "Service: signal", "Contact", "Role", "LinkedIn"]
COMPANIES_ONLY = ["Company", "Sector", "HQ / office", "Own revenue (year)", "Service: signal"]
FULL = ["Company", "Country", "City", "Sector", "Revenue EUR", "Year", "Revenue status", "Service", "Contact", "Role",
        "LinkedIn", "Email", "Sales angle", "Fit", "What the source says", "Role source", "Checked on", "Link"]
FULL_WIDTHS = [34, 14, 16, 24, 16, 8, 14, 24, 26, 36, 52, 34, 44, 10, 60, 52, 12, 22]


def people_by_company(run):
    """Recorded people per company number, best fit first, each person once."""
    best = {}
    for person in run.contacts():
        if person.get("rejected"):
            continue
        old = best.get(person["profile"])
        if not old or (person["priority"], -person["company"]) > (old["priority"], -old["company"]):
            best[person["profile"]] = person
    grouped = {}
    for person in best.values():
        grouped.setdefault(person["company"], []).append(person)
    for number, people in grouped.items():
        people.sort(key=lambda p: (-p["priority"], p["name"]))
        seen, unique = set(), []
        for person in people:
            if norm(person["name"]) not in seen:
                seen.add(norm(person["name"]))
                unique.append(person)
        grouped[number] = unique
    return grouped


def final(run, keep=()):
    """The companies and people of the result, in delivery order.

    `keep` holds the company numbers of a table the person has already seen. Those companies stay, in the same
    order, for as long as one verified person is left at them: when the person throws out one contact, the
    rest of the table does not move."""
    brief, pool = run.brief, run.pool
    per_company = setting("contacts_per_company")
    if brief["stop_after"] == "companies":
        return [{"number": n, "company": c, "people": []} for n, c in enumerate(pool, 1)][:brief["company_count"]]
    grouped = people_by_company(run)
    rows = [{"number": number, "company": pool[number - 1], "people": people[:per_company]}
            for number, people in grouped.items() if people]
    if brief["company_names"]:
        rows.sort(key=lambda row: row["number"])
    elif keep:
        place = {number: index for index, number in enumerate(keep)}
        rows.sort(key=lambda row: (place.get(row["number"], len(place)), -max(p["priority"] for p in row["people"]),
                                   -len(row["people"]), row["number"]))
    else:
        rows.sort(key=lambda row: (-max(p["priority"] for p in row["people"]), -len(row["people"]),
                                   -sum(p["priority"] for p in row["people"]), row["number"]))
    return rows[:brief["company_count"]]


def email_text(person):
    email = person.get("email")
    if not email:
        return ""
    return email["address"] + (" (unverified, inferred from the company pattern)" if email["status"] == "inferred" else "")


def place(company):
    where = ", ".join(part for part in (company.get("city"), company.get("country")) if part)
    if company.get("origin") == "web":
        return ("HQ: " if company.get("presence") == "headquarters" else "Office: ") + where
    return where


def revenue_text(company):
    if company.get("revenue_eur") is None:
        return ""
    return money(company["revenue_eur"]) + (f" ({company['year']})" if company.get("year") else "")


def signal_text(company):
    return f"{company['service']}: {company['signal']}" + ("" if company.get("signal_date") in (None, "undated") else f" ({company['signal_date']})")


def _cell(value):
    text = str(value).replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
    return text.replace("\n", " ").replace("\r", " ").replace("[", "\\[").replace("]", "\\]")


def _link(url):
    return "[" + _cell(url) + "](" + url.replace("(", "%28").replace(")", "%29") + ")" if url else ""


def chat_table(run, rows):
    """The Markdown table for the chat. Company facts repeat on every row so a copied row stands alone."""
    brief = run.brief
    web = brief["source"] == "web" or any(row["company"].get("origin") == "web" for row in rows)
    if brief["stop_after"] == "companies":
        headers = COMPANIES_ONLY
        lines = [[_cell(c["name"]), _cell(c.get("sector", "")), _cell(place(c)), revenue_text(c), _cell(signal_text(c)) if c.get("signal") else ""]
                 for c in (row["company"] for row in rows)]
    elif web:
        headers = CHAT_WEB
        lines = [[_cell(c["name"]), _cell(c.get("sector", "")), _cell(place(c)), revenue_text(c),
                  _cell(signal_text(c)) if c.get("signal") else "", _cell(p["name"]), _cell(p["title"]), _link(p["linkedin_url"])]
                 for row in rows for c in [row["company"]] for p in row["people"]]
    else:
        headers = CHAT
        lines = [[_cell(row["company"]["name"]), _cell(p["name"]), _cell(p["title"]), _link(p["linkedin_url"]),
                  _cell(email_text(p)), _cell(p["angle"])] for row in rows for p in row["people"]]
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    out += ["| " + " | ".join(line) + " |" for line in lines]
    return "\n".join(out), len(lines)


def source_list(rows):
    """Numbered sources for companies found on the open web: revenue, place and signal."""
    lines = []
    for row in rows:
        company = row["company"]
        if company.get("origin") != "web":
            continue
        parts = [f"revenue {company['revenue_source']}", f"place {company['presence_source']}", f"signal {company['signal_source']}"]
        if company.get("fx_rate"):
            parts.append(f"converted from {company['revenue']:,.0f} {company['currency']} at {company['fx_rate']} ({company['fx_period']}, {company['fx_source']})")
        if company.get("employees") is not None:
            parts.append(f"{company['employees']:,} employees on {company['employees_date']} ({company['employees_source']})")
        if company.get("scope_note"):
            parts.append(company["scope_note"])
        lines.append(f"{len(lines) + 1}. {company['name']}: " + "; ".join(parts))
    return lines


def full_rows(rows):
    table = []
    for row in rows:
        company = row["company"]
        base = [company["name"], company.get("country", ""), company.get("city", ""), company.get("sector", ""),
                company.get("revenue_eur") if company.get("revenue_eur") is not None else "", company.get("year") or "",
                company.get("revenue_status") or ("verified" if company.get("origin") == "web" else "")]
        if not row["people"]:
            table.append(base + [company.get("service", ""), "", "", "", "", company.get("signal", ""), "", "", company.get("signal_source", ""), company.get("checked_on", ""), ""])
        for person in row["people"]:
            link = "seen in a saved result" if person.get("link_seen") else "from earlier research" if person.get("origin") == "store" else "not machine-checked"
            table.append(base + [person["service"], person["name"], person["title"], person["linkedin_url"], email_text(person),
                                 person["angle"], person["tier"], person["evidence"], person["source_url"], person["checked_on"], link])
    return table


def spreadsheet(fmt, headers, rows):
    if fmt == "csv":
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        writer.writerow(headers)
        for row in rows:
            # Keep untrusted spreadsheet values literal.
            writer.writerow(["'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row])
        return out.getvalue().encode("utf-8-sig")
    from .xlsx import write_xlsx
    out = io.BytesIO()
    write_xlsx(out, headers, rows, link_column=headers.index("LinkedIn" if headers == FULL else "LinkedIn URL"),
               widths=FULL_WIDTHS if headers == FULL else None)
    return out.getvalue()


def write_files(run, rows, formats=("csv",)):
    table = full_rows(rows)
    paths = {}
    for fmt in formats:
        paths[fmt] = run.folder / ("results." + fmt)
        paths[fmt].write_bytes(spreadsheet(fmt, FULL, table))
    return paths


HUB = ["First Name", "Last Name", "Email", "Job Title", "LinkedIn URL", "Company name",
       "Company domain name", "Industry", "City", "Country/Region", "Annual revenue (EUR)",
       "Revenue status", "BTO service", "Sales angle", "Research date", "Role source", "Link verification"]


def domain(site):
    site = (site or "").strip()
    try:
        host = urlsplit(site if "://" in site else "//" + site).hostname or ""
    except ValueError:
        return ""
    host = host.removeprefix("www.")
    return host if re.fullmatch(r"[\w.-]+\.[a-z]{2,}", host) else ""


def download(data, fmt, selected):
    if fmt not in ("csv", "xlsx", "hubspot") or not isinstance(selected, list) or not selected:
        raise ValueError("Invalid export")
    keys = set(selected)
    rows = [r for r in data["rows"] if r[FULL.index("LinkedIn")] in keys]
    if data["companies_only"] or not all(keys) or len(rows) != len(keys):
        raise ValueError("Results changed. Refresh the page.")
    if fmt != "hubspot":
        return "selected." + fmt, spreadsheet(fmt, FULL, rows)

    groups = {"import": [], "enrichment": []}
    emails = Counter(row[FULL.index("Email")].strip().casefold() for row in rows)
    for row in rows:
        r = dict(zip(FULL, row))
        name = re.sub(r"^(?:(?:Dr|Prof|Mr|Mrs|Ms)\.?\s+)+", "", r["Contact"], flags=re.I)
        first, _, last = name.strip().partition(" ")
        email = r["Email"].strip()
        ready = re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) and emails[email.casefold()] == 1
        target = groups["import" if ready else "enrichment"]
        target.append([first, last, email if ready else "", r["Role"], r["LinkedIn"], r["Company"],
                       data["domains"].get(r["LinkedIn"], ""), r["Sector"], r["City"], r["Country"],
                       r["Revenue EUR"], r["Revenue status"], r["Service"], r["Sales angle"],
                       r["Checked on"], r["Role source"], r["Link"]] + ([] if ready else [email]))
    out = io.BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for group, records in groups.items():
            if records:
                headers = HUB if group == "import" else HUB + ["Email for review"]
                for ext in ("csv", "xlsx"):
                    archive.writestr(group + "." + ext, spreadsheet(ext, headers, records))
    return "hubspot.zip", out.getvalue()


def notes(run, rows, counts):
    """What the person must know beyond the table. Every sentence is computed from the record."""
    brief, lines = run.brief, []
    wanted, got = brief["company_count"], len(rows)
    people = [p for row in rows for p in row["people"]]
    if got < wanted:
        lines.append(f"{got} of {wanted} companies. {counts['reason']}")
    for item in counts.get("named", []):
        if item["outcome"] == "excluded":
            lines.append(f"Left out: {item.get('company') or item['name']} {item['reason']}.")
        elif item["outcome"] == "ambiguous":
            lines.append(f"Not assessed: '{item['name']}' could mean " + "; ".join(item["candidates"]) + ". Say which one.")
        elif item["outcome"] == "duplicate":
            lines.append(f"'{item['name']}' is the same company as {item['company']} and appears once.")
    for found in run.found_companies():
        if not found["qualified"]:
            lines.append(f"Left out: {found['name']}, because {found['reason']}.")
    if brief["stop_after"] != "companies":
        thin = [row["company"]["name"] for row in rows if len(row["people"]) < setting("contacts_per_company")]
        if thin:
            lines.append(f"One contact instead of two at: {', '.join(thin)}.")
        fresh = [p for p in people if p.get("origin") != "store"]
        unchecked = sum(1 for p in fresh if not p.get("link_seen"))
        if fresh and unchecked == len(fresh):
            lines.append("The LinkedIn links are unverified. Check each profile before use.")
        elif unchecked:
            lines.append(f"{unchecked} of {len(people)} LinkedIn links are unverified. They are marked in the browser table: check those profiles before use.")
        reused = sum(1 for p in people if p.get("origin") == "store")
        if reused:
            lines.append(f"{reused} contacts come from earlier research, each checked within the last {setting('contact_fresh_days')} days.")
    estimated = sum(1 for row in rows if row["company"].get("revenue_status") == "estimated")
    if estimated:
        lines.append(f"The revenue of {estimated} of these companies is an estimate in the database, not a published figure.")
    return lines


def page_data(run, rows, counts, note_lines):
    wrong = {}
    for person in run.contacts():
        if person.get("rejected"):
            wrong[person["profile"]] = {"name": person["name"], "company": run.pool[person["company"] - 1]["name"],
                                        "linkedin": person["linkedin_url"]}
    return {
        "request": counts["summary"], "requested": run.brief["company_count"], "companies": len(rows),
        "contacts": sum(len(row["people"]) for row in rows), "notes": note_lines, "sources": source_list(rows),
        "domains": {p["linkedin_url"]: domain(row["company"].get("website")) for row in rows for p in row["people"]},
        "headers": FULL, "rows": full_rows(rows), "companies_only": run.brief["stop_after"] == "companies",
        "reason": counts["reason"] if len(rows) < run.brief["company_count"] else "",
        "wrong": sorted(wrong.values(), key=lambda item: (item["company"], item["name"])),
        "version": run.state.get("plugin_version", ""),
    }
