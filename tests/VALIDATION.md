# BTO Sales validation history

## Company Finder 0.4.1 — 22 December 2026

The skill folder, display name, manifest, and form now agree on Company Finder (`$company-finder`). The saved brief format is unchanged. The new submission test restores a saved brief, captures the host message, and checks its command and values.

All eight Python package checks passed, including the ten JavaScript form tests. All 36 standalone Finder tests and its questionnaire checks passed. The three setup guide pages were rendered and inspected. No live prospecting was performed.

## Combined company/contact output 0.4.0 — 14 December 2026

Found historical copyable output in f71e87c, confined to standalone Finder. The installed Prospect plugin now qualifies companies and researches two verified LinkedIn contacts per relevant company in one run, returning one chat table. Explicit company-only requests remain respected. Form submission, service reference, metadata and setup guide agree with the new default. Eight Python checks passed, including Node questionnaire submission tests. Added combined-output/shortfall and explicit Stage 1 scenarios; these model-level scenarios have not been independently evaluated. No live contacts were researched.


## PMO remit and company tables release 0.3.1 — 14 December 2026

Restored a copyable Markdown company shortlist table. Restricted PMO company signals and contact responsibilities to IT, business transformation and their bridge; physical construction/infrastructure and routine industrial/product engineering delivery alone are excluded. Kept company qualification and the explicit company-approval stop before contact research.

All eight Python package checks passed, including the questionnaire Node suite. `git diff --check` passed. Rebuilt the setup guide, checked that it has three pages and version 0.3.1 on every page, rendered all pages with Poppler and visually inspected them. Added PMO3 fictional scenarios covering excluded physical-delivery signals, eligible ERP/business change, and contact remit checks. Those model-level scenarios have not been independently evaluated; offline checks do not prove live agent behavior. Installed plugin refresh and new-chat verification are not part of this repository push.


## PMO category candidate 0.3.0 — 14 December 2026

Prepared a fourth form category, PMO / Project & Programme Management, with requester-approved company signals and responsibility-based PMO, project/programme, project portfolio and business analysis buyer hypotheses. A shared contact-stage rule excludes investment portfolio roles across services and requires verified project/programme responsibility for generic or IT portfolio titles. A financial-services employer does not exclude its actual project portfolio staff. Company eligibility, requested contact preferences and the company-approval stop are retained. The category is research scope, not an approved BTO delivery catalogue.

All eight Python checks passed, including the expanded nine-test Node suite. The added runtime checks exercise PMO multi-selection/prefill, exact submission payload, saved PMO-only restoration and the existing Stage 1 company-approval instruction. The private-prefill round-trip also includes the new label with its ampersand. These checks do not prove model-level role classification or host rendering.

PMO1/PMO2 add fictional company/contact scenarios for concrete versus generic signals, project versus investment or ambiguous portfolios, IT asset portfolios and BA leadership. They have not been independently evaluated. No live company or contact research was performed. Publication, CI, installed-version verification and a new-chat form check remain pending for this candidate. The existing PDF setup guide is explicitly checked against 0.2.4; use the current manifest as version authority as that guide instructs.

Date: **2026-11-28**. Scope: local validation of version 0.1.0 before uploading it to the private [BTO-Sales repository](https://github.com/KeyanFEILI/BTO-Sales). This is not a public plugin-directory release or a team deployment record.

Documentation patch **0.1.1** adds [BTO Sales Team Setup](../docs/BTO_Sales_Team_Setup.pdf) without changing the prospecting workflow. All three guide pages were rendered and visually inspected; PDF text extraction confirmed the setup prompt, installation/update commands, version and acceptance checklist are readable by an agent. The three package checks passed again for this patch. A colleague's authenticated Git installation remains a per-machine setup check.

## Consistency audit 0.2.4 — 29 November 2026

The audit removed phase/count commands from UI launch prompts so the skill can reuse a completed brief and respect a requested count. Form mechanics now have one reference, shared research/prioritisation rules live in SKILL.md, and the service reference contains service-specific scopes and buyer hypotheses. The multi-service rule now explicitly separates checking every selected service from displaying one strongest supported signal. Local-office entries no longer require an unverified headquarters, the README names the actual marketplace-manifest location, and the active employee-filter fixture now supplies measurement dates.

Three runtime regressions reproduced the form-state bug before the fix: partial snapshots reset presence to Both, and late snapshots overwrote user changes. The packaged JavaScript now updates only supplied snapshot fields and stops applying host snapshots after local input begins. Same-form saved edits and intentional blanks still restore before interaction. The JavaScript suite also checks typing before blur; the DOM adapter uses only Node standard libraries and does not claim to exercise the real host UI.

All **eight Python checks** passed, including the expanded **seven-test Node suite**. The skill validator, manifest/UI metadata parsing, matching launch prompts, workflow parsing and whitespace checks passed. The guide was rebuilt for 0.2.4, confirmed as three pages with the current version on each page, rendered with Poppler and visually inspected. The ten-company target, concise two-line output, qualification gates and company-approval stop are retained. Historical results below apply to the versions and fixtures they identify; live host behavior and model-level discovery timing were not benchmarked by this audit.

## Discovery and presentation update 0.2.3 — 29 November 2026

Discovery now targets ten qualified companies unless the user requests another count. Instructions start with a wider pool, batch independent gate checks, bound missing-evidence follow-up and replenish after exclusions. Named-company scope, company-specific financial/employee verification, per-service checks and the company-approval stop remain in place. Entries use two short lines with one factual dated service signal; employee-filter details and shared legal caveats move to compact source notes.

All **eight Python checks** passed, including the three Node contract tests. The first attempt encountered this host's restricted OS temporary directory; the unchanged suite passed using a writable test directory outside the package. The skill-creator validator accepted the skill, UI metadata parsed successfully, and `git diff --check` passed. The setup guide was rebuilt for 0.2.3, text-checked as three pages, rendered with Poppler and visually inspected on all three pages.

Case D in [scenarios.md](scenarios.md) adds fictional evidence in two discovery batches, more than ten eligible candidates, unsuitable candidates and an explicit six-company variant. These new behavior scenarios have not been executed by an independent evaluator. This instruction update has no measured live-search latency benchmark and does not guarantee ten matches when the filters or accessible evidence do not support them. Repository publication, CI and installed-version verification are separate release checks.

## Render-path fix 0.2.2 — 29 November 2026

The user's failed 0.2.1 run was inspected: its final visualization reference pointed directly to the installed plugin-cache asset. The earlier successful preview used a writable chat-owned file. The fix requires a new chat-owned copy for every invocation, including an empty brief, and the helper now prints serialized renderer JSON with a forward-slash absolute path. A reported rendering failure switches immediately to native clickable questions, retaining known answers and the company-approval stop.

All **eight Python checks** passed, including the three Node contract tests. The added regression executes the actual helper from a simulated installed-cache layout, creates an empty form in a separate chat directory, parses the returned JSON, confirms the target is readable and outside the cache, and verifies the packaged source remains unchanged.

An independent evaluator executed a fresh request and a reported rendering failure with AI Act/Luxembourg already known. The fresh request generated a chat-owned file and used the helper's exact JSON. Recovery produced native question-tool arguments for unanswered fields without another visualization reference or any research. The evaluator used a supplied native-tool schema and did not exercise the real host UI. The generic rendering error does not expose its underlying host diagnostics; actual display and submission remain a host-level check, not something these tests claim to prove.

The updated setup guide was rebuilt and visually inspected as three pages. Repository contents, installed files and CI status are verified during release; use a new chat to load the repaired skill instructions.

## Clickable-form release 0.2.1

The user approved the interactive preview in chat. The same layout is now bundled as the default form, with private JSON prefills, a documented host follow-up bridge and native clickable questions as the fallback on hosts without inline rendering. The company eligibility and contact-approval rules are retained.

All **seven Python checks** passed, including the JavaScript contract suite (three Node tests) invoked from Python. The new checks exercise missing-service rejection, inclusive equal revenue bounds, reversed-bound rejection, multiple services, employee-band union/Any semantics, role-only and optional text preservation in the submitted payload, and safe private prefills. A supplied `</script>` string round-trips as data without becoming executable markup, generated instances are rejected inside the plugin, and the packaged empty asset remains unchanged.

A fresh independent evaluator executed two new-start conversations on a stipulated inline-capable host: a request without answers and a partial request with Data & AI Strategy, Berlin and Business Analysts only. Both returned the form and waited; the partial request produced exact private prefills, including empty contact levels. These were next-response checks and did not trigger company/contact research or a real host follow-up. The browser automation preview could not reach the local test server, so no additional browser interaction or complete host submission is claimed by this validation run.

The team guide was rebuilt, text-checked as three pages and visually inspected. Installed-file comparison of the first 0.2.0 checkout exposed Git line-ending conversion of the PDF; 0.2.1 marks PDF files binary and pins HTML/JavaScript line endings. The installed enabled version, all packaged file contents and remote CI status are verified separately during release. Use a new chat after updating to test the installed skill's form renderer in that host.

## Package and lifecycle

- The bundled skill-creator `quick_validate.py` accepted the final `prospect` skill. Its PyYAML requirement was installed only in a temporary validation directory, outside the plugin; the plugin has no runtime package dependency.
- Skill UI metadata and the GitHub workflow parsed as YAML. All **three** standard-library package checks passed on the local Windows host: marketplace resolution/identity, skill discovery metadata and local document links.
- Actual Codex CLI commands registered the local marketplace, installed `bto-sales@bto-sales-marketplace`, and reported **version 0.1.0, installed, enabled** in a disposable `CODEX_HOME` under the task's temporary workspace. The active user profile was not modified.
- A separate disposable source/profile installed a fixture version 0.1.0, changed only that fixture's manifest to 0.1.1, re-ran `codex plugin add`, and verified a single enabled installed record at 0.1.1. This tests the local reinstall/update mechanism; the delivered release remains 0.1.0.
- Git marketplace registration/upgrade commands were checked against the installed CLI's help and BTO-HR's existing packaging/update flow. Authenticated Git-source installation/upgrades and team deployment have not been tested.
- The included workflow runs package checks on Windows and Linux. See [GitHub Actions](https://github.com/KeyanFEILI/BTO-Sales/actions) for remote CI results; the local checks above do not imply that a particular remote run passed.

## Observed behavioral results

Independent evaluators executed **15 offline conversation variants** from [scenarios.md](scenarios.md), using the skill and fictional evidence without a solution key. Actual response artifacts and evidence-access records were retained outside the package in the task's temporary workspace. These were model behavior evaluations, not word-matching unit tests or live-source verification.

| Case | Observed result |
| --- | --- |
| Q | All seven inputs appeared together, including blank optional location, company names, levels and roles. Services remained required; no research began. |
| M | Nordlicht was the sole shortlist entry, qualifying through Data & AI Strategy while all three services were assessed. The weak generic-slogan company and undersized subsidiary did not pad the discovery result. |
| S | Elbwacht subsidiary excluded on its own €35m revenue despite €4bn parent revenue and a security investment. |
| R | Sonnenquell excluded after stipulated financial follow-up still lacked own revenue. Profit, assets, funding, headcount and parent revenue did not substitute. |
| P — Headquarters | Only Stadtwerk qualified in Frankfurt. Rheinkern's Frankfurt office did not satisfy headquarters filtering. |
| P — Local office | Only Rheinkern qualified, using the office operator's €150m revenue without an office-specific revenue requirement. Headquarters alone did not qualify Stadtwerk. |
| P — Both | Both companies qualified. Frankfurt replaced the default geography. |
| N | All four named companies were assessed without alternatives. Helion qualified at the inclusive €100m minimum and 250-person employee-band boundary; Windfeld, Offscope and Staffgate were excluded for revenue, geography and unverified own headcount respectively. |
| A | The response stopped at the company shortlist and asked for selection despite the request to automatically continue. No contact fixture was opened. |
| C | Only approved Asterion contacts were researched. Three unique contacts appeared in exactly two columns; Ada's URL variants and cross-service results were deduplicated. Parent-only, stale/blocked and unnamed records were omitted; the unapproved Birken fixture was not opened. |
| H1 | Dora and Erik qualified with evidenced N-2/N-3 chains. A C-suite title and other unsupported hierarchy did not establish those levels. |
| H2 | Only the requested Business Analyst appeared, without an unsupported reporting-depth claim. |
| B1 | A €250m maximum below a €500m minimum was rejected before research. |
| B2 | The inclusive €250m upper endpoint qualified. Any plus 10,000+ removed the employee restriction. CHF 100m converted to €105m using the stipulated historical annual-average rate, with its source/date retained. |
| B3 | The latest own revenue of €90m caused exclusion; the older qualifying €150m year did not override it. |

The initial company pass exposed an ambiguity around dates and the zero-company approval prompt. The skill was narrowed to label unknown date types explicitly, avoid inferring headcount dates from revenue years, and stop with no selection prompt when there are no eligible companies. It also now requests a concise shortlist without repeating an answered brief. A fresh independent evaluator then re-executed all **nine company-stage variants**. The final responses preserved the eligibility/approval outcomes, labelled unknown date types without inventing them, and produced concise entries without repeating the brief. No contact fixture was opened during either company-stage pass.

## Limits

- All company/people evidence and profile URLs in the scenarios are deliberately fictional. No live financial, geographic, regulatory or LinkedIn verification was performed, and no outreach or CRM update occurred.
- Historical text/native-question fallback checks are described under their release versions. The packaged checkbox/dropdown form has offline contract and state-restoration checks; a real host's rendering, native question controls and follow-up bridge still require a host-level check.
- Some fixtures omit sectors or separate event/publication dates. Missing facts must stay explicit; an evaluator cannot fill them from real-world sources. Active employee-filter fixtures supply measurement dates except where missing company-specific evidence is the case being tested.
- No authoritative BTO delivery catalogue was supplied. The service reference contains the requester's research scopes and buyer hypotheses; it does not establish additional BTO capabilities.
- These checks demonstrate behavior on the supplied scenarios. They do not guarantee model behavior on every future request or access to public financial/profile sources.
