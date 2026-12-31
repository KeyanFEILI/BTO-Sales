---
name: prospect
description: Find companies that may need a BTO service and the people who own that work there, each with a LinkedIn profile that was actually seen, delivered as a table. Use for BTO sales prospecting, for example "25 German automotive companies for AI Act" or "check these five companies for PMO".
---

# BTO prospecting

One program runs the whole request. It is `scripts/bto.py` in this skill's folder, called below as `bto`:

    python "<this skill's folder>/scripts/bto.py" <command>

Use `python3` where `python` is not found. The program never goes online. You do the web research; it holds the request, decides what happens next, checks every finding as it is saved, and renders the table.

**You never plan the run and never keep its state in the chat.** Everything a run knows is in its folder. You run a command, do what its output says, and run the next command it names.

## The loop

1. **Start.** Run `bto start`. It opens a page in the person's browser that asks for the request, one question at a time, and prints the run's folder.
   - A line above this skill may say a run was already started when the command was typed. Then do not start another: use that run.
   - The person already gave some answers in the chat: write them to a JSON file and run `bto start --answers <file>`. The page then opens on the whole request on one screen, and the person presses Find prospects. `bto questions` lists the answers a request can hold and what belongs in each. Leave out what you are unsure of: an empty field costs the person a second, a wrong one costs a search.
   - The person asked you to start without checking ("just run it"), and named a service: add `--go`. The search starts without the page's question. Do not add it only because the request looks complete: a request always carries answers the person did not give, such as the revenue floor, and the one press on the page is where they see them. A search on the wrong answers costs minutes; the press costs a second.
2. **Do what the output says.** Every output has the same shape:
   - `state:` where the run stands.
   - `do:` what you do now.
   - `then:` the exact line to run after that.
3. **Repeat** until the output starts with `state: done`.

## What the `do:` lines ask of you

- **Wait for the form.** Run the wait line as a background task when your host has them, otherwise with the longest time limit you are allowed. While it waits, write nothing to the person. If it returns `still waiting`, run it again without a word.
- **Hand out briefs.** Each brief is a file for one researcher. Start one researcher per brief, all in the same message, each with the prompt `Follow <brief path> exactly.` Write no text before or between them and give each the shortest description you can: the person waits while you write. Start them so that your message returns when all of them are done (in Claude Code: not in the background). A large request prints 25 or more briefs; start them all at once. The briefs themselves make sure the searches do not all run in the same moment. In Claude Code the researcher is the `bto-sales:researcher` agent. On another host use its subagents, on a model of the Sonnet class: the brief carries everything a researcher needs. With no subagents, follow the briefs yourself, one after another. When every researcher has returned, run the `then:` line. Do not summarise what they found: the page shows it.
- **Deliver the table.** Read the named file with your file-reading tool and paste its content into the chat exactly as it is. Never retype the table and never build it from memory: a retyped address is a wrong address.

## When something does not fit

- A command answers `refused:`. Nothing was changed. The `fix:` line says what to do.
- A command answers `state: paused`. The host refused web searches, usually because its search allowance for one message is used up. Everything found so far is saved. Tell the person in one sentence, start no researcher, and run the first `then:` line when they want to carry on or the second when they want the table now.
- The person wants to stop: `bto finish --run <folder>` delivers what is verified so far. They can also press Stop on the page.
- The person says a contact is wrong: `bto reject --run <folder> --linkedin <address> --why "<their reason>"`. That person is never offered again, and the output says how to carry on. On the results page they can do it themselves: a line opens, and the button Remove is beside the evidence.
- A new chat, or you lost track: `bto status` shows the newest run and the line to run next. `bto runs` lists earlier ones.
- The form cannot open on this computer: `bto start` says so and tells you to ask the questions in the chat instead.
- Something this skill does not describe: say so in plain words before you act. Say what happened, that everything already saved is safe, and the one small step you suggest. Do not improvise silently.

## What this skill never does

Research sends no messages, changes no CRM and uses no paid data source. It does not log in to LinkedIn or scrape pages. Only the user may click Enrich with Apollo (may use credits) or Sync to HubSpot (writes contacts) on the live page. Never trigger either action during research or request credentials in chat. It does not invent a person, a title, an address or a need: a company where nobody can be verified is reported as such.

## Speaking to the person

Short and plain. One sentence when the form opens. Nothing while the search runs. The table and one sentence at the end. Never show the person a command or a file path unless they ask for it.
