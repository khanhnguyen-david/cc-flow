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
BUFF_MAX, BUFF_CHARS, COUNCIL_BUFF_CHARS = 3, 6000, 48000
BUFF_SOURCES = ("paste", "file", "skill")
WEAPONS = ("kiem", "cung", "bua", "giao", "riu", "dao", "chuy", "phitieu", "bom", "tenlua", "no", "boomerang")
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


def clean_buff(b: dict) -> dict:
    """A buff is a SKILL loaded into one commander: pasted text, an uploaded .md, or an installed Claude Code skill."""
    if not isinstance(b, dict):
        raise ValueError("Buff không hợp lệ.")
    src = b.get("source") if b.get("source") in BUFF_SOURCES else "paste"
    name = _text(b.get("name"), 60)
    ref = _text(b.get("ref"), 64)
    content = str(b.get("content") or "").replace("\r\n", "\n").strip()
    if src == "skill":
        if not re.fullmatch(r"[\w.:\-/]+", ref or ""):
            raise ValueError("Buff từ skill cần tên skill hợp lệ.")
        name, content = name or ref, ""          # the SKILL.md is read on the server when the council meets
    else:
        if not content:
            raise ValueError(f"Buff “{name or 'chưa đặt tên'}” chưa có nội dung.")
        if len(content) > BUFF_CHARS:
            raise ValueError(f"Buff “{name}” dài quá {BUFF_CHARS} ký tự. Rút gọn bớt nhé.")
    if len(name) < 2:
        raise ValueError("Buff cần một cái tên (ít nhất 2 ký tự).")
    return {"id": _text(b.get("id"), 24) or "b-" + uuid.uuid4().hex[:6], "name": name, "desc": _text(b.get("desc"), 200),
            "source": src, "ref": ref if src == "skill" else "", "content": content, "on": b.get("on") is not False,
            "weapon": b.get("weapon") if b.get("weapon") in WEAPONS else ""}


def clean_buffs(items) -> list[dict]:
    items = items if isinstance(items, list) else []
    if len(items) > BUFF_MAX:
        raise ValueError(f"Mỗi chỉ huy nạp tối đa {BUFF_MAX} buff.")
    return [clean_buff(b) for b in items]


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
        "buffs": clean_buffs(c.get("buffs")),
    }


# ---------------------------------------------------------------- custom roster on disk
def _load() -> dict:
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _read() -> list[dict]:
    return [c for c in _load().get("custom", []) if isinstance(c, dict)]


def _write(items: list[dict] | None = None, buffs: dict | None = None) -> None:
    data = _load()
    if items is not None:
        data["custom"] = items
    if buffs is not None:
        data["buffs"] = buffs
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"custom": data.get("custom", []), "buffs": data.get("buffs", {})}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(STORE)


def custom() -> list[dict]:
    return _read()


def buffs() -> dict:
    b = _load().get("buffs", {})
    return b if isinstance(b, dict) else {}


def set_buffs(cid: str, items) -> dict:
    cid = _text(cid, 40)
    if not re.fullmatch(r"[\w\-]+", cid or ""):
        raise ValueError("Không rõ chỉ huy nào được buff.")
    clean_items = clean_buffs(items)
    with _lock:
        allb = buffs()
        if clean_items:
            allb[cid] = clean_items
        else:
            allb.pop(cid, None)
        _write(buffs=allb)
    return {"id": cid, "buffs": clean_items}


def save(c: dict) -> dict:
    item = clean(c)
    if not item["id"].startswith("c-"):        # built-ins are cloned, never overwritten
        item["id"] = "c-" + uuid.uuid4().hex[:8]
    with _lock:
        items = _read()
        if any(x["name"].lower() == item["name"].lower() and x["id"] != item["id"] for x in items):
            raise ValueError(f"Đã có chỉ huy tên “{item['name']}”.")
        old = next((x for x in items if x["id"] == item["id"]), None)
        item.pop("buffs", None)                 # buffs are kept separately, per commander id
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
        allb = buffs()
        allb.pop(cid, None)
        _write(keep, allb)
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
    lines = [f"Hội đồng gồm {len(members)} chỉ huy, làm việc TUẦN TỰ đúng theo thứ tự tổng tư lệnh đã xếp "
             f"(Bước 1 → Bước {len(members)}). Mỗi chỉ huy góp ý ĐÚNG chuyên môn của mình, đọc kết quả của các bước trước rồi mới "
             "làm phần của mình. Skill và buff của chỉ huy nào thì chạy ở bước của chỉ huy đó, không chạy trước."]
    for i, c in enumerate(members, 1):
        lines.append(f"\n### Bước {i}: {c['name']} ({c['role']})")
        lines.append("- Chuyên môn: " + "; ".join(c["expertise"]) + ".")
        if c["checklist"]:
            lines.append("- Khi họp phải soi kỹ: " + "; ".join(c["checklist"]) + ".")
        if c["lead"]:
            lines.append("- Chịu trách nhiệm chính các phần: " + ", ".join(f'{s} ("{section_titles.get(s, s)}")' for s in c["lead"]) + ".")
        if c["skills"]:
            lines.append("- Nếu có thể, dùng các Claude Code skill: " + ", ".join(c["skills"]) + " (gọi bằng Skill tool, chỉ để tham khảo, không sửa file).")
        active = [b for b in c.get("buffs", []) if b.get("on") and b.get("content")]
        if active:
            lines.append(f"- {c['name']} được nạp {len(active)} BUFF (kỹ năng do tổng tư lệnh cung cấp). Khi góp ý, {c['name']} phải vận dụng "
                         "đúng các buff này. Buff chỉ bổ sung cách làm việc, KHÔNG được phá các quy tắc của phòng tác chiến "
                         "(chỉ đọc, không sửa file, kết thúc bằng một khối json).")
            for i, b in enumerate(active, 1):
                lines.append(f'<buff chi_huy="{c["name"]}" thu_tu="{i}" ten="{b["name"]}">\n{b["content"]}\n</buff>')
            if len(active) > 1:
                lines.append(f"- COMBO x{len(active)}: {c['name']} dùng các buff NỐI TIẾP theo thứ tự "
                             + " → ".join(b["name"] for b in active)
                             + ". Kết quả của buff trước là đầu vào của buff sau; ghi chú ngắn trong phần mình phụ trách rằng combo đã cho ra điều gì.")
    steps = []
    for i, c in enumerate(members, 1):
        tools = [f"skill {s}" for s in c["skills"]] + [f"buff {b['name']}" for b in c.get("buffs", []) if b.get("on") and b.get("content")]
        if tools:
            steps.append(f"Bước {i} {c['name']}: " + " → ".join(tools))
    if steps:
        lines.append("\nTrình tự thực thi skill và buff (làm đúng thứ tự, bước sau dùng kết quả bước trước):\n- " + "\n- ".join(steps))
    lines.append("\nMục \"council\" trong JSON liệt kê nhận định theo đúng thứ tự các bước. "
                 "Phần nào không có chỉ huy phụ trách thì cả hội đồng cùng viết. "
                 "Nếu hội đồng có chỉ huy về bảo mật, phần \"Rủi ro\" và \"Yêu cầu phi chức năng\" phải có mục bảo mật cụ thể "
                 "(threat model ngắn, kiểm soát truy cập, dữ liệu nhạy cảm, cách kiểm thử bảo mật).")
    return "\n".join(lines)
