"""
Sakura-Truth-Seeker: コスト換算モジュール

さくらのAI Engine無償枠(リクエスト数課金)で処理したトークン量を、
他社の従量課金API(例: OpenAI GPT-4o)で処理した場合の想定コストに換算する。

料金は変動するため、USED_PRICE_TABLE は必ず最新の公式料金ページで
確認・更新してから記事に使用すること(本ファイルの値は記事執筆時点の目安)。
"""
from __future__ import annotations

from dataclasses import dataclass

USD_JPY = 150  # 概算レート。記事執筆時に最新レートへ更新すること。

# 1M tokens あたりのUSD価格 (input, output)。要最新確認。
PRICE_TABLE_PER_MTOK_USD = {
    "gpt-4o": (2.5, 10.0),
}


@dataclass
class CostEstimate:
    model: str
    input_tokens: int
    output_tokens: int
    usd: float
    jpy: float


def estimate_equivalent_cost(
    input_tokens: int, output_tokens: int, model: str = "gpt-4o"
) -> CostEstimate:
    in_price, out_price = PRICE_TABLE_PER_MTOK_USD[model]
    usd = (input_tokens / 1_000_000) * in_price + (
        output_tokens / 1_000_000
    ) * out_price
    return CostEstimate(
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        usd=usd,
        jpy=usd * USD_JPY,
    )


def project_full_campaign(
    per_request_input_tokens: int,
    per_request_output_tokens: int,
    total_requests: int = 3000,
    model: str = "gpt-4o",
) -> CostEstimate:
    return estimate_equivalent_cost(
        per_request_input_tokens * total_requests,
        per_request_output_tokens * total_requests,
        model=model,
    )
