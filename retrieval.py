"""以中文字元 n-gram TF-IDF 檢索條文。不需要斷詞，也不需要 API。"""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).parent

# HR 的口語說法 → 法條用詞。查詢時附加，不取代原本的問題。
SYNONYMS = {
    "特休": "特別休假",
    "加班": "延長工作時間 延長工作時間之工資",
    "資遣": "終止勞動契約 雇主不得預告勞工終止",
    "提前": "預告期間 預告之",
    "過世": "喪亡 喪假",
    "薪水": "工資",
}


def expand(question: str) -> str:
    return " ".join([question] + [v for k, v in SYNONYMS.items() if k in question])


class Retriever:
    def __init__(self) -> None:
        self.articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(1, 3), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(a["text"] for a in self.articles)

    def search(self, question: str, k: int = 5) -> list[tuple[dict, float]]:
        scores = (self.matrix @ self.vectorizer.transform([expand(question)]).T).toarray().ravel()
        return [(self.articles[i], float(scores[i])) for i in scores.argsort()[::-1][:k]]
