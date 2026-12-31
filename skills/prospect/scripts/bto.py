#!/usr/bin/env python3
"""BTO prospecting: the one command behind the prospect skill.

  start      open a new run and its form page
  next       say what to do now (with --wait: wait for the form first)
  record     save findings from a file; each one is checked as it is saved
  status     where a run stands
  finish     stop now and deliver what was verified
  doctor     check this computer can run the skill

Everything a run knows is in its folder. Nothing here goes online.
"""
import argparse
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from btolib import checks, db, plan, server, sources, store  # noqa: E402
from btolib.brief import normalise, provided, questions, summary  # noqa: E402
from btolib.core import DATA, Refused, command, home, quoted, read_json, utf8_output, version, write_json  # noqa: E402
from btolib.run import Run  # noqa: E402


def say(*lines):
    print("\n".join(lines))


def get_run(args):
    return Run(Path(args.run)) if getattr(args, "run", None) else Run.latest()


def answers_from(path):
    try:
        return read_json(path)
    except FileNotFoundError:
        raise Refused(f"There is no file {path}.")
    except ValueError as error:
        raise Refused(f"{path} is not valid JSON ({error}).", "Write it again as one JSON object.")


def cmd_start(args):
    prefill = None
    if args.answers:
        raw = answers_from(args.answers)
        full = normalise(raw, lenient=not args.go)
        prefill = full if args.go else {key: full[key] for key in provided(raw) | {"source"}}
    run = Run.create(prefill)
    say(f"run: {run.folder.as_posix()}")
    url = None if args.no_page else server.launch(run)
    if args.go:
        write_json(run.folder / "brief.json", prefill)
        run.log("submitted", by="assistant")
        if url:
            say(f"page: {url} (shows the progress and, at the end, the results)")
        return say(*plan.next_action(run))
    if url:
        filled = f" It already holds: {summary(normalise(prefill, lenient=True))}." if prefill else ""
        return say(f"page: {url}",
                   "do: tell the person in one short sentence that the form is open in their browser and that the search starts when they press Find prospects."
                   + filled,
                   "do: then wait for the form with the line below. Run it as a background task if you can, and write nothing to the person while it waits.",
                   "then: " + run.cmd("next", "--wait"))
    say("page: cannot be opened on this computer",
        "do: ask the person for their request in one message. Offer the defaults; the questions and choices are printed by: " + command("questions"),
        "do: write the answers to a JSON file and send them with the line below.",
        "then: " + run.cmd("submit", "--answers", "<file>"))


def cmd_fill(args):
    run = get_run(args)
    if run.brief is not None:
        raise Refused("The form was already sent.", "Its answers can no longer be changed. Start a new run for a new request.")
    raw = answers_from(args.answers)
    full = normalise(raw, lenient=True)
    write_json(run.folder / "prefill.json", {key: full[key] for key in provided(raw) | {"source"}})
    run.log("prefilled")
    say(f"filled: {summary(full)}",
        "do: tell the person in one sentence what you filled in and what you left for them. The page shows it; they press Find prospects.",
        "then: " + run.cmd("next", "--wait"))


def cmd_submit(args):
    run = get_run(args)
    if run.brief is not None:
        raise Refused("This run already has its request.", "Carry on with: " + run.cmd("next"))
    write_json(run.folder / "brief.json", normalise(answers_from(args.answers)))
    run.log("submitted", by="assistant")
    say(*plan.next_action(run))


def cmd_next(args):
    say(*plan.next_action(get_run(args), wait=args.wait, max_seconds=args.max_seconds))


def cmd_slot(args):
    say(*plan.slot(get_run(args), args.file))


KINDS = {"contact", "miss", "company", "exclude", "email-pattern"}


def cmd_record(args):
    run = get_run(args)
    state = run.state
    if state["status"] != "research":
        raise Refused("This run is not taking findings: " + ("its form has not been sent yet." if state["status"] == "form" else "it is finished."),
                      "See where it stands with: " + run.cmd("status"))
    rows = answers_from(args.file)
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise Refused("The findings file must be a JSON list with one entry per finding.")
    saved = refused = 0
    out = []
    stem = Path(args.file).stem
    for index, row in enumerate(rows, 1):
        kind = row.get("kind")
        try:
            if kind not in KINDS:
                raise Refused(f"\"kind\" must be one of: {', '.join(sorted(KINDS))}.")
            if kind == "contact":
                record = checks.contact(run, row)
                if row.get("replace"):
                    for other in run.contacts():
                        if other["company"] == record["company"] and checks.norm(other["name"]) == checks.norm(record["name"]) and other["profile"] != record["profile"]:
                            run.remove("contacts", f"{other['company']}-{other['profile']}")
                new = run.put("contacts", f"{record['company']}-{record['profile']}", record)
                count = sum(1 for c in run.contacts() if c["company"] == record["company"])
                note = "" if record["link_seen"] or not record["seen_on"] else " The LinkedIn address is marked as not machine-checked."
                full = " This company is complete: look for nobody else there." if count >= 2 else ""
                message = f"{record['company_name']}: {record['name']} ({count} recorded for this company).{full}{note}"
            elif kind == "miss":
                record = checks.miss(run, row)
                if any(c["company"] == record["company"] for c in run.contacts()):
                    new, message = False, f"{record['company_name']} already has a contact, so the miss is not needed."
                elif record["reason"] == "no_search":
                    new, message = run.put("misses", str(record["company"]), record), f"{record['company_name']}: not searched. It will be sent out again."
                else:
                    new, message = run.put("misses", str(record["company"]), record), f"{record['company_name']}: nobody verified."
            elif kind == "email-pattern":
                record = checks.email_pattern(run, row)
                new, message = run.put("patterns", str(record["company"]), record), f"email pattern {record['format']}@{record['domain']}"
            else:
                record = checks.company(run, row) if kind == "company" else checks.exclusion(run, row)
                new = run.put("companies", checks.company_key(record["name"]), record)
                message = f"{record['name']} passes every check." if record["qualified"] else f"{record['name']} is left out: {record['reason']}."
            saved += 1
            out.append(f"{index} {'saved' if new else 'already saved'}: {message}")
            run.log("record", kind=kind, saved=True, new=new, file=stem)
        except Refused as refusal:
            refused += 1
            out.append(f"{index} refused: {refusal.what}" + (f"\n   fix: {refusal.fix}" if refusal.fix else ""))
            run.log("record", kind=str(kind), saved=False, why=refusal.what, file=stem)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            refused += 1
            out.append(f"{index} refused: this entry could not be read ({error.__class__.__name__}: {error}).\n   fix: write it in the shape shown in the brief.")
            run.log("record", kind=str(kind), saved=False, why="unreadable entry", file=stem)
    tail = f"{saved} saved, {refused} refused."
    if refused:
        tail += " Nothing was saved for a refused entry. Correct those entries in the file and run the same line again."
    say(*out, tail)


def cmd_match(args):
    run = get_run(args)
    numbered = [dict(company, number=number, key=checks.employer_key(company["name"])) for number, company in enumerate(run.pool, 1)]
    for name in args.names:
        hits = db.lookup(name, among=numbered)
        if not hits:
            say(f"{name}: not among this run's companies")
        else:
            say(f"{name}: " + "; ".join(f"{hit['number']} {hit['name']}" for hit in hits[:5]))


def cmd_finish(args):
    run = get_run(args)
    if run.state["status"] == "form":
        raise Refused("This run has no request yet, so there is nothing to deliver.")
    if run.state["status"] == "done":
        return say(*plan.done_lines(run))
    say(*plan.finish(run, args.reason or "The search was stopped on request."))


def cmd_reject(args):
    run = get_run(args)
    if not plan.mark_wrong(run, checks.profile_key(args.linkedin), args.why):
        raise Refused("That LinkedIn profile is not recorded in this run or in the contact store.")
    run.log("rejected", why=args.why, by="assistant")
    state = run.state
    if state["status"] == "done":
        state["status"] = "research"
        run.save(state)
        say("removed: this person is out of the table and will not be offered again.",
            "do: carry on with the line below; it looks for a replacement or delivers the table without them.",
            "then: " + run.cmd("next"))
    else:
        say("removed: this person will not be in the table and will not be offered again.")


def cmd_status(args):
    run = get_run(args)
    state = run.state
    say(f"run: {run.folder.as_posix()}", f"made with version {state['plugin_version']}, on {state['created'][:16].replace('T', ' ')}")
    if state["status"] == "form":
        return say("state: the form has not been sent yet", f"page: {server.page_url(run) or 'closed'}", "then: " + run.cmd("next", "--wait"))
    data = plan.progress(run)
    say(f"request: {data['summary']}",
        f"state: {state['status']}, {data['covered']} of {data['requested']} companies have a verified contact, "
        f"{data['checked']} checked, {data['contacts']} contacts, {data['round']} research rounds",
        "then: " + run.cmd("next"))


def cmd_timing(args):
    say(*plan.timing(get_run(args)))


def cmd_questions(args):
    say("A request holds these answers. Write the ones the person gave as one JSON object, for example:",
        '  {"services": ["Data & AI Strategy"], "locations": ["Germany"], "company_count": 10}',
        "Anything left out takes its default.", "", questions())


def cmd_runs(args):
    folder = home() / "runs"
    found = sorted((p for p in folder.glob("*") if (p / "run.json").exists()), reverse=True) if folder.exists() else []
    if not found:
        return say("No runs yet.")
    for path in found[:args.limit]:
        state = read_json(path / "run.json")
        done = state.get("finished") or {}
        tail = f"{done.get('companies')} companies, {done.get('contacts')} contacts" if done else state["status"]
        say(f"{path.name}  {state.get('summary', 'form not sent')}  |  {tail}")


def cmd_doctor(args):
    problems = []
    if sys.version_info < (3, 9):
        problems.append(f"Python {sys.version.split()[0]} is too old. The skill needs Python 3.9 or newer.")
    try:
        count = len(db.companies())
        if count < 100:
            problems.append(f"The company database holds only {count} companies. The file {DATA / 'companies.json'} looks incomplete.")
    except Exception as error:
        problems.append(f"The company database cannot be read ({error}). Install the skill again.")
    try:
        normalise({})
    except Refused as refusal:
        problems.append(f"The default request is not valid ({refusal.what}). catalog.json and fields.json disagree.")
    try:
        target = home()
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as error:
        problems.append(f"The folder for runs, {home()}, cannot be written ({error}). Set BTO_SALES_HOME to a folder you can write to.")
    try:
        with socket.socket() as probe_socket:
            probe_socket.bind(("127.0.0.1", 0))
    except OSError:
        problems.append("This computer does not allow a local page. The skill then asks its questions in the chat instead of on a form.")
    if problems:
        return say(*["problem: " + problem for problem in problems])
    say(f"ok: BTO Sales {version()}, {count} companies, runs are kept in {home().as_posix()}",
        f"web results saved for link checking in the last two days: {sources.count()} "
        + ("(the host saves them)" if sources.count() else "(none yet: on a host without hooks, LinkedIn addresses are marked as not machine-checked)"))


def cmd_serve(args):
    server.serve(Path(args.run))


def cmd_stop(args):
    say("stopped" if server.stop(get_run(args)) else "the page was not running")


def main():
    utf8_output()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, function, run=True, **kwargs):
        item = sub.add_parser(name, **kwargs)
        item.set_defaults(function=function)
        if run:
            item.add_argument("--run", help="the run folder; the newest run when left out")
        return item

    start = add("start", cmd_start, run=False, help="open a new run and its form")
    start.add_argument("--answers", help="a JSON file with answers the person already gave")
    start.add_argument("--go", action="store_true", help="start the search without the page's question; only when the person asked for that")
    start.add_argument("--no-page", action="store_true", help="do not open a page")
    fill = add("fill", cmd_fill, help="put answers into the open form")
    fill.add_argument("--answers", required=True)
    submit = add("submit", cmd_submit, help="send a request without the form")
    submit.add_argument("--answers", required=True)
    step = add("next", cmd_next, help="say what to do now")
    step.add_argument("--wait", action="store_true", help="wait until the form is sent")
    step.add_argument("--max-seconds", type=int, default=0, help="stop waiting after this long; 0 waits without limit")
    record = add("record", cmd_record, help="save findings from a file")
    record.add_argument("--file", required=True)
    slot = add("slot", cmd_slot, help="wait until this brief may search")
    slot.add_argument("--file", required=True, help="the brief's name, such as batch-07")
    match = add("match", cmd_match, help="find a company's number in this run")
    match.add_argument("names", nargs="+")
    finish = add("finish", cmd_finish, help="stop now and deliver what was verified")
    finish.add_argument("--reason")
    reject = add("reject", cmd_reject, help="remove a wrong person for good")
    reject.add_argument("--linkedin", required=True)
    reject.add_argument("--why", required=True)
    add("status", cmd_status, help="where a run stands")
    add("timing", cmd_timing, help="where a run's time went")
    add("questions", cmd_questions, run=False, help="the request as plain questions")
    runs = add("runs", cmd_runs, run=False, help="recent runs")
    runs.add_argument("--limit", type=int, default=10)
    add("doctor", cmd_doctor, run=False, help="check this computer")
    add("serve", cmd_serve, help=argparse.SUPPRESS)
    add("stop", cmd_stop, help="close a run's page")
    args = parser.parse_args()
    given = getattr(args, "run", None)
    if given and not os.environ.get("BTO_SALES_HOME"):
        # A run lives in <home>/runs/<name>. A command that names a run uses that run's home,
        # so a researcher's command works whatever its own shell has set.
        import pathlib
        parent = pathlib.Path(given).resolve().parent
        if parent.name == "runs":
            os.environ["BTO_SALES_HOME"] = str(parent.parent)
    try:
        args.function(args)
    except Refused as refusal:
        say("refused: " + refusal.what, *([f"fix: {refusal.fix}"] if refusal.fix else []), "safe: nothing was changed")
        sys.exit(2)
    except BrokenPipeError:
        pass
    except Exception as error:  # an unexpected fault: say so in the same three-part shape
        say(f"error: the command failed unexpectedly ({error.__class__.__name__}: {error})",
            "safe: findings already saved stay saved; the run folder was not removed",
            "fix: run the same line once more. If it fails again, report this text to whoever maintains the skill.")
        sys.exit(1)


if __name__ == "__main__":
    main()
