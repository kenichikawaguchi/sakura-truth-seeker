"""
Sakura-Truth-Seeker CLI

使い方:
  # 本番実行 (Tavily + さくらのAI Engineに実際にアクセス)
  python main.py --topic "Silicon Valley AI engineering trends 2026" \\
      --query "Silicon Valley AI coding tools 2026" \\
      --query "how Silicon Valley engineers use AI agents" \\
      --out report.md

  # ドライラン (APIキー不要。収集/整形ロジックだけをモックデータで確認)
  python main.py --topic "..." --query "..." --dry-run --out report.md
"""
from __future__ import annotations

import argparse
import sys

from config import load_settings
from collector import collect, SourceDoc, dump_docs
from prompt_builder import build_prompt, prompt_stats
from sakura_client import call_sakura_ai_engine
from cost_calc import estimate_equivalent_cost, project_full_campaign


def mock_docs(n: int = 12) -> list[SourceDoc]:
    """--dry-run 用のダミー情報源。ネットワーク接続なしで整形ロジックを検証する。"""
    return [
        SourceDoc(
            title=f"Dummy Source {i}",
            url=f"https://example.com/article-{i}",
            content=(
                f"This is placeholder content number {i} used to verify the "
                "prompt-building and token-budget logic without calling any "
                "external API. " * 40
            ),
        )
        for i in range(1, n + 1)
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Sakura-Truth-Seeker")
    parser.add_argument("--topic", required=True, help="調査テーマ")
    parser.add_argument(
        "--query", action="append", dest="queries", required=True,
        help="Tavily検索クエリ (複数指定可)",
    )
    parser.add_argument("--out", default="report.md", help="レポート出力先")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="外部APIを呼ばず、モックデータでパイプラインを検証する",
    )
    parser.add_argument(
        "--save-docs", default=None, help="収集した生データをJSONで保存するパス"
    )
    args = parser.parse_args()

    settings = load_settings()

    # --- 1. 情報収集 ---
    if args.dry_run:
        print("[main] dry-run: モックデータで情報収集をスキップ")
        docs = mock_docs()
    else:
        if not settings.tavily_api_key:
            print("ERROR: TAVILY_API_KEY が設定されていません", file=sys.stderr)
            return 1
        print(f"[main] Tavilyで{len(args.queries)}クエリを検索中...")
        docs = collect(
            args.queries,
            api_key=settings.tavily_api_key,
            total_max_results=settings.max_search_results,
        )
    print(f"[main] 収集した情報源: {len(docs)}件")

    if args.save_docs:
        dump_docs(docs, args.save_docs)
        print(f"[main] 生データを {args.save_docs} に保存")

    if not docs:
        print("ERROR: 情報源が0件のため中断します", file=sys.stderr)
        return 1

    # --- 2. プロンプト整形 ---
    prompt, used_docs = build_prompt(
        docs, topic=args.topic, max_context_tokens=settings.max_context_tokens
    )
    stats = prompt_stats(prompt)
    print(
        f"[main] プロンプト整形完了: 使用ドキュメント {used_docs}/{len(docs)}件, "
        f"約{stats['estimated_tokens']:,}トークン ({stats['chars']:,}文字)"
    )

    # --- 3. AI分析 (1リクエスト) ---
    if args.dry_run:
        print("[main] dry-run: さくらのAI Engineへの送信をスキップ")
        report_body = (
            "# (dry-run) モック分析結果\n\n"
            "実際の実行では、ここにさくらのAI Engineが1リクエストで生成した"
            "分析レポート(矛盾点/コンセンサス/未知のトレンド)が入ります。"
        )
        input_tokens = stats["estimated_tokens"]
        output_tokens = 1500
        ttft = None
        total_sec = 0.0
    else:
        if not settings.sakura_api_key:
            print("ERROR: SAKURA_API_KEY が設定されていません", file=sys.stderr)
            return 1
        print(f"[main] さくらのAI Engine ({settings.sakura_model}) に1リクエスト送信中...")
        result = call_sakura_ai_engine(
            prompt,
            base_url=settings.sakura_base_url,
            api_key=settings.sakura_api_key,
            model=settings.sakura_model,
        )
        report_body = result.text
        input_tokens = result.input_tokens or stats["estimated_tokens"]
        output_tokens = result.output_tokens or _estimate_output_tokens(report_body)
        ttft = result.ttft_sec
        total_sec = result.total_sec

    # --- 4. コスト換算 ---
    cost = estimate_equivalent_cost(input_tokens, output_tokens)
    campaign_cost = project_full_campaign(input_tokens, output_tokens)

    # --- 5. レポート出力 ---
    report = build_report(
        topic=args.topic,
        used_docs=used_docs,
        total_docs=len(docs),
        prompt_stats=stats,
        report_body=report_body,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        ttft=ttft,
        total_sec=total_sec,
        cost=cost,
        campaign_cost=campaign_cost,
    )
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"[main] レポートを {args.out} に出力しました")
    return 0


def _estimate_output_tokens(text: str) -> int:
    from prompt_builder import _estimate_tokens

    return _estimate_tokens(text)


def build_report(
    *,
    topic,
    used_docs,
    total_docs,
    prompt_stats,
    report_body,
    input_tokens,
    output_tokens,
    ttft,
    total_sec,
    cost,
    campaign_cost,
) -> str:
    ttft_line = f"{ttft:.2f}秒" if ttft is not None else "N/A (非ストリーミング/dry-run)"
    return f"""# 調査レポート: {topic}

## 実行メタデータ
- 使用した情報源: {used_docs} / {total_docs} 件
- プロンプト文字数: {prompt_stats['chars']:,} 文字（概算 {prompt_stats['estimated_tokens']:,} トークン）
- 入力トークン数(概算): {input_tokens:,}
- 出力トークン数(概算): {output_tokens:,}
- TTFT (Time To First Token): {ttft_line}
- 総処理時間: {total_sec:.2f}秒
- 1リクエストあたりの他社API換算コスト ({cost.model}): 約{cost.usd:.2f} USD (約{cost.jpy:,.0f} 円)
- 3,000リクエスト分に換算した場合: 約{campaign_cost.usd:,.0f} USD (約{campaign_cost.jpy:,.0f} 円)

---

{report_body}
"""


if __name__ == "__main__":
    raise SystemExit(main())
