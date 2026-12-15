# Chat table default — 14 December 2026 — version 1.2.2

## Relevance-first workflow 1.3.1 — 15 December 2026

Normal prospecting now uses a provisional research pool, eligible reserves and evidence-based finalization. PMO contacts require IT/business responsibility plus explicit fit evidence and a grounded sales angle. Routine IT operations and physical-project roles do not qualify by title. The final table has six columns including Primary Sales Angle. Legacy selection/cache interfaces remain readable for offline compatibility.

Regression coverage includes multi-location discovery, replacement from reserves, unchanged hard filters, exclusion of legacy/unassessed and construction-scope contacts, finalization required before pool export, two-contact output, visible sales angles, six-column spreadsheet bounds and explicit-only file exports. These are synthetic offline checks; no new live-contact quality benchmark is claimed.

## Two-contact output 1.2.3 — 14 December 2026 (historical)

Set the research queue, reusable-profile count and export cap to two verified LinkedIn contacts per selected company. People without verified profile URLs remain internal and do not fill slots. Added IT/business PMO to the catalog and generated forms. Preserved visible clickable profile URLs, chat-first output and files only on request. 27 Python checks and the Node questionnaire test passed, including deduplication, profileless shortfalls, two-contact queue completion, PMO submission and 200-company/400-contact output. Generated packages and guides are verified locally; live host behavior and model-level role classification are not claimed tested.


Default output is a copyable five-column table pasted directly into chat. The form submission, skill instructions and setup guide all request this behavior. Actual LinkedIn URLs are visible and clickable. Default export writes only internal Markdown and evidence logs, never Excel/CSV. Explicit `--files xlsx`, `--files csv` or both retain on-demand file support.

The CLI regression tests verify the exact five headers, visible profile URL text, preserved unknown cells and unverified inference labels, and the absence of spreadsheet/CSV files by default. Separate explicit file-format checks verify only requested files are created. Existing cold-start, filter, evidence and MCQ tests are retained. The package is rebuilt and smoke-tested separately; prospect records remain outside Git. The original Sales Skill is unchanged.

The historical live-research checks below were performed on 11 December. They are evidence for research behavior, not a promise of default Excel output in this release.

# Validation — 11 December 2026 — version 1.2.1

## Failure reproduced and fixed

The available saved commands were inspected. The user's generic “Command failed” message did not include its original shell traceback; the preceding saved prospect-selection command had succeeded. Against the unchanged 1.2.0 entrypoint, this command reproduced the missing-file defect:

```sh
python bto-prospect-finder/scripts/finder.py select --brief bto-prospect-finder/tests/germany-15.json --cache <absent-directory>/Contacts.json --output <work>/selection.json
```

Actual result: exit 1, `FileNotFoundError: [Errno 2] No such file or directory`. The traceback points to `main` unconditionally calling `read_json` on the contact cache before selection. An empty file also failed JSON decoding. Merge/export required a cache argument, and selection defaulted to the populated demonstration seed. That seed's recent attempts could suppress live research; the form instructed the assistant to reuse contacts first.

The identical missing-file command now exits 0: 15 selected German companies and 15 live-research tasks. Selection/validation no longer load bundled contacts automatically. Merge/export accept absent/empty optional data; export accepts current research via `--contacts findings.json`. The bundled contact template is empty. The form now requests live research. Python performs no HTTP requests: discovery is an assistant web-tool step, followed by local validation/export.

## Automated checks

- 25 Python behavior tests pass, including actual CLI calls with no cache argument, nonexistent files, zero bytes, whitespace, empty objects/lists and the canonical empty schema. Each cold selection queues 15 companies. No absent cache is created as a prerequisite.
- Zero-contact caches containing prior unsuccessful attempts still queue every selected company. Optional fresh contacts remain reusable; service relevance, expiry, refresh, duplicate identities and the three-person cap remain tested.
- CLI merge creates reusable data without a previous cache. Export accepts findings directly, retains the legacy `--cache` alias, and produces only real contact rows. Empty data produces headers without invented people or status rows.
- Evidence tests cover observed-profile shape, current-role dates, wrong company IDs, public email provenance, rejection of personal/generic mailboxes, two-example company-pattern proof, and the explicit unverified inference label. These are structural checks; the assistant evaluates source evidence.
- Existing Node form interaction tests pass: multiple locations/industries, wildcard/empty-selection behavior, separate inclusive minimum/maximum bounds, invalid bounds without clamping, state restoration, direct submission, duplicate-submit prevention and copy fallback. Only its submission instruction changed; no UI redesign or startup data access was added.
- Original Sales Skill suite: 8 tests pass. No files outside `bto-prospect-finder/` change.
- Skill-creator frontmatter validation passes. Fresh ZIP extraction is tested with its contact template physically removed: validate, form, 15-company selection and export still run without it, from a separate working directory.
- Synthetic capacity checks cover 200 companies/600 contacts. At least 15 cold companies are queued for live discovery; 600 real contacts and cold-research timing are not claimed.

## Live five-company German workflow

A new brief selected Germany, All industries, Data & AI Strategy, minimum EUR 100m, no upper limit, five companies. No cache argument or pre-existing contact file was used. Local selection returned Volkswagen AG, Schwarz Dienstleistung KG, Mercedes-Benz Group AG, BMW AG and Lidl Stiftung & Co. KG, with service/industry buyer roles and five research tasks.

The assistant actually called supported web search/open tools for every company, then wrote session findings and exported that fixed selection: **five real contacts across all five companies, four evidenced personal LinkedIn URLs and one directly published professional email**. Unavailable fields remained blank. No emails were inferred for this run, no same-name/unrelated-entity profiles were substituted, and no placeholder/status rows were returned. A stale Mercedes-Benz CIO listing was rejected for the current successor. Official evidence established the Schwarz legal-name change before accepting its contact.

Findings, source URLs/check dates, actual failure output, selection and Excel/CSV/Markdown results are outside Git in this task's work/output directories. No prospect records are added to the package. This verifies live research in the current Codex host, not installation or web-tool availability in every ChatGPT workspace. Each workspace must expose supported web/search capabilities; Python internet access is neither needed nor assumed.

Excel readback verifies six rows including the header, exactly the requested five columns, five unique company groups, four native LinkedIn hyperlinks, one public professional email, zero formulas and no status cells. The 2–3 minute target is not an end-to-end cold-research guarantee.

## Package and data

Version 1.2.1. The company database remains byte-for-byte unchanged, SHA-256 `eea138db1f2766e57a1a3c14cd76b9288fef0bca7ebe4f13b0be9cf632bd3454`. Runtime uses Python's standard library only. Tests, local findings, private caches and nested archives are excluded from `skill.zip`. The setup PDF and agent-readable mirror remove mandatory cache initialization; all three PDF pages were rendered and reviewed.

## Reproduce

From the repository root:

```sh
python -m unittest discover -s bto-prospect-finder/tests -v
node bto-prospect-finder/tests/test_questionnaire.cjs
python bto-prospect-finder/scripts/finder.py validate
python bto-prospect-finder/scripts/finder.py select --brief bto-prospect-finder/tests/germany-15.json --cache <missing-file.json> --output <work>/selection.json
```

Selection alone does not discover contacts. The assistant must use supported host web/search tools and record findings before the normal prospecting export:

```sh
python bto-prospect-finder/scripts/finder.py export --selection <work>/selection.json --contacts <work>/findings.json --output-dir <work>/results
python bto-prospect-finder/scripts/package_skill.py --output bto-prospect-finder/skill.zip
```
