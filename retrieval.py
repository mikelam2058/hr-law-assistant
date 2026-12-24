"""以中文字元 n-gram TF-IDF 檢索條文。不需要斷詞，也不需要 API。"""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).parent


class Retriever:
    def __init__(self) -> None:
        self.articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        self.vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(1, 3), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(a["text"] for a in self.articles)

    def search(self, question: str, k: int = 5) -> list[tuple[dict, float]]:
        scores = (self.matrix @ self.vectorizer.transform([question]).T).toarray().ravel()
        return [(self.articles[i], float(scores[i])) for i in scores.argsort()[::-1][:k]]
