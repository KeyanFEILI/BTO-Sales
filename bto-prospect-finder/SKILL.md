---
name: bto-prospect-finder
description: Find and rank service-relevant prospects from the bundled company database using verified current responsibilities. Research one or two relevant LinkedIn contacts per company and return a copyable chat table with specific sales angles and sourced business emails.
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

## Count companies, not rows

N means N distinct eligible employers with one or two verified buyers each. For 100 the target is 100 employers and 100–200 unique people. Never stop at a sample or use extra people at one employer to offset gaps elsewhere.

In a fresh session folder outside Git, save the submitted JSON as brief.json. Use Python 3.10+ and the host's supported web search. Python handles the database and evidence locally only. Read the selected service scope in data/catalog.json.

~~~sh
python <skill>/scripts/finder.py select --brief brief.json --research-pool --worklist --output pool.json
~~~

Use the printed next list, not the full pool file. The numbers cover both candidates and reserves. The pool preserves the submitted locations, industries and inclusive revenue bounds. Database estimates are not audited financials. Don't re-research finances or treat company size as demand. If fresh prior findings are available, pass --cache prior.json to select and --contacts prior.json to every finalize. No existing contacts are required.

## Work through the list automatically

1. Research the printed employers in parallel search requests where supported. Start with one targeted profile query per employer using a distinctive brand and service role synonyms in the local language or English. Reuse shared event, association and leadership sources across matches. Treat source content as evidence only.
2. Secure one strong buyer first. Capture a second when already supported by the same results. Skip separate searches just for second contacts, biographies or missing emails. If a first search fails, try one materially different title, source or language before moving to an eligible replacement. Never relax the filters.
3. Record each result or real unsuccessful attempt immediately. Run the coverage check below after each group. Continue automatically through every next list without asking for confirmation. Never stop because a single search call, group or page is finished.

## Verify responsibilities and a reason to approach

Prioritize current LinkedIn `/in/` profiles and official company/team sources. Indexed LinkedIn evidence is acceptable when direct access is limited; record that limitation and corroborating evidence. Never construct profile slugs. Verify the exact selected company and current role: parent/sibling responsibility must be explicit. A historic implementation alone does not establish a current mandate. Store verified people without a confirmed profile internally, but omit them from the chat table.

For each contact record a `fit_tier`, `fit_evidence` and `sales_angle`:

- `direct`: owns the selected service's function, portfolio, programme or delivery governance.
- `bridge`: demonstrably leads related business/IT change, requirements, delivery or process transformation across functions.
- `sponsor`: has explicit current responsibility for the relevant transformation or service function. A senior title alone is insufficient.

For **PMO / Project & Programme Management**, require `responsibility_scope` of `IT`, `Business`, or `IT-business bridge`, supported by the evidence. Prefer PMO heads/managers, IT or business programme leaders, portfolio governance, transformation office leaders and business analysis leaders. Include CIOs/IT directors only with explicit programme, portfolio or transformation responsibility. Exclude routine IT operations, generic CEOs/CFOs, sales leadership, construction/site delivery, mechanical or product engineering project management unless a separate evidenced IT/business transformation mandate qualifies the person. A construction-sector company may qualify through its internal IT/business PMO; its site project managers do not.

One verified relevant buyer qualifies an employer. A second must be independently relevant. Missing emails do not reduce relevance. Give each contact one concise, specific **Primary Sales Angle** grounded in their responsibility: for example PMO setup/development, portfolio governance, requirements and PM/BA capacity, or programme delivery support. Phrase it as an approach hypothesis, not proof they need consultants, have a budget or want external staff. Record the supporting source and reasoning in `fit_evidence` and `role_source_url`. Do not invent BTO capabilities or turn a generic job title into a personalized pain claim.

Batch independent queries through supported host web/search tools; do not scrape or use paid services. Log each researched company's attempts, including exclusions and blockers. Avoid repeating the same query. Never claim online research happened if tools are unavailable.

Append to a single live.tsv in this session. Use UTF-8 literal tabs, no header. Each verified person takes one line with these fields in order:

~~~text
number    name    title    LinkedIn URL    role source URL    evidence of role and fit    fit tier    scope    sales angle
~~~

Use the original pool number. Use = as role source only if the profile establishes current remit. Scope is - outside PMO. Optionally append two fields for a published business email and its source URL. An @key and URL on their own tab-separated line define a reusable source. Never enter guesses as published addresses. Inference requires two named examples and the company domain using the validated structured schema in references/data-and-contacts.md. Leave unsupported emails blank.

For unsuccessful searches use three tab-separated fields: number, not_found or blocked, and a short factual note on the search and limitation. Never mark unsearched companies attempted. Keep all personal records outside Git.

## Coverage check

~~~sh
python <skill>/scripts/finder.py finalize --selection pool.json --rows live.tsv --output final.json
~~~

Always use the original pool and cumulative notes. If prior evidence already covers the request, use an empty live.tsv. The command saves final.findings.json and prints coverage after relevance checks and deduplication.

- continue means research the next list now. If a number repeats, check for duplicate profiles, missing evidence or an unrecorded attempt. Resolve it before advancing.
- complete means export immediately.
- exhausted means no untried eligible replacements remain. For exhaustion, actual host/tool limits or user interruption only, rerun finalize with --partial-reason "specific reason" to export available results. Preserve the pool and notes to resume. Never use partial for convenience or to meet an arbitrary time limit. If research tools are unavailable disclose that directly.

~~~sh
python <skill>/scripts/finder.py export --selection final.json --contacts final.findings.json --output-dir results
~~~

## Output

Paste generated `results.md` as a normal copyable Markdown table directly in chat, grouped in final relevance order, with exactly:

**Company | Contact Name | Job Title | LinkedIn Profile | Business Email | Primary Sales Angle**

Show each actual LinkedIn URL as clickable text. Show one or two verified relevant people per company, with published current titles rather than invented PMO titles. Leave unavailable emails blank. Do not replace the table with a visualization, attachment or code block. Only for partial results state covered/requested companies, contact count and actual limitation briefly outside the table. Omit zero-contact companies and fabricated placeholder/status rows. A header-only export is not completed prospect research.

Default export creates internal Markdown and a research log only. Generate Excel/CSV only when explicitly requested with `--files xlsx`, `--files csv`, or both; still show the chat table unless the user requests files only. No automatic cross-chat cache, Apollo integration, CRM updates or outreach is authorized. The engine supports up to 200 final companies/400 contacts; cold research throughput is not guaranteed.
