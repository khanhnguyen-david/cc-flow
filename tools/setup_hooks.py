#!/usr/bin/env python3
"""Connect Claude Code to cc/flow without editing JSON by hand.

Adds cc/flow's HTTP hooks (and, if you have none, the status line) to a
Claude Code settings file. Your existing hooks and settings are kept, a
backup is written first, and running it twice changes nothing.

    python3 tools/setup_hooks.py                    # every project: ~/.claude/settings.json
    python3 tools/setup_hooks.py --project .        # one project:   ./.claude/settings.json
    python3 tools/setup_hooks.py --dry-run          # show what would change, write nothing
    python3 tools/setup_hooks.py --remove           # take cc/flow back out

Options: --port N (default $CCFLOW_PORT or 7777), --no-statusline,
--force-statusline (replace a status line you already have).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUSLINE = ROOT / "statusline.py"
# events cc/flow listens to; tool events need a matcher
EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
          "SubagentStart", "SubagentStop", "Stop", "SessionEnd"]
TOOL_EVENTS = {"PreToolUse", "PostToolUse", "PostToolUseFailure"}


def is_ours(hook: dict) -> bool:
    url = str(hook.get("url", ""))
    return hook.get("type") == "http" and url.startswith(("http://127.0.0.1:", "http://localhost:")) and url.endswith("/hook")


def is_our_statusline(sl) -> bool:
    cmd = str(sl.get("command", "")) if isinstance(sl, dict) else ""
    return "statusline.py" in cmd and (str(STATUSLINE) in cmd or "cc-flow" in cmd or "ccflow" in cmd)


def add(settings: dict, url: str) -> list[str]:
    hooks = settings.setdefault("hooks", {})
    changed = []
    for ev in EVENTS:
        groups = hooks.setdefault(ev, [])
        if any(is_ours(h) and h.get("url") == url for g in groups for h in g.get("hooks", [])):
            continue
        # an older cc/flow hook on another port: point it at the new url instead of adding a second one
        old = [h for g in groups for h in g.get("hooks", []) if is_ours(h)]
        if old:
            for h in old:
                h["url"] = url
        else:
            group = {"hooks": [{"type": "http", "url": url, "timeout": 2}]}
            if ev in TOOL_EVENTS:
                group = {"matcher": "*", **group}
            groups.append(group)
        changed.append(ev)
    return changed


def remove(settings: dict) -> list[str]:
    hooks = settings.get("hooks") or {}
    changed = []
    for ev in list(hooks):
        groups = hooks[ev]
        if not isinstance(groups, list):
            continue
        keep = []
        for g in groups:
            hs = [h for h in g.get("hooks", []) if not is_ours(h)]
            if len(hs) != len(g.get("hooks", [])):
                changed.append(ev)
            if hs:
                keep.append({**g, "hooks": hs})
        if keep:
            hooks[ev] = keep
        else:
            del hooks[ev]
    if "hooks" in settings and not settings["hooks"]:
        del settings["hooks"]
    return sorted(set(changed))


def main() -> int:
    ap = argparse.ArgumentParser(description="Kết nối Claude Code với cc/flow (thêm hooks + status line).")
    ap.add_argument("--project", metavar="DIR", help="ghi vào DIR/.claude/settings.json thay vì ~/.claude/settings.json")
    ap.add_argument("--port", type=int, default=int(os.environ.get("CCFLOW_PORT", "7777")))
    ap.add_argument("--remove", action="store_true", help="gỡ hooks và status line của cc/flow")
    ap.add_argument("--no-statusline", action="store_true", help="không đụng tới status line")
    ap.add_argument("--force-statusline", action="store_true", help="thay status line bạn đang có bằng của cc/flow")
    ap.add_argument("--dry-run", action="store_true", help="chỉ in ra kết quả, không ghi file")
    a = ap.parse_args()

    if a.project:
        target = Path(a.project).expanduser().resolve() / ".claude" / "settings.json"
    else:
        target = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")).expanduser() / "settings.json"

    settings: dict = {}
    if target.exists():
        try:
            settings = json.loads(target.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError as e:
            print(f"✗ {target} không phải JSON hợp lệ ({e}). Sửa file đó trước, cc/flow không ghi gì cả.")
            return 1
        if not isinstance(settings, dict):
            print(f"✗ {target} không chứa một object JSON. Không ghi gì cả.")
            return 1

    url = f"http://127.0.0.1:{a.port}/hook"
    prev_sl = target.parent / "ccflow-prev-statusline.json"   # your own status line, kept for --remove
    notes = []
    if a.remove:
        changed = remove(settings)
        if not a.no_statusline and is_our_statusline(settings.get("statusLine")):
            del settings["statusLine"]
            if prev_sl.exists():
                try:
                    settings["statusLine"] = json.loads(prev_sl.read_text(encoding="utf-8"))
                    notes.append("Đã trả lại status line cũ của bạn.")
                except (OSError, json.JSONDecodeError):
                    pass
            changed.append("statusLine")
        summary = f"Gỡ cc/flow khỏi: {', '.join(changed)}" if changed else "Không có gì của cc/flow để gỡ."
    else:
        changed = add(settings, url)
        if not a.no_statusline:
            sl = settings.get("statusLine")
            cmd = f'"{sys.executable}" "{STATUSLINE}"' + ("" if a.port == 7777 else f" --url http://127.0.0.1:{a.port}")
            ours = {"type": "command", "command": cmd}
            if not sl or a.force_statusline or is_our_statusline(sl):
                if sl and not is_our_statusline(sl) and not a.dry_run:
                    prev_sl.parent.mkdir(parents=True, exist_ok=True)
                    prev_sl.write_text(json.dumps(sl, indent=2, ensure_ascii=False), encoding="utf-8")
                    notes.append(f"Status line cũ được cất ở {prev_sl}, --remove sẽ trả lại.")
                if sl != ours:
                    settings["statusLine"] = ours
                    changed.append("statusLine")
            else:
                notes.append("Bạn đã có status line riêng nên cc/flow giữ nguyên nó. Quota (Mana/Nhớt) sẽ trống "
                             "cho tới khi chạy lại với --force-statusline, hoặc tự gọi statusline.py trong script của bạn.")
        summary = (f"Thêm hooks cc/flow ({url}) cho: {', '.join(changed)}" if changed
                   else "Đã kết nối từ trước, không cần đổi gì.")

    print(("[dry-run] " if a.dry_run else "") + summary)
    for n in notes:
        print("• " + n)
    if not changed or a.dry_run:
        if a.dry_run and changed:
            print(json.dumps(settings, indent=2, ensure_ascii=False))
        return 0

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        stamp, n = time.strftime("%Y%m%d-%H%M%S"), 0
        backup = target.with_name(f"settings.json.bak-{stamp}")
        while backup.exists():
            n += 1
            backup = target.with_name(f"settings.json.bak-{stamp}-{n}")
        shutil.copy2(target, backup)
        print(f"• Đã sao lưu file cũ: {backup}")
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(target)
    print(f"✓ Đã ghi {target}")
    if a.remove and prev_sl.exists() and "statusLine" in changed:
        prev_sl.unlink()
    if not a.remove:
        print("→ Mở một session Claude Code MỚI (session đang mở không nhận hooks mới).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
