#!/usr/bin/env python3
"""把 GitHub 上的仓库列表和人工笔记合并成 data/repos.json，并写回 index.html 的内嵌快照。

用法：
    python3 scripts/sync.py            # 先请求 GitHub API，失败则用 data/github-raw.json
    python3 scripts/sync.py --offline  # 不联网，直接用 data/github-raw.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "github-raw.json"
META = ROOT / "data" / "meta.json"
OUT = ROOT / "data" / "repos.json"
HTML = ROOT / "dist" / "index.html"

USER = "Bullobis"
API = f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed"
UA = {"User-Agent": f"{USER}-repo-index", "Accept": "application/vnd.github+json"}


def fetch_api() -> list[dict] | None:
    headers = dict(UA)
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[sync] GitHub API 不可用：{exc}", file=sys.stderr)
        return None
    if not isinstance(data, list):
        print(f"[sync] GitHub API 返回了意外内容：{str(data)[:120]}", file=sys.stderr)
        return None
    return data


def fnv1a(text: str) -> int:
    h = 2166136261
    for byte in text.encode("utf-8"):
        h ^= byte
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def simplify(raw: list[dict], meta: dict) -> list[dict]:
    excluded = {n.lower() for n in meta.get("_exclude", [])}
    repos = []
    for r in raw:
        if r.get("fork") or r.get("private"):
            continue
        name = r["name"]
        if name.lower() in excluded:
            continue
        m = meta.get(name, {})
        spdx = (r.get("license") or {}).get("spdx_id") or ""
        license_text = m.get("licenseText") or ("" if spdx in ("", "NOASSERTION") else spdx) or "未声明"
        links = [{"label": "在 GitHub 打开", "href": r["html_url"]}]
        for extra in m.get("links", []):
            if extra["href"] != r["html_url"] and all(extra["href"] != x["href"] for x in links):
                links.append(extra)
        repos.append(
            {
                "name": name,
                "desc": (r.get("description") or "").strip(),
                "note": m.get("note", ""),
                "lang": r.get("language") or "",
                "stars": r.get("stargazers_count", 0),
                "forks": r.get("forks_count", 0),
                "issues": r.get("open_issues_count", 0),
                "sizeKb": r.get("size", 0),
                "created": (r.get("created_at") or "")[:10],
                "pushed": (r.get("pushed_at") or "")[:10],
                "pushedAt": r.get("pushed_at") or "",
                "license": spdx,
                "licenseText": license_text,
                "topics": r.get("topics") or [],
                "links": links,
            }
        )
    repos.sort(key=lambda x: (x["pushedAt"], x["stars"]), reverse=True)
    return repos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="不请求 GitHub API")
    args = ap.parse_args()

    raw = None if args.offline else fetch_api()
    if raw is None:
        if not RAW.exists():
            print("[sync] 没有可用的 data/github-raw.json", file=sys.stderr)
            return 1
        raw = json.loads(RAW.read_text(encoding="utf-8"))
        source = "本地快照"
    else:
        RAW.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        source = "GitHub API"

    meta = json.loads(META.read_text(encoding="utf-8"))
    repos = simplify(raw, meta)
    OUT.write_text(json.dumps(repos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()  # 北京时间
    (ROOT / "data" / "synced.txt").write_text(today + "\n", encoding="utf-8")

    if HTML.exists():
        html = HTML.read_text(encoding="utf-8")
        payload = json.dumps(repos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        new_html, n = re.subn(
            r'(<script id="repo-data" type="application/json">).*?(</script>)',
            lambda m: m.group(1) + payload + m.group(2),
            html,
            count=1,
            flags=re.S,
        )
        if n == 0:
            print("[sync] index.html 里没找到 repo-data 数据块", file=sys.stderr)
            return 1
        # 页面里只放排除仓库名的 32 位 FNV-1a 哈希，不把名字写进公开源码
        exclude_payload = json.dumps(sorted(fnv1a(n.lower()) for n in meta.get("_exclude", [])))
        new_html, n2 = re.subn(
            r'(<script id="repo-exclude" type="application/json">).*?(</script>)',
            lambda m: m.group(1) + exclude_payload + m.group(2),
            new_html,
            count=1,
            flags=re.S,
        )
        if n2 == 0:
            print("[sync] index.html 里没找到 repo-exclude 数据块", file=sys.stderr)
            return 1
        new_html, n3 = re.subn(r'(<dd id="s-synced">)[^<]*(</dd>)', rf"\g<1>{today}\g<2>", new_html, count=1)
        if n3 == 0:
            print("[sync] index.html 里没找到 s-synced 日期标记", file=sys.stderr)
            return 1
        HTML.write_text(new_html, encoding="utf-8")

    print(f"[sync] 来源：{source}，{len(repos)} 个仓库，日期 {today}")
    for r in repos:
        print(f"  - {r['name']:<18} {r['lang']:<12} ★{r['stars']:<3} pushed {r['pushed']}  note={'有' if r['note'] else '无'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())