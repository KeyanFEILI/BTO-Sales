#!/usr/bin/env python3
"""Build a portable upload ZIP, excluding tests, local runs and the ZIP itself."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def build(output):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from forms import build_assets
    build_assets()
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    files = [ROOT / "SKILL.md", ROOT / "README.md"]
    for folder in ["assets", "data", "references", "scripts"]:
        files.extend(p for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in [".pyc", ".zip"])
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path in sorted(files):
            if path.resolve() != output:
                archive.write(path, str(Path(ROOT.name) / path.relative_to(ROOT)).replace("\\", "/"))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    print(build(parser.parse_args().output))
