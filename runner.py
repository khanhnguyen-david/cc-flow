"""Run Claude Code headless (`claude -p`) for the "Ra chiến trường" panel.

Each run streams `--output-format stream-json` lines, which are turned into small
"__run__" events and broadcast to the UI over the same SSE channel as hook events.
Hooks configured for the project still fire during the run, so the workflow graph
fills in exactly as for a run you start in the terminal.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

MODES = {"plan", "acceptEdits", "auto", "dontAsk", "default"}
if os.environ.get("CCFLOW_ALLOW_BYPASS") == "1":
    MODES.add("bypassPermissions")
MAX_PROMPT = 20000
KEEP_RUNS = 30


def claude_bin() -> str | None:
    return os.environ.get("CCFLOW_CLAUDE_BIN") or shutil.which("claude")


def _brief_input(name: str, inp: dict) -> str:
    if not isinstance(inp, dict):
        return ""
    for k in ("description", "command", "file_path", "pattern", "query", "url", "skill", "subagent_type", "prompt"):
        v = inp.get(k)
        if v:
            v = str(v).replace("\n", " ")
            return v[:140] + ("…" if len(v) > 140 else "")
    return ""


class Runs:
    def __init__(self, publish):
        self.publish = publish          # callable(dict) -> None, broadcasts to SSE clients
        self.runs: dict[str, dict] = {}  # run_id -> public state
        self.procs: dict[str, subprocess.Popen] = {}
        self.briefs: dict[str, str] = {}
        self.on_end: dict = {}  # run_id -> callback(final_state), e.g. parse a PRD when the council is done
        self.lock = threading.Lock()

    # ---------- public API ----------
    def snapshot(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.runs.values()]

    def start(self, prompt: str, cwd: str, mode: str, resume: str | None, model: str | None,
              append_system_prompt: str | None = None, purpose: str = "run", on_end=None) -> dict:
        exe = claude_bin()
        if not exe:
            raise ValueError("Không tìm thấy lệnh `claude` trong PATH. Đặt CCFLOW_CLAUDE_BIN=/đường/dẫn/claude.")
        prompt = (prompt or "").strip()
        if not prompt:
            raise ValueError("Prompt đang trống.")
        if len(prompt) > MAX_PROMPT:
            raise ValueError(f"Prompt dài quá {MAX_PROMPT} ký tự.")
        path = Path(os.path.expanduser(cwd or "")).resolve()
        if not cwd or not path.is_dir():
            raise ValueError(f"Thư mục không tồn tại: {cwd}")
        roots = [Path(os.path.expanduser(r)).resolve() for r in os.environ.get("CCFLOW_RUN_ROOTS", "").split(os.pathsep) if r]
        if roots and not any(path == r or r in path.parents for r in roots):
            raise ValueError("Thư mục nằm ngoài CCFLOW_RUN_ROOTS.")
        if mode not in MODES:
            raise ValueError(f"Chế độ quyền không hợp lệ: {mode}")

        args = [exe, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                "--permission-mode", mode, "--permission-prompts", "none"]
        if resume:
            args += ["--resume", str(resume)[:100]]
        if model:
            args += ["--model", str(model)[:60]]
        run_id = uuid.uuid4().hex[:12]
        brief_file = None
        if append_system_prompt:
            if len(append_system_prompt) > 6000:
                # long briefs (buffed commanders) go through a file: command lines are capped (~32k chars on Windows)
                fd, brief_file = tempfile.mkstemp(prefix="ccflow-brief-", suffix=".md")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(append_system_prompt)
                args += ["--append-system-prompt-file", brief_file]
            else:
                args += ["--append-system-prompt", append_system_prompt]
        state = {"run_id": run_id, "purpose": purpose, "prompt": prompt, "cwd": str(path), "mode": mode, "resume": resume,
                 "status": "running", "started": time.time(), "ended": None, "session_id": resume, "model": None,
                 "text": "", "tools": [], "result": None}
        with self.lock:
            self.runs[run_id] = state
            while len(self.runs) > KEEP_RUNS:
                self.runs.pop(next(iter(self.runs)))
        self._emit(run_id, "start", run=dict(state))

        # Prompt goes through stdin so text starting with "-" is never read as a flag.
        try:
            proc = subprocess.Popen(args, cwd=str(path), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                    start_new_session=True)
        except Exception:
            if brief_file:
                Path(brief_file).unlink(missing_ok=True)
            raise
        if brief_file:
            self.briefs[run_id] = brief_file
        self.procs[run_id] = proc
        if on_end:
            self.on_end[run_id] = on_end
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        threading.Thread(target=self._pump, args=(run_id, proc), daemon=True).start()
        return {"run_id": run_id}

    def stop(self, run_id: str) -> bool:
        proc = self.procs.get(run_id)
        if not proc or proc.poll() is not None:
            return False
        try:
            os.killpg(proc.pid, signal.SIGINT)  # SIGINT lets Claude Code end the turn cleanly
        except (ProcessLookupError, PermissionError, AttributeError):
            proc.send_signal(signal.SIGINT)

        def hard_stop():
            time.sleep(6)
            if proc.poll() is None:
                proc.terminate()
        threading.Thread(target=hard_stop, daemon=True).start()
        with self.lock:
            if run_id in self.runs:
                self.runs[run_id]["stopping"] = True
        self._emit(run_id, "stopping")
        return True

    # ---------- internals ----------
    def _emit(self, run_id: str, kind: str, **data):
        self.publish({"hook_event_name": "__run__", "run_id": run_id, "kind": kind, "ts": time.time(), **data})

    def _upd(self, run_id: str, **kv):
        with self.lock:
            r = self.runs.get(run_id)
            if r:
                r.update(kv)

    def _pump(self, run_id: str, proc: subprocess.Popen):
        stderr_tail: list[str] = []

        def read_err():
            for line in proc.stderr:
                stderr_tail.append(line.rstrip())
                del stderr_tail[:-20]
        threading.Thread(target=read_err, daemon=True).start()

        streamed = False  # True once text_delta events arrive, so full text blocks are not doubled
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = m.get("type")
            if t == "system" and m.get("subtype") == "init":
                self._upd(run_id, session_id=m.get("session_id"), model=m.get("model"))
                self._emit(run_id, "init", session_id=m.get("session_id"), model=m.get("model"))
            elif t == "system" and m.get("subtype") == "api_retry":
                self._emit(run_id, "retry", attempt=m.get("attempt"), error=m.get("error"))
            elif t == "stream_event" and not m.get("parent_tool_use_id"):
                ev = m.get("event") or {}
                d = ev.get("delta") or {}
                if d.get("type") == "text_delta" and d.get("text"):
                    streamed = True
                    with self.lock:
                        if run_id in self.runs:
                            self.runs[run_id]["text"] += d["text"]
                    self._emit(run_id, "delta", text=d["text"])
                elif ev.get("type") == "message_start" and streamed:
                    with self.lock:
                        if run_id in self.runs and self.runs[run_id]["text"]:
                            self.runs[run_id]["text"] += "\n\n"
                    self._emit(run_id, "delta", text="\n\n")
            elif t == "assistant":
                sub = bool(m.get("parent_tool_use_id"))
                for block in ((m.get("message") or {}).get("content") or []):
                    if block.get("type") == "tool_use":
                        tool = {"id": block.get("id"), "name": block.get("name"), "brief": _brief_input(block.get("name"), block.get("input") or {}),
                                "sub": sub, "ts": time.time(), "status": "running"}
                        with self.lock:
                            if run_id in self.runs:
                                self.runs[run_id]["tools"].append(tool)
                        self._emit(run_id, "tool", tool=tool)
                    elif block.get("type") == "text" and not sub and not streamed and block.get("text"):
                        with self.lock:
                            if run_id in self.runs:
                                sep = "\n\n" if self.runs[run_id]["text"] else ""
                                self.runs[run_id]["text"] += sep + block["text"]
                        self._emit(run_id, "delta", text=("\n\n" if streamed else "") + block["text"])
            elif t == "user":
                for block in ((m.get("message") or {}).get("content") or []):
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        st = "error" if block.get("is_error") else "done"
                        with self.lock:
                            for tl in (self.runs.get(run_id) or {}).get("tools", []):
                                if tl["id"] == block.get("tool_use_id"):
                                    tl["status"] = st
                        self._emit(run_id, "tool_done", id=block.get("tool_use_id"), status=st)
            elif t == "result":
                res = {k: m.get(k) for k in ("subtype", "is_error", "result", "session_id", "total_cost_usd",
                                             "duration_ms", "duration_api_ms", "num_turns")}
                res["permission_denials"] = len(m.get("permission_denials") or [])
                with self.lock:
                    r = self.runs.get(run_id)
                    if r:
                        r["result"] = res
                        r["session_id"] = res.get("session_id") or r["session_id"]
                        if not r["text"] and res.get("result"):
                            r["text"] = res["result"]
                self._emit(run_id, "result", result=res)

        code = proc.wait()
        self.procs.pop(run_id, None)
        with self.lock:
            r = self.runs.get(run_id) or {}
            res = r.get("result")
            status = "stopped" if r.get("stopping") else ("error" if code != 0 or (res and res.get("is_error")) or not res else "done")
            r.update(status=status, ended=time.time(), exit_code=code,
                     stderr="\n".join(stderr_tail[-8:]) if status == "error" else "")
            final = dict(r)
        self._emit(run_id, "end", run=final)
        bf = self.briefs.pop(run_id, None)
        if bf:
            Path(bf).unlink(missing_ok=True)
        cb = self.on_end.pop(run_id, None)
        if cb:
            try:
                cb(final)
            except Exception as e:  # never let a parser bug kill the pump thread silently
                self.publish({"hook_event_name": "__prd__", "error": f"Lỗi xử lý kết quả: {e}", "ts": time.time()})
