# Which helper does the research, and what was measured

This file records the timed trials behind the settings in `skills/prospect/data/catalog.json`,
the brief wording and round logic in `skills/prospect/scripts/btolib/plan.py` and the model
line in `agents/researcher.md`. It holds counts and times only. No person and no address is
in it.

All trials ran in one Claude Code cloud session on 2026-12-22, with the request
"Data & AI Strategy, Germany". A helper is one subagent that receives one brief (a file
listing companies to research) and the prompt `Follow <brief path> exactly.` Helper time
is counted from the moment the helper first reads its brief to its last `record` command.
Hit rate is companies with at least one contact that passed the program's checks, divided
by companies checked.

## The setup the measurements led to

- The research runs on Sonnet.
- A request with plenty of companies to choose from gives each company **one search** and no
  follow-up, 16 companies per brief. A request with few companies, or companies the person
  named, keeps three searches per company, 8 per brief.
- All briefs of a round go out at once. The briefs themselves hold the searches back: the
  first 96 searches start at once, the next 96 twenty seconds later, and so on
  (`bto.py slot`, settings `search_burst` and `search_window`).
- One real request for 100 companies reached `state: done, 100 of 100 companies` in 378
  seconds. About 80 of those seconds were two changes made to the program while the run
  was waiting (see "The 100-company runs").

## Sonnet against Haiku

| Wording | Companies | Sonnet hit rate | Haiku hit rate | Sonnet helper time | Haiku helper time |
|---|---|---|---|---|---|
| Old (one `site:linkedin.com/in` search per title) | top 8, four brief sizes each | 15 of 32 | 7 of 32 | 21 to 53 s | 15 to 44 s |
| Three searches, LinkedIn-only list search first | top 8 | 6 of 8 | 6 of 8 | 68 s | 58 to 64 s |
| Three searches, LinkedIn-only list search first | 32 mid-sized (ranks 65 to 80 and 185 to 200) | 14 of 32 | 8 of 32 | 47 to 51 s | 48 to 60 s |

Sonnet found a contact at 20 of 40 companies with the new wording. Haiku found one at 14 of 40
and was no faster. Haiku also wrote commentary into title fields, answered with more than the
one line the brief asks for, and two Haiku helpers called session tools that have nothing to do
with the brief. So Sonnet does the research.

## The search wording

| Wording, same 32 mid-sized companies, Sonnet | Searches | Helper time | Hit rate |
|---|---|---|---|
| Old: `<company> <title> site:linkedin.com/in`, three rounds of searches | about 96 | 58 to 64 s from start | 1 of 32 |
| Three searches: one limited to linkedin.com by the tool's domain filter, asking for "every person with name, current job title and LinkedIn profile URL"; one open question "Who leads <topic> at <company>?"; one follow-up | 97 | 47 to 51 s | 14 of 32 |
| One search: only the LinkedIn-only list search, no follow-up | 32 | 31 to 38 s | 8 of 32 |

The old search line returned LinkedIn addresses but rarely the job title next to them, so
helpers could not complete a contact.

The helpers' logs of the three-search trials show where the contacts came from. The first
LinkedIn-only search showed 21 of 28 contacts. The 81 other searches won 6 more companies.
So a search spent on a new company finds a contact two to five times as often as a second
or third search on the same company. That is why a request with plenty of companies gives
each company one search: 8 of 32 companies for 32 searches, against 14 of 32 for 97.

## Companies per brief

| Brief | Searches in one message | Helper time | Hit rate |
|---|---|---|---|
| 1, 2, 4, 8 companies, old wording, three searches | 1 to 16 | 21 to 31 s, 32 to 43 s, 38 to 40 s, 53 s | 3, 5, 3, 4 of 8 |
| 8 companies, one search each | 8 | 31 to 38 s | 8 of 32 |
| 16 companies, one search each | 16 | 36 to 45 s | 5 of 32 (16 of them other companies) |

Hit rate shows no trend with brief size. Twice the companies cost a helper about 7 seconds
more, and starting one helper costs the main agent about 1.4 seconds of writing. So the
one-search brief holds 16 companies. On the 16 companies both sizes shared, both found 4.

## How many searches the host answers at once

Helpers are not the limit: 32 helpers started in one message all read their brief within
2 seconds of each other. The web search tool is the limit.

| Searches sent at the same moment | What happened |
|---|---|
| 96 | all answered |
| about 170 | about a quarter failed with "too many requests" |
| 504 (first 100-company run) | 126 answered; 252 refused at once with "usage limit"; 41 "too many requests"; 85 refused because the turn's allowance of 1000 searches was spent |
| 96 every 20 seconds, 770 in total (second 100-company run) | 769 answered, 1 came back empty |

So the program lets 96 searches start every 20 seconds. Each brief after the first six carries
a line the helper runs before searching; it waits until that brief's turn.

The host also allows 1000 searches per turn, shared by all helpers. A new message from the
person brings a new allowance: 841 searches ran in one turn after the first run had used up
the turn before.

## The 100-company runs

**First run, three searches per company, no search gate.** 250 companies went to 32 helpers
at once. Half of the 504 searches were refused. The run was closed with 13 of 100 companies.

**Second run, one search per company, with the gate.**

| Moment | Seconds after start |
|---|---|
| Round 1 sent: 400 companies in 25 briefs | 0 |
| Helpers reading (25 helper starts written) | 36 |
| Last brief of round 1 recorded, 73 companies with a contact | 156 |
| Round 2 sent: 370 companies in 24 briefs | 216 |
| Last brief of round 2 recorded, 101 companies with a contact | 345 |
| `state: done, 100 of 100 companies, 123 contacts` | 379 |

`bto.py timing` reports 378 seconds for the whole run. Two stretches of it were not research.
Between second 156 and 216 the round sizing was changed (see below); `next` alone takes a few
seconds. Between second 345 and 379 a fault was fixed: the program answered "paused" for one
empty search although the request was already met. Without those two stretches the run comes
to about 300 seconds. That figure is a subtraction, not a measurement.

Hit rate by position in the company list, one search each:

| Companies | With a contact |
|---|---|
| ranks 1 to 200 | 52 of 200 |
| ranks 201 to 400 | 21 of 200 |
| ranks 401 to 770 | 28 of 370 |

The rate falls down the list. So after a round the program now sizes the next round from the
later half of the companies checked, not from the average, and a request that searches once
per company may check up to eight times the companies asked for instead of five.

Of the 100 delivered companies, 23 have two contacts. The request size "two contacts each"
was not reached by any setup: three searches per company gave 19 contacts at 14 companies
and 9 at 6.

## Checks that stayed

Every check in `btolib/checks.py` is unchanged, apart from accepting the miss reason
`no_search` for a company whose search the host refused. In the second run the program
refused 2 of 831 findings, both because neither title nor evidence showed the service.

The hook that saves search results was not installed in the trial session, so the program
marked every contact "not machine-checked". As a replacement a script compared every saved
contact with the search results the helpers had received:

- All 124 contacts of the second run, and all 111 of the earlier trials, have their LinkedIn
  address in a search result the helper received.
- For 111 of the 124, the result link with that address carries the person's surname in its
  title. For 12 more the address itself carries the name. One is tied by first name only.
- No helper fetched a linkedin.com page and none used a paid tool, in any run.

Of the 124 contacts, 88 own the function, 34 run the work across functions (project and
product roles) and 2 are executives with a mandate for it.

## Comparisons that were not made

- A run without changes to the program in the middle. The 300 seconds above are a subtraction.
- More than 96 searches per 20 seconds, or a shorter wait than 20 seconds. Either could
  shorten the run; neither was tried.
- Only one service and one country were tried. Titles in other languages and the other three
  services are untested.
- Opus was not tried. Neither was Sonnet at low effort, nor a helper limited to the search
  and shell tools.
- Searching for people by title and city instead of company by company was tried with six
  searches. They returned fewer than one usable contact per search at a company on the list,
  so it was not built.
- A second search for companies that have one contact, to reach two each, was not tried.
- Fetching a company's own page failed on this host for network reasons, so the step
  "open a page when the search result lacks a field" of the three-search brief is untested.
- No other host than Claude Code was tried.
