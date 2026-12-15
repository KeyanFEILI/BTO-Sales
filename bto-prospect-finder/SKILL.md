---
name: bto-prospect-finder
description: Find and rank service-relevant prospects from the bundled company database using verified current responsibilities. Research two LinkedIn contacts per company and return a copyable chat table with specific sales angles and sourced business emails.
---

# BTO Prospect Finder

Use the bundled database, not company discovery. This standalone workflow selects companies from the supplied database; the Sales Prospect plugin uses public company qualification. In both, submitting the brief authorizes contact research without an additional company-approval stage unless the user explicitly requests one.

## Show the ready form first

When choices are missing, display the **prebuilt, single-screen questionnaire immediately**. Do not read the catalog, company database, contacts, browse, perform research or show separate native question cards before displaying it. The controls and defaults are already packaged in the assets. There is no loading screen, company-count calculation or network request on the form's startup path.

On a host supporting inline HTML, copy `assets/questionnaire-inline.html` into this chat's explicitly writable visualization directory (otherwise this task's durable work directory). Confirm the copy exists, then emit the host's supported inline content reference to that **chat-owned copy**, never the installed cache or source asset. On Codex's visualization surface the reference is `visualize{"path":"<actual-absolute-path-with-forward-slashes>"}`. End the response and wait for submission. Use no questionnaire-preparation commentary. Do not invent a renderer on hosts that lack it.

On other hosts, immediately copy the prebuilt `assets/questionnaire.html` into the session's output directory and provide its downloadable-file link. It opens the same form. No Python execution, catalog loading or company data is needed for either default display. If the user reports a rendering failure, use this ready standalone form without another failed inline reference. Native question cards or prose are a last resort when both form surfaces are unavailable; explain that specific host limitation.

The five groups are multi-select locations, multi-select industries, BTO service, **independently selectable minimum and maximum annual revenue**, and company count. Defaults: Germany; All industries; Data & AI Strategy; minimum EUR 100m and no upper limit; 10 companies, with form choices 10, 25, 50 and 100. Bounds are inclusive. Maximum below minimum blocks submission with an inline error and is rejected by the selection engine. Never swap, clamp or silently broaden the bounds. Barcelona means city only. Locations and industries use checkboxes: match any selected location AND any selected industry. All industries removes the industry restriction and clears named sectors in the UI. Require at least one choice in each group. The company count is a total across the combined filters, with each company returned once. The engine supports explicit requests up to 200 companies.

`Find prospects` sends the submitted brief through the documented host follow-up bridge when present. Saving form choices is draft restoration, not submission. A standalone host provides copy/download of the brief. Do not research before the user submits.

Canonical brief JSON inside `bto_prospect_finder`: `locations` (array), `industries` (array), `service`, `min_revenue_eur`, `max_revenue_eur`, `company_count`. Use `null` for no upper limit. Legacy singular `country`/`industry` and `revenue_range` briefs remain accepted and normalize to arrays and numeric bounds. Preserve answers already supplied. For partial prefills only, use the lightweight helper below, which reads the small catalog but never companies or contacts:

```sh
python <skill>/scripts/finder.py form --answers <partial-brief.json> --inline --output <chat-owned-path>/prospect-form.html
```

Omit `--inline` for a standalone document. A complete valid user request is already a submission: validate it and proceed without repeating the form. Read `data/catalog.json` for buyer profiles only after the brief has been submitted.

## Filter locally; research before choosing the final companies

Use Python 3.10+ and session-owned output paths. The helpers filter and validate locally; they do not browse. Financial size, verification status and reporting year are eligibility/provenance information, not buying intent or service relevance. Keep the submitted geography, industry and inclusive revenue bounds unchanged. Use only bundled database companies; replacements must meet the same filters. Do not rediscover company finances. Retain estimates and group-style labels without representing them as audited legal-entity financials.

```sh
python <skill>/scripts/finder.py select --brief <brief.json> --research-pool --output <session>/selection.json
```

This prepares a provisional pool of up to three times the requested count plus eligible reserves. It interleaves selected locations for discovery so a newer data source in one country cannot monopolize the initial pool. This is not a country quota. `companies` is provisional, `candidate_pool` is the initial research cohort, and `reserve_candidates` contains replacements. The source ordering inside each geography is only an operational discovery order. Final ranking comes from researched contact responsibilities.

Read `data/catalog.json` for service scopes and buyer hypotheses after submission. Research pool companies in batches; prefer promising service-role evidence over mechanically exhausting revenue order. Promote eligible reserves when initial companies have no relevant people or only weak adjacent roles. Do not stop merely because the first requested number of companies has been searched. Stop when enough strongly relevant companies with two verified contacts are available, or eligible candidates/research access are exhausted. If the remaining pool is too large to complete in the turn, return the verified subset, state that research is incomplete, and retain the queue; do not imply all eligible alternatives were exhausted. No fixed 2–3 minute deadline takes precedence over relevance.

## Verify responsibilities and a reason to approach

Prioritize current LinkedIn `/in/` profiles and official company/team sources. Indexed LinkedIn evidence is acceptable when direct access is limited; record that limitation and corroborating evidence. Never construct profile slugs. Verify the exact selected company and current role: parent/sibling responsibility must be explicit. A historic implementation alone does not establish a current mandate. Store verified people without a confirmed profile internally, but omit them from the chat table.

For each contact record a `fit_tier`, `fit_evidence` and `sales_angle`:

- `direct`: owns the selected service's function, portfolio, programme or delivery governance.
- `bridge`: demonstrably leads related business/IT change, requirements, delivery or process transformation across functions.
- `sponsor`: has explicit current responsibility for the relevant transformation or service function. A senior title alone is insufficient.

For **PMO / Project & Programme Management**, require `responsibility_scope` of `IT`, `Business`, or `IT-business bridge`, supported by the evidence. Prefer PMO heads/managers, IT or business programme leaders, portfolio governance, transformation office leaders and business analysis leaders. Include CIOs/IT directors only with explicit programme, portfolio or transformation responsibility. Exclude routine IT operations, generic CEOs/CFOs, sales leadership, construction/site delivery, mechanical or product engineering project management unless a separate evidenced IT/business transformation mandate qualifies the person. A construction-sector company may qualify through its internal IT/business PMO; its site project managers do not.

Find two distinct relevant people at each final company; do not fill a second slot with an unrelated executive. Missing emails do not reduce relevance. Give each contact one concise, specific **Primary Sales Angle** grounded in their responsibility: for example PMO setup/development, portfolio governance, requirements and PM/BA capacity, or programme delivery support. Phrase it as an approach hypothesis, not proof they need consultants, have a budget or want external staff. Record the supporting source and reasoning in `fit_evidence` and `role_source_url`. Do not invent BTO capabilities or turn a generic job title into a personalized pain claim.

Batch independent queries through supported host web/search tools; do not scrape or use paid services. Log each researched company's attempts, including exclusions and blockers. Avoid repeating the same query. Never claim online research happened if tools are unavailable.

Write `<session>/findings.json` per `references/data-and-contacts.md`, with actual check dates, evidence URLs and attempts. No populated contacts database is required. Optional user-supplied previous research may be reused only when fresh and relevant; legacy contacts need fit assessment before finalization. Do not initialize a cache as a prerequisite. Keep all personal research data outside Git.

Accept explicitly published person-specific business emails. Otherwise leave blank. Inference requires two named public company examples and a matching company domain; validate the pattern and retain `unverified (pattern inferred)`. Never use private addresses, generic mailboxes as person addresses, or unsupported guesses.

## Finalize by relevance, then export

```sh
python <skill>/scripts/finder.py finalize --selection <session>/selection.json --contacts <session>/findings.json --output <session>/final-selection.json
python <skill>/scripts/finder.py export --selection <session>/final-selection.json --contacts <session>/findings.json --output-dir <session>/results
```

Finalization considers evidenced contacts at both initial and reserve companies, keeps hard filters, prioritizes strongest fit tier, then two-contact coverage and combined fit, and returns at most the requested company count. It rejects people without the fit fields or, for PMO, an eligible responsibility scope. Source quality and truth of the remit remain the researching assistant's responsibility; schema validation cannot establish those facts. The final company list may differ from the provisional list. Never silently broaden filters to fill gaps. Legacy `select` without `--research-pool` remains available for offline compatibility, not the normal prospecting workflow.

## Output

Paste generated `results.md` as a normal copyable Markdown table directly in chat, grouped in final relevance order, with exactly:

**Company | Contact Name | Job Title | LinkedIn Profile | Business Email | Primary Sales Angle**

Show each actual LinkedIn URL as clickable text. Target two verified relevant people per company, with published current titles rather than invented PMO titles. Leave unavailable emails blank. Do not replace the table with a visualization, attachment or code block. Report company-specific shortfalls and material research limits briefly outside it. Omit zero-contact companies and fabricated placeholder/status rows. A header-only export is not completed prospect research.

Default export creates internal Markdown and a research log only. Generate Excel/CSV only when explicitly requested with `--files xlsx`, `--files csv`, or both; still show the chat table unless the user requests files only. No automatic cross-chat cache, Apollo integration, CRM updates or outreach is authorized. The engine supports up to 200 final companies/400 contacts; cold research throughput is not guaranteed.

For compact research context, `finder.py worklist --selection <session>/selection.json` lists candidate-pool numbers and roles. Optional legacy `export --rows live.tsv` remains supported, but those rows must be assessed and enriched with the structured fit fields before finalization. Use structured findings for the normal workflow.
