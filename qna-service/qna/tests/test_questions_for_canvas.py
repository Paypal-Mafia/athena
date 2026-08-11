"""복습 화면이 쓰는 것들 — 질문의 좌표, 주차 필터, 선배 질문의 자리 되찾기."""
import pytest
from classes.models import ClassOffering, Enrollment
from qna.models import Answer, ClassMaterial, Question


@pytest.fixture
def last_year_offering(db, offering):
    """같은 계보(학수번호+학과)의 지난 학기 개설분. 교수도 분반도 다르다."""
    return ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=offering.course_code,
        section="003", dept=offering.dept, name=offering.name,
        professor="지난학기교수",
    )


def _senior_question(offering, author, week, content, quote, page):
    """근거 인용문이 달린 선배 질문 하나. page는 **선배 자료의** 쪽 번호다."""
    question = Question.objects.create(
        class_offering=offering, author=author, week=week,
        content=content, archived=True,
    )
    Answer.objects.create(
        question=question, content="선배가 받은 답변",
        evidence_week=week, evidence_page=page, evidence_quote=quote,
        source="material",
    )
    return question


# ── 1단계 · 질문 API ───────────────────────────────────────

@pytest.mark.django_db
def test_question_carries_its_anchor(auth_client, offering, enrollment, user):
    """캔버스에서 온 질문은 가리킨 자리를 들고 내려와야 그 자리에 다시 그린다."""
    anchor = {"week": 3, "page": 12, "u": 0.4, "v": 0.6, "text": "피벗"}
    Question.objects.create(class_offering=offering, author=user, week=3,
                            content="여기 왜 이래요?", anchor=anchor)

    rows = auth_client.get(f"/api/classes/{offering.id}/questions").json()["results"]

    assert rows[0]["anchor"] == anchor


@pytest.mark.django_db
def test_question_without_anchor_says_so_plainly(auth_client, offering, enrollment, user):
    """채팅에서 온 질문에는 좌표가 없다. 화면은 이 null을 보고 핀을 그리지 않는다."""
    Question.objects.create(class_offering=offering, author=user, week=3,
                            content="좌표 없는 질문")

    rows = auth_client.get(f"/api/classes/{offering.id}/questions").json()["results"]

    assert rows[0]["anchor"] is None


@pytest.mark.django_db
def test_questions_can_be_narrowed_to_one_week(auth_client, offering, enrollment, user):
    """주차로 좁히지 못하면 페이지네이션(20건)에 옛 질문이 묻힌다."""
    Question.objects.create(class_offering=offering, author=user, week=3, content="3주차")
    Question.objects.create(class_offering=offering, author=user, week=5, content="5주차")

    rows = auth_client.get(
        f"/api/classes/{offering.id}/questions?week=5").json()["results"]

    assert [row["content"] for row in rows] == ["5주차"]


@pytest.mark.django_db
@pytest.mark.parametrize("bad", ["0", "17", "다섯"])
def test_bad_week_is_rejected_not_ignored(auth_client, offering, enrollment, bad):
    """조용히 무시하면 전체 목록을 그 주차 것으로 읽는다."""
    response = auth_client.get(f"/api/classes/{offering.id}/questions?week={bad}")

    assert response.status_code == 400


# ── 9단계 · 선배 질문의 자리 되찾기 ─────────────────────────

@pytest.mark.django_db
def test_senior_evidence_moves_to_the_page_my_material_actually_has(
    auth_client, offering, enrollment, user, other_user, last_year_offering
):
    """선배 자료의 9쪽이 내 자료에서는 2쪽일 수 있다 — 글자를 따라간다.

    번호를 그대로 믿으면 엉뚱한 슬라이드에 붙는데, 화면상 멀쩡해 보여서
    아무도 못 짚는다.
    """
    _senior_question(last_year_offering, other_user, week=7,
                     content="퀵정렬 최악이 언제인가요?",
                     quote="이미 정렬된 입력에서 첫 원소를 피벗으로 고를 때",
                     page=9)
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7, filename="7주차.pdf",
        pages={"1": "강의 개요",
               "2": "이미 정렬된 입력에서 첫 원소를 피벗으로 고를 때 최악이다"},
    )

    rows = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions?week=7"
    ).json()["results"]

    assert rows[0]["evidence"]["page"] == 2, "선배 쪽 번호(9)를 그대로 쓰면 안 된다"
    assert rows[0]["evidence"]["spans"], "칠할 구간까지 함께 와야 그 줄에 표식을 그린다"


@pytest.mark.django_db
def test_senior_question_without_a_match_shows_no_evidence(
    auth_client, offering, enrollment, user, other_user, last_year_offering
):
    """내 자료에 그 문장이 없으면 자리를 말하지 않는다 — 주차로 물러나지 않는다."""
    _senior_question(last_year_offering, other_user, week=7,
                     content="합병정렬은요?",
                     quote="합병정렬은 반씩 쪼갠 뒤 정렬하며 합친다", page=4)
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7, filename="7주차.pdf",
        pages={"1": "퀵정렬만 나오는 자료"},
    )

    rows = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions?week=7"
    ).json()["results"]

    assert rows[0]["evidence"] is None


@pytest.mark.django_db
def test_senior_question_shows_no_evidence_when_i_have_no_material(
    auth_client, offering, enrollment, other_user, last_year_offering
):
    """자료를 안 올렸으면 칠할 자리가 없다. 그래도 질문 자체는 읽힌다."""
    _senior_question(last_year_offering, other_user, week=7,
                     content="자료 없이 보는 질문",
                     quote="이미 정렬된 입력에서 첫 원소를 피벗으로", page=9)

    rows = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions?week=7"
    ).json()["results"]

    assert rows[0]["evidence"] is None
    assert rows[0]["content"] == "자료 없이 보는 질문"


@pytest.mark.django_db
def test_my_material_is_found_through_the_lineage_not_the_offering(
    auth_client, offering, enrollment, user, other_user, last_year_offering
):
    """내 자료는 **이번 학기** 개설분에 매여 있다.

    지난 학기 개설분으로 좁혀 찾으면 아무것도 안 나오고, 선배 질문은 영영
    자리를 못 찾는다. 계보(학수번호+학과)로 찾아야 한다.
    """
    _senior_question(last_year_offering, other_user, week=7,
                     content="계보로 찾는지 보는 질문",
                     quote="힙 정렬은 제자리에서 도는 정렬이다", page=3)
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7, filename="7주차.pdf",
        pages={"1": "머리말", "2": "힙 정렬은 제자리에서 도는 정렬이다"},
    )

    rows = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions?week=7"
    ).json()["results"]

    assert rows[0]["evidence"] is not None
    assert rows[0]["evidence"]["page"] == 2


@pytest.mark.django_db
def test_someone_elses_material_never_leaks_into_my_view(
    auth_client, offering, enrollment, user, other_user, last_year_offering
):
    """남이 올린 자료로는 자리를 찾지 않는다 — 원본 비공개 전제가 여기서도 지켜진다."""
    _senior_question(last_year_offering, other_user, week=7,
                     content="남의 자료로 찾히면 안 되는 질문",
                     quote="이 문장은 남의 자료에만 있다 그러므로", page=3)
    Enrollment.objects.create(user=other_user, class_offering=offering)
    ClassMaterial.objects.create(
        owner=other_user, class_offering=offering, week=7, filename="남의것.pdf",
        pages={"1": "이 문장은 남의 자료에만 있다 그러므로 찾히면 안 된다"},
    )

    rows = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions?week=7"
    ).json()["results"]

    assert rows[0]["evidence"] is None
