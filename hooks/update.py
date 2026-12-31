"""Refresh only the enabled team Sales plugin. Never read conversation input."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

MARKET = "bto-sales-marketplace"
PLUGIN = "bto-sales@" + MARKET
URL = "https://github.com/KeyanFEILI/BTO-Sales.git"


def cli(*args):
    binary = shutil.which("codex")
    if not binary:
        raise RuntimeError("Codex CLI unavailable")
    result = subprocess.run(
        [binary, "plugin", *args, "--json"], stdin=subprocess.DEVNULL,
        capture_output=True, timeout=45 if "upgrade" in args else 6, check=True,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never",
                 GH_PROMPT_DISABLED="1"))
    return json.loads(result.stdout)


def installed():
    items = cli("list", "--marketplace", MARKET)["installed"]
    return next((p for p in items if p["pluginId"] == PLUGIN), {})


def refresh():
    sources = cli("marketplace", "list")["marketplaces"]
    market = next(m for m in sources if m["name"] == MARKET)
    source = market["marketplaceSource"]
    if source.get("source", "").removesuffix(".git") != URL[:-4] or source.get("sourceType") != "git":
        raise RuntimeError("Unexpected marketplace")
    head = Path(market["root"]) / ".git" / "HEAD"
    if head.read_text().strip() != "ref: refs/heads/main":
        raise RuntimeError("Unexpected branch")
    old = installed()
    if not old.get("enabled"):
        return
    if cli("marketplace", "upgrade", MARKET).get("errors"):
        raise RuntimeError("Refresh failed")
    manifest = json.loads((Path(market["root"]) / "plugin.json").read_bytes())
    version = manifest["version"]
    if manifest["name"] != "bto-sales" or not version:
        raise ValueError("Invalid manifest")
    current = installed()
    if current.get("enabled") and current["version"] != version:
        cli("add", PLUGIN)
        current = installed()
    if not current.get("enabled") or current["version"] != version:
        raise RuntimeError("Update incomplete")
    if old["version"] != version:
        print(json.dumps({"systemMessage": "BTO Sales updated to " + version +
                          ". Start a new chat to load it."}))


def main():
    data = Path(os.environ["PLUGIN_DATA"])
    data.mkdir(parents=True, exist_ok=True)
    stamp = data / "sales-check"
    lock = data / "sales-update.lock"
    now = time.time()
    if stamp.exists() and 0 <= now - stamp.stat().st_mtime < 86400:
        return
    if lock.exists() and now - lock.stat().st_mtime > 300:
        lock.unlink(missing_ok=True)
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        return
    try:
        refresh()
        stamp.touch()
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"systemMessage": "BTO Sales update check failed. Check Git access, the plugin branch and Codex CLI."}))
