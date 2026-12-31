# BTO Sales

A plugin that finds companies which may need one of BTO's four services (AI Act;
Cybersecurity / Penetration Testing; Data & AI Strategy; PMO / Project & Programme
Management) and the people who own that work there. Each contact comes with a LinkedIn
profile address that was seen in a search result. The result is a table.

## Use

Type a request such as "25 German automotive companies for AI Act" or "check these five
companies for PMO". The skill `prospect` starts and a page opens in the browser. A request
the chat understood is shown whole on one screen, and one press starts the search. A new
request is two questions first: what to sell, and where.

While the search runs, the page shows how many companies are found and the latest finds. At
the end it shows the table, with one button to copy it and two for the files. A line opens
to show what the source says about a person, and there the person can be marked wrong: they
leave the table, the copy and both files, and are never offered again.

## How it works

One program, `skills/prospect/scripts/bto.py` (Python 3, standard library only), holds the
request, picks companies from the bundled database, writes one brief per researcher, checks
every finding when it is recorded, decides the next step and renders the table. The agent
does the web research and follows the program's `state:`, `do:` and `then:` lines.
`skills/prospect/SKILL.md` is the whole instruction.

A large request gives each company one search, 16 companies per researcher, and sends all
researchers out at once. The briefs hold the searches back so that at most 96 start every
20 seconds, because the host refuses more (`search_burst` and `search_window` in
`data/catalog.json`; `search_burst` 0 switches the waiting off). A request with few or named
companies gives each company three searches. When the host refuses searches anyway, the
program answers `state: paused` and loses nothing.

It uses the host's built-in web search only. It never logs in to LinkedIn, never opens a
linkedin.com page and never uses a paid data source.

## Install

- Claude Code: add this folder as a marketplace (`/plugin marketplace add <path or repository>`)
  and install `bto-sales`. The manifests are in `.claude-plugin/`.
- Codex desktop requires Git with read access to this private repository, the Codex CLI
  and Python 3.10+ (python on Windows, python3 elsewhere). Run once in a terminal:

      codex plugin marketplace add https://github.com/KeyanFEILI/BTO-Sales.git --ref main
      codex plugin add bto-sales@bto-sales-marketplace

  Review the Sales hooks in Settings > Hooks or /hooks. The startup hook refreshes
  this marketplace on startup or resume, at most once per day after success.
  Open a new chat after updates. Use $prospect. Check for duplicate older Sales
  installations before using the skill. Keep unrelated plugins installed.


## Files

- `skills/prospect/` the skill, the program and its data (`data/catalog.json` holds the
  services and all settings).
- `agents/researcher.md` the helper that follows one brief.
- `hooks/hooks.json` saves search results so a contact can be marked as machine-checked.
- `tests/test_engine.py` unit tests: `python3 -m unittest discover -s tests`.
- `tests/sim.py` plays a whole run without going online:
  `python3 tests/sim.py --count 100 --hit-rate 0.5 --mistakes 0.1`.
- `tests/trial.sh` and `tests/trial_report.py` prepare and time a small real trial.
- `DELEGATION.md` the measurements behind the helper model and the round size.

Runs are stored outside the plugin, in the folder named by `BTO_SALES_HOME`. A run folder
holds real people's names and is never committed.

## Team setup and upgrades

While this repository is private, each colleague needs GitHub read access
and Git signed in on their own computer. Never share credentials.

Paste the following into Codex desktop:

> Install or refresh BTO Sales from https://github.com/KeyanFEILI/BTO-Sales.git
> on main. Check the source of bto-sales-marketplace first. If absent, run
> `codex plugin marketplace add https://github.com/KeyanFEILI/BTO-Sales.git --ref main`.
> If already registered to this source, run
> `codex plugin marketplace upgrade bto-sales-marketplace`.
> Install `codex plugin add bto-sales@bto-sales-marketplace` if needed.
> Verify the installed version matches main, is enabled and contains the prospect skill.
> Only after verification, remove any earlier BTO Sales plugin installed from
> the temporary team or local marketplace. Preserve other plugins and user data.
> Guide me through reviewing the Sales hooks in Settings > Hooks.

Open a new chat and select `$prospect`. The start hook checks once per day
after a successful refresh. It requires the Codex CLI, Git and Python on PATH.
If Git access fails, restore access and run
`codex plugin marketplace upgrade bto-sales-marketplace`. Check with
`codex plugin list --marketplace bto-sales-marketplace --json`.
Review changed hooks when prompted. The research hooks can open the form
and save returned web results locally during active prospect research.

For maintainers, release on main. Keep the three plugin versions and
skills/prospect/data/catalog.json in sync. Run the tests before pushing.

## Select and export contacts

On the live results page, tick contacts or select all visible rows. Selections survive
a refresh in the same tab. Search does not clear hidden selections. Clear selection
restores the original behavior: Copy uses visible rows, Excel and CSV use all rows.
Removing a person deselects them. Undo restores the row without selecting it.

Export to HubSpot downloads a ZIP locally. Use either CSV or Excel from each
nonempty group. Review names, domains, revenue in EUR, source links and field
mappings before importing. Map custom fields or skip them. Import contains the
contacts with a unique sourced email. Enrichment holds missing, inferred and
repeated emails for review. No CRM data is read or written. The export cannot
check for existing HubSpot contacts. Standalone HTML files retain the original
full downloads without the live selection controls.
