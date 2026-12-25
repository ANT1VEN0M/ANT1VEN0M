#!/usr/bin/env python3
"""Refresh the profile's project versions and download links from GitHub Releases."""
from __future__ import annotations
import json, os, urllib.error, urllib.request

OWNER = "ANT1VEN0M"
PROJECTS = [
    ("Bunker VPN · Android", "BunkerVPN", "Android VPN-клиент на Xray Core."),
    ("OnPulse", "OnPulse", "Android VPN-клиент на Xray с подписками, проверками сервисов и Auto."),
    ("Bunker Parser", "BunkerParser", "Проверка прокси через Xray и Mihomo; Android и Desktop."),
    ("BunkerPing", "BunkerPing", "Подбор маршрута WARP / AmneziaWG / WireGuard / MASQUE под сеть и игровые профили; Android и Desktop."),
    ("Bunker URL Test", "Bunker-Url-Test", "Монитор доступности сайтов и сервисов, история и уведомления."),
    ("Bunker VPN · Windows", "BunkerVPN-Windows", "Windows VPN-клиент с диагностикой и управлением подключением."),
    ("Bunker Auto Engine", "Bunker-Auto-Engine", "Автоматизация обработки VPN-подписок и сетевых проверок."),
    ("Bunker Clipboard · Windows", "Bunker-Clipboard", "Лёгкая история буфера обмена для Windows 10/11."),
    ("Bunker Clipboard · Android", "Bunker-Clipboard-Android", "Локальная история текста для Android."),
]
START = "<!-- AUTO_PROJECT_RELEASES_START -->"
END = "<!-- AUTO_PROJECT_RELEASES_END -->"

def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ANT1VEN0M-profile-release-updater",
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
    })
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def make_block():
    rows, downloads = [], []
    for display, repo, description in PROJECTS:
        try:
            release = api(f"/repos/{OWNER}/{repo}/releases/latest")
            tag = release.get("tag_name") or "без тега"
            version = tag.lstrip("vV") or tag
            rows.append(f"| [**{display}**](https://github.com/{OWNER}/{repo}) | {description} | **{version}** | [Релиз]({release['html_url']}) |")
            assets = release.get("assets", [])
            files = [
                a for a in assets
                if (
                    a.get("name", "").lower().endswith((".apk", ".exe", ".msi", ".zip"))
                    or a.get("name", "").lower().endswith(("-linux-amd64", "-linux-arm64"))
                )
                and not (a.get("name", "").lower().endswith(".apk") and any(flag in a.get("name", "").lower() for flag in ("debug", "unsigned")))
            ]
            links = [f"[{a['name']}]({a['browser_download_url']})" for a in files[:4]]
            downloads.append(f"- **{display} · {version}:** " + (" · ".join(links) if links else f"[страница релиза]({release['html_url']})"))
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            rows.append(f"| [**{display}**](https://github.com/{OWNER}/{repo}) | {description} | Релиз не опубликован | [Репозиторий](https://github.com/{OWNER}/{repo}) |")
            downloads.append(f"- **{display}:** публичный релиз пока не опубликован.")
    return "\n".join([
        START, "## 🚀 Основные проекты и актуальные версии", "",
        "Версии и ссылки берутся из последних опубликованных стабильных GitHub Releases. Черновики и prerelease не учитываются.", "",
        "| Проект | Назначение | Версия | Релиз |", "|---|---|---:|---|", *rows, "",
        "### 📥 Скачать", "", *downloads, "",
        "> Автоматизация обновляет только сведения о релизах и загрузках. Описания функций поддерживаются отдельно. Если релиз не опубликован, профиль не придумывает версию или ссылку.",
        END,
    ])

def main():
    with open("README.md", encoding="utf-8") as f:
        content = f.read()
    if content.count(START) != 1 or content.count(END) != 1:
        raise SystemExit("README markers missing or duplicated; refusing to overwrite content")
    left = content.index(START)
    right = content.index(END) + len(END)
    new = content[:left] + make_block() + content[right:]
    if new == content:
        print("Profile is already up to date.")
        return
    with open("README.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    print("Updated release versions and download links in README.md")

if __name__ == "__main__":
    main()
