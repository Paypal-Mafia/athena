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
         "question": "둘째 페이지에 뭐가 있나요?"},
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


def fake_call(contents, model=None, timeout_ms=None):
    """함정 질문에는 근거를 대지 않는, 잘 행동하는 모델."""
    prompt = "".join(p for kind, p in contents if kind == "text")
    if "자료에 없는 것" in prompt:
        body = {"answer": "자료에 없습니다.", "evidence_page": 0, "evidence_quote": ""}
    else:
        body = {"answer": "힙순서 속성입니다.", "evidence_page": 2,
                "evidence_quote": "힙순서 속성이 적혀 있습니다"}
    return json.dumps(body, ensure_ascii=False), {"prompt_tokens": 100,
                                                  "cached_tokens": 0, "output_tokens": 10}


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
