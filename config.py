"""
Sakura-Truth-Seeker: 設定モジュール

環境変数から必要な設定を読み込む。
  TAVILY_API_KEY   : Tavily Search API キー
  SAKURA_API_KEY    : さくらのAI Engine APIキー
  SAKURA_BASE_URL   : さくらのAI Engine エンドポイント (OpenAI互換, デフォルト値あり)
  SAKURA_MODEL      : 分析に使うLong Context対応モデル名 (例: preview/Kimi-K2.6 系)
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

# main.py / proxy.py どちらのエントリポイントからでも、このモジュールを
# importした時点で .env が読み込まれる。
# カレントディレクトリの .env を探す。override=False なので、既にシェルで
# exportされている環境変数があればそちらを優先する。
load_dotenv(override=False)


@dataclass(frozen=True)
class Settings:
    tavily_api_key: str
    sakura_api_key: str
    sakura_base_url: str
    sakura_model: str
    max_context_tokens: int
    max_search_results: int


def load_settings() -> Settings:
    return Settings(
        tavily_api_key=os.environ.get("TAVILY_API_KEY", ""),
        sakura_api_key=os.environ.get("SAKURA_API_KEY", ""),
        sakura_base_url=os.environ.get(
            "SAKURA_BASE_URL", "https://api.ai.sakura.ad.jp/v1"
        ),
        sakura_model=os.environ.get("SAKURA_MODEL", "preview/Kimi-K2.6"),
        # モデルのコンテキストウィンドウ上限。事前に公式ドキュメントで確認して調整すること。
        max_context_tokens=int(os.environ.get("MAX_CONTEXT_TOKENS", "120000")),
        max_search_results=int(os.environ.get("MAX_SEARCH_RESULTS", "80")),
    )
