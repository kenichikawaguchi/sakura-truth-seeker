"""
Sakura-Truth-Seeker: さくらのAI Engine クライアント

OpenAI互換の /v1/chat/completions エンドポイントに対して、整形済みの
巨大プロンプトを「1リクエスト」で送信する。TTFT計測のためストリーミング
にも対応する。
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class SakuraResponse:
    text: str
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    ttft_sec: Optional[float]
    total_sec: float


def call_sakura_ai_engine(
    prompt: str,
    base_url: str,
    api_key: str,
    model: str,
    stream: bool = True,
    timeout: int = 600,
) -> SakuraResponse:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": stream,
    }

    start = time.monotonic()
    first_token_at = None
    full_text = []

    if not stream:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        total = time.monotonic() - start
        choices = data.get("choices") or []
        if not choices:
            raise ValueError(f"さくらのAI Engineからのレスポンスにchoicesが含まれていません: {data}")
        text = choices[0]["message"]["content"]
        usage = data.get("usage", {})
        return SakuraResponse(
            text=text,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            ttft_sec=None,
            total_sec=total,
        )

    import json

    with requests.post(
        url, headers=headers, json=payload, timeout=timeout, stream=True
    ) as resp:
        resp.raise_for_status()
        # 注意: iter_lines(decode_unicode=True) は使わないこと。
        # チャンク境界でマルチバイトUTF-8文字(日本語など)が分断されると
        # デコードが破綻し、JSONDecodeError("Unterminated string...")
        # を引き起こす。改行(\n)はUTF-8では単独バイトで表現されるため、
        # バイト列のまま行分割してから行ごとにdecode("utf-8")する方が安全。
        for raw_line in resp.iter_lines(decode_unicode=False):
            if not raw_line:
                continue
            line = raw_line.decode("utf-8")
            if not line.startswith("data:"):
                continue
            data_str = line[len("data:"):].strip()
            if data_str == "[DONE]":
                break

            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                # 万一まだ壊れたチャンクが来ても、1行分だけ読み飛ばして継続する
                print(f"[sakura_client] skip malformed SSE line: {data_str[:80]!r}")
                continue

            # ストリーム冒頭・末尾には、usage情報のみでchoicesが空配列の
            # イベントが混ざることがある(OpenAI互換APIでよくあるパターン)。
            # その場合はcontentを含まないので単にスキップする。
            choices = chunk.get("choices") or []
            if not choices:
                continue

            delta = choices[0].get("delta", {})
            # Kimi-K2.6は思考モデルのため、本文(content)より前に
            # reasoning/reasoning_content フィールドが先にストリームされる。
            # レポートに使うのは本文のみなのでcontentだけを拾う。
            piece = delta.get("content")
            if piece:
                if first_token_at is None:
                    first_token_at = time.monotonic()
                full_text.append(piece)

    total = time.monotonic() - start
    ttft = (first_token_at - start) if first_token_at else None
    return SakuraResponse(
        text="".join(full_text),
        input_tokens=None,
        output_tokens=None,
        ttft_sec=ttft,
        total_sec=total,
    )
