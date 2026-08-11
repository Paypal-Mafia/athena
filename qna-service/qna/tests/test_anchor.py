"""슬라이드에서 가리킨 자리를 질문과 함께 저장한다.

이 필드가 있어야 "이거 왜 이래?"의 '이거'가 서버까지 간다. 좌표는 픽셀이 아니라
페이지 정규화 0~1이다 — 렌더 배율이 바뀌면 픽셀은 거짓말이 되기 때문이다.

픽스처는 이 앱의 다른 테스트(test_question_api.py)와 같은 conftest.py 픽스처
(auth_client/offering/enrollment/user)를 그대로 쓴다. qna.tests.factories나
reverse("class-questions")는 이 레포에 없다 — URL도 다른 테스트처럼 직접 문자열로 쓴다.
"""
import pytest

from qna.models import Answer, Question

ANCHOR = {
    "week": 5, "page": 3, "u": 0.42, "v": 0.31,
    "text": "우선순위 큐는 (키, 원소) 쌍으로 항목을 저장하는 ADT이다",
    "at": {"u": 1.15, "v": 0.28},
}


@pytest.mark.django_db
def test_앵커를_보내면_질문에_저장된다(auth_client, offering, enrollment):
    auth_client.post(f"/api/classes/{offering.id}/questions",
                     {"content": "이거 왜 이래?", "week": 5, "anchor": ANCHOR},
                     format="json")

    question = Question.objects.get()
    assert question.anchor["page"] == 3
    assert question.anchor["u"] == pytest.approx(0.42)
    assert "우선순위 큐" in question.anchor["text"]


@pytest.mark.django_db
def test_앵커가_없어도_질문은_저장된다(auth_client, offering, enrollment):
    # 기존 /class/:id 화면에서 온 질문에는 앵커가 없다. 막으면 옛 화면이 죽는다
    response = auth_client.post(f"/api/classes/{offering.id}/questions",
                                {"content": "정렬이 뭐야", "week": 5}, format="json")

    assert response.status_code == 201
    assert Question.objects.get().anchor is None


@pytest.mark.django_db
def test_400자를_넘는_앵커_텍스트는_거절한다(auth_client, offering, enrollment):
    # 프론트 MAX_ANCHOR(src/pages/anchorText.js)와 같은 값이다.
    # 여기가 뚫리면 프롬프트가 통째로 실린다
    bad = {**ANCHOR, "text": "가" * 401}

    response = auth_client.post(f"/api/classes/{offering.id}/questions",
                                {"content": "왜?", "week": 5, "anchor": bad}, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_핀_좌표가_페이지_밖이면_거절한다(auth_client, offering, enrollment):
    # 핀은 슬라이드 위에 꽂힌다. 0~1 밖이면 만들어진 좌표다
    bad = {**ANCHOR, "u": 4.2}

    response = auth_client.post(f"/api/classes/{offering.id}/questions",
                                {"content": "왜?", "week": 5, "anchor": bad}, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_메모_카드_자리는_슬라이드_밖이어도_된다(auth_client, offering, enrollment):
    # 카드는 슬라이드 옆에 뜬다. at은 0~1 밖이 정상이다
    response = auth_client.post(
        f"/api/classes/{offering.id}/questions",
        {"content": "왜?", "week": 5, "anchor": {**ANCHOR, "at": {"u": 1.4, "v": -0.2}}},
        format="json")

    assert response.status_code == 201


# ── 근거 주차 ────────────────────────────────────────────

@pytest.mark.django_db
def test_다른_주차_근거는_그_주차와_함께_내려간다(auth_client, offering, enrollment, user):
    # 크로스위크 답변은 "3주차 12쪽"을 가리켜야 한다. 주차가 없으면 화면이
    # 질문의 주차를 근거 주차로 착각해 엉뚱한 슬라이드를 연다
    question = Question.objects.create(
        class_offering=offering, author=user, week=5, content="왜?")
    Answer.objects.create(question=question, content="답",
                          evidence_week=3, evidence_page=12, evidence_quote="인용")

    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    evidence = response.json()["results"][0]["evidence"]
    assert evidence["week"] == 3
    assert evidence["page"] == 12


@pytest.mark.django_db
def test_주차가_비어_있으면_질문의_주차로_읽는다(auth_client, offering, enrollment, user):
    # 기존 행에는 evidence_week가 없다. null은 "이번 주차"라는 뜻이다
    question = Question.objects.create(
        class_offering=offering, author=user, week=5, content="왜?")
    Answer.objects.create(question=question, content="답",
                          evidence_page=2, evidence_quote="인용")

    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    assert response.json()["results"][0]["evidence"]["week"] == 5
