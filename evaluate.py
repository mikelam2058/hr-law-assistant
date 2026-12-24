"""評測問答與拒答訊號。會呼叫 API 並產生費用。

用法：python evaluate.py run --samples 3    執行並寫入 results/runs.jsonl（可中斷後續跑）
      python evaluate.py report             只分析已存的結果，免費
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
RUNS = ROOT / "results" / "runs.jsonl"


def is_correct(q: dict, status: str, answer: str) -> bool:
    if status != q["expect"]:
        return False
    text = answer.replace(" ", "")
    # 前面不能還有數字，否則「17天」會被當成「7天」
    return all(any(re.search(r"(?<![0-9十])" + re.escape(v), text) for v in variants) for variants in q["facts"])


def auroc(errors: list[float], corrects: list[float]) -> float | None:
    """隨機抽一個錯的和一個對的，錯的分數較高的機率。0.5 等於亂猜。"""
    if not errors or not corrects:
        return None
    wins = sum((e > c) + 0.5 * (e == c) for e in errors for c in corrects)
    return wins / (len(errors) * len(corrects))


def load_runs() -> list[dict]:
    if not RUNS.exists():
        return []
    return [json.loads(x) for x in RUNS.read_text(encoding="utf-8").splitlines() if x]


def run(samples: int) -> None:
    import anthropic

    from assistant import MODEL, ask
    from retrieval import Retriever

    questions = json.loads((ROOT / "data/questions.json").read_text(encoding="utf-8"))
    done = {(r["id"], r["sample"]) for r in load_runs()}
    client, retriever = anthropic.Anthropic(), Retriever()
    RUNS.parent.mkdir(exist_ok=True)
    with RUNS.open("a", encoding="utf-8") as f:
        for s in range(samples):
            for q in questions:
                if (q["id"], s) in done:
                    continue
                r = ask(client, retriever, q["question"])
                reply = r.pop("reply")
                r.pop("articles")
                row = {"id": q["id"], "sample": s, "model": MODEL, "expect": q["expect"], **reply.model_dump(), **r,
                       "correct": is_correct(q, reply.status, reply.answer)}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print("對" if row["correct"] else "錯", q["id"], reply.status, r["thinking_tokens"])


def add_agreement(rows: list[dict]) -> None:
    """同一題多次抽樣中，與這次「狀態＋引用條文」相同的比例。"""
    def key(r):
        return r["status"], tuple(sorted({c["article_id"] for c in r["citations"]}))
    counts = Counter((r["id"], key(r)) for r in rows)
    totals = Counter(r["id"] for r in rows)
    for r in rows:
        r["agreement"] = counts[r["id"], key(r)] / totals[r["id"]]


def report() -> None:
    rows = load_runs()
    if not rows:
        raise SystemExit("還沒有結果，請先執行 python evaluate.py run")
    add_agreement(rows)
    print(f"共 {len(rows)} 次回答，正確 {sum(r['correct'] for r in rows)}")
    for kind in ("answer", "clarify", "no_basis"):
        sub = [r for r in rows if r["expect"] == kind]
        if sub:
            print(f"  {kind}: {sum(r['correct'] for r in sub)}/{len(sub)}")
    bad = [r for r in rows if r["status"] == "answer" and r["quotes_valid"] and not r["correct"]]
    print(f"通過引文檢查、會顯示給使用者的錯誤答案：{len(bad)}")
    print("\n各訊號預測「答錯」的能力（AUROC，0.5 等於亂猜）")
    signals = {
        "思考 token 較多": lambda r: r["thinking_tokens"] or 0,
        "檢索分數較低": lambda r: -r["retrieval_score"],
        "多次回答不一致": lambda r: -r["agreement"],
        "引文對不上（只看有作答的）": None,
    }
    for name, fn in signals.items():
        pool = rows if fn else [r for r in rows if r["status"] == "answer"]
        fn = fn or (lambda r: not r["quotes_valid"])
        a = auroc([fn(r) for r in pool if not r["correct"]], [fn(r) for r in pool if r["correct"]])
        print(f"  {name}: {'無法計算（全對或全錯）' if a is None else f'{a:.2f}'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["run", "report"])
    p.add_argument("--samples", type=int, default=3)
    a = p.parse_args()
    run(a.samples) if a.command == "run" else report()
