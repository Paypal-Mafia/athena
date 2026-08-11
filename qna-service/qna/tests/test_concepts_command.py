"""`manage.py concepts` — 아카이브를 개념으로 묶어 보여준다."""
import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from qna.models import ClassMaterial, Question
from qna.services import concepts


def run(**options):
    out = StringIO()
    call_command("concepts", stdout=out, **options)
    return out.getvalue()


@pytest.fixture
def archive(user, offering):
    ClassMaterial.objects.create(owner=user, class_offering=offering, week=6,
                                 filename="heap.pdf", pages={"1": "힙 순서 속성"})
    for text in ["힙 순서 속성이 뭔가요?", "부모 키가 더 커야 하나요?", "upHeap이 뭔가요?"]:
        Question.objects.create(class_offering=offering, author=user,
                                week=6, content=text)
    return offering


def test_개념별_질문_수를_많은_순으로_보여준다(archive, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(concepts, "_call_model", lambda prompt: json.dumps({
        "concepts": [
            {"name": "upHeap", "questions": [2]},
            {"name": "힙 순서 속성", "questions": [0, 1]},
        ]}, ensure_ascii=False))

    output = run(class_id=archive.id, week=6)

    assert output.index("힙 순서 속성") < output.index("upHeap")
    assert "2건" in output
    assert "1건" in output


def test_자료가_없으면_알려주고_멈춘다(user, offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    Question.objects.create(class_offering=offering, author=user,
                            week=6, content="힙이 뭔가요?")

    with pytest.raises(CommandError, match="자료"):
        run(class_id=offering.id, week=6)


def test_출력이_윈도우_콘솔_인코딩을_통과한다(archive, monkeypatch):
    # 실제로 터졌다. 윈도우 콘솔 기본 코드페이지(cp949)에 em-dash가 없어서
    # 리포트가 첫 줄에서 UnicodeEncodeError로 죽었다. 테스트는 StringIO를 써서
    # 이걸 못 잡는다 — 인코딩을 직접 확인한다.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(concepts, "_call_model", lambda prompt: json.dumps({
        "concepts": [{"name": "힙 순서 속성", "questions": [0, 1]}]}, ensure_ascii=False))

    output = run(class_id=archive.id, week=6)

    output.encode("cp949")


def test_분류에_실패해도_죽지_않는다(archive, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    output = run(class_id=archive.id, week=6)

    assert "묶지 못" in output
