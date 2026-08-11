"""인용을 '글자 복사'가 아니라 '줄 고르기'로 받는다 (select-then-generate).

**지금 방식과 무엇이 다른가.** 지금은 모델이 자료의 문장을 그대로 옮겨 적고,
우리가 원문에서 되찾아 검증한다. 되찾지 못하면 환각 신호다 — 이 서비스의 가장
값진 자산이고, 잣대·회귀 발견·모델 캐스케이드가 전부 거기서 나왔다.

대가도 분명하다. **모델이 옮겨 적기를 틀리면 성립하지 않는다.** 실측:

    Gemini 3.1 flash-lite   성립률 98.7%
    Mercury 2 (diffusion)   성립률 82.7%  ← 2배 빠른데 이것 때문에 단독 채택 못 함

줄에 번호를 붙여 주고 번호로 고르게 하면 옮겨 적을 일이 아예 없다. 고른 구간을
**우리가** 원문에서 잘라내므로 성립이 구조적으로 보장된다. 학계에서는 이 방향을
attribute-first(먼저 고르고 그 위에서 생성)라 부른다.

**그런데 공짜가 아니다 — 성립률이 자동으로 100%가 되면 환각 신호가 죽는다.**
그래서 이건 "적용"이 아니라 "재보고 고를 것"이다. 판정 기준을 미리 못 박는다:

    근거 페이지 정확도와 답변 정확도가 지금보다 떨어지지 않아야 한다.
    떨어지면, 성립률이 100%여도 채택하지 않는다.

**왜 줄 단위인가 (실측으로 정했다).** 최종 파이프라인 실행 4회의 인용문 48건을
지금 추출본에 대고 재보니:

    한 줄 안에 들어감        29.2%
    이어진 여러 줄로 표현됨  50.0%   ← 그래서 단일 번호가 아니라 **구간**을 받는다
    떨어진 줄을 이어붙임     18.8%   ← 이 방식으로는 만들 수 없다(만들면 안 되는 것이기도 하다)
    원문에 아예 없음          2.1%

줄은 plain 추출본에서 **물리적으로 이어진 구간**이라, 잘라낸 결과가 반드시
원문의 연속 부분문자열이 된다. 이 파일이 지키는 불변식이 그것이다.
"""

# 페이지 머리표. 모델이 근거 페이지를 함께 골라야 하므로 번호와 함께 보인다.
PAGE_MARK = "[p.{number}]"


def numbered(pages):
    """(모델에게 보일 텍스트, {줄번호: (페이지, 줄내용)}).

    빈 줄에는 번호를 주지 않는다 — 번호를 낭비하면 모델이 빈 줄을 근거로 고른다.
    """
    lines, index, counter = [], {}, 0
    for number, text in sorted(pages.items()):
        lines.append(PAGE_MARK.format(number=number))
        for line in (text or "").splitlines():
            if not line.strip():
                continue
            counter += 1
            index[counter] = (number, line)
            lines.append(f"<{counter}> {line}")
    return "\n".join(lines), index


def resolve(pages, index, first, last=None):
    """{"page", "quote", "span": (start, end)} 또는 None.

    quote는 **원문의 연속 구간**이고, span은 그 구간의 좌표다.

    **좌표를 함께 주는 이유가 이 방식의 요점이다.** 지금 경로는 모델이 옮겨 적은
    문장을 원문에서 되찾아 칠하는데, 되찾기는 8자 미만을 거절한다(짧은 조각은
    페이지 아무 데나 걸린다). 여기서는 어느 구간인지 이미 알고 있으므로 되찾을
    이유가 없다 — 짧은 줄을 골라도 칠할 자리가 정확하다.

    None을 돌려주는 경우: 없는 번호 / 거꾸로 고른 구간 / 페이지를 넘는 구간.
    페이지를 넘으면 한 자리를 칠할 수 없으므로 거절한다.
    """
    last = first if last is None else last
    if first not in index or last not in index or last < first:
        return None

    page, _line = index[first]
    if index[last][0] != page:
        return None

    # 원문에서 직접 잘라낸다. 줄 내용을 다시 이어 붙이면 원문의 줄바꿈·공백과
    # 어긋날 수 있고, 그러면 이 함수가 지키려는 것이 무너진다.
    text = pages.get(page) or ""
    start = text.find(index[first][1])
    end_line = index[last][1]
    end = text.find(end_line, start)
    if start < 0 or end < 0:
        return None
    stop = end + len(end_line)
    return {"page": page, "quote": text[start:stop], "span": (start, stop)}
