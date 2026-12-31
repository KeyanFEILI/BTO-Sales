"""One run is one folder. The folder is the record; the chat is not.

Layout of a run folder:
  run.json        the state of the run, written only by `next` and `start`
  brief.json      the request as the person submitted it
  pool.json       the numbered companies this run may research
  briefs/         one research brief per batch of companies
  contacts/       one file per recorded person
  misses/         one file per company where nobody could be verified
  companies/      one file per company found on the open web, with its checks
  patterns/       one file per proven company email pattern
  log/            every event with its time, for `timing`
  results.*       the table, rendered from the files above

Several researchers may record at the same time, so every record is its own file and
only one command (`next`) ever rewrites run.json and pool.json.
"""
import json
import os
import re
from pathlib import Path

from .core import Refused, command, home, now_iso, quoted, read_json, today, version, write_json


def slug(text, limit=60):
    return re.sub(r"[^a-z0-9]+", "-", str(text).casefold()).strip("-")[:limit] or "x"


class Run:
    def __init__(self, folder):
        self.folder = Path(folder)
        if not (self.folder / "run.json").exists():
            raise Refused(f"There is no run in {self.folder}.", "Start one with: " + command("start"))
        self._pool = None
        self._cache = {}

    @classmethod
    def create(cls, prefill=None):
        runs = home() / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        day = today().isoformat()
        for number in range(1, 1000):
            folder = runs / f"{day}-{number:02d}"
            try:
                folder.mkdir()
                break
            except FileExistsError:
                continue
        write_json(folder / "run.json", {
            "plugin_version": version(), "id": folder.name, "created": now_iso(), "status": "form",
            "requested": None, "round": 0, "rounds": [], "sent": {}, "finished": None})
        if prefill:
            write_json(folder / "prefill.json", prefill)
        run = cls(folder)
        run.log("started")
        return run

    @classmethod
    def latest(cls):
        runs = home() / "runs"
        folders = sorted((p for p in runs.glob("*") if (p / "run.json").exists()), key=lambda p: p.name) if runs.exists() else []
        if not folders:
            raise Refused("There is no run yet.", "Start one with: " + command("start"))
        return cls(folders[-1])

    # --- state -------------------------------------------------------------
    @property
    def state(self):
        return read_json(self.folder / "run.json")

    def save(self, state):
        write_json(self.folder / "run.json", state)

    def log(self, event, **data):
        """Append one event. Several researchers log at once, so each process writes its own
        file: two processes appending to one file can tear each other's lines on Windows."""
        line = json.dumps({"at": now_iso(), "event": event, **data}, ensure_ascii=False)
        folder = self.folder / "log"
        folder.mkdir(exist_ok=True)
        with open(folder / f"{os.getpid()}.jsonl", "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def events(self):
        """Every logged event in time order."""
        events = []
        for path in (self.folder / "log").glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
        return sorted(events, key=lambda event: event["at"])

    @property
    def brief(self):
        path = self.folder / "brief.json"
        return read_json(path) if path.exists() else None

    @property
    def pool(self):
        if self._pool is None:
            path = self.folder / "pool.json"
            self._pool = read_json(path) if path.exists() else []
        return self._pool

    def save_pool(self, pool):
        write_json(self.folder / "pool.json", pool)
        self._pool = pool

    def company(self, number):
        try:
            number = int(number)
        except (TypeError, ValueError):
            number = 0
        if not 1 <= number <= len(self.pool):
            raise Refused(f"There is no company number {number!r} in this run.",
                          f"Company numbers run from 1 to {len(self.pool)} and are printed in the research brief.")
        return number, self.pool[number - 1]

    # --- records -----------------------------------------------------------
    def _records(self, kind):
        """The records of one kind. Read once per command; this command's own writes keep it current."""
        if kind in self._cache:
            return self._cache[kind]
        folder = self.folder / kind
        if not folder.exists():
            return []
        records = []
        for path in sorted(folder.glob("*.json")):
            try:
                records.append(read_json(path))
            except (ValueError, OSError):
                continue  # a file being written right now; it is read on the next call
        self._cache[kind] = records
        return records

    def contacts(self):
        return self._records("contacts")

    def misses(self):
        return self._records("misses")

    def found_companies(self):
        return self._records("companies")

    def patterns(self):
        return self._records("patterns")

    def put(self, kind, name, record):
        path = self.folder / kind / (slug(name, 90) + ".json")
        same = path.exists() and {k: v for k, v in read_json(path).items() if k != "recorded_at"} == {k: v for k, v in record.items() if k != "recorded_at"}
        if not same:
            write_json(path, record)
            self._cache.pop(kind, None)
        return not same

    def remove(self, kind, name):
        path = self.folder / kind / (slug(name, 90) + ".json")
        if path.exists():
            path.unlink()
            self._cache.pop(kind, None)

    # --- commands printed for the assistant ---------------------------------
    def cmd(self, verb, *rest):
        return command(verb, "--run", quoted(self.folder), *rest)
