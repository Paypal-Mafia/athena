"""manage.py cache_probe — 캐시가 실제로 걸리는지 재는 관측 명령.

tech-plan-results.md에 `cache_report`로 계획됐지만 만들어지지 않았고, 문턱 실험은
임시로 돌려서 **재현이 안 된다.** §7-1의 숫자(5주차 0% / 6주차 65.4%)를 다시
확인하거나 다른 업체에서 재려면 명령이 있어야 한다.

**재는 것:** 같은 앞부분(계층 1~3)을 질문만 바꿔 여러 번 보내고, 두 번째부터
`cached_tokens`가 0이 아닌지 본다. 이것이 tech-plan-results.md의 스파이크 1·5를
한 번에 답한다 — "암묵 캐시가 자동으로 걸리는가", "가변 부분이 뒤에 붙어도 앞부분
캐시가 유지되는가".

**채점하지 않는다.** 답변 품질은 evaluate가 잰다. 여기서 나오는 건 토큰뿐이다.
"""
import io
import json

import pytest
from django.core.management import CommandError, call_command

from qna.models import ClassMaterial


@pytest.fixture
def material(user, offering):
    return ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5, filename="w5.pdf",
        pages={"1": "힙은 완전이진트리다.", "2": "힙순서 속성이 적혀 있습니다."},
        layout_pages={"1": "힙은   완전이진트리다.", "2": "힙순서   속성이 적혀 있습니다."},
    )


def fake_calls(record, cached_after_first=1800):
    """첫 호출은 캐시 0, 두 번째부터 캐시가 걸리는 모델."""
    def call(contents, model=None, timeout_ms=None, cache_key=None):
        prompt = "".join(p for kind, p in contents if kind == "text")
        record.append({"prompt": prompt, "model": model, "cache_key": cache_key})
        cached = 0 if len(record) == 1 else cached_after_first
        return json.dumps({"answer": "네.", "evidence_page": 0, "evidence_quote": ""}), {
            "prompt_tokens": 2342, "cached_tokens": cached, "output_tokens": 5}
    return call


def run(monkeypatch, offering, user, tmp_path, record=None, **extra):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("qna.services.answer.call_contents_raw",
                        fake_calls(record if record is not None else []))
    out = tmp_path / "probe.json"
    call_command("cache_probe", class_id=offering.id, owner=user.username,
                 week=5, out=str(out), **extra)
    return json.loads(out.read_text(encoding="utf-8"))


class TestProbe:
    def test_기본으로_두_번_부른다(self, monkeypatch, offering, user, material, tmp_path):
        """한 번만 부르면 캐시가 걸렸는지 알 수 없다 — 두 번째가 판정이다."""
        record = []
        result = run(monkeypatch, offering, user, tmp_path, record=record)

        assert len(record) == 2
        assert len(result["calls"]) == 2

    def test_횟수를_지정할_수_있다(self, monkeypatch, offering, user, material, tmp_path):
        record = []
        run(monkeypatch, offering, user, tmp_path, record=record, times=3)
        assert len(record) == 3

    def test_호출마다_프롬프트와_캐시_토큰을_남긴다(
            self, monkeypatch, offering, user, material, tmp_path):
        result = run(monkeypatch, offering, user, tmp_path)

        first, second = result["calls"]
        assert first["prompt_tokens"] == 2342
        assert first["cached_tokens"] == 0
        assert second["cached_tokens"] == 1800

    def test_두번째_이후로_hit_ratio를_낸다(
            self, monkeypatch, offering, user, material, tmp_path):
        """첫 호출은 캐시를 만드는 호출이라 분모에 넣으면 비율이 절반으로 깎인다."""
        result = run(monkeypatch, offering, user, tmp_path)
        assert result["cache_hit_ratio_after_first"] == pytest.approx(1800 / 2342)

    def test_앞부분은_매번_같고_질문만_다르다(
            self, monkeypatch, offering, user, material, tmp_path):
        """이게 계층 규율이 실제 호출에서도 지켜지는지 보는 유일한 자리다."""
        record = []
        run(monkeypatch, offering, user, tmp_path, record=record, times=3)

        prefixes = {call["prompt"][:400] for call in record}
        questions = {call["prompt"].rsplit("질문:", 1)[-1] for call in record}
        assert len(prefixes) == 1, "앞부분이 갈렸다 — 캐시가 걸릴 수 없다"
        assert len(questions) == 3, "질문이 같으면 가변부가 캐시를 깨는지 알 수 없다"

    def test_프롬프트에_열_배치_판을_싣는다(
            self, monkeypatch, offering, user, material, tmp_path):
        """서비스가 보내는 것과 같은 판이어야 잰 숫자가 실제 값이 된다."""
        record = []
        run(monkeypatch, offering, user, tmp_path, record=record)
        assert "힙순서   속성" in record[0]["prompt"]

    def test_모델을_갈아끼울_수_있다(self, monkeypatch, offering, user, material, tmp_path):
        record = []
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        run(monkeypatch, offering, user, tmp_path, record=record, model="gpt-5.6")
        assert record[0]["model"] == "gpt-5.6"

    def test_캐시_키를_주면_함께_보낸다(self, monkeypatch, offering, user, material, tmp_path):
        """같은 수업·주차의 요청을 한 캐시로 몰 수 있는지 재는 자리."""
        record = []
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        run(monkeypatch, offering, user, tmp_path, record=record,
            model="gpt-5.6", cache_key="auto")
        assert record[0]["cache_key"] == f"class:{offering.id}:week:5"

    def test_안_주면_보내지_않는다(self, monkeypatch, offering, user, material, tmp_path):
        record = []
        run(monkeypatch, offering, user, tmp_path, record=record)
        assert record[0]["cache_key"] is None


class TestSafety:
    def test_결과_파일에_강의자료_본문을_남기지_않는다(
            self, monkeypatch, offering, user, material, tmp_path):
        """§3-1 — 자료 원본은 올린 본인만 본다. 관측 기록이 그 원칙을 새게 하면 안 된다."""
        out = tmp_path / "probe.json"
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setattr("qna.services.answer.call_contents_raw", fake_calls([]))
        call_command("cache_probe", class_id=offering.id, owner=user.username,
                     week=5, out=str(out))

        raw = out.read_text(encoding="utf-8")
        assert "완전이진트리" not in raw
        assert "힙순서" not in raw

    def test_출력이_윈도우_콘솔_인코딩을_통과한다(
            self, monkeypatch, offering, user, material, tmp_path):
        """실제로 터진 적이 있다(concepts 리포트). 윈도우 콘솔 기본 코드페이지(cp949)에
        em-dash가 없어서 첫 줄에서 UnicodeEncodeError로 죽었다. StringIO를 쓰는
        테스트는 이걸 못 잡으므로 인코딩을 직접 확인한다.

        사용량을 못 받은 경우를 쓴다 — 적중률과 판정 두 줄이 다 '못 잼' 갈래로
        가서, 그 갈래가 화면에 내보내는 글자를 한 번에 지난다.
        """
        def no_usage(contents, model=None, timeout_ms=None, cache_key=None):
            return "{}", {}

        buf = io.StringIO()
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setattr("qna.services.answer.call_contents_raw", no_usage)
        call_command("cache_probe", class_id=offering.id, owner=user.username,
                     week=5, out=str(tmp_path / "p.json"), stdout=buf)

        buf.getvalue().encode("cp949")

    def test_자료가_없으면_부르기_전에_멈춘다(
            self, monkeypatch, offering, user, tmp_path):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        with pytest.raises(CommandError, match="자료"):
            call_command("cache_probe", class_id=offering.id, owner=user.username,
                         week=5, out=str(tmp_path / "x.json"))

    def test_키가_없으면_부르기_전에_멈춘다(
            self, monkeypatch, offering, user, material, tmp_path):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(CommandError, match="OPENAI_API_KEY"):
            call_command("cache_probe", class_id=offering.id, owner=user.username,
                         week=5, model="gpt-5.6", out=str(tmp_path / "x.json"))
