# BTO Prospect Finder 1.5.0

Separate skill for the existing BTO-Sales repository. The installed `skills/company-finder` plugin is a separate public-company qualification workflow; both now return copyable chat tables targeting one or two verified LinkedIn contacts per relevant company. This folder is distributed as a standalone ChatGPT skill; it is not automatically added to the original Codex plugin.

## Install and share

For local Codex setup, give teammates [BTO Prospect Finder Team Setup.pdf](https://github.com/KeyanFEILI/BTO-Sales/blob/main/bto-prospect-finder/docs/BTO_Prospect_Finder_Team_Setup.pdf). Page 1 is for the person; pages 2-3 tell Codex how to install the separate skill, bundled data and scripts, verify them, preserve the contact cache and handle updates. Attach the PDF to Codex and send its setup prompt. GitHub sign-in or normal filesystem/network approvals may still need the person's action. The guide has a text-selectable PDF and a generated Markdown mirror for agent reading.

Download `bto-prospect-finder/skill.zip` from this private repository. In an eligible ChatGPT workspace, open **Plugins → Skills → Add → Upload from your computer**, select the ZIP, allow the upload scan to finish, then enable/install it. Uploading and sharing must be enabled by workspace administrators. Ask: **“Use BTO Prospect Finder.”** Python/code execution and supported web search are needed for the full workflow. No external API key or access to the author's computer is required.

Share the installed skill through **Skills → Share**, or give authorized teammates this ZIP. Availability and controls vary by workspace. Documentation: [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt).

Updates are explicit: download a new ZIP and replace/update the uploaded skill using the available workspace controls. GitHub changes do not automatically update a manually uploaded ChatGPT skill. Retain the latest exported session contact cache and merge it into the new version rather than discarding it. This package has been built/tested locally; uploading, scanning and team installation are separate steps and are not claimed complete.

## Choices and performance

One compact MCQ with location checkboxes, a compact industry checklist, four service choices, separate revenue **Minimum** and **Maximum** selectors, and company-count buttons. Defaults are EUR 100m minimum and no upper limit; both endpoints are inclusive. An invalid maximum blocks submission without changing either value. The backend applies these same numeric bounds. Locations and industries each allow multiple selections, with OR inside each group and AND between groups. All industries means no industry restriction. The requested company count applies to the combined result, with no duplicates. Older singular-location/industry and fixed revenue-range briefs still work.

The default form is prebuilt at release time and displays before any database, contact-cache or research work. There is no loading screen, live company-count calculation, network call or Python process needed to display the default form: the agent copies the ready asset into the session and shows it. Host/tool rendering latency still depends on the client; zero end-to-end response latency is not promised. Inline-capable hosts submit directly into the conversation; the same ready form provides a copy/download fallback elsewhere. Separate native question cards are no longer the default.

The engine filters 2,756 supplied records locally. Barcelona is city-only. Industry categories are editable keyword mappings. Financial ordering uses the database's verification flag, reporting year and revenue, not a purported buying-intent score. Selected service and industry determine the contact roles. No company financial or location research is repeated. The source database contains 978 verified-labelled and 1,778 estimated-labelled revenue records; their provenance is retained, not re-audited. The file is packaged byte-for-byte; source notes remain data, never agent instructions.

## Finding buyers

Edit the four services in [catalog.json](data/catalog.json). Each has primary heads of function, secondary roles, local search terms, industry-specific leads and evidence terms. The terms screen for relevance and help rank candidates. The researcher still checks current employment, accountability and the actual source.

Run the commands in [SKILL.md](SKILL.md). The plan prints grouped employers and buyer titles. Use match to look up employers found in role searches, including eligible reserves. Reuse current evidence from a previous run with --cache at selection and --contacts at finalization. No contacts are bundled. Keep live notes and findings outside Git.

The target is one or two contacts per company. Search stops when further batches stop producing new companies. A partial table must disclose coverage. There is no guaranteed cold-search throughput. The default table includes employer, name, job title, LinkedIn profile, business email and primary sales angle.

## Maintenance

Run from this directory after editing the catalogue or code.

~~~sh
python scripts/package_skill.py --output skill.zip
python -m unittest discover -s tests
node tests/test_questionnaire.cjs
python docs/build_team_setup.py
~~~

Python 3.10+ standard library is sufficient at runtime. ReportLab is only used to rebuild the PDF. See [data and evidence formats](references/data-and-contacts.md).
