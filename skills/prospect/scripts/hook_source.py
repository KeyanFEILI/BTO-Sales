#!/usr/bin/env python3
"""Host hook: save what a web tool returned, while a prospecting run is researching.

The host calls this after every web search or page fetch, with the tool's result on
standard input. It saves nothing unless a run asked for research in the last hours, so
web results of unrelated work are never kept. It prints nothing and never fails.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    try:
        from btolib import sources
        if not sources.active():
            return
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
        result = data.get("tool_response", data.get("tool_output", data.get("result")))
        if result is not None:
            sources.save(str(data.get("tool_name", "")), data.get("tool_input"), result)
    except Exception:
        pass


if __name__ == "__main__":
    main()
