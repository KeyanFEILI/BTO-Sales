# BTO Sales

For high-volume database prospecting, install [BTO Prospect Finder](bto-prospect-finder/README.md) using the [team setup PDF](bto-prospect-finder/docs/BTO_Prospect_Finder_Team_Setup.pdf) or [ChatGPT skill package](bto-prospect-finder/skill.zip). Choose 10, 25, 50 or 100 companies. The marketplace plugin below is a separate public-discovery workflow.

Version **0.4.0** returns one copyable Markdown table directly in chat, normally with **two verified LinkedIn contacts per relevant company**. A submitted brief triggers company qualification followed by contact research in the same run. An extra company-approval pause occurs only when explicitly requested. Company-only/Stage 1 requests and explicit subsets remain respected. Contact shortfalls are reported without fabrication, and files are generated only on request.

The table includes company, sector, HQ/qualifying office, own annual revenue/year, selected-service signal, contact name, current role, visible clickable LinkedIn URL and sources. Discovery targets **10 qualified companies** by default, or the user's requested count. **PMO / Project & Programme Management** remains limited to IT, business transformation and their bridge; physical construction or routine industrial engineering delivery alone does not qualify.

Discovery uses a wider candidate pool, batched eligibility checks, bounded follow-up and evidence reuse. Company-specific revenue and any active employee filter remain mandatory. Every selected service is checked, while only the strongest supported signal is displayed. Named-company requests assess only the supplied companies; unverified candidates never pad the result.

The clickable form is copied into the current chat's writable visualization/work area, including runs without prefills; rendering failures switch to native clickable questions. Submitted briefs authorize contact research for qualifying relevant companies. No separate application, hosted site, scraper, MCP server or API key is required.

Source repository: [KeyanFEILI/BTO-Sales](https://github.com/KeyanFEILI/BTO-Sales), a private Git marketplace for the team. Colleagues need repository access and supported Git authentication. This repository is separate from BTO HR; it is not a public plugin-directory listing. Installing the package does not grant access to financial databases or LinkedIn.

## Team setup guide

Download [BTO Sales Team Setup](docs/BTO_Sales_Team_Setup.pdf), attach it to a local Codex chat, and send the setup message on page 1. The three-page guide includes the agent installation checklist, a first-use check, update instructions and an acceptance report. It follows the BTO HR guide's structure and visual style, adapted to BTO Sales.

To rebuild the PDF during maintenance, run `python docs/build_team_setup.py` with ReportLab available, then render and inspect all three pages. ReportLab is needed only to rebuild the guide. The form has no external library dependencies; creating its chat-owned instance uses standard-library Python 3.9+ or equivalent file tools.

## Install a local copy

Use a Codex environment with plugin support. Extract the complete package to a stable directory. In PowerShell, replace the example path with that directory:

```powershell
$salesPackage = 'C:\path\to\BTO-Sales'
codex plugin marketplace list --json
codex plugin marketplace add $salesPackage
codex plugin add bto-sales@bto-sales-marketplace
codex plugin list --marketplace bto-sales-marketplace --json
```

Inspect an existing `bto-sales-marketplace` registration before adding it; reuse it if it already points to the intended source. Verify that `bto-sales@bto-sales-marketplace` is installed, enabled and reports the version in the current `plugin.json` (`0.4.0` for this release). Start a new chat and select **BTO Sales / Prospect**, or request `$prospect`. Keep BTO HR installed separately. [OpenAI's plugin guide](https://learn.chatgpt.com/docs/plugins) explains supported surfaces and the new-chat requirement.

The startup form keeps optional inputs visible and prefills answers already supplied. Defaults are Luxembourg/Germany/Austria/Switzerland, either headquarters or local-office presence, annual revenue at least €100m with no upper limit, and any employee count. A location override replaces the default geography. Company names restrict qualification and contact research to those companies. The combined form requires the host's inline visualization support; native clickable questions are the fallback on other supported hosts. Text-only collection is reserved for hosts with neither interactive capability, with that limitation stated.

## Share with colleagues and receive updates

For one-off sharing, send the complete archive; each colleague extracts and installs it as above. Local-path installations do not receive Git marketplace updates: distribute a replacement package to the same stable directory, use the supported plugin update/reinstall flow if needed, and verify the installed version before starting a new chat. Preserve any private records outside the package before replacing it.

For ongoing team distribution, colleagues register the private Git repository instead of a local path. The plugin manifest is `plugin.json`; marketplace discovery uses `.agents/plugins/marketplace.json`. Register the repository root, without a subdirectory:

```powershell
$salesRepository = 'https://github.com/KeyanFEILI/BTO-Sales.git'
codex plugin marketplace add $salesRepository --ref main
codex plugin add bto-sales@bto-sales-marketplace
codex plugin list --marketplace bto-sales-marketplace --json
```

When migrating a local registration to Git, inspect its source and use the supported marketplace registration flow to replace it; do not create two installations. Repository access must already work through the colleague's supported Git authentication. Never put tokens in commands, URLs or this repository.

For updates from a **registered Git source**:

```powershell
codex plugin marketplace upgrade bto-sales-marketplace
codex plugin list --marketplace bto-sales-marketplace --json
```

Compare the installed enabled version with `plugin.json` in the refreshed marketplace root. If the installed version is older, use the supported plugin update/reinstall flow (`codex plugin add bto-sales@bto-sales-marketplace` on CLI versions that refresh an existing install), then inspect it again. Do not claim success from a marketplace refresh alone. Start a new chat after a verified update. There is no automatic update hook in this release.

## Maintain and validate

The repository reuses BTO-HR's root `plugin.json`, `.agents/plugins/marketplace.json`, `skills/<name>/SKILL.md`, shared-reference and version-verification patterns. Inspection baseline: [BTO-HR commit 0b57d0b](https://github.com/KeyanFEILI/BTO-HR/tree/0b57d0b7038a19328d22d9128c6e8a8102821390). Its [custom updater](https://github.com/KeyanFEILI/BTO-HR/blob/0b57d0b7038a19328d22d9128c6e8a8102821390/hooks/update.py) was inspected but is not copied: the supported marketplace flow keeps this package smaller and avoids duplicate updater logic.

Edit [services.md](skills/prospect/references/services.md) for service definitions and buyer profiles. These are requester-supplied research scopes, not an approved delivery catalogue. Add authoritative BTO capability descriptions only when supplied. Form choices, defaults and client validation live in [questionnaire.html](skills/prospect/assets/questionnaire.html); rendering/prefill instructions are in [questionnaire.md](skills/prospect/references/questionnaire.md). Research rules remain in [SKILL.md](skills/prospect/SKILL.md). Generated form instances containing prospect information belong outside the plugin and Git.

Run checks with Python 3.9+ and Node.js 18+ (standard libraries only; Node is a development test dependency):

```sh
python -m unittest discover -s tests -v
```

For behavioral validation, use the independent requests and fictional evidence in [scenarios.md](tests/scenarios.md), following its isolation rules. Check observed responses and tool access, especially the combined two-contact output and explicit company-only restriction; word-matching tests cannot establish that behavior. Results and limitations are recorded in [VALIDATION.md](tests/VALIDATION.md).

For a release, edit the manifest version, rerun package checks and affected behavioral scenarios, inspect the diff for real prospect records or credentials, then commit/publish through the team's chosen review process. Keep every real prospect record outside Git; `.gitignore` is only a fallback guard. No outreach or CRM changes are authorized by this plugin.


## Output history

Commit `f71e87c` introduced copyable chat tables for the standalone `bto-prospect-finder` package (v1.2.2), with up to three contacts. It did not update the installed `skills/prospect` plugin. Version 0.4.0 brings combined chat output to the plugin; standalone Finder v1.2.3 also targets two verified LinkedIn contacts per selected company. Their company-selection methods remain distinct: the plugin verifies public company evidence, while Finder filters its supplied database.
