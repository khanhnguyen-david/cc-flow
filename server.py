#!/usr/bin/env python3
"""CC Flow — realtime tracker for Claude Code skills & agents.

Claude Code posts hook events (type: "http") to POST /hook.
The UI (GET /) subscribes to GET /api/stream (Server-Sent Events).

Stdlib only. Binds to 127.0.0.1 by default because hook payloads
contain prompts, file paths and tool output.

Usage:
    python3 server.py                 # http://127.0.0.1:7777
    CCFLOW_PORT=8080 python3 server.py
    CCFLOW_TOKEN=secret python3 server.py   # require "Authorization: Bearer secret" on /hook
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from runner import MODES, Runs, claude_bin
import arsenal
import banner
import commanders
import prd

HOST = os.environ.get("CCFLOW_HOST", "127.0.0.1")
PORT = int(os.environ.get("CCFLOW_PORT", "7777"))
TOKEN = os.environ.get("CCFLOW_TOKEN", "")
MAX_EVENTS = int(os.environ.get("CCFLOW_MAX_EVENTS", "20000"))
MAX_FIELD = 2000  # chars kept per large field
ROOT = Path(__file__).resolve().parent
LOG_FILE = Path(os.environ.get("CCFLOW_LOG", ROOT / "data" / "events.jsonl"))
UI_FILE = ROOT / "ui" / "index.html"
RUN_ENABLED = os.environ.get("CCFLOW_ENABLE_RUN", "1") != "0"
ARSENAL_ENABLED = os.environ.get("CCFLOW_ENABLE_ARSENAL", "1") != "0"

# Fields we keep. Everything else in the hook payload is dropped.
KEEP = {
    "session_id", "prompt_id", "hook_event_name", "cwd", "model", "source",
    "reason", "permission_mode", "prompt", "tool_name", "tool_input",
    "tool_response", "tool_use_id", "duration_ms", "error", "is_interrupt",
    "agent_id", "agent_type", "last_assistant_message", "session_title",
    "mcp_server",
}


def _clip(value, limit=MAX_FIELD):
    """Truncate big strings / JSON blobs so memory and the UI stay light."""
    if isinstance(value, str):
        return value if len(value) <= limit else value[:limit] + f"… [+{len(value) - limit} chars]"
    if isinstance(value, (dict, list)):
        raw = json.dumps(value, ensure_ascii=False)
        if len(raw) <= limit:
            return value
        if isinstance(value, dict):  # keep the keys that identify skills/agents
            small = {k: _clip(v, 300) for k, v in value.items()
                     if k in ("skill", "command", "name", "args", "subagent_type",
                              "description", "model", "agentId", "file_path",
                              "pattern", "url", "query")}
            small["_truncated"] = True
            return small
        return raw[:limit] + "…"
    return value


def slim(payload: dict) -> dict:
    ev = {k: _clip(v) for k, v in payload.items() if k in KEEP}
    if "prompt" in ev:
        ev["prompt"] = _clip(payload.get("prompt", ""), 4000)
    ev["ts"] = time.time()
    return ev


class Hub:
    def __init__(self):
        self.events: list[dict] = []
        self.clients: set[queue.Queue] = set()
        self.lock = threading.Lock()
        self.seq = 0
        self.usage: dict | None = None  # latest status-line usage, kept in memory only
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if LOG_FILE.exists():
            for line in LOG_FILE.read_text(encoding="utf-8").splitlines()[-MAX_EVENTS:]:
                try:
                    self.events.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
            self.seq = max((e.get("seq", 0) for e in self.events), default=0)

    def publish(self, ev: dict):
        with self.lock:
            self.seq += 1
            ev["seq"] = self.seq
            self.events.append(ev)
            if len(self.events) > MAX_EVENTS:
                del self.events[: len(self.events) - MAX_EVENTS]
            with LOG_FILE.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
            for q in list(self.clients):
                try:
                    q.put_nowait(ev)
                except queue.Full:
                    self.clients.discard(q)

    def broadcast(self, ev: dict):
        """Push to live clients only (not stored): used for streaming run output."""
        with self.lock:
            for q in list(self.clients):
                try:
                    q.put_nowait(ev)
                except queue.Full:
                    self.clients.discard(q)

    def set_usage(self, u: dict):
        with self.lock:
            self.usage = u
            for q in list(self.clients):
                try:
                    q.put_nowait({"hook_event_name": "__usage__", "usage": u, "ts": u["ts"]})
                except queue.Full:
                    self.clients.discard(q)

    def clear(self):
        with self.lock:
            self.events.clear()
            LOG_FILE.write_text("", encoding="utf-8")
            for q in list(self.clients):
                q.put_nowait({"hook_event_name": "__reset__", "ts": time.time()})


HUB = Hub()
RUNS = Runs(HUB.broadcast)

# ---------------- account (read-only, identity fields only) ----------------
def _claude_config_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(base) / ".claude.json" if base else Path.home() / ".claude.json"


def read_account() -> dict:
    """Return only who is signed in to Claude Code. Never tokens or anything else.

    Source: the `oauthAccount` block Claude Code keeps in ~/.claude.json (or
    $CLAUDE_CONFIG_DIR/.claude.json). Override with CCFLOW_ACCOUNT_NAME / CCFLOW_ACCOUNT_EMAIL.
    """
    acc = {}
    try:
        raw = json.loads(_claude_config_path().read_text(encoding="utf-8"))
        oa = raw.get("oauthAccount") or {}
        acc = {
            "name": oa.get("displayName") or oa.get("name"),
            "email": oa.get("emailAddress") or oa.get("email"),
            "org": oa.get("organizationName"),
            "role": oa.get("organizationRole"),
            "billing": oa.get("billingType"),
        }
    except Exception:
        pass
    acc["name"] = os.environ.get("CCFLOW_ACCOUNT_NAME") or acc.get("name")
    acc["email"] = os.environ.get("CCFLOW_ACCOUNT_EMAIL") or acc.get("email")
    acc = {k: v for k, v in acc.items() if v}
    acc["source"] = "claude-config" if acc else "none"
    return acc


class Handler(BaseHTTPRequestHandler):
    server_version = "CCFlow/1.0"

    def log_message(self, fmt, *args):  # quieter console
        if os.environ.get("CCFLOW_VERBOSE"):
            super().log_message(fmt, *args)

    def _send(self, code: int, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _run_guard(self) -> str | None:
        """The run endpoints start Claude Code on this machine, so only this UI may call them:
        Host must be this server (blocks DNS rebinding), Origin (if any) must match it, and a custom
        header + JSON body are required (a cross-site form or fetch can't send them without a CORS
        preflight, which this server never approves)."""
        if not RUN_ENABLED:
            return "Tính năng Ra chiến trường đang tắt (CCFLOW_ENABLE_RUN=0)."
        return self._local_guard()

    def _local_guard(self, need_json: bool = True) -> str | None:
        host = (self.headers.get("Host") or "").lower()
        allowed = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", f"[::1]:{PORT}"}
        allowed |= {h.strip().lower() for h in os.environ.get("CCFLOW_ALLOWED_HOSTS", "").split(",") if h.strip()}
        if host not in allowed:
            return "Host không hợp lệ."
        origin = self.headers.get("Origin")
        if origin and origin.lower() != f"http://{host}":
            return "Origin không hợp lệ."
        if self.headers.get("X-CCFlow") != "1" or (need_json and not (self.headers.get("Content-Type") or "").startswith("application/json")):
            return "Thiếu header bảo vệ."
        if TOKEN and self.headers.get("Authorization", "") != f"Bearer {TOKEN}":
            return "unauthorized"
        return None

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length > 800_000:                      # councils carry their buffs (SKILL text)
            raise ValueError("Body quá lớn.")
        return json.loads(self.rfile.read(length) or b"{}")

    # ---------- POST ----------
    def do_POST(self):
        self.path = self.path.split("?", 1)[0]
        if self.path.startswith("/hook"):
            if TOKEN and self.headers.get("Authorization", "") != f"Bearer {TOKEN}":
                return self._send(401, b'{"error":"unauthorized"}')
            length = int(self.headers.get("Content-Length", "0") or 0)
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, b'{"error":"bad json"}')
            HUB.publish(slim(payload))
            # Empty JSON = "no decision": Claude Code continues normally.
            return self._send(200, b"{}")
        if self.path == "/usage":
            if TOKEN and self.headers.get("Authorization", "") != f"Bearer {TOKEN}":
                return self._send(401, b'{"error":"unauthorized"}')
            length = int(self.headers.get("Content-Length", "0") or 0)
            try:
                u = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, b'{"error":"bad json"}')
            rl = u.get("rate_limits") or {}
            HUB.set_usage({
                "session_id": u.get("session_id"), "model": u.get("model"), "version": u.get("version"),
                "rate_limits": {k: rl[k] for k in ("five_hour", "seven_day", "spend_limit") if isinstance(rl.get(k), dict)},
                "context": u.get("context") or {}, "cost_usd": u.get("cost_usd"), "ts": time.time(),
                "workspace": {k: v for k, v in (u.get("workspace") or {}).items() if v},
            })
            return self._send(200, b"{}")
        if self.path in ("/api/run", "/api/run/stop"):
            err = self._run_guard()
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            try:
                body = self._json_body()
                if self.path == "/api/run":
                    out = RUNS.start(body.get("prompt", ""), body.get("cwd", ""), body.get("mode", "plan"),
                                     body.get("resume") or None, body.get("model") or None)
                else:
                    out = {"ok": RUNS.stop(str(body.get("run_id", "")))}
            except (ValueError, json.JSONDecodeError, OSError) as e:
                return self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
            return self._send(200, json.dumps(out, ensure_ascii=False).encode())
        if self.path.startswith("/api/prd/"):
            action = self.path.rsplit("/", 1)[1]
            if action not in ("create", "save", "revise", "export", "cancel", "restore"):
                return self._send(404, b'{"error":"not found"}')
            err = self._run_guard() if action in ("create", "revise") else self._local_guard()
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            try:
                b = self._json_body()
                if action == "create":
                    out = prd.create(RUNS, HUB.broadcast, b.get("idea", ""), b.get("context", ""), b.get("cwd", ""), council=b.get("council"))
                elif action == "save":
                    out = prd.save(b)
                    HUB.broadcast({"hook_event_name": "__prd__", "prd": out, "ts": time.time()})
                elif action == "revise":
                    out = prd.revise(RUNS, HUB.broadcast, str(b.get("id", "")), str(b.get("section_id", "")), b.get("feedback", ""))
                elif action in ("cancel", "restore"):
                    out = (prd.cancel(RUNS, str(b.get("id", "")), b.get("reason", "")) if action == "cancel"
                           else prd.restore(str(b.get("id", ""))))
                    HUB.broadcast({"hook_event_name": "__prd__", "prd": out, "ts": time.time()})
                else:
                    out = prd.export(str(b.get("id", "")), b.get("path"), bool(b.get("write_file", True)), bool(b.get("overwrite")))
                    HUB.broadcast({"hook_event_name": "__prd__", "prd": out["prd"], "ts": time.time()})
            except (ValueError, json.JSONDecodeError, OSError) as e:
                return self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
            return self._send(200, json.dumps(out, ensure_ascii=False).encode())
        if self.path in ("/api/commanders/save", "/api/commanders/delete", "/api/commanders/buffs"):
            err = self._local_guard()
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            try:
                body = self._json_body()
                if self.path.endswith("buffs"):
                    out = commanders.set_buffs(str(body.get("id", "")), body.get("buffs"))
                else:
                    out = commanders.save(body) if self.path.endswith("save") else commanders.delete(str(body.get("id", "")))
            except (ValueError, json.JSONDecodeError, OSError) as e:
                return self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
            return self._send(200, json.dumps(out, ensure_ascii=False).encode())
        if self.path in ("/api/arsenal/install", "/api/arsenal/remove"):
            err = None if ARSENAL_ENABLED else "Kho mìn đang tắt (CCFLOW_ENABLE_ARSENAL=0)."
            err = err or self._local_guard()
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            try:
                body = self._json_body()
                out = arsenal.install(body) if self.path.endswith("install") else arsenal.remove(body)
            except (ValueError, json.JSONDecodeError, OSError, subprocess.TimeoutExpired) as e:
                return self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
            return self._send(200, json.dumps(out, ensure_ascii=False).encode())
        if self.path == "/api/clear":
            HUB.clear()
            return self._send(200, b'{"ok":true}')
        self._send(404, b'{"error":"not found"}')

    # ---------- GET ----------
    def do_GET(self):
        self.path, _, self.query = self.path.partition("?")
        if self.path in ("/", "/index.html"):
            return self._send(200, UI_FILE.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/events":
            with HUB.lock:
                body = json.dumps(HUB.events, ensure_ascii=False).encode()
            return self._send(200, body)
        if self.path == "/api/commanders":
            err = self._local_guard(need_json=False)
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            return self._send(200, json.dumps({"custom": commanders.custom(), "buffs": commanders.buffs()}, ensure_ascii=False).encode())
        if self.path == "/api/git":
            err = self._local_guard(need_json=False)
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            from urllib.parse import parse_qs
            cwd = (parse_qs(self.query).get("cwd") or [None])[0]
            return self._send(200, json.dumps(arsenal.git_info(cwd), ensure_ascii=False).encode())
        if self.path == "/api/arsenal":
            err = None if ARSENAL_ENABLED else "Kho mìn đang tắt (CCFLOW_ENABLE_ARSENAL=0)."
            err = err or self._local_guard(need_json=False)
            if err:
                return self._send(403, json.dumps({"error": err}, ensure_ascii=False).encode())
            from urllib.parse import parse_qs
            project = (parse_qs(self.query).get("project") or [None])[0]
            return self._send(200, json.dumps(arsenal.inventory(project), ensure_ascii=False).encode())
        if self.path == "/api/run/config":
            cfg = {"enabled": RUN_ENABLED, "claude": bool(claude_bin()), "modes": sorted(MODES)}
            return self._send(200, json.dumps(cfg).encode())
        if self.path == "/api/account":
            return self._send(200, json.dumps(read_account(), ensure_ascii=False).encode())
        if self.path == "/api/usage":
            return self._send(200, json.dumps(HUB.usage or {}, ensure_ascii=False).encode())
        if self.path == "/api/health":
            return self._send(200, json.dumps({"ok": True, "events": len(HUB.events)}).encode())
        if self.path == "/api/stream":
            return self._stream()
        self._send(404, b'{"error":"not found"}')

    def _stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q: queue.Queue = queue.Queue(maxsize=5000)
        with HUB.lock:
            snapshot = list(HUB.events)
            HUB.clients.add(q)
        try:
            self.wfile.write(b"event: snapshot\ndata: " + json.dumps(snapshot, ensure_ascii=False).encode() + b"\n\n")
            self.wfile.write(b"event: account\ndata: " + json.dumps(read_account(), ensure_ascii=False).encode() + b"\n\n")
            self.wfile.write(b"event: runs\ndata: " + json.dumps(
                {"runs": RUNS.snapshot(), "enabled": RUN_ENABLED, "claude": bool(claude_bin()), "modes": sorted(MODES)},
                ensure_ascii=False).encode() + b"\n\n")
            self.wfile.write(b"event: prds\ndata: " + json.dumps(prd.all_prds(), ensure_ascii=False).encode() + b"\n\n")
            if HUB.usage:
                self.wfile.write(b"event: usage\ndata: " + json.dumps(HUB.usage, ensure_ascii=False).encode() + b"\n\n")
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(b"data: " + json.dumps(ev, ensure_ascii=False).encode() + b"\n\n")
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")  # keep-alive
                self.wfile.flush()
        except CLIENT_GONE:
            pass
        finally:
            with HUB.lock:
                HUB.clients.discard(q)


# Browsers open speculative connections and close them unused, and tabs drop the SSE stream on
# reload. Python would print a traceback for each; those are normal, so stay quiet about them.
CLIENT_GONE = (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], CLIENT_GONE):
            return
        super().handle_error(request, client_address)


def main():
    try:
        srv = Server((HOST, PORT), Handler)
    except OSError as e:
        if getattr(e, "errno", None) in (48, 98, 10048):   # address already in use (macOS, Linux, Windows)
            banner.port_busy(HOST, PORT)
            sys.exit(1)
        raise
    srv.daemon_threads = True
    banner.startup(HOST, PORT, LOG_FILE, events=len(HUB.events), run_enabled=RUN_ENABLED)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        banner.goodbye()


if __name__ == "__main__":
    main()
