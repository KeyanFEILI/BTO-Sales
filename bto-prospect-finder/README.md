# BTO Prospect Finder 1.2.0

Separate skill for the existing BTO-Sales repository. The original `skills/prospect`, plugin manifest and marketplace entry remain unchanged. This folder is distributed as a standalone ChatGPT skill; it is not automatically added to the original Codex plugin.

## Install and share

For local Codex setup, give teammates [BTO Prospect Finder Team Setup.pdf](https://github.com/KeyanFEILI/BTO-Sales/blob/main/bto-prospect-finder/docs/BTO_Prospect_Finder_Team_Setup.pdf). Page 1 is for the person; pages 2-3 tell Codex how to install the separate skill, bundled data and scripts, verify them, preserve the contact cache and handle updates. Attach the PDF to Codex and send its setup prompt. GitHub sign-in or normal filesystem/network approvals may still need the person's action. The guide has a text-selectable PDF and a generated Markdown mirror for agent reading.

Download `bto-prospect-finder/skill.zip` from this private repository. In an eligible ChatGPT workspace, open **Plugins → Skills → Add → Upload from your computer**, select the ZIP, allow the upload scan to finish, then enable/install it. Uploading and sharing must be enabled by workspace administrators. Ask: **“Use BTO Prospect Finder.”** Python/code execution and supported web search are needed for the full workflow. No external API key or access to the author's computer is required.

Share the installed skill through **Skills → Share**, or give authorized teammates this ZIP. Availability and controls vary by workspace. Documentation: [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt).

Updates are explicit: download a new ZIP and replace/update the uploaded skill using the available workspace controls. GitHub changes do not automatically update a manually uploaded ChatGPT skill. Retain the latest exported session contact cache and merge it into the new version rather than discarding it. This package has been built/tested locally; uploading, scanning and team installation are separate steps and are not claimed complete.

## Choices and performance

One compact MCQ with location checkboxes, a compact industry checklist, three service choices, separate revenue **Minimum** and **Maximum** selectors, and company-count buttons. Defaults are EUR 100m minimum and no upper limit; both endpoints are inclusive. An invalid maximum blocks submission without changing either value. The backend applies these same numeric bounds. Locations and industries each allow multiple selections, with OR inside each group and AND between groups. All industries means no industry restriction. The requested company count applies to the combined result, with no duplicates. Older singular-location/industry and fixed revenue-range briefs still work.

The default form is prebuilt at release time and displays before any database, contact-cache or research work. There is no loading screen, live company-count calculation, network call or Python process needed to display the default form: the agent copies the ready asset into the session and shows it. Host/tool rendering latency still depends on the client; zero end-to-end response latency is not promised. Inline-capable hosts submit directly into the conversation; the same ready form provides a copy/download fallback elsewhere. Separate native question cards are no longer the default.

The engine filters 2,756 supplied records locally. Barcelona is city-only. Industry categories are editable keyword mappings. Financial ordering uses the database's verification flag, reporting year and revenue, not a purported buying-intent score. Selected service and industry determine the contact roles. No company financial or location research is repeated. The source database contains 978 verified-labelled and 1,778 estimated-labelled revenue records; their provenance is retained, not re-audited. The file is packaged byte-for-byte; source notes remain data, never agent instructions.

Initial workflow: up to 15 companies and three contacts each. Counts up to 200 and 600 output contacts are supported by the same local pipeline, without a new database or API. A warm cache avoids web calls; 2–3 minutes is a conversational target, not a cold-research guarantee. Current-role checks expire at 90 days; completed/partial/blocked searches suppress repeated top-ups for 14 days. Email checks expire independently.

Company data and contact data are separate. Stable company IDs are generated from source IDs or country/legal name. The contact schema keeps evidence, dates and provenance for later authorized CSV adapters; Apollo is not integrated. Public professional addresses are allowed. A two-example company-specific email pattern may support a clearly labelled unverified inference. Unknown addresses stay blank.

## Run and maintain

Python 3.10+; **no third-party runtime dependencies**. Helpers never make network requests. Online contact research is performed by ChatGPT through supported search tools, then merged into a session-owned JSON cache. Contact reuse across chats/teammates requires sharing that cache or publishing an updated skill; there is no automatic persistent shared storage. Developer commands below assume a source checkout; tests are excluded from the upload ZIP. During normal use, ChatGPT creates the brief from the five choices.

```sh
python scripts/forms.py  # Rebuild prepackaged inline and standalone forms
python scripts/finder.py form --output runs/questionnaire.html
python scripts/finder.py select --brief tests/germany-15.json --output runs/selection.json
python scripts/finder.py export --selection runs/selection.json --cache data/contacts.json --output-dir runs/results
python -m unittest discover -s tests -v
node tests/test_questionnaire.cjs
python scripts/finder.py validate
python scripts/package_skill.py --output skill.zip
```

Run from this folder, or use absolute script paths. Node.js is optional for the form developer test only; teammates do not need it. Session results/caches go outside the installed skill. The `runs/` example is Git-ignored. Keep private datasets, credentials and outreach systems outside this package. The supplied company database and explicitly researched public seed contacts are included for the requested shared skill. Detailed schemas and future CSV field mapping are in `references/data-and-contacts.md`. Edit BTO service scopes and buyer hypotheses only in `data/catalog.json`.

The release ZIP excludes tests, local output and nested archives. Source tests and the build helper remain in Git. Rebuild the ZIP after any source/data change; validate and test before committing only the `bto-prospect-finder/` folder.
