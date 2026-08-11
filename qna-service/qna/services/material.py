"""강의자료 PDF에서 텍스트를 뽑고, 답변의 근거 위치를 찾는다.

프롬프트에 자료 전문을 넣는다. 한 주차가 수천 자 규모라 검색·청킹이 필요한
크기가 아니고, 전문을 넣어야 모델이 근거 페이지를 스스로 고를 수 있다.

근거 하이라이트를 그냥 문자열 검색으로 하면 대부분 실패한다. 두 가지 이유다.
- 추출된 PPT 텍스트는 띄어쓰기가 깨진다("PQ-Sort의일종"). 모델은 자연스럽게
  띄어 쓰므로 공백을 무시하고 찾아야 한다.
- 모델이 자료의 떨어진 두 곳을 이어붙여 인용하는 일이 있다. 통째로 못 찾으면
  조각으로 쪼개 각각 찾는다.
"""
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError

# 이보다 짧은 조각은 페이지 아무 데나 걸려서 하이라이트로 의미가 없다.
MIN_FRAGMENT = 8

# 모델이 항목을 병합했을 때 되쪼개는 기준 — 개행, 쉼표, 가운뎃점, 슬래시, 넓은 공백.
_FRAGMENT_SPLIT = re.compile(r"[\n,·/]|\s{2,}")

# 공백처럼 없는 셈 치는 글자 — PPT 불릿. 화면에서는 글머리 기호일 뿐이라 모델은
# 그냥 건너뛰고 읽는데, 추출된 텍스트에는 남아 있어 매칭을 깬다.
#
# 기준선 측정에서 실제로 났다. 모델이 p.13을 이렇게 인용했다:
#   "초기 리스트가 완전히 또는 거의 정렬된 경우 in-place insertion-sort가더 빠르다"
# 원문은 두 조각 사이에 ◼이 있어 통째 매칭이 실패했다. 모델은 잘못한 게 없다 —
# 사람이 읽는 대로 이어 읽었을 뿐이다.
# ◦는 Symbol 폰트 0x77(ω)이 하위 글머리 기호로 쓰인 것을 복원한 결과다.
_BULLETS = "◼◆•▪‣▶※□○◦"
_IGNORABLE = re.compile(rf"[\s{_BULLETS}]+")


def _is_ignorable(ch):
    return ch.isspace() or ch in _BULLETS


# ── Symbol 폰트 복구 ─────────────────────────────────────────
#
# PowerPoint가 수식 기호(← ≥ ⌊ …)를 Symbol 폰트 글자로 넣으면, PDF에는 유니코드가
# 아니라 사설 영역(U+F020~U+F0FF) 코드포인트로 남는다. pypdf 기본 모드는 이걸
# 통째로 버려서 원문이 조용히 망가진다:
#
#   원문   부모는 첨자 i/2에 존재        →  추출   부모는 첨자 i에 존재
#   원문   key(v) ≥ key(parent(v))     →  추출   key(v)  key(parent(v))
#   원문   for i ← ⌊n/2⌋ downto 1      →  추출   for i  n/2 downto 1
#
# 두 자료(5·6주차) 전수 조사에서 14종 83회, 그중 ←가 48회 — 의사코드 전부가
# 이 상태였다. 모델이 "부모는 첨자 i에 존재"를 성실히 읽고 틀린 답을 내던 것이
# 여기서 나왔다. 자료 원본을 멀티모달로 함께 보내도 같은 문제를 풀 수 있지만,
# 실측에서 지연이 4.2배(2,177→9,110ms)가 됐다. 이 표는 지연을 안 늘린다.
#
# 값은 Adobe Symbol 인코딩. 0xEB/0xFB는 대괄호의 아랫조각인데, PPT에서 바닥
# 기호(⌊ ⌋)를 그리는 데 쓰인다.
SYMBOL_PUA = {0xF000 + code: char for code, char in {
    0x2D: "−", 0x2F: "/", 0x31: "1", 0x32: "2", 0x3C: "<", 0x3D: "=", 0x3E: ">",
    0x40: "≅", 0x44: "Δ", 0x47: "Γ", 0x4C: "Λ", 0x51: "Θ", 0x53: "Σ", 0x57: "Ω",
    0x61: "α", 0x62: "β", 0x64: "δ", 0x65: "ε", 0x6C: "λ", 0x6D: "μ",
    0x70: "π", 0x72: "ρ", 0x73: "σ", 0x74: "τ", 0x77: "◦",  # ω는 하위 불릿으로 쓰인다
    0xA3: "≤", 0xA5: "∞", 0xAB: "↔", 0xAC: "←", 0xAD: "↑", 0xAE: "→", 0xAF: "↓",
    0xB0: "°", 0xB1: "±", 0xB3: "≥", 0xB4: "×", 0xB7: "·", 0xB8: "÷", 0xB9: "≠",
    0xBA: "≡", 0xBB: "≈", 0xBC: "…",
    0xC5: "⊕", 0xC6: "∅", 0xC7: "∩", 0xC8: "∪", 0xCC: "⊂", 0xCD: "⊆",
    0xCE: "∈", 0xCF: "∉", 0xD6: "√", 0xD7: "·", 0xD8: "¬", 0xD9: "∧", 0xDA: "∨",
    0xDB: "⇔", 0xDC: "⇐", 0xDE: "⇒", 0xE5: "∑", 0xEB: "⌊", 0xF2: "∫", 0xFB: "⌋",
}.items()}

# 사설영역 전체를 훑되, 표에 없는 코드포인트는 None으로 두어 지운다.
# (원문자를 소스에 박으면 화면에서 공백과 구별되지 않아 읽을 수 없다.)
_PUA_TABLE = {code: SYMBOL_PUA.get(code) for code in range(0xF000, 0xF100)}


def decode_symbols(text):
    """Symbol 폰트 사설영역 코드포인트를 원래 기호로 되돌린다.

    매핑에 없는 사설영역 글자는 지운다 — 남기면 화면에 두부(□)가 뜨고,
    인용문 매칭에도 걸리적거린다.
    """
    return (text or "").translate(_PUA_TABLE)


def tidy_layout(text):
    """layout 추출본의 여백을 정리한다. 열 구분은 남기고 과한 공백만 줄인다.

    layout 모드를 쓰는 이유는 표 때문이다. 기본 모드는 성능 요약 표를 한 줄로
    뭉개서 어느 값이 어느 작업인지 알 수 없게 만든다 — 실제로 오답이 났다.
    다만 열을 표현하는 공백이 그대로면 텍스트가 두 배가 되므로, 열 경계는
    남기되(3칸) 그 이상은 줄인다. 실측 결과 원본의 1.3배 선에서 멈춘다.
    """
    text = re.sub(r"[ \t]{4,}", "   ", text or "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


class MaterialError(Exception):
    """자료를 읽을 수 없다. 업로드 경로가 400으로 돌려주라는 뜻이다."""


def _plain_text(page):
    """읽기 순서대로 이어 붙인 텍스트 — 문장이 끊기지 않는다."""
    return decode_symbols(page.extract_text() or "").strip()


def _layout_text(page):
    """열 배치를 공백으로 살린 텍스트 — 표가 표로 남는다.

    pypdf에서 상대적으로 새 경로라 특정 페이지에서 터질 수 있다. 한 장 때문에
    업로드 전체를 실패시키지 않고 기본 모드로 물러난다.
    """
    try:
        raw = page.extract_text(extraction_mode="layout")
    except Exception:  # noqa: BLE001 — 추출기 내부 오류 종류가 열려 있다
        raw = None
    return tidy_layout(decode_symbols(raw or "")) or _plain_text(page)


# 같은 PDF에서 두 가지 텍스트를 뽑는다. 목적이 달라 요구가 정반대이기 때문이다.
#
#   plain  — 읽기 순서대로 이어 붙인다. **근거 하이라이트와 화면**이 쓴다.
#   layout — 열 배치를 공백으로 살린다. **모델에게 보내는 프롬프트**가 쓴다.
#
# 왜 하나로 못 쓰나. 실측으로 갈렸다. layout만 쓰면 성능 요약 표가 표로 남아
# 답변 정확도가 오르지만(visual 75%→100%), 다단 슬라이드에서 왼쪽·오른쪽 단이
# 같은 줄에 섞여 **문장이 끊긴다** — 근거 성립률이 100%→68%로 무너졌고, 실패
# 8건 중 6건이 plain에서는 그대로 찾아졌다. 반대로 plain만 쓰면 표를 잃는다.
EXTRACTORS = {"plain": _plain_text, "layout": _layout_text}


def extract_pages(file, mode="plain"):
    """{페이지 번호(1부터): 텍스트}. 읽을 수 없으면 MaterialError."""
    extract = EXTRACTORS[mode]
    try:
        reader = PdfReader(file)
        return {i: extract(page) for i, page in enumerate(reader.pages, start=1)}
    except (PdfReadError, OSError, ValueError) as exc:
        raise MaterialError("PDF를 읽을 수 없습니다.") from exc


def _find_ignoring_whitespace(page_text, needle):
    """공백·불릿을 무시하고 찾아 원문 (start, end)로 되돌린다. 없으면 None.

    구간은 원문 좌표라, 사이에 낀 불릿은 하이라이트 안에 함께 들어간다. 원래
    인용문 사이에 있던 글머리 기호이므로 화면에서 어색하지 않다.
    """
    kept = [(i, ch) for i, ch in enumerate(page_text) if not _is_ignorable(ch)]
    stripped = "".join(ch for _, ch in kept)
    target = _IGNORABLE.sub("", needle)
    if len(target) < MIN_FRAGMENT:
        return None
    at = stripped.find(target)
    if at < 0:
        return None
    return kept[at][0], kept[at + len(target) - 1][0] + 1


def locate_evidence(page_text, quote):
    """인용문을 칠할 (start, end) 구간 목록. 근거가 없으면 빈 목록.

    빈 목록은 "모델이 자료에 없는 것을 인용했다"는 신호이기도 하다.
    """
    if not page_text or not quote:
        return []

    whole = _find_ignoring_whitespace(page_text, quote)
    if whole:
        return [whole]

    spans = []
    for fragment in _FRAGMENT_SPLIT.split(quote):
        span = _find_ignoring_whitespace(page_text, fragment)
        if span and span not in spans:
            spans.append(span)
    return sorted(spans)


def find_quote(page_map, quote):
    """인용문이 실제로 놓인 (쪽 번호, 구간 목록). 못 찾으면 None.

    선배 질문을 내 자료 위에 올릴 때 쓴다. 계보는 학수번호+학과로 잇고
    (permissions.require_lineage_enrollment) 선배와 나는 다른 개설강좌 —
    곧 **다른 PDF**다. 교수가 슬라이드 한 장만 끼워 넣어도 12쪽이 서로 다른
    내용이 되므로, 답변에 적힌 쪽 번호를 그대로 믿으면 **조용히 틀린다.**
    화면상 멀쩡해 보여서 누가 짚기 전까지 아무도 모르는 종류의 오류다.
    번호 대신 인용문 글자를 되찾아, 찾은 자리를 답으로 삼는다.

    못 찾으면 None이고, 호출부는 그 질문을 **띄우지 않는다.** 여기서 쪽
    번호로 물러나면 위에 적은 그 실패로 정확히 되돌아간다.

    여러 쪽에 걸리면 **칠할 구간이 가장 긴 쪽**을 고른다. 인용문이 통째로 든
    쪽과 짧은 조각 하나만 우연히 걸린 쪽 중 앞엣것이 그 슬라이드다. 같은
    길이면 앞 쪽을 고른다 — 실측(19건 교차 검사)에서 여러 쪽에 걸린 것은
    16건 중 1건이었다.
    """
    if not quote:
        return None

    best = None  # (덮은 글자 수, 쪽, 구간)
    for page in sorted(page_map):
        spans = locate_evidence(page_map[page], quote)
        if not spans:
            continue
        covered = sum(end - start for start, end in spans)
        if best is None or covered > best[0]:
            best = (covered, page, spans)

    return None if best is None else (best[1], best[2])
