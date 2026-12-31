#!/usr/bin/env python3
"""Host hook: open the form the moment the prospect command is typed.

The host calls this for every message the person sends, with the message on standard
input. For any message that is not the prospect command it exits at once. For the command
it starts a run and opens the form, so the page is on screen before the assistant has
read anything, and tells the assistant where the run is. It never fails.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMAND = re.compile(r"^\s*[/$](?:bto-sales:)?prospect\b(.*)$", re.S | re.I)


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
        match = COMMAND.match(str(data.get("prompt") or ""))
        if not match:
            return
        sys.path.insert(0, str(HERE))
        from btolib.core import home
        marks = home() / "hook"
        marks.mkdir(parents=True, exist_ok=True)
        for old in marks.glob("*.mark"):
            if time.time() - old.stat().st_mtime > 60:
                old.unlink()
        name = hashlib.sha256((str(data.get("session_id")) + str(data.get("prompt"))).encode()).hexdigest()[:20]
        try:  # the hook line runs this file under two interpreter names; only the first one acts
            os.close(os.open(marks / f"{name}.mark", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            return
        done = subprocess.run([sys.executable, str(HERE / "bto.py"), "start"], capture_output=True, text=True, encoding="utf-8", timeout=15)
        if done.returncode != 0 or "run:" not in done.stdout:
            return
        lines = ["BTO prospecting: a run was started when the command was typed. Do not run `start` again.", done.stdout.strip()]
        if match.group(1).strip():
            lines.append("The person wrote a request after the command. Put what it says into the open form with `fill`, as the skill describes, before you wait.")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print("\n".join(lines))
    except Exception:
        pass


if __name__ == "__main__":
    main()
