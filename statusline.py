#!/usr/bin/env python3
"""Claude Code status line for cc/flow.

Claude Code pipes session JSON (model, context window, cost, rate_limits…) into this
script on every update. We forward the usage part to the cc/flow server and print a
compact status line. Never blocks Claude Code: the POST has a 0.4s timeout and any
error is ignored.

settings.json:
  "statusLine": { "type": "command", "command": "python3 /ABS/PATH/cc-flow/statusline.py" }
"""
import json
import os
import sys
import urllib.request

_arg = sys.argv[sys.argv.index("--url") + 1] if "--url" in sys.argv[:-1] else None   # set by tools/setup_hooks.py --port
URL = (_arg or os.environ.get("CCFLOW_URL", "http://127.0.0.1:7777")).rstrip("/") + "/usage"
TOKEN = os.environ.get("CCFLOW_TOKEN", "")


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}

    rl = data.get("rate_limits") or {}
    cw = data.get("context_window") or {}
    payload = {
        "session_id": data.get("session_id"),
        "model": (data.get("model") or {}).get("display_name"),
        "version": data.get("version"),
        "rate_limits": rl,
        "workspace": {
            "project_dir": (data.get("workspace") or {}).get("project_dir"),
            "current_dir": (data.get("workspace") or {}).get("current_dir") or data.get("cwd"),
            "git_worktree": (data.get("workspace") or {}).get("git_worktree"),
            "repo": (data.get("workspace") or {}).get("repo"),
        },
        "context": {"used_percentage": cw.get("used_percentage"), "size": cw.get("context_window_size")},
        "cost_usd": (data.get("cost") or {}).get("total_cost_usd"),
    }
    try:
        headers = {"Content-Type": "application/json"}
        if TOKEN:
            headers["Authorization"] = f"Bearer {TOKEN}"
        req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers=headers)
        urllib.request.urlopen(req, timeout=0.4).read()
    except Exception:
        pass

    # ----- the line Claude Code shows -----
    parts = [payload["model"] or "Claude"]
    if cw.get("used_percentage") is not None:
        parts.append(f"ctx {round(cw['used_percentage'])}%")
    # The reported number matches what is LEFT (checked against /usage); set CCFLOW_RAW_IS_USED=1 to flip.
    raw_is_used = os.environ.get("CCFLOW_RAW_IS_USED") == "1"
    for key, label in (("five_hour", "mana"), ("seven_day", "nhớt")):
        pct = (rl.get(key) or {}).get("used_percentage")
        if pct is not None:
            left = 100 - pct if raw_is_used else pct
            parts.append(f"{label} còn {round(left)}%")
    print(" · ".join(parts))


if __name__ == "__main__":
    main()
