# Sakura-Truth-Seeker

さくらのAI Engineの「リクエスト数ベース無償枠(3,000回)」を最大限活用するための実証アプリ。
Web上の大量情報をTavily Search APIで収集し、Long Context対応モデルへ**1リクエスト**で
まとめて読み込ませることで、トークン従量課金を気にせず高度な情報分析を行う。

## 構成

```
config.py          設定読み込み(環境変数)
collector.py        Tavily Search APIによる情報収集
prompt_builder.py   収集データをコンテキスト上限内の1プロンプトに整形
sakura_client.py    さくらのAI Engine(OpenAI互換API)への1リクエスト送信・TTFT計測
cost_calc.py        他社従量課金APIとのコスト換算
main.py              CLIエントリポイント
proxy.py             VS Code + Cline用の最小プロキシ(コーディング支援用)
```

## セットアップ

```bash
pip install -r requirements.txt

export TAVILY_API_KEY="..."
export SAKURA_API_KEY="..."
export SAKURA_BASE_URL="https://api.ai.sakura.ad.jp/v1"   # 要: 公式ドキュメントで確認
export SAKURA_MODEL="preview/Kimi-K2.6"                      # 分析用のLong Contextモデル
export MAX_CONTEXT_TOKENS="120000"                          # 使用モデルの上限に合わせて調整
```

`SAKURA_BASE_URL` と `SAKURA_MODEL` は、さくらのAI Engineの公式ドキュメントで
提供中のモデル名・エンドポイントを確認のうえ実際の値に置き換えてください
(本リポジトリのデフォルト値は仮のプレースホルダです)。

## 実行

```bash
# 動作確認 (外部APIを叩かない)
python main.py --topic "テーマ" --query "ダミー" --dry-run --out report.md

# 本番実行
python main.py \
  --topic "Silicon Valley engineers' real-world AI tool usage 2026" \
  --query "Silicon Valley AI coding agent workflow 2026" \
  --query "how engineers at YC startups use AI tools" \
  --query "Cursor Cline Copilot adoption survey 2026" \
  --save-docs sources.json \
  --out report.md
```

出力される `report.md` には、実行メタデータ(使用トークン数・TTFT・
他社API換算コスト・3,000リクエスト換算コスト)とAIの分析結果が含まれる。

## Cline連携 (環境構築パート用)

```bash
pip install fastapi uvicorn httpx
export SAKURA_API_KEY="..."
export SAKURA_MODEL="qwen3-coder"
uvicorn proxy:app --port 8787
```

VS CodeのCline設定で「OpenAI Compatible」プロバイダを選び、
Base URLに `http://localhost:8787/v1` を指定すればコーディング支援も
さくらのAI Engine経由で無償枠内に収まる。

## 注意事項

- `SAKURA_BASE_URL` / `SAKURA_MODEL` / コンテキスト上限は必ず公式ドキュメントで最新値を確認すること。
- `cost_calc.py` の価格テーブルは記事執筆時点の目安。実際の記事公開前に最新料金へ更新すること。
- Tavilyの無料枠には検索回数上限があるため、本番実行前に残クレジットを確認すること。
