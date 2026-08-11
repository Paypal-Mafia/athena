"""시드 문답에 붙일 근거를 자료에서 고른다.

왜 필요한가. 선배 질문은 **근거가 있어야만** 화면에 뜬다. 서버는 선배 답변의
인용문을 읽는 사람의 자료에서 되찾아 그 쪽에 올리는데(ArchivedQuestionSerializer),
인용문이 없으면 되찾을 것이 없어 evidence가 null이 되고 화면은 그 질문을 버린다.
쪽 번호로 물러나지 않기로 했기 때문이다 — 선배와 후배는 다른 PDF를 쓴다.

그래서 인용문을 **지어내면 안 된다.** 자료에 실제로 있는 문장이라야 되찾히고,
되찾히지 않으면 붙이나 마나다.
"""
from .material import MIN_FRAGMENT, find_quote


def _usable_lines(pages):
    """(쪽, 줄) 목록 — 되찾을 수 있을 만큼 긴 줄만.

    MIN_FRAGMENT 아래는 페이지 아무 데나 걸려서 위치가 뜻을 잃는다. 같은 하한을
    쓰는 곳이 locate_evidence이므로 값을 여기서 다시 정하지 않는다.
    """
    lines = []
    for page in sorted(pages):
        for line in str(pages[page]).splitlines():
            text = line.strip()
            if len(text.replace(" ", "")) >= MIN_FRAGMENT:
                lines.append((page, text))
    return lines


def pick_evidence(pages, index):
    """index번째 질문에 붙일 (쪽, 인용문). 쓸 문장이 없으면 None.

    질문을 여러 쪽에 **고루** 흩는다. 전부 한 쪽에 몰면 그 쪽만 뜨겁고 나머지는
    0건이 되어, "어디에서 질문이 몰렸나"를 보여주려는 화면이 거짓말을 한다.

    고른 문장이 실제로 되찾히는지 여기서 확인한다. 확인 없이 붙이면 화면에서
    조용히 사라지고, 왜 안 보이는지는 한참 뒤에나 알게 된다.
    """
    lines = _usable_lines(pages)
    if not lines:
        return None

    # 흩는 순서는 index를 줄 수로 나눈 나머지다 — 같은 자료·같은 index면 늘 같은
    # 결과라, 시드를 다시 돌려도 근거가 흔들리지 않는다.
    start = index % len(lines)
    for offset in range(len(lines)):
        page, quote = lines[(start + offset) % len(lines)]
        if find_quote(pages, quote) is not None:
            return page, quote
    return None
