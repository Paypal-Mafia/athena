"""주차 리포트를 굽는다 — 집계는 반드시, 요약문은 되면.

이 서비스는 새 일을 하지 않는다. 이미 있는 `concepts.group_by_concept`를 부르고,
그 결과를 `WeekReport`에 붙잡아 두고, 그 위에 한 문단을 얹는다. 시험이 지키는 것은
**무엇이 실패해도 집계는 남는가**다.
"""
import pytest
from qna.models import ClassMaterial, Question, WeekReport
from qna.services import week_report


@pytest.fixture
def material(offering, professor):
    """3주차 자료. 이게 없으면 개념 분류를 아예 건너뛴다 — 아래 시험이 그걸 지킨다."""
    return ClassMaterial.objects.create(
        owner=professor, class_offering=offering, week=3, filename="3주차.pdf",
        pages={"1": "힙 순서 속성"}, layout_pages={"1": "힙 순서 속성"},
    )


def make_question(offering, author, week, content, archived=True):
    return Question.objects.create(
        class_offering=offering, author=author, week=week,
        content=content, archived=archived,
    )


def classifier(result):
    """개념 분류 대역. 호출 인자를 기록해 무엇을 넘겼는지 볼 수 있게 한다."""
    calls = []

    def classify(offering, week, pages, questions):
        calls.append({"week": week, "pages": pages, "questions": list(questions)})
        return result

    classify.calls = calls
    return classify


def narrator(text="이번 주차에는 힙 순서 속성에서 가장 많이 막혔습니다."):
    calls = []

    def narrate(offering, week, rows, total):
        calls.append({"week": week, "rows": rows, "total": total})
        return text

    narrate.calls = calls
    return narrate


def test_no_archived_questions_means_no_report(offering, user):
    """질문이 없는 주차에 빈 리포트를 만들면 교수가 "0명이 막혔다"를 읽는다.

    그 주차는 아직 안 왔거나 아무도 안 물은 것이고, 그 둘은 리포트가 아니다.
    """
    assert week_report.build(offering, 3, classify=classifier(None),
                             narrate=narrator()) is None
    assert not WeekReport.objects.exists()


def test_classified_concepts_are_stored(offering, user, material):
    first = make_question(offering, user, 3, "부모가 자식보다 작아도 되나요?")
    second = make_question(offering, user, 3, "완전이진트리면 다 힙인가요?")
    classify = classifier({
        "concepts": [{"name": "힙 순서 속성", "question_ids": [first.id]}],
        "untagged": [second.id],
    })

    report = week_report.build(offering, 3, classify=classify, narrate=narrator())

    assert report.concepts == [{"name": "힙 순서 속성", "question_ids": [first.id]}]
    assert report.untagged == [second.id]
    assert report.summary == "이번 주차에는 힙 순서 속성에서 가장 많이 막혔습니다."


def test_rebuilding_replaces_instead_of_piling_up(offering, user, material):
    """다시 구울 수 있어야 한다 — 분류가 나아지면 갈아끼운다."""
    question = make_question(offering, user, 3, "질문")
    week_report.build(offering, 3, narrate=narrator(),
                      classify=classifier({"concepts": [{"name": "옛 개념",
                                                         "question_ids": [question.id]}],
                                           "untagged": []}))

    report = week_report.build(
        offering, 3, narrate=narrator(),
        classify=classifier({"concepts": [{"name": "새 개념",
                                           "question_ids": [question.id]}],
                             "untagged": []}))

    assert WeekReport.objects.count() == 1
    assert report.concepts[0]["name"] == "새 개념"


def test_failed_classification_keeps_every_question_as_untagged(offering, user):
    """분류가 실패해도 리포트는 남는다.

    개념 이름이 없으면 "어디서 막혔나"는 못 보여주지만 "무엇을 물었나"는 그대로
    보여줄 수 있다. 분류 실패를 리포트 실패로 접으면 그것까지 잃는다.
    """
    first = make_question(offering, user, 3, "질문 하나")
    second = make_question(offering, user, 3, "질문 둘")

    report = week_report.build(offering, 3, classify=classifier(None),
                               narrate=narrator())

    assert report.concepts == []
    assert sorted(report.untagged) == sorted([first.id, second.id])


def test_missing_material_still_produces_a_report(offering, user):
    """자료가 없으면 개념 이름을 자료의 용어로 뽑을 수 없다 — 분류를 아예 안 부른다."""
    make_question(offering, user, 3, "자료 없이 물은 질문")
    classify = classifier({"concepts": [{"name": "부르면 안 된다", "question_ids": []}],
                           "untagged": []})

    report = week_report.build(offering, 3, classify=classify, narrate=narrator())

    assert classify.calls == []
    assert report.concepts == []
    assert len(report.untagged) == 1


def test_material_text_reaches_the_classifier(offering, user, material):
    """분류에는 열 배치를 살린 판을 싣는다 — 표가 표로 남아야 용어를 제대로 읽는다."""
    material.layout_pages = {"1": "열 배치 텍스트"}
    material.pages = {"1": "기준 텍스트"}
    material.save(update_fields=["layout_pages", "pages"])
    make_question(offering, user, 3, "질문")
    classify = classifier({"concepts": [], "untagged": []})

    week_report.build(offering, 3, classify=classify, narrate=narrator())

    assert classify.calls[0]["pages"] == {1: "열 배치 텍스트"}


def test_a_failed_summary_does_not_take_the_aggregate_down(offering, user, material):
    """요약문은 집계 위에 얹는 한 문단이다. 그 문단이 없어도 리포트는 성립한다."""
    question = make_question(offering, user, 3, "질문")
    classify = classifier({"concepts": [{"name": "힙 순서 속성",
                                         "question_ids": [question.id]}],
                           "untagged": []})

    report = week_report.build(offering, 3, classify=classify,
                              narrate=lambda *args: "")

    assert report.summary == ""
    assert report.concepts[0]["name"] == "힙 순서 속성"


def test_questions_taken_down_from_the_archive_are_not_counted(offering, user):
    """사소하거나 중복이라 내려간 질문은 후배에게도, 교수에게도 안 보인다."""
    kept = make_question(offering, user, 3, "남는 질문")
    make_question(offering, user, 3, "내려간 질문", archived=False)
    classify = classifier(None)

    report = week_report.build(offering, 3, classify=classify, narrate=narrator())

    assert report.untagged == [kept.id]


def test_other_weeks_do_not_leak_into_this_report(offering, user):
    this_week = make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 4, "4주차 질문")

    report = week_report.build(offering, 3, classify=classifier(None),
                               narrate=narrator())

    assert report.untagged == [this_week.id]


def test_the_narrator_reads_the_same_ranking_the_screen_shows(offering, user, other_user, material):
    """요약문이 화면과 다른 순서를 근거로 쓰면 "가장 많이 막힌 곳"이 어긋난다."""
    few = make_question(offering, user, 3, "적게 물은 개념")
    many = [make_question(offering, user, 3, "A"),
            make_question(offering, other_user, 3, "B")]
    narrate = narrator()

    week_report.build(offering, 3, narrate=narrate, classify=classifier({
        "concepts": [{"name": "완전이진트리", "question_ids": [few.id]},
                     {"name": "힙 순서 속성", "question_ids": [q.id for q in many]}],
        "untagged": [],
    }))

    (call,) = narrate.calls
    assert [row["name"] for row in call["rows"]] == ["힙 순서 속성", "완전이진트리"]
    assert call["total"] == 3


def test_summary_prompt_carries_the_concepts_and_how_many_got_stuck(offering):
    """프롬프트에 인원수가 없으면 모델이 "가장 많이 막힌 곳"을 지어낸다."""
    rows = [{"name": "힙 순서 속성", "student_count": 12, "question_count": 14,
             "questions": []},
            {"name": "upHeap 연산", "student_count": 7, "question_count": 7,
             "questions": []}]

    prompt = week_report.build_summary_prompt(offering, 3, rows, 21)

    assert "힙 순서 속성" in prompt
    assert "12" in prompt
    assert "3주차" in prompt


def test_narration_without_an_api_key_is_empty_not_an_error(offering, monkeypatch):
    """키가 없는 환경에서도 집계는 나온다. 요약만 빈다."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert week_report.narrate(offering, 3, [{"name": "개념", "student_count": 1,
                                             "question_count": 1, "questions": []}], 1) == ""
