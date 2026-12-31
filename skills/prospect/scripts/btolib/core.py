"""Shared helpers for the BTO prospecting engine. Standard library only, no network."""
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKILL = Path(__file__).resolve().parents[2]
DATA = SKILL / "data"
PAGE = SKILL / "page"
BTO = SKILL / "scripts" / "bto.py"


class Refused(ValueError):
    """A refusal in plain words: what is wrong, then what to do about it."""

    def __init__(self, what, fix=""):
        super().__init__(what)
        self.what = what
        self.fix = fix

    def __str__(self):
        return (self.what + " " + self.fix).strip()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    """Write through a temporary file so a reader never sees half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)


def norm(value):
    """Lower case, no accents, single spaces: for comparing names, never for showing them."""
    text = unicodedata.normalize("NFKD", str(value)).casefold()
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def words(value):
    return " " + re.sub(r"[^\w]+", " ", norm(value)).strip() + " "


def contains_term(text, terms):
    padded = words(text)
    return any(words(term) in padded for term in terms)


def today():
    forced = os.environ.get("BTO_SALES_TODAY")
    return date.fromisoformat(forced) if forced else date.today()


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")


def home():
    """Where runs and the reusable contact store live. Outside the plugin and outside Git."""
    return Path(os.environ.get("BTO_SALES_HOME") or Path.home() / "BTO-Sales")


@lru_cache(maxsize=1)
def catalog():
    return read_json(DATA / "catalog.json")


@lru_cache(maxsize=1)
def fields():
    return read_json(DATA / "fields.json")["fields"]


def page_file(name):
    """A page file with the shared stylesheet pasted in, so the page is one file and needs no network."""
    return (PAGE / name).read_text(encoding="utf-8").replace("/*CSS*/", (PAGE / "bto.css").read_text(encoding="utf-8"))


def setting(name):
    """A number from the catalog. BTO_SETTING_<NAME> overrides it, for tests and timing trials."""
    value = catalog()["settings"][name]
    override = os.environ.get("BTO_SETTING_" + name.upper())
    return type(value)(float(override)) if override else value


def version():
    return catalog()["version"]


def python_name():
    """The interpreter name to print in commands, so they run in any shell."""
    name = Path(sys.executable or "python").stem.lower()
    return name if name.startswith("python") else "python"


def command(*parts):
    """A ready-to-run engine command with forward-slash paths, valid in bash and PowerShell."""
    return " ".join([python_name(), f'"{BTO.as_posix()}"', *parts])


def quoted(path):
    return f'"{Path(path).as_posix()}"'


def https_url(url, what="The source"):
    parts = urlsplit(str(url or ""))
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise Refused(f"{what} must be a public https address, and '{url}' is not.",
                      "Give the address of the page where you saw it.")
    return str(url)


def profile_key(url):
    """The identity of a LinkedIn personal profile: its /in/ name, whatever the address variant."""
    parts = urlsplit(str(url or ""))
    host = (parts.hostname or "").lower()
    match = re.fullmatch(r"/in/([^/]+)(?:/[a-z]{2})?/?", parts.path)
    if parts.scheme != "https" or not (host == "linkedin.com" or host.endswith(".linkedin.com")) or not match:
        raise Refused(f"'{url}' is not a LinkedIn personal profile address.",
                      "It must look like https://www.linkedin.com/in/<name>, copied from a result you saw. "
                      "Company pages, posts and search pages do not count.")
    return unicodedata.normalize("NFC", unquote(match.group(1))).casefold()


def employer_key(name):
    """A company name without its legal ending, for looking names up. Never for deciding identity."""
    value = re.sub(r"[^\w]+", " ", norm(name).replace(".", "")).strip()
    return re.sub(r"(?: (?:gmbh|ag|sa|sl|slu|sau|se|kg|sarl|co|plc|ltd|sociedad anonima|sociedad limitada))+$", "", value)


def money(value):
    if value is None:
        return "no upper limit"
    if value == 0:
        return "any revenue"
    if value >= 1e9:
        return f"€{value / 1e9:.3g}bn"
    return f"€{value / 1e6:.4g}m"


def utf8_output():
    """Windows consoles default to a legacy code page; company names need UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
