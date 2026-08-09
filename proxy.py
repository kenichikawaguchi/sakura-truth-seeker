"""
Cline (VS Code拡張) からのOpenAI互換リクエストを、さくらのAI Engineへ
そのまま転送する最小プロキシ。

Clineの「OpenAI Compatible」プロバイダ設定で、
  Base URL: http://localhost:8787/v1
  API Key : 任意の文字列でOK (このプロキシ自体は検証しない)
  Model    : このプロキシが強制的に SAKURA_MODEL に書き換える
と設定すれば、Cline → このプロキシ → さくらのAI Engine の順で流れる。

起動方法:
  pip install fastapi uvicorn httpx --break-system-packages
  export SAKURA_API_KEY=...
  export SAKURA_BASE_URL=https://api.ai.sakura.ad.jp/v1
  export SAKURA_MODEL=qwen3-coder   # コーディング用モデル
  uvicorn proxy:app --port 8787
"""
from __future__ import annotations

import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse

app = FastAPI()

SAKURA_BASE_URL = os.environ.get("SAKURA_BASE_URL", "https://api.ai.sakura.ad.jp/v1")
SAKURA_API_KEY = os.environ.get("SAKURA_API_KEY", "")
SAKURA_MODEL = os.environ.get("SAKURA_MODEL", "qwen3-coder")


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    # Clineが送ってくるモデル名を、さくらのAI Engine側のモデル名へ強制的に置換
    body["model"] = SAKURA_MODEL

    headers = {
        "Authorization": f"Bearer {SAKURA_API_KEY}",
        "Content-Type": "application/json",
    }
    url = f"{SAKURA_BASE_URL.rstrip('/')}/chat/completions"
    stream = bool(body.get("stream"))

    client = httpx.AsyncClient(timeout=600)

    if not stream:
        resp = await client.post(url, headers=headers, json=body)
        data = resp.json()
        await client.aclose()
        return JSONResponse(content=data, status_code=resp.status_code)

    async def event_gen():
        async with client.stream("POST", url, headers=headers, json=body) as resp:
            async for chunk in resp.aiter_bytes():
                yield chunk
        await client.aclose()

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.get("/v1/models")
async def list_models():
    # Cline側のモデル一覧取得に応答するダミーエンドポイント
    return {
        "object": "list",
        "data": [{"id": SAKURA_MODEL, "object": "model"}],
    }
