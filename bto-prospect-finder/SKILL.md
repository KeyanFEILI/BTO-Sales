---
name: bto-prospect-finder
description: Select companies locally from the bundled BTO company database and find up to three evidenced decision-makers per company, reusing a contact cache. Use for BTO Prospect Finder requests with LinkedIn profiles, business emails and Excel exports.
---

# BTO Prospect Finder

Use the bundled database, not company discovery. This is a separate workflow from the original Sales prospect skill: selecting the brief authorizes contact research without an additional company-approval stage.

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

## Local selection and cached contacts

Run scripts with Python 3.10+ and use session-owned paths for outputs and the writable cache. Never depend on an author's absolute path. Python helpers use only the standard library.

```sh
python <skill>/scripts/finder.py select --brief <brief.json> --cache <session>/contacts.json --output <session>/selection.json
```

If the session has no cache, initialize it by copying `data/contacts.json`, or pass that bundled file for the first selection. Downloaded shared cache JSON from the user can replace/extend it through `merge`; do not overwrite a newer cache with a package update. Cross-chat persistence is not guaranteed by ChatGPT: offer an updated cache download when research changes it. Shared use requires uploading the latest cache/package or an administrator-managed skill update; there is no hidden shared database.

The engine filters supplied company records, assigns stable IDs, deduplicates companies, ranks by database verification status, reporting year and recorded revenue, then selects the requested count. Industry and service determine buyer hypotheses; financial size is not evidence of demand or budget. No company financial/geographic research is needed. The input includes estimated revenue and group-style names: retain those labels and target the exact database entity. Never represent all records as independently verified legal-entity financials. See `references/data-and-contacts.md` when interpreting or updating data.

`selection.json` contains company IDs, database provenance, automatically chosen buyer roles, fresh reusable contacts, and a bounded `research_queue` for cache gaps. Service scopes and industry-specific buyer profiles live only in `data/catalog.json`. They are research hypotheses, not a BTO delivery catalogue or proof of regulatory applicability. Do not invent BTO capabilities.

## Research only contact gaps

1. Use fresh cached, service-relevant contacts first. Existing complete results need no web searches. Search only queued companies/roles; never repeat company filtering online.
2. Batch independent searches through available supported web/search tools. Prioritize actual LinkedIn `/in/` profiles and official leadership/team pages. Public search-indexed LinkedIn evidence is acceptable when the profile itself is access-limited; record that limitation and supporting official evidence. Do not bypass sign-in, CAPTCHAs or access restrictions, use scraping, or call paid services.
3. Verify the person's current title, responsibilities and affiliation with the **specific selected company**. A sibling, parent or similarly named company does not count without explicit evidence of responsibility for the selected entity. Titles alone do not prove reporting depth. Never construct a profile slug from a name. If a real decision-maker is verified by reliable company/industry evidence but their LinkedIn profile cannot be verified, retain the person and leave LinkedIn blank; prioritize people with verified profiles.
4. Find up to three unique relevant people per company, across the selected service's responsibilities. Return fewer when evidence supports fewer. Stop when enough relevant contacts are verified; do not fill to three mechanically.
5. Accept professional emails explicitly published for the named person. Leave the address blank if unavailable. An inference requires a company-specific pattern supported by at least two named, publicly sourced examples and a matching company domain. Use the helper's pattern validation and label it `unverified (pattern inferred)` in the email cell. Never call a public address deliverability-verified. Exclude private/personal addresses, generic mailboxes presented as a person's address, guessed domains and unsupported patterns.
6. Store findings with source URLs, concise evidence summaries and check dates per `references/data-and-contacts.md`. Merge once per batch. For unsuccessful searches, record a company/service research attempt and limitation, so the same gap is not searched again within 14 days. A cached partial result also suppresses repeat top-up searches for that period; users may explicitly request refresh.

```sh
python <skill>/scripts/finder.py merge --cache <session>/contacts.json --incoming <findings.json> --output <session>/contacts.json
python <skill>/scripts/finder.py export --selection <selection.json> --cache <session>/contacts.json --output-dir <session>/results
```

The export re-reads current contacts for the **fixed selection**; it must not select different companies after research. Cache role checks expire after 90 days; expired emails are omitted independently. Expired contacts go back into the queue. `--refresh` on `select` explicitly bypasses gap suppression but still returns fresh reusable contacts.

## Output

Return exactly these five table columns, grouped by company:

**Company | Contact Name | Job Title | LinkedIn Profile | Business Email**

Use the generated `results.md`; each profile links to the evidenced LinkedIn URL. A company with no verified person gets one row with `Not found` in Contact Name and blank remaining contact fields. This is a status row, not a fabricated contact. Unknown emails stay blank. Do not add contact columns, biographies, phone numbers or fabricated placeholders for people. Preserve the explicit unverified label for inferred emails.

The export generates `results.xlsx` and CSV with the same five columns. Provide the downloadable Excel for 15-company or larger requests, and whenever asked. Keep detailed evidence in the cache and `research-log.json`, not extra output columns. Offer the updated cache as a separate download for reuse. Disclose blocked verification briefly if needed without altering the table schema.

Aim for 2–3 minutes including choices when the cache covers the request. Cold research takes longer and can return fewer than 45 people. The local engine handles up to 200 companies/600 contacts; this does not guarantee cold-research throughput. No Apollo integration, CRM updates or outreach is authorized.
