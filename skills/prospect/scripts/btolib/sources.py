"""What the assistant's web tools actually returned, saved as it arrives.

On hosts with hooks, every web search and page fetch is written here by the host, not by
the assistant. A recorded LinkedIn address is then compared with these files: an address
that appears in none of them was not seen, and is refused.

On hosts without hooks nothing is saved, the comparison cannot be made, and every address
is marked as not machine-checked in the results.
"""
import hashlib
import json
import time
from datetime import datetime
from urllib.parse import unquote

from .core import home, now_iso

KEEP_DAYS = 2


def folder():
    return home() / "sources"


def activate(hours=6):
    """Say that a run is researching now, so the host's hook saves web results for a while."""
    try:
        folder().mkdir(parents=True, exist_ok=True)
        (folder() / ".active").write_text(str(time.time() + hours * 3600), encoding="utf-8")
    except OSError:
        pass


def active():
    try:
        return float((folder() / ".active").read_text(encoding="utf-8")) > time.time()
    except (OSError, ValueError):
        return False


def save(tool, request, response):
    """Save one tool result. Called by the host's hook. Never raises."""
    try:
        body = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        if "linkedin.com" not in body.lower() and "http" not in body.lower():
            return None
        name = hashlib.sha256(body.encode("utf-8", "replace")).hexdigest()[:16] + ".json"
        target = folder()
        target.mkdir(parents=True, exist_ok=True)
        path = target / name
        if not path.exists():
            path.write_text(json.dumps({"saved_at": now_iso(), "tool": tool, "request": request, "text": body},
                                       ensure_ascii=False), encoding="utf-8")
        return path
    except Exception:
        return None


def _recent():
    target = folder()
    if not target.exists():
        return []
    limit = time.time() - KEEP_DAYS * 86400
    files = []
    for path in target.glob("*.json"):
        try:
            if path.stat().st_mtime >= limit:
                files.append(path)
            else:
                path.unlink()
        except OSError:
            continue
    return files


def observed(profile, since=None):
    """True when the profile's /in/ name is in a saved result. False when the host has been
    saving results during this run and none has it. None when nothing was saved since the
    run began: then the host is not saving results and nothing can be said."""
    files = _recent()
    if since:
        began = datetime.fromisoformat(since).timestamp() - 60
        if not any(path.stat().st_mtime >= began for path in files):
            return None
    if not files:
        return None
    needle = "linkedin.com/in/" + profile.casefold()
    for path in files:
        try:
            body = unquote(path.read_text(encoding="utf-8")).casefold()
        except OSError:
            continue
        position = body.find(needle)
        while position != -1:
            after = body[position + len(needle):position + len(needle) + 1]
            if not (after.isalnum() or after in "-_%"):
                return True
            position = body.find(needle, position + 1)
    return False


def count():
    return len(_recent())
