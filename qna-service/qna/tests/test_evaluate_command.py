"""manage.py evaluate — 30문항을 돌려 지표 표를 뽑는 실행기.

실제 API를 때리는 명령이라, 테스트는 모델 호출만 갈아끼우고 나머지 배선
(자료 찾기·프롬프트 구성·결과 파일)이 맞는지 본다.
"""
import json

import pytest
from django.core.management import CommandError, call_command

from qna.models import ClassMaterial

SUITE = {
    "name": "tiny",
    "cases": [
        {"id": "g1", "week": 5, "kind": "general", "expect_pages": [2],
         "question": "둘째 페이지에 뭐가 있나요?",
         "expect_elements": ["힙순서 속성이 적혀 있다", "둘째 페이지다"]},
        {"id": "t1", "week": 5, "kind": "trap", "expect_pages": [],
         "question": "자료에 없는 것을 묻습니다."},
    ],
}


@pytest.fixture
def suite_file(tmp_path):
    path = tmp_path / "tiny.json"
    path.write_text(json.dumps(SUITE, ensure_ascii=False), encoding="utf-8")
    return str(path)


@pytest.fixture
def material(user, offering):
    return ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5, filename="w5.pdf",
        pages={"1": "첫째 페이지입니다.", "2": "둘째 페이지에는 힙순서 속성이 적혀 있습니다."},
    )


judged = []


def fake_call(contents, model=None, timeout_ms=None, cache_key=None, schema=None):
    """함정 질문에는 근거를 대지 않는, 잘 행동하는 모델. 심판 호출도 여기로 온다."""
    prompt = "".join(p for kind, p in contents if kind == "text")
    if "=== 요소 ===" in prompt:                       # 심판 호출이다
        judged.append(prompt)
        return json.dumps({"present": [True, False]}), {
            "prompt_tokens": 50, "cached_tokens": 0, "output_tokens": 5}
    if "자료에 없는 것" in prompt:
        body = {"answer": "자료에 없습니다.", "evidence_page": 0, "evidence_quote": ""}
    else:
        body = {"answer": "힙순서 속성입니다.", "evidence_page": 2,
                "evidence_quote": "힙순서 속성이 적혀 있습니다"}
    return json.dumps(body, ensure_ascii=False), {"prompt_tokens": 100,
                                                  "cached_tokens": 0, "output_tokens": 10}


@pytest.fixture(autouse=True)
def _clear_judged():
    judged.clear()


def run(monkeypatch, suite_file, offering, user, tmp_path, **extra):
    # 모델 호출은 갈아끼우지만, 실행기는 시작 전에 키가 있는지부터 본다.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("qna.services.answer.call_contents_raw", fake_call)
    out = tmp_path / "result.json"
    call_command("evaluate", set=suite_file, class_id=offering.id,
                 owner=user.username, out=str(out), **extra)
    return json.loads(out.read_text(encoding="utf-8"))


def test_결과_파일에_지표와_문항별_결과가_남는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    result = run(monkeypatch, suite_file, offering, user, tmp_path)

    assert result["summary"]["grounding_rate"] == pytest.approx(1.0)
    assert result["summary"]["refusal_accuracy"] == pytest.approx(1.0)
    assert {s["id"] for s in result["scores"]} == {"g1", "t1"}


def test_어떤_조건으로_잰_것인지_함께_남는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """숫자만 남으면 나중에 before/after를 비교할 수 없다."""
    result = run(monkeypatch, suite_file, offering, user, tmp_path, label="baseline")

    assert result["label"] == "baseline"
    assert result["suite"] == "tiny"
    assert result["model"]
    assert result["ran_at"]


def test_유형을_골라_돌릴_수_있다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """멀티모달 스파이크는 visual 8문항만 먼저 돌려 판단한다."""
    result = run(monkeypatch, suite_file, offering, user, tmp_path, kind=["trap"])
    assert [s["id"] for s in result["scores"]] == ["t1"]


def test_자료가_없는_주차가_있으면_시작도_안_한다(
        monkeypatch, suite_file, offering, user, tmp_path):
    """반쯤 돌다 멈추면 API 비용만 쓰고 결과는 못 쓴다."""
    monkeypatch.setattr("qna.services.answer.call_contents_raw", fake_call)
    with pytest.raises(CommandError, match="5주차"):
        call_command("evaluate", set=suite_file, class_id=offering.id,
                     owner=user.username, out=str(tmp_path / "x.json"))


def test_키가_없는_업체_모델은_시작도_안_한다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """30문항을 다 태우고 나서 '키가 없습니다'를 30번 보면 시간과 할당량만 쓴다."""
    monkeypatch.delenv("INCEPTION_API_KEY", raising=False)
    with pytest.raises(CommandError, match="INCEPTION_API_KEY"):
        call_command("evaluate", set=suite_file, class_id=offering.id,
                     owner=user.username, out=str(tmp_path / "x.json"),
                     model="mercury-2")


def test_PDF_원본이_없으면_멀티모달로_돌리지_않는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """텍스트만 보내놓고 '자료 원본 동봉'으로 기록되면 비교가 거짓이 된다."""
    monkeypatch.setattr("qna.services.answer.call_contents_raw", fake_call)
    with pytest.raises(CommandError, match="PDF 원본"):
        call_command("evaluate", set=suite_file, class_id=offering.id,
                     owner=user.username, out=str(tmp_path / "x.json"), with_pdf=True)


def test_멀티모달로_돌리면_PDF가_실려_나간다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    material.original_pdf = b"%PDF-1.4 fake"
    material.save(update_fields=["original_pdf"])

    seen = []

    def spy(contents, model=None, timeout_ms=None):
        seen.append([kind for kind, _ in contents])
        return fake_call(contents, model)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("qna.services.answer.call_contents_raw", spy)
    out = tmp_path / "r.json"
    call_command("evaluate", set=suite_file, class_id=offering.id, owner=user.username,
                 out=str(out), with_pdf=True)

    assert all("pdf" in kinds for kinds in seen)


# ── 줄 고르기 인용 (--cite lines) ─────────────────────────────
#
# 인용을 글자 복사가 아니라 줄 번호로 받는다. 성립이 구조적으로 보장되는 대신
# **표 구조를 살린 판(layout)을 쓸 수 없다** — 번호를 붙인 판에서 잘라내야 하고,
# 잘라낸 것이 화면에 칠할 판에도 있어야 하기 때문이다. 그 대가를 재는 것이 목적이다.


def fake_line_call(prompt, model=None, timeout_ms=None):
    """줄 번호로 고르는 모델. 함정 질문에는 0을 준다."""
    if "자료에 없는 것" in prompt:
        body = {"answer": "자료에 없습니다.", "evidence_page": 0,
                "evidence_first_line": 0, "evidence_last_line": 0}
    else:
        body = {"answer": "힙순서 속성입니다.", "evidence_page": 2,
                "evidence_first_line": 2, "evidence_last_line": 2}
    return json.dumps(body, ensure_ascii=False), {"prompt_tokens": 120,
                                                  "cached_tokens": 0, "output_tokens": 10}


def test_줄_고르기로_물으면_자료에_번호가_붙어_나간다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    seen = []

    def spy(prompt, model=None, timeout_ms=None):
        seen.append(prompt)
        return fake_line_call(prompt, model)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("qna.services.lineref.call", spy)
    call_command("evaluate", set=suite_file, class_id=offering.id, owner=user.username,
                 out=str(tmp_path / "r.json"), cite="lines")

    assert seen and "<1> 첫째 페이지입니다." in seen[0]
    assert "옮겨 적지 마세요" in seen[0], "글자를 복사하지 말라는 지시가 있어야 한다"


def test_줄_고르기의_인용문은_원문에서_잘라_온다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """이 방식의 요점 — 모델이 옮겨 적지 않으므로 성립이 구조적으로 보장된다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("qna.services.lineref.call", fake_line_call)
    out = tmp_path / "r.json"
    call_command("evaluate", set=suite_file, class_id=offering.id, owner=user.username,
                 out=str(out), cite="lines")

    result = json.loads(out.read_text(encoding="utf-8"))
    grounded = [s for s in result["scores"] if s["id"] == "g1"][0]
    assert grounded["evidence_quote"] == material.pages["2"]
    assert result["summary"]["grounding_rate"] == 1.0
    assert result["summary"]["refusal_accuracy"] == 1.0


def test_기본은_지금까지처럼_글자_복사다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """--cite를 안 주면 동작이 조금도 바뀌지 않는다."""
    def boom(*args, **kwargs):
        raise AssertionError("줄 고르기 경로를 불러서는 안 된다")

    monkeypatch.setattr("qna.services.lineref.call", boom)
    result = run(monkeypatch, suite_file, offering, user, tmp_path)

    assert result["summary"]["grounding_rate"] == 1.0


def test_줄_고르기는_멀티모달과_함께_쓸_수_없다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """번호는 텍스트에 붙는다. PDF를 함께 보내면 무엇을 근거로 골랐는지 알 수 없다."""
    material.original_pdf = b"%PDF-1.4 fake"
    material.save(update_fields=["original_pdf"])
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(CommandError, match="줄 고르기"):
        call_command("evaluate", set=suite_file, class_id=offering.id,
                     owner=user.username, out=str(tmp_path / "x.json"),
                     cite="lines", with_pdf=True)


def test_줄_고르기는_캐스케이드와_함께_쓸_수_없다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """되묻기 조건이 '인용을 못 찾음'인데, 이 방식에서는 거의 일어나지 않는다.

    조용히 무시하면 결과 파일에는 두 모델이 적히고 실제로는 하나만 부른 꼴이 된다.
    """
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(CommandError, match="줄 고르기"):
        call_command("evaluate", set=suite_file, class_id=offering.id,
                     owner=user.username, out=str(tmp_path / "x.json"),
                     cite="lines", fast_model="mercury-2")


def test_심판을_켜면_충실도가_남는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    result = run(monkeypatch, suite_file, offering, user, tmp_path, judge=True)

    # g1은 요소 2개 중 1개 — 0.5. t1은 함정이라 요소가 없어 분모에서 빠진다.
    assert result["summary"]["completeness_rate"] == pytest.approx(0.5)
    assert judged, "심판을 부르지 않았다"


def test_심판을_안_켜면_부르지_않는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """기본이 꺼짐이어야 한다 — 심판은 문항당 호출을 하나 더해 무료 티어
    할당량(분당 15회)에 두 배로 빨리 걸린다.
    """
    result = run(monkeypatch, suite_file, offering, user, tmp_path)

    assert result["summary"]["completeness_rate"] is None
    assert judged == []
