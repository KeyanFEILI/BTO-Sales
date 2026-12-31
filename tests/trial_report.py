"""Counts and times of one trial run, read from its folder. Prints no person's name or address.

  python3 tests/trial_report.py <run folder> [<unix time the helpers were started>]

For every brief: seconds from the round being written until a helper first read the brief
(file access time), until its first record call and until its last one, and what was saved
or refused. Then the hit rate: companies with a verified contact divided by companies checked.
"""
import json
import sys
from datetime import datetime
from pathlib import Path


def main():
    run = Path(sys.argv[1])
    events = []
    for path in (run / "log").glob("*.jsonl"):
        events += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    events.sort(key=lambda e: e["at"])
    stamp = lambda e: datetime.fromisoformat(e["at"]).timestamp()
    outs = [e for e in events if e["event"] == "round-out"]
    state = json.loads((run / "run.json").read_text(encoding="utf-8"))
    start = float(sys.argv[2]) if len(sys.argv) > 2 else stamp(events[0])
    print(f"start of clock: {'given' if len(sys.argv) > 2 else 'first log event'}")
    last_record = start
    for index, round_ in enumerate(state["rounds"]):
        sent = stamp(outs[index]) if index < len(outs) else start
        print(f"round {round_['n']}: {len(round_['companies'])} companies in {len(round_['briefs'])} briefs, written at +{sent - start:.0f} s")
        for name in round_["briefs"]:
            stem = name[:-3]
            mine = [e for e in events if e["event"] == "record" and e.get("file") == stem]
            read = (run / "briefs" / name).stat().st_atime
            saved = sum(1 for e in mine if e.get("saved") and e.get("new"))
            refused = [e for e in mine if not e.get("saved")]
            if mine:
                last_record = max(last_record, stamp(mine[-1]))
                pids = len({round(stamp(e), 0) for e in mine})
                print(f"  {stem}: read +{read - start:.0f} s, first record +{stamp(mine[0]) - start:.0f} s, last record +{stamp(mine[-1]) - start:.0f} s, "
                      f"{saved} saved, {len(refused)} refused")
            else:
                print(f"  {stem}: read +{read - start:.0f} s, nothing recorded")
            for e in refused:
                print(f"    refused: {e.get('why', '')[:110]}")
    contacts = [json.loads(p.read_text(encoding="utf-8")) for p in (run / "contacts").glob("*.json")] if (run / "contacts").exists() else []
    misses = [json.loads(p.read_text(encoding="utf-8")) for p in (run / "misses").glob("*.json")] if (run / "misses").exists() else []
    covered = {c["company"] for c in contacts if not c.get("rejected")}
    missed = {m["company"] for m in misses} - covered
    checked = len(covered | missed)
    two = sum(1 for n in covered if sum(1 for c in contacts if c["company"] == n) >= 2)
    print(f"last record at +{last_record - start:.0f} s")
    print(f"companies checked: {checked}, with a contact: {len(covered)} (two contacts: {two}), contacts: {len(contacts)}")
    if checked:
        print(f"hit rate: {len(covered) / checked:.2f}")


if __name__ == "__main__":
    main()
