"""수식 기호 복구 — 계획 C를 멀티모달 없이 푸는 길.

**무엇을 발견했나.** 강의자료의 ← ≥ ≤ ⌊ ⌋ 같은 기호는 사라진 게 아니었다.
PowerPoint가 Symbol 폰트로 넣은 글자라 PDF에는 사설 영역(U+F020~U+F0FF)
코드포인트로 남아 있는데, pypdf 기본 모드가 그걸 통째로 버리고 있었다.

    원문   부모는 첨자 i/2에 존재
    추출   부모는 첨자 i에 존재      ← /2가 통째로 사라진다

두 자료 전수 조사에서 14종 83회. ←가 48회로 의사코드 전부가 이 상태였다.

**왜 이게 멀티모달보다 나은가.** PDF 원본을 함께 보내는 방식은 visual 문항
정확도를 75%→87.5%로 올렸지만 지연이 2,177ms→9,110ms(4.2배)가 됐다. 기호를
제대로 뽑으면 같은 문제를 지연 증가 없이 푼다.

layout 모드도 함께 쓴다 — 기본 모드는 표를 한 줄로 뭉개서 어느 값이 어느
작업인지 알 수 없게 만든다(p.16 성능 요약 표에서 실제로 오답이 났다).
"""
from qna.services.material import SYMBOL_PUA, decode_symbols, tidy_layout

# PUA 문자는 화면에서 공백과 구별되지 않는다. 반드시 이스케이프로 적는다 —
# 원문자를 그대로 붙여넣으면 이 파일을 나중에 아무도 읽을 수 없다.
ARROW_LEFT = chr(0xF0AC)   # Symbol 0xAC — 의사코드 배정, 자료에 48회
GREATER_EQ = chr(0xF0B3)   # Symbol 0xB3
LESS_EQ = chr(0xF0A3)      # Symbol 0xA3
FLOOR_L = chr(0xF0EB)      # Symbol 0xEB — 대괄호 아랫조각(왼쪽)
FLOOR_R = chr(0xF0FB)      # Symbol 0xFB — 대괄호 아랫조각(오른쪽)
SLASH, TWO = chr(0xF02F), chr(0xF032)
SWAP = chr(0xF0AB)         # Symbol 0xAB
EMPTY_SET = chr(0xF0C6)    # Symbol 0xC6
UNKNOWN = chr(0xF0D3)      # 매핑에 없는 사설영역 문자


class TestDecodeSymbols:
    def test_배정_화살표를_되살린다(self):
        """의사코드에서 48회 나온다. 이게 없으면 'k  key(root())'가 된다."""
        assert decode_symbols(f"1. k {ARROW_LEFT} key(root())") == "1. k ← key(root())"

    def test_부등호를_되살린다(self):
        assert (decode_symbols(f"key(v) {GREATER_EQ} key(parent(v))")
                == "key(v) ≥ key(parent(v))")
        assert decode_symbols(f"h {LESS_EQ} log n + 1") == "h ≤ log n + 1"

    def test_바닥_괄호를_되살린다(self):
        """PPT가 대괄호 아랫조각으로 바닥 기호를 그렸다. w6 p.40의 ⌊n/2⌋."""
        raw = f"for i {ARROW_LEFT} {FLOOR_L}n/2{FLOOR_R} downto 1"
        assert decode_symbols(raw) == "for i ← ⌊n/2⌋ downto 1"

    def test_숫자와_슬래시도_되살린다(self):
        """이게 빠지면 '부모는 첨자 i에 존재'라는 틀린 문장이 된다."""
        assert decode_symbols(f"부모는 첨자 i{SLASH}{TWO}에 존재") == "부모는 첨자 i/2에 존재"

    def test_교환_화살표와_공집합(self):
        assert decode_symbols(f"A[pass] {SWAP} A[minLoc]") == "A[pass] ↔ A[minLoc]"
        assert decode_symbols(f"l.left {ARROW_LEFT} {EMPTY_SET}") == "l.left ← ∅"

    def test_모르는_사설영역_문자는_지운다(self):
        """매핑에 없는 글자를 남기면 화면에 두부(□)가 뜨고 인용 매칭도 깨진다."""
        assert decode_symbols("앞뒤") == "앞뒤"

    def test_보통_글자는_건드리지_않는다(self):
        assert decode_symbols("O(n log n) 시간에 정렬") == "O(n log n) 시간에 정렬"

    def test_매핑표가_비어_있지_않다(self):
        assert SYMBOL_PUA[0xF0AC] == "←" and SYMBOL_PUA[0xF0B3] == "≥"


class TestTidyLayout:
    """layout 모드는 열을 공백으로 표현한다. 열은 살리되 여백은 줄인다."""

    def test_열_구분은_남긴다(self):
        """표에서 이 공백이 곧 열 경계다. 다 지우면 값이 어느 열인지 잃는다."""
        tidied = tidy_layout("연결        O(1)        O(log n)")
        assert "   " in tidied
        assert "O(1)" in tidied and "O(log n)" in tidied

    def test_과한_여백은_줄인다(self):
        assert "        " not in tidy_layout("가" + " " * 40 + "나")

    def test_빈_줄이_길게_이어지지_않는다(self):
        assert tidy_layout("가\n\n\n\n\n나") == "가\n\n나"

    def test_줄_끝_공백과_앞뒤_여백을_턴다(self):
        assert tidy_layout("  \n가   \n나  \n  ") == "가\n나"
