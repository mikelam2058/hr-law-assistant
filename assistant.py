"""HR 法規遵循助手：回答、反問或拒答。

用法：python assistant.py "員工到職滿 1 年，特休有幾天？"
"""
import re
import sys
from typing import Literal

import anthropic
from pydantic import BaseModel

from retrieval import Retriever

MODEL = "claude-opus-5-6"

SYSTEM = """你是協助台灣公司 HR 的法規助手。只能根據 <articles> 內的條文回答，不要用條文以外的記憶補充。
收錄範圍只有勞動基準法與勞工請假規則，其他法規可能另有規定。

status 的選擇：
- answer：條文足以直接回答。
- clarify：條文相關，但缺少會改變答案的關鍵事實。在 answer 欄寫出要反問的問題。
- no_basis：條文沒有答案，或答案在未收錄的法規、公告裡。在 answer 欄說明缺什麼、該去哪裡查。

status 為 answer 時，citations 至少要有一筆，quote 必須逐字抄自條文，不可改寫或省略。
answer 用繁體中文，先講結論，三句以內。"""


class Citation(BaseModel):
    article_id: str
    quote: str


class Reply(BaseModel):
    status: Literal["answer", "clarify", "no_basis"]
    answer: str
    citations: list[Citation]


def normalize(s: str) -> str:
    return re.sub(r"\s+", "", s)


def quotes_valid(reply: Reply, articles: list[dict]) -> bool:
    """每段引文都必須逐字出現在它標示的條文裡。純程式比對，不靠模型自評。"""
    texts = {a["id"]: normalize(a["text"]) for a in articles}
    return bool(reply.citations) and all(
        normalize(c.quote) and normalize(c.quote) in texts.get(c.article_id, "") for c in reply.citations
    )


def ask(client: anthropic.Anthropic, retriever: Retriever, question: str, k: int = 5) -> dict:
    hits = retriever.search(question, k)
    articles = [a for a, _ in hits]
    context = "\n\n".join(f'<article id="{a["id"]}">\n{a["text"]}\n</article>' for a in articles)
    # 刻意不啟用備援模型：評測時混入另一個模型，思考 token 就無法比較。
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium"},
        system=SYSTEM,
        messages=[{"role": "user", "content": f"<articles>\n{context}\n</articles>\n\n問題：{question}"}],
        output_format=Reply,
    )
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise RuntimeError(f"沒有可用的回答：{response.stop_reason}")
    reply = response.parsed_output
    details = response.usage.output_tokens_details
    return {
        "reply": reply,
        "articles": articles,
        "quotes_valid": quotes_valid(reply, articles),
        "retrieval_score": hits[0][1],
        "thinking_tokens": details.thinking_tokens if details else None,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }


def render(result: dict) -> str:
    reply = result["reply"]
    if reply.status == "clarify":
        return f"【需要更多資訊】{reply.answer}"
    if reply.status == "no_basis":
        return f"【無法回答】{reply.answer}"
    if not result["quotes_valid"]:
        return "【無法回答】模型給了答案，但引文對不上原文，因此不顯示。請直接查閱法規或詢問專業人士。"
    by_id = {a["id"]: a for a in result["articles"]}
    lines = [reply.answer, "", "依據："]
    for c in reply.citations:
        a = by_id[c.article_id]
        lines.append(f"- {a['law']}第 {a['no']} 條（版本：{a['version']}）「{c.quote}」\n  {a['url']}")
    return "\n".join(lines + ["", "本工具不能取代法律意見。"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(render(ask(anthropic.Anthropic(), Retriever(), sys.argv[1])))
