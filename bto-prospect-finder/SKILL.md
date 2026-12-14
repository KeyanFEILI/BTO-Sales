---
name: bto-prospect-finder
description: Select companies locally from the bundled BTO company database, then research two real decision-makers per company online. Return a copyable table directly in chat with genuine LinkedIn profiles and professional emails. No existing contacts database is required.
---

# BTO Prospect Finder

Use the bundled database, not company discovery. This standalone workflow selects companies from the supplied database; the Sales Prospect plugin uses public company qualification. In both, submitting the brief authorizes contact research without an additional company-approval stage unless the user explicitly requests one.

## Show the ready form first

When choices are missing, display the **prebuilt, single-screen questionnaire immediately**. Do not read the catalog, company database, contacts, browse, perform research or show separate native question cards before displaying it. The controls and defaults are already packaged in the assets. There is no loading screen, company-count calculation or network request on the form's startup path.

On a host supporting inline HTML, copy `assets/questionnaire-inline.html` into this chat's explicitly writable visualization directory (otherwise this task's durable work directory). Confirm the copy exists, then emit the host's supported inline content reference to that **chat-owned copy**, never the installed cache or source asset. On Codex's visualization surface the reference is `visualize{"path":"<actual-absolute-path-with-forward-slashes>"}`. End the response and wait for submission. Use no questionnaire-preparation commentary. Do not invent a renderer on hosts that lack it.

On other hosts, immediately copy the prebuilt `assets/questionnaire.html` into the session's output directory and provide its downloadable-file link. It opens the same form. No Python execution, catalog loading or company data is needed for either default display. If the user reports a rendering failure, use this ready standalone form without another failed inline reference. Native question cards or prose are a last resort when both form surfaces are unavailable; explain that specific host limitation.

The five groups are multi-select locations, multi-select industries, BTO service, **independently selectable minimum and maximum annual revenue**, and company count. Defaults: Germany; All industries; Data & AI Strategy; minimum EUR 100m and no upper limit; 15 companies. Bounds are inclusive. Maximum below minimum blocks submission with an inline error and is rejected by the selection engine. Never swap, clamp or silently broaden the bounds. Barcelona means city only. Locations and industries use checkboxes: match any selected location AND any selected industry. All industries removes the industry restriction and clears named sectors in the UI. Require at least one choice in each group. The company count is a total across the combined filters, with each company returned once. The engine supports explicit requests up to 200 companies.

`Find prospects` sends the submitted brief through the documented host follow-up bridge when present. Saving form choices is draft restoration, not submission. A standalone host provides copy/download of the brief. Do not research before the user submits.

Canonical brief JSON inside `bto_prospect_finder`: `locations` (array), `industries` (array), `service`, `min_revenue_eur`, `max_revenue_eur`, `company_count`. Use `null` for no upper limit. Legacy singular `country`/`industry` and `revenue_range` briefs remain accepted and normalize to arrays and numeric bounds. Preserve answers already supplied. For partial prefills only, use the lightweight helper below, which reads the small catalog but never companies or contacts:

```sh
python <skill>/scripts/finder.py form --answers <partial-brief.json> --inline --output <chat-owned-path>/prospect-form.html
```

Omit `--inline` for a standalone document. A complete valid user request is already a submission: validate it and proceed without repeating the form. Read `data/catalog.json` for buyer profiles only after the brief has been submitted.

## Select companies locally

Run scripts with Python 3.10+ and use session-owned paths for outputs. Never depend on an author's absolute path. Python helpers use only the standard library, perform local filtering/evidence validation/export, and have **no internet discovery capability**. The assistant must perform contact research using the host's supported web/search tools; do not assume Python has internet access.

```sh
python <skill>/scripts/finder.py select --brief <brief.json> --output <session>/selection.json
```

No populated contacts database is bundled or required. Omitted, missing or empty contact files start with no contacts and queue every selected company for live research. Do not copy or initialize a cache before selecting. A user-supplied previous research file may optionally be passed with `--cache`; see `references/data-and-contacts.md` for reuse and evidence schemas.

The engine filters supplied company records, assigns stable IDs, deduplicates companies, ranks by database verification status, reporting year and recorded revenue, then selects the requested count. Industry and service determine buyer hypotheses; financial size is not evidence of demand or budget. No company financial/geographic research is needed. The input includes estimated revenue and group-style names: retain those labels and target the exact database entity. Never represent all records as independently verified legal-entity financials. See `references/data-and-contacts.md` when interpreting or updating data.

`selection.json` contains company IDs, database provenance, automatically chosen buyer roles, and the `research_queue`. Read it and **perform the queued online searches before exporting**. Selection is not contact discovery, and exporting an empty file does not complete the task. Service scopes and industry-specific buyer profiles live only in `data/catalog.json`. They are research hypotheses, not a BTO delivery catalogue or proof of regulatory applicability. Do not invent BTO capabilities.

## Research real contacts online

1. Research every selected company on a new run. Start with its suggested buyer roles and industry from `selection.json`, adapting role synonyms to the actual company. Batch independent company/role queries through the host's supported web/search capabilities (for example its available search and open-page tools). These are assistant tool calls, not shell commands or a Python HTTP client. Do not repeat company financial/geographic research. Optional fresh, evidenced contacts explicitly provided for reuse can avoid duplicate searches; no cache is assumed.
2. Prioritize actual LinkedIn `/in/` profiles and official leadership/team pages. Public search-indexed LinkedIn evidence is acceptable when the profile itself is access-limited; record that limitation and supporting official evidence. Do not bypass sign-in, CAPTCHAs or access restrictions, use scraping, or call paid services. If this ChatGPT environment has no supported web research tools, record that limitation internally and return only previously verified results actually available; never claim live research ran or treat empty exports as success.
3. Verify the person's current title, responsibilities and affiliation with the **specific selected company**. A sibling, parent or similarly named company does not count without explicit evidence of responsibility for the selected entity. Titles alone do not prove reporting depth. Never construct a profile slug from a name. If a real decision-maker is verified by reliable company/industry evidence but their LinkedIn profile cannot be verified, retain the evidence internally but omit the person from the chat table; only verified LinkedIn contacts count toward the two-contact target.
4. Find two unique relevant people per company, across the selected service's responsibilities. Return fewer when evidence supports fewer. Stop when enough relevant contacts are verified; do not fill to two mechanically.
5. Accept professional emails explicitly published for the named person. Leave the address blank if unavailable. An inference requires a company-specific pattern supported by at least two named, publicly sourced examples and a matching company domain. Use the helper's pattern validation and label it `unverified (pattern inferred)` in the email cell. Never call a public address deliverability-verified. Exclude private/personal addresses, generic mailboxes presented as a person's address, guessed domains and unsupported patterns.
6. Write current-session findings to `<session>/findings.json` with source URLs, concise evidence summaries and check dates per `references/data-and-contacts.md`. This is the output of live research, not a prerequisite. Record a research attempt for every queued company, including unsuccessful/blocked searches. Avoid repeating a query within the request. Return available verified people without padding. Export the findings directly. If a previous research file was explicitly used, merge it with the new findings before export so reusable people remain included; see the reference's optional merge command.

```sh
python <skill>/scripts/finder.py export --selection <session>/selection.json --contacts <session>/findings.json --output-dir <session>/results
```

The export reads the newly researched contacts for the **fixed selection**; it must not select different companies after research. Unknown emails stay blank; unverified profile URLs never enter the contact table. Do not return an empty table until the queued research has actually been attempted or supported research access is unavailable. Detailed evidence and limitations belong in the findings and research log.

## Output

Return a normal, copyable Markdown table directly in the chat with exactly these five columns, grouped by company. Do not replace the table with a file link or visualization:

**Company | Contact Name | Job Title | LinkedIn Profile | Business Email**

Paste the contents of generated `results.md` into the response; do not attach it or put it in a code block. Show each actual LinkedIn URL as clickable text so it remains useful when copied. Include only real, verified people with verified LinkedIn profiles, targeting two per company. Report company-specific shortfalls briefly outside the table without fabricated rows. Omit companies with no verified contact from the table; their attempts remain in the research log. Do not add status rows/columns, biographies, phone numbers, commentary or fabricated placeholders for people. Preserve the explicit unverified label for inferred emails.

Default export creates only the internal Markdown table and research log. Do not generate or attach Excel, CSV, or other downloadable files unless the user explicitly requests them, regardless of company count. For an explicit file request, add `--files xlsx`, `--files csv`, or `--files xlsx csv` to the export command; still show the chat table unless the user asks for files only. Keep detailed evidence in the findings and `research-log.json`, not extra output columns or explanations. Findings remain available internally for optional future reuse; no automatic cross-chat/team storage is assumed.

Support at least 15 companies/up to 30 real contacts. Aim for 2–3 minutes, using batched independent searches and stopping at sufficient evidence; genuine cold research can take longer. The local engine handles up to 200 companies/400 contacts without promising that cold-research throughput. No Apollo integration, CRM updates or outreach is authorized.
