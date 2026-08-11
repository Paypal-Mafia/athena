"""인터넷 검색으로 답한 사실이 저장되고 화면까지 내려가는가.

**왜 화면에 구분해서 보여야 하는가.** 시험은 교수 자료를 기준으로 나온다.
검색으로 답한 것을 자료 근거와 같은 모양으로 보여주면, 학생은 자료에 없는
정의를 자료에 있는 것으로 알고 외운다. 저작권 문제가 아니라 학습 정확성
문제다.
"""
import json

import pytest

from qna.models import Answer, ClassMaterial
from qna.services import answer as answer_service

SOURCES = [{"title": "wikipedia.org", "uri": "https://example.test/rbtree"}]


def _wire(monkeypatch, page=0, quote="", content="자료에 없습니다."):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("QNA_WEB_SEARCH", "1")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: json.dumps(
        {"answer": content, "evidence_page": page, "evidence_quote": quote},
        ensure_ascii=False))
    monkeypatch.setattr(answer_service, "_call_web",
                        lambda prompt, model: ("레드블랙 트리는 균형 이진 탐색 트리입니다.",
                                               SOURCES))


@pytest.mark.django_db
def test_web_answer_is_labelled_and_carries_sources(
    auth_client, offering, enrollment, monkeypatch
):
    _wire(monkeypatch)

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "레드블랙 트리가 뭔가요?", "week": 5,
    }, format="json")

    body = response.json()
    assert body["answer"] == "레드블랙 트리는 균형 이진 탐색 트리입니다."
    assert body["source"] == "web"
    assert body["sources"] == SOURCES

    stored = Answer.objects.get()
    assert stored.source == Answer.Source.WEB
    assert stored.web_sources == SOURCES


@pytest.mark.django_db
def test_material_answer_is_not_labelled_as_web(
    auth_client, offering, enrollment, user, monkeypatch
):
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="5주차.pdf", pages={"1": "힙 정렬은 제자리 정렬이다"},
    )
    _wire(monkeypatch, page=1, quote="힙 정렬은 제자리 정렬이다", content="그렇습니다.")

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "힙 정렬이 뭔가요?", "week": 5,
    }, format="json")

    body = response.json()
    assert body["answer"] == "그렇습니다."
    assert body["source"] == "material"
    assert body["sources"] == []


@pytest.mark.django_db
def test_question_without_answer_has_no_source(auth_client, offering, enrollment, monkeypatch):
    """답변을 못 만든 질문에 출처를 붙이면 화면이 없는 답변의 출처를 그린다."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "질문", "week": 5,
    }, format="json")

    body = response.json()
    assert body["answer"] is None
    assert body["source"] is None
    assert body["sources"] == []


@pytest.mark.django_db
def test_stored_web_answer_survives_a_reload(auth_client, offering, enrollment, monkeypatch):
    """새로고침해도 '인터넷 검색' 표시와 출처가 그대로 보여야 한다."""
    _wire(monkeypatch)
    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "레드블랙 트리가 뭔가요?", "week": 5,
    }, format="json")

    listed = auth_client.get(f"/api/classes/{offering.id}/questions").json()["results"][0]

    assert listed["source"] == "web"
    assert listed["sources"] == SOURCES
