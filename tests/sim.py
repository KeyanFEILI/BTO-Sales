"""A stand-in for the assistant, so a whole run can be tested without going online.

`drive` plays the main assistant: it runs `next`, hands every brief it is given to a
stand-in researcher, and runs `next` again until the run is done. The stand-in researcher
reads the company numbers from the brief and reports made-up people. Every name and
address it reports is fictional and marked as a fixture.
"""
import json
import os
import random
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BTO = ROOT / "skills" / "prospect" / "scripts" / "bto.py"

TITLES = {
    "AI Act": ("Head of AI Governance", "Leads AI governance and the AI risk programme."),
    "Cybersecurity / Penetration Testing": ("Chief Information Security Officer", "Leads information security and cyber risk."),
    "Data & AI Strategy": ("Head of Data and AI", "Leads the data and AI function and its platform."),
    "PMO / Project & Programme Management": ("Head of IT PMO", "Leads the IT PMO and programme management for the ERP transformation."),
}


def bto(*args, env=None, check=True):
    """Run the engine as the assistant would, and return what it printed."""
    full = dict(os.environ, BTO_SALES_NO_BROWSER="1", PYTHONIOENCODING="utf-8", **(env or {}))
    done = subprocess.run([sys.executable, str(BTO), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=full)
    if check and done.returncode not in (0, 2):
        raise AssertionError(f"bto {' '.join(map(str, args))} failed:\n{done.stdout}\n{done.stderr}")
    return done.stdout


def briefs_in(output):
    return [Path(line.strip().strip('"')) for line in output.splitlines() if line.strip().startswith('"') and line.strip().endswith('.md"')]


def research(run, brief_path, service, hit_rate=0.7, mistakes=0.0, seed=1, skip=(), env=None, refuse_first=0):
    """Play one researcher on one contact brief. Returns what `record` answered.
    `refuse_first` plays a host whose search tool refuses to search for the first briefs of a run."""
    text = Path(brief_path).read_text(encoding="utf-8")
    numbers = [int(n) for n in re.findall(r"^\*\*(\d+)\. ", text, flags=re.M)]
    title, evidence = TITLES[service]
    rows = []
    refused = int(re.search(r"batch-(\d+)", Path(brief_path).stem).group(1)) <= refuse_first
    for number in numbers:
        if number in skip:
            continue
        if refused:
            rows.append({"kind": "miss", "company": number, "reason": "no_search", "note": "Fixture: the search tool refused to search."})
            continue
        dice = random.Random(seed * 100003 + number)
        if dice.random() >= hit_rate:
            rows.append({"kind": "miss", "company": number, "reason": "not_found", "note": "Fixture: searched the listed titles, nobody verifiable."})
            continue
        for letter in ("a", "b")[:1 + (dice.random() < 0.8)]:
            row = {"kind": "contact", "company": number, "name": f"Fixture Person{number}{letter}", "title": title,
                   "linkedin": f"https://www.linkedin.com/in/bto-fixture-{seed}-{number}-{letter}", "source": "same",
                   "evidence": evidence, "tier": "direct", "angle": "Support for the function this person leads"}
            if service.startswith("PMO"):
                row["scope"] = "IT"
            if dice.random() < mistakes:
                row["linkedin"] = "https://www.linkedin.com/company/not-a-person"
            rows.append(row)
    target = Path(run) / "found" / (Path(brief_path).stem + ".json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return bto("record", "--run", run, "--file", target, env=env)


def drive(run, service, parallel=True, env=None, max_steps=60, first=None, **researcher):
    """Play the main assistant until the run is done. Returns the last output and the counts."""
    stats = {"next_calls": 0, "briefs": 0, "pauses": 0, "seconds": time.time()}
    output = first if first is not None else bto("next", "--run", run, env=env)
    stats["next_calls"] += first is None
    while "state: done" not in output and stats["next_calls"] < max_steps:
        stats["pauses"] += "state: paused" in output
        paths = [p for p in briefs_in(output) if p.name.startswith("batch-")]
        stats["briefs"] += len(paths)
        if parallel and len(paths) > 1:
            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(lambda p: research(run, p, service, env=env, **researcher), paths))
        else:
            for path in paths:
                research(run, path, service, env=env, **researcher)
        output = bto("next", "--run", run, env=env)
        stats["next_calls"] += 1
    stats["seconds"] = round(time.time() - stats["seconds"], 2)
    return output, stats


def new_run(answers, home, go=True):
    """Start a run from a request, in a throwaway home. Returns the run folder and what `start` printed."""
    env = {"BTO_SALES_HOME": str(home)}
    Path(home).mkdir(parents=True, exist_ok=True)
    request = Path(home) / f"request-{time.time_ns()}.json"
    request.write_text(json.dumps(answers), encoding="utf-8")
    output = bto("start", "--answers", request, *(["--go"] if go else []), "--no-page", env=env)
    run = Path(re.search(r"^run: (.+)$", output, flags=re.M).group(1))
    return run, output, env


if __name__ == "__main__":
    import argparse
    import tempfile
    parser = argparse.ArgumentParser(description="Run one simulated request and print what happened.")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--hit-rate", type=float, default=0.7)
    parser.add_argument("--mistakes", type=float, default=0.0)
    parser.add_argument("--serial", action="store_true")
    parser.add_argument("--refuse-first", type=int, default=0, help="the search tool refuses to search for this many briefs")
    parser.add_argument("--service", default="Data & AI Strategy")
    parser.add_argument("--home")
    options = parser.parse_args()
    home = options.home or tempfile.mkdtemp(prefix="bto-sim-")
    folder, started, environment = new_run({"services": [options.service], "locations": ["Germany"], "company_count": options.count}, home)
    final, numbers = drive(folder, options.service, parallel=not options.serial, env=environment, first=started.split("\n", 1)[1],
                           hit_rate=options.hit_rate, mistakes=options.mistakes, refuse_first=options.refuse_first)
    sys.stdout.reconfigure(encoding="utf-8")
    print(final[:900])
    print(numbers)
    print(bto("timing", "--run", folder, env=environment))
