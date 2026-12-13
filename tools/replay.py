#!/usr/bin/env python3
"""Send a realistic sequence of Claude Code hook events to a running cc/flow server.
Useful to test the pipeline without Claude Code:  python3 tools/replay.py [http://127.0.0.1:7777]
"""
import json
import sys
import time
import urllib.request

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:7777").rstrip("/") + "/hook"
SID = "replay-" + str(int(time.time()))


def send(name, **kw):
    body = json.dumps({"hook_event_name": name, "session_id": SID, "cwd": "/work/demo", **kw}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=2).read()


def tool(name, inp, tid, agent=None, fail=None, wait=0.3):
    extra = {"agent_id": agent} if agent else {}
    send("PreToolUse", tool_name=name, tool_input=inp, tool_use_id=tid, **extra)
    time.sleep(wait)
    if fail:
        send("PostToolUseFailure", tool_name=name, tool_input=inp, tool_use_id=tid, error=fail, duration_ms=int(wait * 1000), **extra)
    else:
        send("PostToolUse", tool_name=name, tool_input=inp, tool_use_id=tid, tool_response={"ok": True}, duration_ms=int(wait * 1000), **extra)


send("SessionStart", source="startup", model="claude-opus-5-5")
send("UserPromptSubmit", prompt="Refactor auth module và viết test")
tool("Skill", {"skill": "frontend-design"}, "t1")
tool("Read", {"file_path": "src/auth.py"}, "t2")
send("PreToolUse", tool_name="Agent", tool_input={"subagent_type": "Explore", "description": "Tìm chỗ dùng auth"}, tool_use_id="t3")
send("SubagentStart", agent_id="a1", agent_type="Explore")
tool("Grep", {"pattern": "login("}, "t4", agent="a1")
tool("Read", {"file_path": "src/api.py"}, "t5", agent="a1")
send("SubagentStop", agent_id="a1", agent_type="Explore", last_assistant_message="Found 4 call sites")
send("PostToolUse", tool_name="Agent", tool_input={"subagent_type": "Explore"}, tool_use_id="t3", tool_response={"agentId": "a1"})
tool("mcp__github__get_issue", {"issue": 42}, "t6")
tool("Bash", {"command": "pytest", "description": "Run tests"}, "t7", fail="1 failed")
tool("Edit", {"file_path": "src/auth.py"}, "t8")
tool("Bash", {"command": "pytest", "description": "Run tests again"}, "t9")
send("Stop", last_assistant_message="Done")
print("replayed to", URL)
