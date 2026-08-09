"""
Sakura-Truth-Seeker: 情報収集モジュール (Tavily Search API)

指定キーワードに関連するWeb情報を大量に検索し、Markdown形式のテキストとして
まとめて返す。1件ごとに (title, url, content) を保持し、後段のプロンプト整形
モジュールに渡す。
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict
from typing import List

import requests

TAVILY_ENDPOINT = "https://api.tavily.com/search"


@dataclass
class SourceDoc:
    title: str
    url: str
    content: str

    def to_markdown(self, idx: int) -> str:
        return (
            f"### [{idx}] {self.title}\n"
            f"- URL: {self.url}\n\n"
            f"{self.content.strip()}\n"
        )


def _single_query(
    query: str, api_key: str, max_results: int, search_depth: str = "advanced"
) -> List[SourceDoc]:
    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_raw_content": True,
    }
    resp = requests.post(TAVILY_ENDPOINT, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    docs: List[SourceDoc] = []
    for item in data.get("results", []):
        content = item.get("raw_content") or item.get("content") or ""
        if not content.strip():
            continue
        docs.append(
            SourceDoc(
                title=item.get("title", "(no title)"),
                url=item.get("url", ""),
                content=content,
            )
        )
    return docs


def collect(
    queries: List[str],
    api_key: str,
    total_max_results: int = 80,
    per_query_max: int = 10,
    sleep_sec: float = 0.5,
) -> List[SourceDoc]:
    """複数クエリでTavily検索を行い、重複URLを除去して返す。"""
    seen_urls = set()
    all_docs: List[SourceDoc] = []

    for q in queries:
        remaining = total_max_results - len(all_docs)
        if remaining <= 0:
            break
        n = min(per_query_max, remaining)
        try:
            docs = _single_query(q, api_key, max_results=n)
        except requests.RequestException as e:
            print(f"[collector] query failed: {q!r} ({e})")
            continue

        for d in docs:
            if d.url in seen_urls:
                continue
            seen_urls.add(d.url)
            all_docs.append(d)

        time.sleep(sleep_sec)  # 無料枠のレート制限に配慮

    return all_docs


def dump_docs(docs: List[SourceDoc], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(d) for d in docs], f, ensure_ascii=False, indent=2)


def load_docs(path: str) -> List[SourceDoc]:
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [SourceDoc(**item) for item in raw]
