"""不需要 API 的測試。執行：python -m pytest"""
from types import SimpleNamespace

import pytest

import evaluate
from assistant import Citation, Reply, ask, quotes_valid, render
from retrieval import Retriever

LEAVE = "勞動基準法#38"


@pytest.fixture(scope="module")
def retriever():
    return Retriever()


def fake_client(reply, stop_reason="end_turn"):
    usage = SimpleNamespace(input_tokens=1, output_tokens=2, output_tokens_details=SimpleNamespace(thinking_tokens=7))
    response = SimpleNamespace(stop_reason=stop_reason, parsed_output=reply, usage=usage)
    return SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: response))


def reply(quote, article=LEAVE, status="answer"):
    return Reply(status=status, answer="7 天。", citations=[Citation(article_id=article, quote=quote)])


def test_colloquial_question_finds_article(retriever):
    assert LEAVE in [a["id"] for a, _ in retriever.search("員工特休有幾天？")]


def test_real_quote_is_shown_with_source(retriever):
    out = render(ask(fake_client(reply("一年以上二年未滿者，七日。")), retriever, "滿 1 年特休有幾天？"))
    assert "第 38 條" in out and "flno=38" in out


@pytest.mark.parametrize("bad", [reply("一年以上者，十日。"), reply("七日", article="勞動基準法#999"), reply("")])
def test_unsupported_answer_is_withheld(retriever, bad):
    out = render(ask(fake_client(bad), retriever, "滿 1 年特休有幾天？"))
    assert out.startswith("【無法回答】") and "7 天" not in out


def test_answer_without_citation_is_invalid(retriever):
    assert not quotes_valid(Reply(status="answer", answer="x", citations=[]), retriever.articles)


def test_truncated_response_raises(retriever):
    with pytest.raises(RuntimeError):
        ask(fake_client(None, "max_tokens"), retriever, "特休？")


def test_scoring():
    q = {"expect": "answer", "facts": [["7天", "7日"]]}
    assert evaluate.is_correct(q, "answer", "有 7 天")
    assert not evaluate.is_correct(q, "answer", "有 10 天")
    assert not evaluate.is_correct(q, "answer", "有 17 天")
    assert not evaluate.is_correct(q, "no_basis", "7 天")


def test_auroc():
    assert evaluate.auroc([3, 4], [1, 2]) == 1
    assert evaluate.auroc([1], [1]) == 0.5
    assert evaluate.auroc([], [1]) is None
