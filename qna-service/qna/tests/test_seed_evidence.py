"""시드가 만든 선배 문답에 **되찾을 수 있는** 근거를 붙이는지.

근거 없는 선배 질문은 화면에 뜨지 않는다 — 서버가 evidence를 null로 내리고
화면이 그것을 버린다(쪽 번호로 물러나면 다른 PDF의 번호를 붙이게 되므로).
그래서 시드가 근거를 안 붙이면 "선배 질문" 기능이 데모에서 통째로 비어 보인다.

인용문을 지어내서는 안 된다. 자료에 실제로 있는 문장이어야 find_quote가 후배
자료에서 되찾고, 되찾지 못하면 없는 것과 같다.
"""
import pytest
from qna.services.material import find_quote
from qna.services.seed_evidence import pick_evidence


PAGES = {
    1: "강의 개요와 평가 방식",
    2: "선택 정렬은 removeMin을 n회 반복하는 정렬이다\n짧다",
    3: "제자리에서 수행한다는 것은 상수 메모리만 더 쓴다는 뜻이다",
}


def test_picks_a_sentence_that_actually_exists_in_the_material():
    found = pick_evidence(PAGES, 0)

    assert found is not None
    page, quote = found
    assert quote in PAGES[page]


def test_the_picked_quote_can_be_found_back():
    """되찾을 수 없는 인용문은 붙여도 화면에 안 뜬다 — 붙이는 의미가 없다."""
    for index in range(6):
        found = pick_evidence(PAGES, index)
        assert found is not None
        page, quote = found
        assert find_quote(PAGES, quote) is not None


def test_spreads_questions_across_pages():
    """전부 같은 쪽에 몰면 한 쪽만 뜨겁고 나머지는 0건이 된다 — 밀도가 거짓말을 한다."""
    picks = {pick_evidence(PAGES, index)[0] for index in range(6)}

    assert len(picks) > 1


def test_skips_lines_too_short_to_locate():
    """MIN_FRAGMENT(8자) 아래는 페이지 아무 데나 걸려 위치가 뜻을 잃는다."""
    found = pick_evidence({1: "짧다", 2: "선택 정렬은 removeMin을 n회 반복한다"}, 0)

    assert found[0] == 2


def test_returns_none_when_nothing_is_long_enough():
    """자료가 없거나 쓸 문장이 없으면 근거를 지어내지 않는다."""
    assert pick_evidence({}, 0) is None
    assert pick_evidence({1: "짧다", 2: "또짧다"}, 0) is None


@pytest.mark.django_db
def test_seed_attaches_evidence_when_a_material_exists(user, offering, make_pdf):
    """시드가 근거를 붙여야 선배 질문이 화면에 뜬다."""
    from django.core.management import call_command
    from qna.models import ClassMaterial, Question

    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5, filename="5주차.pdf",
        pages={"1": "강의 개요와 평가 방식",
               "2": "선택 정렬은 removeMin을 n회 반복하는 정렬이다"},
    )

    call_command("seed_demo", class_id=offering.id, week=5)

    seeded = Question.objects.filter(week=5).exclude(class_offering=offering)
    assert seeded.exists()
    graded = [q for q in seeded if getattr(q, "answer", None)
              and q.answer.evidence_page and q.answer.evidence_quote]
    assert graded, "근거 없는 선배 질문은 화면에 뜨지 않는다"
    for question in graded:
        assert find_quote({1: "강의 개요와 평가 방식",
                           2: "선택 정렬은 removeMin을 n회 반복하는 정렬이다"},
                          question.answer.evidence_quote) is not None


@pytest.mark.django_db
def test_seed_warns_when_there_is_no_material_to_ground_in(user, offering, capsys):
    """자료가 없으면 근거를 붙일 수 없다. 조용히 넘어가면 왜 안 보이는지 모른다."""
    from django.core.management import call_command

    call_command("seed_demo", class_id=offering.id, week=5)

    out = capsys.readouterr().out
    assert "근거" in out
