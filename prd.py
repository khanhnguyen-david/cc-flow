"""Phòng tác chiến: turn an idea into a reviewed PRD ("Phương án tác chiến") before Claude Code builds it.

Flow
  1. create()  - the council meets: a read-only `claude -p --permission-mode dontAsk` run in the project
                 folder surveys the codebase and answers with one ```json block (schema below).
  2. review    - the user edits, approves, or asks the council to rework a single section (revise()).
  3. export()  - once every section is approved, the PRD is written to the repo as Markdown and a
                 ready-to-run prompt is handed to "Ra chiến trường". The user still presses "Dứt".

PRDs are stored as JSON in data/prd/<id>.json.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path

import arsenal
import commanders

ROOT = Path(__file__).resolve().parent
STORE = Path(os.environ.get("CCFLOW_PRD_DIR", ROOT / "data" / "prd"))

SECTIONS = [
    ("goal", "Mục tiêu & vấn đề"),
    ("users", "Người dùng & bối cảnh"),
    ("scope", "Phạm vi: làm / không làm"),
    ("stories", "User stories"),
    ("functional", "Yêu cầu chức năng"),
    ("nonfunctional", "Yêu cầu phi chức năng"),
    ("tech", "Thiết kế kỹ thuật đề xuất"),
    ("acceptance", "Tiêu chí nghiệm thu"),
    ("risks", "Rủi ro"),
    ("plan", "Kế hoạch triển khai"),
]

COUNCIL_PROMPT = """Bạn đang chủ trì PHÒNG TÁC CHIẾN.
{roster}

Nhiệm vụ: biến ý tưởng của tổng tư lệnh thành PHƯƠNG ÁN TÁC CHIẾN (một PRD) đủ rõ để một phiên Claude Code khác implement đúng ý, không phải đoán.

Quy tắc:
1. Khảo sát nhanh codebase trong thư mục hiện tại CHỈ bằng thao tác đọc (README, cấu trúc thư mục, các file liên quan). Không sửa, không tạo file, không chạy lệnh làm thay đổi gì.
2. Bám sát ý tưởng của tổng tư lệnh. Điều gì chưa chắc thì KHÔNG bịa, mà đưa vào open_questions.
3. Viết tiếng Việt, ngắn gọn, cụ thể, dùng Markdown (danh sách, bảng, `code`) bên trong "content". Thuật ngữ kỹ thuật giữ nguyên tiếng Anh.
4. Tiêu chí nghiệm thu phải kiểm chứng được, viết dạng checklist "- [ ] ...".
5. Phần "Thiết kế kỹ thuật đề xuất" phải nêu đúng tên file/module có thật trong repo khi có thể.
6. Kết thúc câu trả lời bằng DUY NHẤT một khối ```json (không có gì sau nó) theo đúng schema:

```json
{{
  "title": "tên ngắn của phương án",
  "summary": "2-3 câu tóm tắt",
  "council": [{{"role": "{names}", "note": "1 câu nhận định quan trọng nhất của chỉ huy này"}}],
  "sections": [{{"id": "goal", "title": "Mục tiêu & vấn đề", "content": "markdown"}}],
  "open_questions": ["câu hỏi cần tổng tư lệnh trả lời"]
}}
```
"council" có đúng một mục cho MỖI chỉ huy trong hội đồng, "role" là mật danh của chỉ huy đó.

"sections" phải có đủ và đúng thứ tự các id sau: """ + ", ".join(f'{i} ("{t}")' for i, t in SECTIONS).replace("{", "{{").replace("}", "}}") + "."

# the classic four, used when a caller does not send a council
DEFAULT_COUNCIL = [
    {"id": "quan-su", "name": "Quân sư", "role": "Product Manager", "avatar": "qs", "color": "prompt",
     "expertise": ["mục tiêu", "người dùng", "phạm vi", "ưu tiên"], "lead": ["goal", "users", "scope"]},
    {"id": "tuong-ky-thuat", "name": "Tướng kỹ thuật", "role": "Tech Lead", "avatar": "tk", "color": "mcp",
     "expertise": ["kiến trúc", "file và module cần đụng tới", "rủi ro kỹ thuật"], "lead": ["tech", "plan"]},
    {"id": "trinh-sat", "name": "Trinh sát", "role": "QA Engineer", "avatar": "ts", "color": "agent",
     "expertise": ["tiêu chí nghiệm thu đo được", "case biên", "cách kiểm thử"], "lead": ["acceptance"]},
    {"id": "hoa-si", "name": "Hoạ sĩ", "role": "UX Designer", "avatar": "hs", "color": "skill",
     "expertise": ["luồng người dùng", "trạng thái giao diện", "khả năng tiếp cận"], "lead": ["stories"]},
]


def council_prompt(members: list[dict]) -> str:
    return COUNCIL_PROMPT.format(roster=commanders.brief(members, dict(SECTIONS)),
                                 names="|".join(m["name"] for m in members))

REVISE_PROMPT = """Tổng tư lệnh yêu cầu hội đồng BÀN LẠI một phần của Phương án tác chiến.

Phần: {title}
Nội dung hiện tại:
<<<
{content}
>>>

Góp ý của tổng tư lệnh:
<<<
{feedback}
>>>

Giữ nhất quán với các phần khác của phương án. Chỉ đọc code nếu cần, không sửa file.
Trả lời bằng DUY NHẤT một khối ```json: {{"content": "nội dung mới của phần này, Markdown, tiếng Việt", "note": "1 câu: đã đổi gì"}}"""


# ---------------------------------------------------------------- storage
def _path(pid: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", pid or ""):
        raise ValueError("Mã phương án không hợp lệ.")
    return STORE / f"{pid}.json"


def load(pid: str) -> dict:
    p = _path(pid)
    if not p.exists():
        raise ValueError("Không tìm thấy phương án.")
    return json.loads(p.read_text(encoding="utf-8"))


def store(prd: dict) -> dict:
    STORE.mkdir(parents=True, exist_ok=True)
    prd["updated"] = time.time()
    tmp = _path(prd["id"]).with_suffix(".tmp")
    tmp.write_text(json.dumps(prd, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_path(prd["id"]))
    return prd


def all_prds(limit: int = 30) -> list[dict]:
    if not STORE.is_dir():
        return []
    items = []
    for f in STORE.glob("*.json"):
        try:
            items.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    return sorted(items, key=lambda x: x.get("updated", 0), reverse=True)[:limit]


# ---------------------------------------------------------------- parsing
def extract_json(text: str) -> dict | None:
    """Last ```json block, else the outermost {...} in the text."""
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.S)
    candidates = list(reversed(blocks))
    if "{" in (text or ""):
        candidates.append(text[text.find("{"): text.rfind("}") + 1])
    for c in candidates:
        try:
            v = json.loads(c)
            if isinstance(v, dict):
                return v
        except json.JSONDecodeError:
            continue
    return None


def _normalise(data: dict) -> dict:
    by_id = {}
    for s in data.get("sections") or []:
        if isinstance(s, dict) and s.get("content"):
            by_id[str(s.get("id") or "")] = s
    sections = []
    for sid, title in SECTIONS:
        s = by_id.pop(sid, None) or {}
        content = str(s.get("content") or "").strip() or "_Hội đồng chưa viết phần này. Bổ sung trước khi duyệt._"
        sections.append({"id": sid, "title": str(s.get("title") or title), "content": content,
                         "original": content, "approved": False, "revisions": []})
    for sid, s in by_id.items():  # extra sections the council added
        content = str(s.get("content") or "").strip()
        sections.append({"id": re.sub(r"[^a-z0-9-]", "", sid.lower()) or f"extra{len(sections)}",
                         "title": str(s.get("title") or sid), "content": content, "original": content,
                         "approved": False, "revisions": []})
    council = [{"role": str(c.get("role", "")), "note": str(c.get("note", ""))}
               for c in (data.get("council") or []) if isinstance(c, dict)][:6]
    questions = [{"q": str(q), "answer": ""} for q in (data.get("open_questions") or []) if str(q).strip()][:12]
    return {"title": str(data.get("title") or "Phương án tác chiến").strip()[:120],
            "summary": str(data.get("summary") or "").strip(), "council": council,
            "sections": sections, "questions": questions}


# ---------------------------------------------------------------- flow
def create(runs, publish, idea: str, context: str, cwd: str, model: str | None = None, council=None) -> dict:
    members = commanders.council(council or DEFAULT_COUNCIL)
    weight = 0
    for m in members:                    # buffs from installed skills: read their SKILL.md now
        for b in m["buffs"]:
            if b["on"] and b["source"] == "skill":
                b["content"] = arsenal.skill_text(b["ref"], cwd) or ""
                b["on"] = bool(b["content"])
            weight += len(b["content"]) if b["on"] else 0
    if weight > commanders.COUNCIL_BUFF_CHARS:
        raise ValueError(f"Tổng buff của hội đồng nặng quá ({weight:,} ký tự, tối đa {commanders.COUNCIL_BUFF_CHARS:,}). "
                         "Tắt bớt buff hoặc rút gọn nội dung.")
    idea = (idea or "").strip()
    if len(idea) < 10:
        raise ValueError("Ý tưởng hơi ngắn, kể thêm chút cho hội đồng có cái mà họp.")
    if len(idea) + len(context or "") > 15000:
        raise ValueError("Ý tưởng dài quá 15.000 ký tự.")
    pid = uuid.uuid4().hex[:12]
    prompt = f"Ý tưởng của tổng tư lệnh:\n{idea}"
    if (context or "").strip():
        prompt += f"\n\nBối cảnh / ràng buộc thêm:\n{context.strip()}"
    prd = {"id": pid, "status": "meeting", "idea": idea, "context": (context or "").strip(), "cwd": cwd,
           "created": time.time(), "title": "Hội đồng đang họp…", "summary": "", "council": [], "sections": [],
           "roster": [{**{k: m[k] for k in ("id", "name", "role", "avatar", "color", "lines")},
                       "buffs": [{"name": b["name"], "weapon": b["weapon"]} for b in m["buffs"] if b["on"]]} for m in members],
           "questions": [], "session_id": None, "run_id": None, "error": None, "exported": None}

    def done(run: dict):
        p = load(pid)
        p["session_id"] = run.get("session_id") or p.get("session_id")
        text = run.get("text") or ((run.get("result") or {}).get("result")) or ""
        data = extract_json(text) if run.get("status") == "done" else None
        if data:
            p.update(_normalise(data))
            p["status"], p["error"] = "review", None
        else:
            p["status"] = "failed"
            p["error"] = ("Hội đồng giải tán giữa chừng." if run.get("status") == "stopped"
                          else run.get("stderr") or "Hội đồng không trả về phương án đúng định dạng.")
            p["raw"] = text[-6000:]
        store(p)
        publish({"hook_event_name": "__prd__", "prd": p, "ts": time.time()})

    store(prd)
    out = runs.start(prompt, cwd, "dontAsk", None, model, append_system_prompt=council_prompt(members),
                     purpose="council", on_end=done)
    prd["run_id"] = out["run_id"]
    store(prd)
    publish({"hook_event_name": "__prd__", "prd": prd, "ts": time.time()})
    return prd


def save(patch: dict) -> dict:
    """User edits: title, summary, section content/approval, answers to open questions."""
    p = load(str(patch.get("id")))
    if p.get("status") == "cancelled":
        raise ValueError("Phương án đã huỷ, khôi phục lại rồi mới sửa được.")
    if "title" in patch:
        p["title"] = str(patch["title"])[:120]
    if "summary" in patch:
        p["summary"] = str(patch["summary"])[:2000]
    by_id = {s["id"]: s for s in p.get("sections", [])}
    for s in patch.get("sections") or []:
        cur = by_id.get(s.get("id"))
        if not cur:
            continue
        if "content" in s:
            cur["content"] = str(s["content"])[:30000]
        if "approved" in s:
            cur["approved"] = bool(s["approved"])
    for i, q in enumerate(patch.get("questions") or []):
        if i < len(p.get("questions", [])) and isinstance(q, dict) and "answer" in q:
            p["questions"][i]["answer"] = str(q["answer"])[:2000]
    return store(p)


def revise(runs, publish, pid: str, section_id: str, feedback: str) -> dict:
    p = load(pid)
    sec = next((s for s in p.get("sections", []) if s["id"] == section_id), None)
    if not sec:
        raise ValueError("Không có phần này trong phương án.")
    if not (feedback or "").strip():
        raise ValueError("Ghi góp ý để hội đồng biết cần bàn lại điều gì.")
    if sec.get("revising"):
        raise ValueError("Phần này đang được bàn lại.")
    prompt = REVISE_PROMPT.format(title=sec["title"], content=sec["content"], feedback=feedback.strip()[:4000])

    def done(run: dict):
        q = load(pid)
        s = next((x for x in q["sections"] if x["id"] == section_id), None)
        if not s:
            return
        s["revising"], s["run_id"] = False, None
        if q.get("status") == "cancelled":
            store(q)
            publish({"hook_event_name": "__prd__", "prd": q, "ts": time.time()})
            return
        data = extract_json(run.get("text") or "") if run.get("status") == "done" else None
        if data and str(data.get("content") or "").strip():
            s["revisions"].append({"ts": time.time(), "feedback": feedback.strip(), "before": s["content"],
                                   "note": str(data.get("note") or "")})
            s["content"], s["approved"] = str(data["content"]).strip(), False
            s["error"] = None
        else:
            s["error"] = "Hội đồng chưa bàn lại được phần này, thử lại nhé."
        q["session_id"] = run.get("session_id") or q.get("session_id")
        store(q)
        publish({"hook_event_name": "__prd__", "prd": q, "ts": time.time()})

    if p.get("status") != "review":
        raise ValueError("Chỉ bàn lại được khi phương án đang chờ duyệt.")
    sec["revising"], sec["error"] = True, None
    store(p)
    r = runs.start(prompt, p["cwd"], "dontAsk", p.get("session_id"), None, purpose="revise", on_end=done)
    q = load(pid)
    s = next((x for x in q["sections"] if x["id"] == section_id), None)
    if s and s.get("revising"):
        s["run_id"] = (r or {}).get("run_id")
        store(q)
        p = q
    publish({"hook_event_name": "__prd__", "prd": p, "ts": time.time()})
    return p


CANCELLABLE = ("review", "failed")


def cancel(runs, pid: str, reason: str = "") -> dict:
    """Shelve the whole plan: nothing gets executed. Kept on disk so it can be restored."""
    p = load(pid)
    if p.get("status") not in CANCELLABLE:
        raise ValueError({"meeting": "Hội đồng đang họp, giải tán hội đồng trước đã.",
                          "exported": "Phương án đã xuất quân rồi, không huỷ được nữa.",
                          "cancelled": "Phương án này đã huỷ rồi."}.get(p.get("status"), "Không huỷ được phương án này."))
    for s in p.get("sections", []):
        if s.get("revising") and s.get("run_id"):
            try:
                runs.stop(s["run_id"])
            except Exception:  # the run may have just finished
                pass
        s["revising"] = False
    p["cancelled"] = {"ts": time.time(), "reason": str(reason or "").strip()[:500], "from": p["status"]}
    p["status"] = "cancelled"
    return store(p)


def restore(pid: str) -> dict:
    p = load(pid)
    if p.get("status") != "cancelled":
        raise ValueError("Phương án này chưa bị huỷ.")
    prev = (p.get("cancelled") or {}).get("from")
    p["status"] = prev if prev in CANCELLABLE else "review"
    p["cancelled"] = None
    return store(p)


def to_markdown(p: dict) -> str:
    out = [f"# Phương án tác chiến: {p['title']}", ""]
    if p.get("summary"):
        out += [f"> {p['summary']}", ""]
    out += [f"_Lập bởi Phòng tác chiến (cc/flow) ngày {time.strftime('%Y-%m-%d', time.localtime(p['created']))}. "
            f"Mọi phần đã được tổng tư lệnh duyệt._", "", "## Ý tưởng gốc", "", p["idea"], ""]
    if p.get("context"):
        out += ["**Bối cảnh / ràng buộc:**", "", p["context"], ""]
    for s in p["sections"]:
        out += [f"## {s['title']}", "", s["content"], ""]
    answered = [q for q in p.get("questions", []) if q.get("answer", "").strip()]
    pending = [q for q in p.get("questions", []) if not q.get("answer", "").strip()]
    if answered or pending:
        out += ["## Câu hỏi mở", ""]
        out += [f"- **{q['q']}**  \n  Trả lời: {q['answer'].strip()}" for q in answered]
        out += [f"- **{q['q']}**  \n  Chưa trả lời: dùng phương án hợp lý nhất và ghi rõ giả định." for q in pending]
        out.append("")
    return "\n".join(out)


def slug(text: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50] or "phuong-an"


def export(pid: str, rel_path: str | None, write_file: bool, overwrite: bool = False) -> dict:
    p = load(pid)
    if p.get("status") == "cancelled":
        raise ValueError("Phương án đã huỷ. Khôi phục lại rồi mới xuất quân được.")
    pending = [s["title"] for s in p.get("sections", []) if not s.get("approved")]
    if pending:
        raise ValueError("Còn phần chưa duyệt: " + ", ".join(pending))
    md = to_markdown(p)
    result = {"markdown": md}
    if write_file:
        rel = (rel_path or f"docs/prd/{time.strftime('%Y%m%d')}-{slug(p['title'])}.md").strip().lstrip("/")
        if not rel.endswith(".md") or ".." in Path(rel).parts:
            raise ValueError("Đường dẫn phải là file .md bên trong project.")
        base = Path(p["cwd"]).resolve()
        target = (base / rel).resolve()
        if base not in target.parents:
            raise ValueError("Đường dẫn phải nằm trong project.")
        if target.exists() and not overwrite:
            raise ValueError(f"Đã có file {rel}. Đổi tên khác hoặc chọn ghi đè.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(md, encoding="utf-8")
        result["path"] = rel
        result["prompt"] = (f"Thực thi Phương án tác chiến trong file `{rel}`.\n"
                            "1. Đọc kỹ toàn bộ file trước khi làm.\n"
                            "2. Làm đúng phạm vi đã ghi, không làm phần đã ghi là \"không làm\".\n"
                            "3. Đạt hết Tiêu chí nghiệm thu, chạy test liên quan.\n"
                            "4. Cuối cùng báo cáo từng tiêu chí: đạt hay chưa, kèm bằng chứng.")
    else:
        result["prompt"] = ("Thực thi Phương án tác chiến dưới đây. Làm đúng phạm vi, đạt hết Tiêu chí nghiệm thu, "
                            "cuối cùng báo cáo từng tiêu chí.\n\n" + md)
    p["exported"] = {"ts": time.time(), "path": result.get("path")}
    p["status"] = "exported"
    store(p)
    result["prd"] = p
    return result
