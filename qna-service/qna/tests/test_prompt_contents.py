"""자료 원본(PDF)을 프롬프트에 함께 실을 수 있게 한다 — 계획 C.

**왜 필요한가.** pypdf 텍스트 추출은 기호와 표 구조를 잃는다. 실측된 손실:
  - p.15 원문 `부모는 첨자 ⌊i/2⌋에 존재` → 추출본 `부모는 첨자 i에 존재` (틀린 문장)
  - p.16 성능 요약 표의 행·열이 한 줄로 뭉개짐
기준선에서 모델은 이걸 성실하게 읽고 "부모는 i/2번 첨자", "연결·순차 모두 O(n)"
이라고 답했다. **모델 잘못이 아니라 입력이 깨진 것이다.**

**왜 텍스트를 빼지 않고 함께 넣는가(하이브리드).** 근거 하이라이트는 추출된
텍스트 좌표 위에서 동작한다. 모델이 이미지를 보고 인용하면 텍스트에 없는 글자를
내놓아 매칭이 깨진다 — 지금 성립률 96%가 우리가 가진 가장 강한 숫자다.
이해는 이미지로, 인용은 텍스트로 나눈다.

**PDF는 주차 계층에 들어간다.** 주차 단위로 고정이라 캐시 대상이다.
"""
import pytest

from qna.services.answer import build_contents, cacheable_prefix

MATERIAL = {1: "우선순위 큐를 무순리스트로 구현하면 insertItem이 O(1)이다."}
PDF = b"%PDF-1.4 fake bytes"
HISTORY = [("앞 질문인가요?", "앞 답변입니다.")]


def kinds(contents):
    return [kind for kind, _ in contents]


def text_of(contents):
    return "".join(payload for kind, payload in contents if kind == "text")


@pytest.mark.django_db
class TestBuildContents:
    def test_자료가_없으면_텍스트_하나로_나간다(self, offering):
        contents = build_contents(offering, "질문", 5, MATERIAL, HISTORY)

        assert kinds(contents) == ["text"]
        assert text_of(contents) == (
            __import__("qna.services.answer", fromlist=["x"])
            .build_prompt(offering, "질문", 5, MATERIAL, HISTORY))

    def test_PDF는_주차_계층_자리에_들어간다(self, offering):
        """이력·질문 뒤에 붙으면 캐시 대상에서 빠진다. 자료 바로 뒤여야 한다."""
        contents = build_contents(offering, "질문", 5, MATERIAL, HISTORY, pdf=PDF)

        assert kinds(contents) == ["text", "pdf", "text"]
        before, _, after = contents
        assert "[p.1]" in before[1]          # 자료 텍스트는 PDF 앞
        assert "앞 질문인가요?" in after[1]   # 이력·질문은 PDF 뒤
        assert "질문" in after[1]

    def test_PDF_바이트가_그대로_실린다(self, offering):
        contents = build_contents(offering, "질문", 5, MATERIAL, pdf=PDF)
        assert [payload for kind, payload in contents if kind == "pdf"] == [PDF]

    def test_PDF가_있어도_텍스트_내용은_같다(self, offering):
        """이미지를 더하는 것이지 텍스트를 빼는 게 아니다 — 하이라이트가 텍스트에 매인다."""
        plain = build_contents(offering, "질문", 5, MATERIAL, HISTORY)
        with_pdf = build_contents(offering, "질문", 5, MATERIAL, HISTORY, pdf=PDF)

        assert text_of(plain) == text_of(with_pdf)


@pytest.mark.django_db
class TestQuoteDiscipline:
    def test_인용은_텍스트_블록에서만_하라고_지시한다(self, offering):
        """모델이 이미지에서 읽은 글자를 인용하면 매칭이 깨진다."""
        prefix = cacheable_prefix(offering, 5, MATERIAL)
        assert "=== 강의자료 ===" in prefix
        assert "블록" in prefix and "복사" in prefix

    def test_이_지시는_PDF_유무와_무관하게_같다(self, offering):
        """규칙이 조건부로 바뀌면 전역 계층이 두 종류가 돼 캐시가 갈린다."""
        plain = build_contents(offering, "질문", 5, MATERIAL)
        with_pdf = build_contents(offering, "질문", 5, MATERIAL, pdf=PDF)

        assert text_of(plain).split("질문:")[0] == text_of(with_pdf).split("질문:")[0]
