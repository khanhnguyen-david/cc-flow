"""Kho mìn: list, install ("Đặt mìn") and remove ("Gỡ mìn") Claude Code skills, subagents and MCP servers.

Where things live (Claude Code docs):
  Skills   managed  <managed>/.claude/skills/<n>/SKILL.md
           user     ~/.claude/skills/<n>/SKILL.md          (synced from claude.ai: ~/.claude/skills/synced/)
           project  <proj>/.claude/skills/<n>/SKILL.md      (+ legacy <proj>/.claude/commands/<n>.md)
           plugin   <plugin>/skills/<n>/SKILL.md            invoked as plugin:skill, never collides
           precedence: managed > user > project
  Agents   managed > project <proj>/.claude/agents/*.md > user ~/.claude/agents/*.md > plugin <plugin>/agents/*.md
  MCP      local   ~/.claude.json  projects[<proj>].mcpServers
           project <proj>/.mcp.json mcpServers
           user    ~/.claude.json  mcpServers
           plugin  <plugin>/.mcp.json or plugin.json mcpServers
           precedence: local > project > user > plugin

Install / remove:
  skills, agents -> write the file; removal MOVES it to ~/.claude/ccflow-trash/<timestamp>/ (recoverable)
  MCP            -> the official CLI: `claude mcp add|add-json|remove --scope <scope>`
Secrets are never returned: MCP env values and header values are reduced to their names.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from runner import claude_bin

HOME = Path.home()
CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
CLAUDE_JSON = (Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json") if os.environ.get("CLAUDE_CONFIG_DIR") else HOME / ".claude.json"
TRASH = CLAUDE_DIR / "ccflow-trash"
MANAGED_DIRS = [Path("/Library/Application Support/ClaudeCode"), Path("/etc/claude-code"), Path("C:/Program Files/ClaudeCode")]
BUILTIN_AGENTS = [
    ("Explore", "Tìm kiếm nhanh, chỉ đọc, trong codebase"),
    ("Plan", "Nghiên cứu codebase để lập kế hoạch"),
    ("general-purpose", "Agent đa năng cho tác vụ nhiều bước"),
    ("claude", "Agent mặc định khi không gõ tên agent"),
    ("statusline-setup", "Cấu hình status line"),
    ("claude-code-guide", "Trả lời câu hỏi về Claude Code"),
    ("web-fetch", "Đọc trang web"),
]
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MCP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


# ---------------------------------------------------------------- helpers
def _read_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def frontmatter(path: Path) -> dict:
    """Tiny YAML-frontmatter reader: flat keys, quoted values, folded/literal blocks, simple lists."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out: dict = {}
    key = None
    for raw in text[3:end].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw)
        if m and not raw.startswith((" ", "\t")):
            key, val = m.group(1), m.group(2).strip()
            if val in (">", "|", ">-", "|-", ""):
                out[key] = ""
            else:
                if val.startswith('"') and val.endswith('"'):
                    try:
                        val = json.loads(val)
                    except json.JSONDecodeError:
                        val = val[1:-1]
                out[key] = val.strip("'")
        elif key is not None:
            item = raw.strip()
            if item.startswith("- "):
                out[key] = (out[key] + ", " if out[key] else "") + item[2:].strip("'\"")
            else:
                out[key] = (out[key] + " " if out[key] else "") + item
    return out


def _short(p: Path | str) -> str:
    s = str(p)
    h = str(HOME)
    return "~" + s[len(h):] if s.startswith(h) else s


def _mcp_view(name: str, cfg: dict, scope: str, where: str, plugin: str | None = None) -> dict:
    cfg = cfg if isinstance(cfg, dict) else {}
    t = cfg.get("type") or ("http" if cfg.get("url") else "stdio")
    target = cfg.get("url") or " ".join([str(cfg.get("command", ""))] + [str(a) for a in (cfg.get("args") or [])][:6]).strip()
    target = re.sub(r"([?&](?:key|token|api[_-]?key|secret)=)[^&\s]+", r"\1•••", target, flags=re.I)
    return {"kind": "mcp", "name": name, "scope": scope, "where": where, "transport": t, "target": target[:200],
            "env": sorted((cfg.get("env") or {}).keys()), "headers": sorted((cfg.get("headers") or {}).keys()),
            "plugin": plugin, "removable": scope in ("local", "project", "user")}


# ---------------------------------------------------------------- plugins
def _settings_files(project: Path | None) -> list[tuple[str, Path]]:
    files = [("user", CLAUDE_DIR / "settings.json")]
    if project:
        files += [("project", project / ".claude" / "settings.json"), ("local", project / ".claude" / "settings.local.json")]
    return files


def _enabled_plugins(project: Path | None) -> dict[str, str]:
    """plugin key -> scope of the settings file that enables it (later files win)."""
    out: dict[str, str] = {}
    for scope, f in _settings_files(project):
        for k, v in (_read_json(f).get("enabledPlugins") or {}).items():
            if v:
                out[k] = scope
            else:
                out.pop(k, None)
    return out


def _plugin_dirs() -> dict[str, Path]:
    """plugin key (name@marketplace) -> install dir, from installed_plugins.json, falling back to a scan."""
    found: dict[str, Path] = {}
    reg = _read_json(CLAUDE_DIR / "plugins" / "installed_plugins.json")
    plugins = reg.get("plugins", reg) if isinstance(reg, dict) else {}
    for key, val in (plugins or {}).items():
        entries = val if isinstance(val, list) else [val]
        for e in entries:
            p = isinstance(e, dict) and (e.get("installPath") or e.get("path"))
            if p and Path(p).is_dir():
                found[key] = Path(p)
                break
    if not found:
        for manifest in (CLAUDE_DIR / "plugins").glob("**/.claude-plugin/plugin.json"):
            root = manifest.parent.parent
            name = _read_json(manifest).get("name") or root.name
            parts = root.relative_to(CLAUDE_DIR / "plugins").parts
            mkt = parts[1] if len(parts) > 2 and parts[0] in ("cache", "marketplaces") else "?"
            found.setdefault(f"{name}@{mkt}", root)
    return found


# ---------------------------------------------------------------- inventory
def skill_text(name: str, project: str | None, limit: int = 6000) -> str | None:
    """Body of an installed skill's SKILL.md (frontmatter dropped), for loading it as a commander buff."""
    for s in inventory(project).get("skills", []):
        if s.get("name") == name and s.get("file"):
            try:
                text = Path(s["file"]).read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
            if text.startswith("---"):
                end = text.find("\n---", 3)
                if end != -1:
                    text = text[end + 4:]
            text = text.strip()
            return text[:limit] + ("\n…(đã cắt bớt)" if len(text) > limit else "")
    return None


def inventory(project: str | None) -> dict:
    proj = Path(os.path.expanduser(project)).resolve() if project else None
    if proj and not proj.is_dir():
        proj = None
    skills, agents, mcps, plugins = [], [], [], []

    def add_skill_dir(base: Path, scope: str, plugin: str | None = None):
        if not base.is_dir():
            return
        for d in sorted(base.iterdir()):
            f = d / "SKILL.md"
            if d.is_dir() and f.is_file():
                fm = frontmatter(f)
                nm = fm.get("name") or d.name
                skills.append({"kind": "skill", "name": f"{plugin.split('@')[0]}:{nm}" if plugin else nm,
                               "description": fm.get("description", ""), "scope": scope, "where": _short(d),
                               "invocable": str(fm.get("user-invocable", "true")).lower() != "false",
                               "plugin": plugin, "removable": scope in ("user", "project"), "file": str(f)})

    def add_agent_dir(base: Path, scope: str, plugin: str | None = None):
        if not base.is_dir():
            return
        for f in sorted(base.rglob("*.md")):
            fm = frontmatter(f)
            nm = fm.get("name") or f.stem
            agents.append({"kind": "agent", "name": f"{plugin.split('@')[0]}:{nm}" if plugin else nm,
                           "description": fm.get("description", ""), "tools": fm.get("tools", ""), "model": fm.get("model", ""),
                           "scope": scope, "where": _short(f), "plugin": plugin, "removable": scope in ("user", "project")})

    for md in MANAGED_DIRS:
        add_skill_dir(md / ".claude" / "skills", "managed")
        add_agent_dir(md / ".claude" / "agents", "managed")
    add_skill_dir(CLAUDE_DIR / "skills", "user")               # the synced/ folder has no SKILL.md, so it is skipped here
    add_skill_dir(CLAUDE_DIR / "skills" / "synced", "synced")  # claude.ai-synced skills: read-only
    add_agent_dir(CLAUDE_DIR / "agents", "user")
    if proj:
        add_skill_dir(proj / ".claude" / "skills", "project")
        cmd_dir = proj / ".claude" / "commands"
        if cmd_dir.is_dir():
            for f in sorted(cmd_dir.glob("*.md")):
                skills.append({"kind": "skill", "name": f.stem, "description": frontmatter(f).get("description", ""),
                               "scope": "project", "legacy": True, "where": _short(f), "removable": True})
        add_agent_dir(proj / ".claude" / "agents", "project")

    cj = _read_json(CLAUDE_JSON)
    for n, c in (cj.get("mcpServers") or {}).items():
        mcps.append(_mcp_view(n, c, "user", _short(CLAUDE_JSON)))
    if proj:
        pj = (cj.get("projects") or {}).get(str(proj)) or {}
        for n, c in (pj.get("mcpServers") or {}).items():
            mcps.append(_mcp_view(n, c, "local", _short(CLAUDE_JSON) + f" › projects[{_short(proj)}]"))
        for n, c in (_read_json(proj / ".mcp.json").get("mcpServers") or {}).items():
            mcps.append(_mcp_view(n, c, "project", _short(proj / ".mcp.json")))

    enabled = _enabled_plugins(proj)
    for key, root in sorted(_plugin_dirs().items()):
        on = key in enabled
        plugins.append({"kind": "plugin", "name": key, "enabled": on, "enabled_in": enabled.get(key), "where": _short(root),
                        "description": _read_json(root / ".claude-plugin" / "plugin.json").get("description", "")})
        if not on:
            continue
        add_skill_dir(root / "skills", "plugin", key)
        add_agent_dir(root / "agents", "plugin", key)
        pm = _read_json(root / ".mcp.json").get("mcpServers") or _read_json(root / ".claude-plugin" / "plugin.json").get("mcpServers") or {}
        if isinstance(pm, dict):
            for n, c in pm.items():
                mcps.append(_mcp_view(n, c, "plugin", _short(root), key))
    for key, scope in enabled.items():
        if not any(p["name"] == key for p in plugins):
            plugins.append({"kind": "plugin", "name": key, "enabled": True, "enabled_in": scope, "where": "(chưa tải về máy)", "description": ""})

    for n, d in BUILTIN_AGENTS:
        agents.append({"kind": "agent", "name": n, "description": d, "scope": "builtin", "where": "tích hợp sẵn", "removable": False})

    # mark entries hidden by a same-named entry with higher precedence
    def shadow(items, order):
        rank = {s: i for i, s in enumerate(order)}
        best: dict[str, dict] = {}
        for it in items:
            if it["scope"] not in rank:
                continue
            cur = best.get(it["name"])
            if cur is None or rank[it["scope"]] < rank[cur["scope"]]:
                best[it["name"]] = it
        for it in items:
            win = best.get(it["name"])
            if win and win is not it and it["scope"] in rank:
                it["shadowed_by"] = win["scope"]
    shadow(skills, ["managed", "synced", "user", "project"])
    shadow(agents, ["managed", "project", "user", "plugin", "builtin"])
    shadow(mcps, ["local", "project", "user", "plugin"])

    return {"project": str(proj) if proj else None, "skills": skills, "agents": agents, "mcp": mcps, "plugins": plugins,
            "claude": bool(claude_bin())}


# ---------------------------------------------------------------- install / remove
def _root_for(scope: str, project: str | None) -> Path:
    if scope == "user":
        return CLAUDE_DIR
    if scope == "project":
        p = Path(os.path.expanduser(project or "")).resolve()
        if not project or not p.is_dir():
            raise ValueError("Chọn một project hợp lệ cho scope project.")
        return p / ".claude"
    raise ValueError(f"Scope không hợp lệ: {scope}")


def _yaml_line(s: str) -> str:
    s = " ".join(str(s).split())
    return json.dumps(s, ensure_ascii=False)  # a JSON string is a valid YAML scalar


def install(body: dict) -> dict:
    kind, scope, project = body.get("kind"), body.get("scope"), body.get("project")
    if kind in ("skill", "agent"):
        name = str(body.get("name", "")).strip()
        if not NAME_RE.match(name):
            raise ValueError("Tên chỉ gồm chữ thường, số và dấu gạch ngang (tối đa 64 ký tự).")
        desc = str(body.get("description", "")).strip()
        if not desc:
            raise ValueError("Cần mô tả (description) để Claude biết khi nào dùng.")
        content = str(body.get("body", "")).strip()
        if len(content) > 100_000:
            raise ValueError("Nội dung quá dài.")
        root = _root_for(scope, project)
        if kind == "skill":
            target = root / "skills" / name / "SKILL.md"
            fm = [f"name: {name}", f"description: {_yaml_line(desc)}"]
        else:
            target = root / "agents" / f"{name}.md"
            fm = [f"name: {name}", f"description: {_yaml_line(desc)}"]
            if body.get("tools"):
                fm.append(f"tools: {_yaml_line(body['tools'])}")
            if body.get("model"):
                if not re.match(r"^[A-Za-z0-9._-]{1,60}$", str(body["model"])):
                    raise ValueError("Model không hợp lệ.")
                fm.append(f"model: {body['model']}")
        if target.exists() and not body.get("overwrite"):
            raise ValueError(f"Đã có {kind} tên '{name}' ở {_short(target)}.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("---\n" + "\n".join(fm) + "\n---\n\n" + (content or desc) + "\n", encoding="utf-8")
        return {"ok": True, "where": _short(target)}

    if kind == "mcp":
        name = str(body.get("name", "")).strip()
        if not MCP_NAME_RE.match(name):
            raise ValueError("Tên MCP không hợp lệ.")
        if scope not in ("local", "project", "user"):
            raise ValueError("Scope MCP phải là local, project hoặc user.")
        transport = body.get("transport", "stdio")
        # Per the docs: variadic --env goes BEFORE the name with another option in between;
        # --header follows the URL so it can't swallow the positional arguments.
        args = ["mcp", "add"]
        if transport in ("http", "sse"):
            url = str(body.get("url", "")).strip()
            if not re.match(r"^https?://", url):
                raise ValueError("URL phải bắt đầu bằng http:// hoặc https://")
            heads = _lines(body.get("headers"))
            for h in heads:
                if ":" not in h:
                    raise ValueError(f"Header sai dạng (Tên: giá trị): {h}")
            args += ["--transport", transport, "--scope", scope, name, url]
            for h in heads:
                args += ["--header", h]
        elif transport == "stdio":
            cmd = shlex.split(str(body.get("command", "")))
            if not cmd:
                raise ValueError("Cần lệnh khởi chạy server, ví dụ: npx -y @modelcontextprotocol/server-filesystem .")
            for e in _lines(body.get("env")):
                if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", e):
                    raise ValueError(f"Biến môi trường sai dạng (KEY=value): {e}")
                args += ["--env", e]
            args += ["--transport", "stdio", "--scope", scope, name, "--", *cmd]
        else:
            raise ValueError("Transport phải là stdio, http hoặc sse.")
        return _claude(args, project)
    raise ValueError("Loại không hợp lệ.")


def remove(body: dict) -> dict:
    kind, scope, project, name = body.get("kind"), body.get("scope"), body.get("project"), str(body.get("name", ""))
    if kind == "mcp":
        if scope not in ("local", "project", "user") or not MCP_NAME_RE.match(name):
            raise ValueError("Không gỡ được MCP này từ đây (plugin hoặc managed).")
        return _claude(["mcp", "remove", name, "--scope", scope], project)
    if kind in ("skill", "agent"):
        root = _root_for(scope, project)
        where = Path(os.path.expanduser(str(body.get("where", "")).replace("~", str(HOME), 1))).resolve()
        allowed = [root / "skills", root / "agents", root / "commands"]
        if not any(a in where.parents for a in allowed) or not where.exists():
            raise ValueError("Đường dẫn không nằm trong thư mục skills/agents của scope này.")
        if kind == "skill" and where.name == "SKILL.md":
            where = where.parent
        dest = TRASH / time.strftime("%Y%m%d-%H%M%S") / scope / where.relative_to(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(where), str(dest))
        return {"ok": True, "trash": _short(dest)}
    raise ValueError("Loại không hợp lệ.")


def git_info(cwd: str | None) -> dict:
    """Branch ("chiến hào") of a folder: name, dirty file count, ahead/behind its upstream."""
    path = Path(os.path.expanduser(cwd or "")).resolve()
    if not cwd or not path.is_dir():
        return {"repo": False, "error": "Thư mục không tồn tại"}
    git = shutil.which("git")
    if not git:
        return {"repo": False, "error": "Không có lệnh git"}

    def run(*a):
        r = subprocess.run([git, "-C", str(path), *a], capture_output=True, text=True, timeout=3)
        return r.returncode, r.stdout.strip()
    try:
        code, branch = run("rev-parse", "--abbrev-ref", "HEAD")
        if code != 0:
            return {"repo": False}
        out = {"repo": True, "branch": branch, "detached": branch == "HEAD"}
        if out["detached"]:
            out["branch"] = run("rev-parse", "--short", "HEAD")[1]
        _, top = run("rev-parse", "--show-toplevel")
        out["root"] = _short(top)
        _, st = run("status", "--porcelain")
        out["dirty"] = len([l for l in st.splitlines() if l.strip()])
        code, up = run("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
        if code == 0:
            out["upstream"] = up
            code, lr = run("rev-list", "--left-right", "--count", "@{u}...HEAD")
            if code == 0 and lr:
                behind, ahead = (int(x) for x in lr.split()[:2])
                out.update(ahead=ahead, behind=behind)
        return out
    except (subprocess.TimeoutExpired, OSError):
        return {"repo": False, "error": "git không phản hồi"}


def _lines(v) -> list[str]:
    return [x.strip() for x in str(v or "").splitlines() if x.strip()]


def _claude(args: list[str], project: str | None) -> dict:
    exe = claude_bin()
    if not exe:
        raise ValueError("Không tìm thấy lệnh `claude` trong PATH.")
    cwd = Path(os.path.expanduser(project)).resolve() if project else HOME
    if not cwd.is_dir():
        cwd = HOME
    r = subprocess.run([exe, *args], cwd=str(cwd), capture_output=True, text=True, timeout=60)
    out = (r.stdout + r.stderr).strip()
    if r.returncode != 0:
        raise ValueError(out[-600:] or f"claude {' '.join(args[:2])} lỗi (exit {r.returncode})")
    return {"ok": True, "output": out[-600:]}
