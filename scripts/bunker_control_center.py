#!/usr/bin/env python3
"""Bunker Control Center: read-only GitHub health collector and optional Telegram notifier."""
from __future__ import annotations
import argparse, datetime as dt, json, os, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

OWNER = "ANT1VEN0M"
REPOS = [
    "BunkerVPN", "BunkerParser", "Bunker-Auto-Engine", "BunkerVPN-Windows",
    "Bunker-Url-Test", "OnPulse", "BunkerPing", "Bunker-Clipboard",
    "Bunker-Clipboard-Android", "ANT1VEN0M",
]
API = "https://api.github.com"
ROOT = Path(__file__).resolve().parents[1]
STATUS_FILE = ROOT / "status" / "bunker-status.json"
REPORT_DIR = ROOT / "reports" / "weekly"

def request_json(url: str, token: str | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Bunker-Control-Center/1.0", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)

def iso_now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

def collect(repo: str, token: str | None, current_run_id: str | None = None):
    base = f"{API}/repos/{OWNER}/{repo}"
    item = {"name": repo, "url": f"https://github.com/{OWNER}/{repo}", "status": "unknown", "latest_run": None, "latest_release": None, "error": None}
    try:
        meta = request_json(base, token)
        item["default_branch"] = meta.get("default_branch")
        item["visibility"] = meta.get("visibility")
        item["archived"] = meta.get("archived", False)
        runs = request_json(base + "/actions/runs?branch=" + urllib.parse.quote(meta.get("default_branch", "main")) + "&per_page=10", token).get("workflow_runs", [])
        if current_run_id:
            runs = [r for r in runs if str(r.get("id")) != str(current_run_id)]
        if runs:
            run = runs[0]
            item["latest_run"] = {k: run.get(k) for k in ("id", "name", "status", "conclusion", "created_at", "updated_at", "html_url", "head_branch")}
            if run.get("status") != "completed":
                item["status"] = "running"
            elif run.get("conclusion") == "success":
                item["status"] = "healthy"
            elif run.get("conclusion") in ("failure", "timed_out", "startup_failure", "action_required"):
                item["status"] = "critical"
            else:
                item["status"] = "warning"
        else:
            item["status"] = "no_runs"
        releases = request_json(base + "/releases?per_page=1", token)
        if releases:
            rel = releases[0]
            item["latest_release"] = {"tag_name": rel.get("tag_name"), "published_at": rel.get("published_at"), "html_url": rel.get("html_url")}
        return item
    except Exception as exc:
        item["status"] = "unknown"
        item["error"] = f"{type(exc).__name__}: {str(exc)[:240]}"
        return item

def telegram_send(token: str, chat_id: str, message: str):
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": message, "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data, headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Bunker-Control-Center/1.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        payload = json.load(response)
    if not payload.get("ok"):
        raise RuntimeError("Telegram API rejected sendMessage")
    return True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weekly", action="store_true", help="write and send weekly summary")
    args = parser.parse_args()
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    old = {}
    if STATUS_FILE.exists():
        try: old = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError): old = {}
    already = set(old.get("notified_alerts", []))
    current_run_id = os.getenv("GITHUB_RUN_ID")
    projects = [collect(name, token, current_run_id if name == OWNER else None) for name in REPOS]
    critical = [p for p in projects if p["status"] == "critical"]
    pending = []
    for p in critical:
        run_id = (p.get("latest_run") or {}).get("id")
        key = f'{p["name"]}:{run_id}'
        if run_id and key not in already:
            pending.append((key, p))
    report = {
        "schema_version": 1, "generated_at": iso_now(), "owner": OWNER,
        "summary": {
            "total": len(projects), "healthy": sum(p["status"] == "healthy" for p in projects),
            "critical": len(critical), "running": sum(p["status"] == "running" for p in projects),
            "warning": sum(p["status"] == "warning" for p in projects),
            "unknown": sum(p["status"] == "unknown" for p in projects),
            "no_runs": sum(p["status"] == "no_runs" for p in projects),
        },
        "projects": projects, "notified_alerts": sorted(already),
    }
    STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATUS_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    bot_token = os.getenv("BUNKER_TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("BUNKER_TELEGRAM_CHAT_ID")
    if bot_token and chat_id:
        for key, project in pending:
            run = project.get("latest_run") or {}
            message = "🚨 BUNKER CONTROL CENTER\nКритический сбой: " + project["name"] + "\nWorkflow: " + str(run.get("name") or "unknown") + "\nRun: " + str(run.get("html_url") or project["url"])
            try:
                telegram_send(bot_token, chat_id, message)
                already.add(key)
            except Exception as exc:
                print(f"Telegram alert failed for {project['name']}: {type(exc).__name__}: {exc}", file=sys.stderr)
        report["notified_alerts"] = sorted(already)[-100:]
        STATUS_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif pending:
        print("Telegram notifications are disabled: BUNKER_TELEGRAM_BOT_TOKEN and/or BUNKER_TELEGRAM_CHAT_ID are not configured.")

    if args.weekly:
        status_ru = {
            "healthy": "работает",
            "critical": "сбой",
            "running": "выполняется",
            "warning": "предупреждение",
            "unknown": "неизвестно",
            "no_runs": "нет запусков",
        }
        lines = ["# Bunker Control Center — еженедельный отчёт", "",
                 f"Дата формирования: {report['generated_at']}", "",
                 f"Всего проектов: {report['summary']['total']} | Работают: {report['summary']['healthy']} | Сбои: {report['summary']['critical']} | Выполняются: {report['summary']['running']} | Неизвестно: {report['summary']['unknown']}", "",
                 "| Проект | Состояние | Последний запуск | Последний релиз |", "|---|---|---|---|"]
        for p in projects:
            run, rel = p.get("latest_run") or {}, p.get("latest_release") or {}
            run_link = f"[{run.get('conclusion') or run.get('status')}]({run.get('html_url')})" if run.get("html_url") else "—"
            rel_text = f"[{rel.get('tag_name')}]({rel.get('html_url')})" if rel.get("tag_name") else "—"
            lines.append(f"| {p['name']} | {status_ru.get(p['status'], p['status'])} | {run_link} | {rel_text} |")
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        report_path = REPORT_DIR / "latest.md"
        report_path.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
        if bot_token and chat_id:
            msg = "📊 BUNKER CONTROL CENTER — еженедельный отчёт\\n" + "\\n".join(
                f"{p['name']}: {status_ru.get(p['status'], p['status'])}" for p in projects
            ) + (
                f"\\n\\nИтого: {report['summary']['healthy']} из {report['summary']['total']} проектов работают."
                f"\\nКритические сбои: {report['summary']['critical']}."
                f"\\nПредупреждения: {report['summary']['warning']}."
            )
            try: telegram_send(bot_token, chat_id, msg)
            except Exception as exc: print(f"Telegram weekly report failed: {exc}", file=sys.stderr)
        print(f"Weekly report written: {report_path}")
    print(json.dumps(report["summary"], ensure_ascii=False))

if __name__ == "__main__":
    main()
