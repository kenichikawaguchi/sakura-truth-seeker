"""
Sakura-Truth-Seeker: プロンプト整形モジュール

収集した全SourceDocを、モデルのコンテキストウィンドウ上限に収まるように
1つの巨大なプロンプトへ整形する。トークン数はtiktokenがあれば正確にカウントし、
無ければ「日本語混じりテキストは概ね1トークン≒2〜3文字」の経験則で概算する。
"""
from __future__ import annotations

from typing import List

from collector import SourceDoc

ANALYSIS_INSTRUCTION = """\
あなたは優秀なリサーチアナリストです。以下に、Web上から収集した複数の情報源
（英語の技術ブログ・ニュース記事・フォーラム投稿など）を番号付きで提示します。
すべての情報源を読んだ上で、日本語で次の3点を出力してください。

1. 【矛盾点】情報源同士で内容が食い違っている箇所を、該当する情報源番号を
   引用しながら具体的に指摘してください。
2. 【コンセンサス】複数の情報源に共通して現れる、確度の高い事実を箇条書きで
   抽出してください。
3. 【未知のトレンド】日本国内ではまだあまり知られていないと思われる最新の
   動向・ツール・手法を、根拠となる情報源番号とともに抽出してください。

出力はMarkdown形式で、上記の3つの見出しに分けて記述してください。
"""


def _estimate_tokens(text: str) -> int:
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        # 日英混在テキストの概算。tiktoken未導入環境向けフォールバック。
        return max(1, len(text) // 2)


def build_prompt(
    docs: List[SourceDoc],
    topic: str,
    max_context_tokens: int,
    reserve_for_output: int = 4000,
) -> str:
    """収集ドキュメントを可能な限り詰め込み、上限を超えたら打ち切る。"""
    header = f"# 調査テーマ\n{topic}\n\n{ANALYSIS_INSTRUCTION}\n\n# 収集した情報源\n"
    budget = max_context_tokens - reserve_for_output
    budget -= _estimate_tokens(header)

    body_parts: List[str] = []
    used_docs = 0
    for i, doc in enumerate(docs, start=1):
        chunk = doc.to_markdown(i)
        chunk_tokens = _estimate_tokens(chunk)
        if chunk_tokens > budget:
            break
        body_parts.append(chunk)
        budget -= chunk_tokens
        used_docs += 1

    prompt = header + "\n".join(body_parts)
    return prompt, used_docs


def prompt_stats(prompt: str) -> dict:
    return {
        "chars": len(prompt),
        "estimated_tokens": _estimate_tokens(prompt),
    }
