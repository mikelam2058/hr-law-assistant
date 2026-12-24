"""檢索評測：標註條文有沒有出現在前 k 筆。不呼叫模型，免費。"""
import json
from pathlib import Path

from retrieval import Retriever

ROOT = Path(__file__).parent


def main() -> None:
    questions = json.loads((ROOT / "data/questions.json").read_text(encoding="utf-8"))
    r = Retriever()
    labelled = [q for q in questions if q["articles"]]
    for k in (1, 3, 5, 8):
        hit = sum(bool(set(q["articles"]) & {a["id"] for a, _ in r.search(q["question"], k)}) for q in labelled)
        print(f"hit@{k}: {hit}/{len(labelled)}")
    for q in labelled:
        got = [a["id"] for a, _ in r.search(q["question"], 5)]
        if not set(q["articles"]) & set(got):
            print("漏掉", q["id"], q["question"], "應有", q["articles"], "得到", got)
    for kind in ("answer", "clarify", "no_basis"):
        top = [r.search(q["question"], 1)[0][1] for q in questions if q["expect"] == kind]
        print(f"{kind} 最高檢索分數：{min(top):.2f} ~ {max(top):.2f}")


if __name__ == "__main__":
    main()
