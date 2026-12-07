#!/usr/bin/env python3
"""把 hulatu.com 的最新文章刷进 README 的自动更新区块。

只用标准库，GitHub Actions 的 ubuntu runner 自带 python3 就能跑。
本地手工运行：/usr/bin/python3 .github/scripts/update_posts.py
"""

from __future__ import annotations

import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FEED_URL = "https://hulatu.com/index.xml"
README = Path(__file__).resolve().parents[2] / "README.md"
LIMIT = 3
TZ = ZoneInfo("Asia/Shanghai")
START = "<!-- LATEST_POSTS:START -->"
END = "<!-- LATEST_POSTS:END -->"


def fetch(url: str, attempts: int = 3) -> bytes:
    last_error: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "hulatu-profile-readme/1.0 (+https://hulatu.com/)"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception as exc:  # 网络问题统一重试
            last_error = exc
            if i < attempts:
                time.sleep(5 * i)
    raise RuntimeError(f"抓取 {url} 失败：{last_error}")


def latest_items(xml_bytes: bytes) -> list[tuple[str, str, str]]:
    root = ET.fromstring(xml_bytes)
    rows = []
    for item in root.findall("./channel/item"):
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            date = published.astimezone(TZ).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            date = ""
        rows.append((date, title, link))
    return rows[:LIMIT]


def render(rows: list[tuple[str, str, str]]) -> str:
    lines = []
    for date, title, link in rows:
        suffix = f" · {date}" if date else ""
        lines.append(f"- [{title}]({link}){suffix}")
    return "\n".join(lines)


def update_readme(block: str) -> bool:
    text = README.read_text(encoding="utf-8")
    start = text.find(START)
    end = text.find(END)
    if start == -1 or end == -1 or end < start:
        raise SystemExit(f"README 里找不到 {START} / {END} 标记")
    new_text = text[: start + len(START)] + "\n\n" + block + "\n\n" + text[end:]
    if new_text == text:
        return False
    README.write_text(new_text, encoding="utf-8")
    return True


def main() -> int:
    try:
        data = fetch(FEED_URL)
    except RuntimeError as exc:
        print(f"::warning::{exc}；保留上一次的内容")
        return 0

    rows = latest_items(data)
    if not rows:
        print("::warning::RSS 里没有解析到文章；保留上一次的内容")
        return 0

    changed = update_readme(render(rows))
    print("README 已更新" if changed else "README 无变化")
    return 0


if __name__ == "__main__":
    sys.exit(main())
