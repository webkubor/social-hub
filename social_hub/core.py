from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "accounts": "data/accounts.json",
    "database": "data/social_hub.db",
    "content_root": "content",
    "inbox": "content/inbox/thoughts.md",
    "review": "data/review/review.json",
    "replies": "data/review/replies.jsonl",
    "state_root": "~/.local/state",
    "providers": {
        "review_decide": [],
        "juejin_publish": [],
    },
}

NOTE_KINDS = {"idea", "prompt", "project", "release"}
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
THOUGHT_RE = re.compile(r"^- (\d{4}-\d{2}-\d{2})(?: \d{2}:\d{2})? (.+)$")


def data_dir() -> Path:
    configured = os.environ.get("SOCIAL_HUB_DATA_DIR")
    root = Path(configured).expanduser() if configured else Path.home() / ".local" / "share" / "social-hub"
    return root.resolve()


def load_config(root: Path | None = None) -> dict[str, Any]:
    base = root or data_dir()
    config = json.loads(json.dumps(DEFAULT_CONFIG))
    config_path = base / "config.json"
    if config_path.exists():
        private = json.loads(config_path.read_text(encoding="utf-8"))
        for key, value in private.items():
            if key == "providers" and isinstance(value, dict):
                config["providers"].update(value)
            else:
                config[key] = value
    return config


def resolve_path(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return fallback


def identities(root: Path, config: dict[str, Any]) -> list[dict[str, Any]]:
    manifest = read_json(resolve_path(root, config["accounts"]), {})
    return manifest.get("strategy", {}).get("idMatrix", {}).get("identities", [])


def accounts(root: Path, config: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    manifest = read_json(resolve_path(root, config["accounts"]), {})
    strategy = manifest.get("strategy", {}).get("core", "")
    rows = []
    for item in manifest.get("accounts", []):
        rows.append(
            {
                "name": item.get("name", ""),
                "platform": item.get("platform", ""),
                "fans": int(item.get("fans", 0) or 0),
                "status": item.get("status", ""),
                "star": bool(item.get("star", False)),
                "role": item.get("role", ""),
            }
        )
    return strategy, rows


def drafts(root: Path, config: dict[str, Any], limit: int = 10) -> dict[str, Any]:
    content_root = resolve_path(root, config["content_root"])
    found: list[dict[str, str]] = []
    if content_root.exists():
        for path in content_root.rglob("*.md"):
            relative = path.relative_to(content_root)
            if "drafts" not in relative.parts or path.name.lower() == "readme.md":
                continue
            title = path.stem
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            match = DATE_RE.search(path.name)
            found.append(
                {
                    "path": str(Path(config["content_root"]) / relative),
                    "title": title,
                    "date": match.group(1) if match else "",
                }
            )
    found.sort(key=lambda item: (item["date"], item["path"]), reverse=True)
    return {"total": len(found), "recent": found[:limit]}


def inbox(root: Path, config: dict[str, Any]) -> dict[str, Any]:
    path = resolve_path(root, config["inbox"])
    result: dict[str, Any] = {"pending": 0, "used": 0, "recent": []}
    if not path.exists():
        return result
    items = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = THOUGHT_RE.match(line)
        if not match:
            continue
        body = match.group(2).strip()
        used = body.startswith("✓")
        body = body.lstrip("✓ ").strip()
        kind = "idea"
        if body.startswith("[") and "]" in body:
            candidate, body = body[1:].split("]", 1)
            if candidate in NOTE_KINDS:
                kind = candidate
        body = body.strip()
        if not body:
            continue
        result["used" if used else "pending"] += 1
        items.append({"date": match.group(1), "kind": kind, "text": body, "used": used})
    result["recent"] = list(reversed(items[-8:]))
    return result


def review_items(root: Path, config: dict[str, Any]) -> list[dict[str, Any]]:
    payload = read_json(resolve_path(root, config["review"]), {"items": []})
    return [item for item in payload.get("items", []) if item.get("status", "待审") == "待审"]


def activity(root: Path, config: dict[str, Any], now: datetime) -> dict[str, Any]:
    result: dict[str, Any] = {
        "windowDays": 7,
        "posts": 0,
        "replies": 0,
        "days": [],
        "recent": [],
        "queue": {},
    }
    by_day = {}
    for offset in range(6, -1, -1):
        day = (now - timedelta(days=offset)).date().isoformat()
        row = {"date": day, "posts": 0, "replies": 0}
        result["days"].append(row)
        by_day[day] = row
    for item in review_items(root, config):
        status = item.get("status", "待审")
        result["queue"][status] = result["queue"].get(status, 0) + 1
    path = resolve_path(root, config["replies"])
    if not path.exists():
        return result
    recent = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        url = row.get("ReplyURL", "")
        if not isinstance(url, str) or not url.startswith("http"):
            continue
        kind = "post" if row.get("Kind") == "post" or row.get("Tier") == "own-post" else "reply"
        date = row.get("Date", "")
        if date in by_day:
            by_day[date][f"{kind}s"] += 1
            result[f"{kind}s"] += 1
        recent.append(
            {
                "date": date,
                "time": row.get("Time", ""),
                "kind": kind,
                "handle": row.get("Handle", ""),
                "text": row.get("ReplyText", ""),
                "url": url,
            }
        )
    recent.sort(key=lambda item: (item["date"], item["time"]), reverse=True)
    result["recent"] = recent[:12]
    return result


def jobs(config: dict[str, Any]) -> list[dict[str, Any]]:
    state_root = Path(config["state_root"]).expanduser().resolve()
    rows = []
    for path in sorted((state_root / "social-hub").glob("*.status.json")):
        payload = read_json(path, {})
        rows.append(
            {
                "job": payload.get("job", path.stem),
                "status": payload.get("status", "unknown"),
                "exit": payload.get("commandExit"),
                "startedAt": payload.get("startedAt", ""),
                "finishedAt": payload.get("finishedAt", ""),
                "error": payload.get("error", ""),
            }
        )
    return rows


def snapshot(root: Path | None = None, now: datetime | None = None) -> dict[str, Any]:
    base = root or data_dir()
    config = load_config(base)
    generated = now or datetime.now(timezone.utc).astimezone()
    warnings = []
    manifest_path = resolve_path(base, config["accounts"])
    if not manifest_path.exists():
        warnings.append(f"账号清单不存在：{manifest_path}")
    strategy, account_rows = accounts(base, config)
    return {
        "generatedAt": generated.isoformat(timespec="seconds"),
        "dir": str(base),
        "strategy": strategy,
        "accounts": account_rows,
        "drafts": drafts(base, config),
        "inbox": inbox(base, config),
        "x": activity(base, config, generated),
        "jobs": jobs(config),
        "warnings": warnings,
    }


def append_note(root: Path, kind: str, text: str, now: datetime | None = None) -> Path:
    if kind not in NOTE_KINDS:
        raise ValueError("kind must be idea, prompt, project, or release")
    body = text.strip()
    if not body or len(body) > 2000:
        raise ValueError("text must contain 1 to 2000 characters")
    config = load_config(root)
    path = resolve_path(root, config["inbox"])
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(timezone.utc).astimezone()).strftime("%Y-%m-%d %H:%M")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"- {stamp} [{kind}] {body}\n")
    return path


def publish_jobs(root: Path, config: dict[str, Any]) -> dict[str, Any]:
    path = resolve_path(root, config["database"])
    if not path.exists():
        return {"ok": False, "error": "本地数据库不存在", "jobs": []}
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
            table = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('publish_jobs','juejin_jobs') ORDER BY name"
            ).fetchone()
            if not table:
                return {"ok": True, "jobs": []}
            name = table[0]
            rows = connection.execute(
                f"SELECT id, title, status, public_url, abstract, tags, updated_at FROM {name} "
                "ORDER BY CASE WHEN status IN ('submitting','reviewing') THEN 0 WHEN status='queued' THEN 1 ELSE 2 END, title"
            ).fetchall()
    except sqlite3.Error as error:
        return {"ok": False, "error": str(error), "jobs": []}
    keys = ("id", "title", "status", "public_url", "abstract", "tags", "updated_at")
    return {"ok": True, "jobs": [dict(zip(keys, row)) for row in rows]}


def render_markdown(markdown: str, title: str) -> str:
    body = []
    for line in markdown.splitlines():
        escaped = html.escape(line)
        if escaped.startswith("## "):
            body.append(f"<h2>{escaped[3:]}</h2>")
        elif escaped.startswith("# "):
            continue
        elif escaped.startswith("- "):
            body.append(f"<li>{escaped[2:]}</li>")
        elif escaped.strip():
            body.append(f"<p>{escaped}</p>")
    return f"<article><h1>{html.escape(title)}</h1>{''.join(body)}</article>"


def draft(root: Path, relative_path: str, config: dict[str, Any]) -> dict[str, Any]:
    content_root = resolve_path(root, config["content_root"])
    content_prefix = Path(config["content_root"]).name
    requested = Path(relative_path)
    if requested.parts and requested.parts[0] == content_prefix:
        requested = Path(*requested.parts[1:])
    target = (content_root / requested).resolve()
    if content_root not in target.parents or target.suffix.lower() != ".md":
        raise ValueError("draft must be a Markdown file under content_root")
    raw = target.read_text(encoding="utf-8")
    title = target.stem
    author = ""
    date = ""
    body = raw
    if raw.startswith("---\n"):
        end = raw.find("\n---", 4)
        if end > 0:
            frontmatter = raw[4:end]
            body = raw[end + 4 :].lstrip("\r\n")
            for line in frontmatter.splitlines():
                key, separator, value = line.partition(":")
                if not separator:
                    continue
                key = key.strip().lower()
                value = value.strip()
                if key == "title":
                    title = value
                elif key == "author":
                    author = value
                elif key in {"date", "created"}:
                    date = value
    if title == target.stem:
        for line in body.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
    return {
        "ok": True,
        "path": str(Path(config["content_root"]) / requested),
        "title": title,
        "author": author,
        "date": date,
        "category": "",
        "raw": raw,
        "html": render_markdown(body, title),
    }


def run_provider(root: Path, name: str, values: dict[str, str]) -> subprocess.CompletedProcess[str]:
    config = load_config(root)
    command = config.get("providers", {}).get(name)
    if not command:
        raise ValueError(f"provider is not configured: {name}")
    argv = [str(part).format(**values) for part in command]
    return subprocess.run(argv, cwd=root, text=True, capture_output=True, check=False)


def _all_review_items(root: Path, config: dict[str, Any]) -> list[dict[str, Any]]:
    payload = read_json(resolve_path(root, config["review"]), {"items": []})
    items = payload.get("items", [])
    return items if isinstance(items, list) else []


def _reply_ledger(root: Path, config: dict[str, Any]) -> list[dict[str, Any]]:
    path = resolve_path(root, config["replies"])
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def decision_evidence(root: Path, config: dict[str, Any], item_id: str, decision: str) -> dict[str, Any]:
    item = next((row for row in _all_review_items(root, config) if str(row.get("id")) == item_id), None)
    if item is None:
        return {"id": item_id, "status": "unknown", "outcome": "unknown", "ok": False, "summary": "结果待核实，请勿重发"}
    status = str(item.get("status", "unknown"))
    public_url = item.get("publishedUrl") if isinstance(item.get("publishedUrl"), str) else ""
    if decision == "reject" and status in {"rejected", "dropped"}:
        return {"id": item_id, "status": status, "outcome": "rejected", "ok": True, "summary": f"#{item_id} 已丢弃"}
    if decision == "approve" and status == "published" and public_url.startswith("https://"):
        ledger_match = any(
            str(row.get("queueId")) == item_id
            and row.get("replyText") == item.get("text")
            and row.get("replyUrl") == public_url
            for row in _reply_ledger(root, config)
        )
        if ledger_match:
            return {
                "id": item_id,
                "status": status,
                "outcome": "publisher_reported",
                "ok": True,
                "publicUrl": public_url,
                "summary": f"#{item_id} 发布器报告已发送（队列与台账一致）",
            }
    if status in {"待审", "pending"}:
        return {"id": item_id, "status": status, "outcome": "blocked", "ok": False, "summary": f"#{item_id} 未发送（{status}）"}
    return {"id": item_id, "status": status, "outcome": "unknown", "ok": False, "summary": f"#{item_id} 结果待核实，请勿重发"}


def _last_json_line(output: str) -> dict[str, Any] | None:
    for line in reversed(output.splitlines()):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    return None


def publish_evidence(root: Path, config: dict[str, Any], job_id: str, output: str) -> dict[str, Any]:
    report = _last_json_line(output)
    jobs = publish_jobs(root, config)
    job = next((row for row in jobs.get("jobs", []) if str(row.get("id")) == job_id), None)
    if job is None:
        return {"jobId": job_id, "outcome": "unknown", "ok": False, "summary": "发布结果未确认，请核对平台及台账后再操作。"}
    state = str(job.get("status", "unknown"))
    public_url = str(job.get("public_url") or "")
    if state == "published" and public_url.startswith("https://"):
        return {
            "jobId": job_id,
            "state": state,
            "outcome": "published",
            "ok": True,
            "publicUrl": public_url,
            "report": report,
            "summary": f"已核验公开内容：{job.get('title', '')}",
        }
    if state in {"submitting", "reviewing"}:
        return {
            "jobId": job_id,
            "state": state,
            "outcome": "unknown",
            "ok": False,
            "report": report,
            "summary": "内容在提交或审核中，尚未确认公开；不要重复提交。",
        }
    return {
        "jobId": job_id,
        "state": state,
        "outcome": "blocked",
        "ok": False,
        "report": report,
        "summary": f"本次未发布：{state}",
    }


def doctor(root: Path | None = None) -> dict[str, Any]:
    base = root or data_dir()
    config = load_config(base)
    checks = []
    for key in ("accounts", "database", "content_root"):
        path = resolve_path(base, config[key])
        checks.append({"name": key, "path": str(path), "ok": path.exists()})
    providers = []
    for name, command in config.get("providers", {}).items():
        providers.append({"name": name, "configured": bool(command)})
    return {"ok": all(item["ok"] for item in checks), "dataDir": str(base), "checks": checks, "providers": providers}
