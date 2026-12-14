"""Commanders (Chỉ huy) for the war room.

The built-in roster lives in the UI (so the demo works without a server). The server only
stores the commanders YOU recruit, in data/commanders.json, and turns whichever members sit
on a council into the meeting brief (see brief()).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

STORE = Path(os.environ.get("CCFLOW_COMMANDERS_FILE", Path(__file__).parent / "data" / "commanders.json"))
SECTION_IDS = ("goal", "users", "scope", "stories", "functional", "nonfunctional", "tech", "acceptance", "risks", "plan")
AVATARS = ("qs", "tk", "ts", "hs", "md", "bd", "cb", "qy", "pk", "dd", "tb", "qp", "hc")
UNITS = ("san-pham", "ky-thuat", "chat-luong", "ha-tang", "bao-mat", "du-lieu")
COLORS = ("prompt", "mcp", "agent", "skill", "tool", "warn", "ok", "err")
MAX_CUSTOM = 40
MIN_COUNCIL, MAX_COUNCIL = 2, 6
_lock = threading.Lock()


def _text(v, n: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _list(v, n_items: int, n_chars: int) -> list[str]:
    if isinstance(v, str):
        v = v.split("\n")
    out = []
    for x in v if isinstance(v, list) else []:
        t = _text(x, n_chars).lstrip("-•* ").strip()
        if t and t not in out:
            out.append(t)
    return out[:n_items]


def clean(c: dict) -> dict:
    """Whitelist and trim a commander coming from the UI."""
    if not isinstance(c, dict):
        raise ValueError("Chỉ huy không hợp lệ.")
    name = _text(c.get("name"), 40)
    role = _text(c.get("role"), 60)
    if len(name) < 2:
        raise ValueError("Chỉ huy cần một mật danh (ít nhất 2 ký tự).")
    if len(role) < 2:
        raise ValueError(f"“{name}” cần một vai trò trong ngành IT, ví dụ Business Analyst.")
    expertise = _list(c.get("expertise"), 12, 80)
    if not expertise:
        raise ValueError(f"“{name}” cần ít nhất một chuyên môn.")
    skills = [s for s in _list(c.get("skills"), 6, 64) if re.fullmatch(r"[\w.:\-/]+", s)]
    return {
        "id": _text(c.get("id"), 40) or "c-" + uuid.uuid4().hex[:8],
        "name": name,
        "role": role,
        "unit": c.get("unit") if c.get("unit") in UNITS else "ky-thuat",
        "avatar": c.get("avatar") if c.get("avatar") in AVATARS else "tk",
        "color": c.get("color") if c.get("color") in COLORS else "tool",
        "motto": _text(c.get("motto"), 120),
        "expertise": expertise,
        "checklist": _list(c.get("checklist"), 10, 160),
        "lead": [s for s in (c.get("lead") or []) if s in SECTION_IDS][:10],
        "skills": skills,
        "lines": _list(c.get("lines"), 6, 90),
    }


# ---------------------------------------------------------------- custom roster on disk
def _read() -> list[dict]:
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return [c for c in data.get("custom", []) if isinstance(c, dict)]
    except (OSError, json.JSONDecodeError, AttributeError):
        return []


def _write(items: list[dict]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"custom": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STORE)


def custom() -> list[dict]:
    return _read()


def save(c: dict) -> dict:
    item = clean(c)
    if not item["id"].startswith("c-"):        # built-ins are cloned, never overwritten
        item["id"] = "c-" + uuid.uuid4().hex[:8]
    with _lock:
        items = _read()
        if any(x["name"].lower() == item["name"].lower() and x["id"] != item["id"] for x in items):
            raise ValueError(f"Đã có chỉ huy tên “{item['name']}”.")
        old = next((x for x in items if x["id"] == item["id"]), None)
        item["updated"] = time.time()
        if old:
            item["created"] = old.get("created", item["updated"])
            items = [item if x["id"] == item["id"] else x for x in items]
        else:
            if len(items) >= MAX_CUSTOM:
                raise ValueError(f"Doanh trại đã đủ {MAX_CUSTOM} chỉ huy tự tạo.")
            item["created"] = item["updated"]
            items.append(item)
        _write(items)
    return item


def delete(cid: str) -> dict:
    with _lock:
        items = _read()
        keep = [x for x in items if x.get("id") != cid]
        if len(keep) == len(items):
            raise ValueError("Không tìm thấy chỉ huy này.")
        _write(keep)
    return {"ok": True, "id": cid}


# ---------------------------------------------------------------- meeting brief
def council(members) -> list[dict]:
    if not isinstance(members, list):
        members = []
    out, seen = [], set()
    for m in members[:MAX_COUNCIL]:
        c = clean(m)
        if c["name"].lower() in seen:
            continue
        seen.add(c["name"].lower())
        out.append(c)
    if len(out) < MIN_COUNCIL:
        raise ValueError(f"Hội đồng cần ít nhất {MIN_COUNCIL} chỉ huy.")
    return out


def brief(members: list[dict], section_titles: dict[str, str]) -> str:
    """The roster part of the council system prompt."""
    lines = [f"Hội đồng gồm {len(members)} chỉ huy. Mỗi người góp ý ĐÚNG theo chuyên môn của mình:"]
    for c in members:
        lines.append(f"\n### {c['name']} ({c['role']})")
        lines.append("- Chuyên môn: " + "; ".join(c["expertise"]) + ".")
        if c["checklist"]:
            lines.append("- Khi họp phải soi kỹ: " + "; ".join(c["checklist"]) + ".")
        if c["lead"]:
            lines.append("- Chịu trách nhiệm chính các phần: " + ", ".join(f'{s} ("{section_titles.get(s, s)}")' for s in c["lead"]) + ".")
        if c["skills"]:
            lines.append("- Nếu có thể, dùng các Claude Code skill: " + ", ".join(c["skills"]) + " (gọi bằng Skill tool, chỉ để tham khảo, không sửa file).")
    lines.append("\nPhần nào không có chỉ huy phụ trách thì cả hội đồng cùng viết. "
                 "Nếu hội đồng có chỉ huy về bảo mật, phần \"Rủi ro\" và \"Yêu cầu phi chức năng\" phải có mục bảo mật cụ thể "
                 "(threat model ngắn, kiểm soát truy cập, dữ liệu nhạy cảm, cách kiểm thử bảo mật).")
    return "\n".join(lines)
