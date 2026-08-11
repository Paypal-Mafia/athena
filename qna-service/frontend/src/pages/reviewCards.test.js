import { describe, expect, it } from "vitest";

import { groupQuestionsByPage, MAX_CARDS_PER_PAGE } from "./reviewCards";

const mine = (id, over) => ({
  id, content: `내 질문 ${id}`, answer: "답", anchor: null, evidence: null, ...over,
});
const senior = (id, over) => ({
  id, content: `선배 질문 ${id}`, answer: "답", evidence: null, ...over,
});

describe("groupQuestionsByPage", () => {
  it("가리킨 자리가 있으면 그 쪽에 세운다", () => {
    const { byPage } = groupQuestionsByPage({
      week: 5,
      mine: [mine(1, { anchor: { week: 5, page: 12, u: 0.3, v: 0.4 } })],
    });

    expect(byPage[12].cards.map((c) => c.id)).toEqual([1]);
  });

  it("가리킨 자리가 없으면 근거 쪽에 세운다", () => {
    // 채팅에서 온 질문이 여기 해당한다 — 좌표는 없고 근거 쪽은 있다
    const { byPage } = groupQuestionsByPage({
      week: 5,
      mine: [mine(2, { evidence: { week: 5, page: 7, spans: [] } })],
    });

    expect(byPage[7].cards.map((c) => c.id)).toEqual([2]);
  });

  it("가리킨 자리가 근거 쪽을 이긴다", () => {
    // 내가 직접 가리킨 자리가 모델이 고른 근거보다 정확하다
    const { byPage } = groupQuestionsByPage({
      week: 5,
      mine: [mine(3, { anchor: { week: 5, page: 12 },
                       evidence: { week: 5, page: 7, spans: [] } })],
    });

    expect(byPage[12]).toBeDefined();
    expect(byPage[7]).toBeUndefined();
  });

  it("자리를 못 찾은 내 질문은 버리지 않고 따로 모은다", () => {
    // 버리면 물어본 적 있는 질문이 사라져, 학생은 자기가 안 물어봤다고 믿는다
    const { byPage, unplaced } = groupQuestionsByPage({
      week: 5, mine: [mine(4)],
    });

    expect(Object.keys(byPage)).toHaveLength(0);
    expect(unplaced.map((q) => q.id)).toEqual([4]);
  });

  it("근거 주차가 다르면 이 자료의 쪽이 아니다", () => {
    // 크로스위크 — 5주차를 보다 3주차 자료에서 답을 찾은 질문이다.
    // 이 주차 슬라이드에 세우면 엉뚱한 쪽에 붙는다.
    const { byPage } = groupQuestionsByPage({
      week: 5,
      mine: [mine(5, { evidence: { week: 3, page: 9, spans: [] } })],
    });

    expect(byPage[9]).toBeUndefined();
  });

  // ── 선배 질문 ──────────────────────────────────────────────

  it("선배 질문은 되찾은 쪽에 세운다", () => {
    const { byPage } = groupQuestionsByPage({
      week: 5, seniors: [senior(11, { evidence: { week: 5, page: 2, spans: [[0, 5]] } })],
    });

    expect(byPage[2].cards[0].kind).toBe("senior");
  });

  it("자리를 못 찾은 선배 질문은 세우지 않는다", () => {
    // 서버가 인용문을 내 자료에서 못 찾으면 evidence가 null로 온다. 쪽 번호로
    // 물러나면 다른 PDF의 번호를 내 슬라이드에 붙이게 된다 — 조용히 틀린다.
    const { byPage, unplaced } = groupQuestionsByPage({
      week: 5, seniors: [senior(12)],
    });

    expect(Object.keys(byPage)).toHaveLength(0);
    expect(unplaced).toHaveLength(0);
  });

  it("선배 질문의 anchor는 쓰지 않는다", () => {
    // 있어도 그것은 선배 자료의 좌표다
    const { byPage } = groupQuestionsByPage({
      week: 5,
      seniors: [senior(13, { anchor: { week: 5, page: 30 }, evidence: null })],
    });

    expect(byPage[30]).toBeUndefined();
  });

  // ── 자리 다툼 ──────────────────────────────────────────────

  it("같은 쪽에서는 내 질문이 먼저다", () => {
    const at = (page) => ({ week: 5, page, spans: [] });
    const { byPage } = groupQuestionsByPage({
      week: 5,
      seniors: [senior(21, { evidence: at(4) })],
      mine: [mine(22, { evidence: at(4) })],
    });

    expect(byPage[4].cards.map((c) => c.kind)).toEqual(["mine", "senior"]);
  });

  it("한 쪽에 너무 많으면 상한까지만 세우고 나머지는 개수로 알린다", () => {
    // 실측상 가장 몰린 쪽이 5건이다. 다 세우면 카드 더미가 다음 쪽 줄을 침범한다.
    const at = { week: 5, page: 8, spans: [] };
    const { byPage } = groupQuestionsByPage({
      week: 5,
      mine: [mine(31, { evidence: at }), mine(32, { evidence: at })],
      seniors: [senior(33, { evidence: at }), senior(34, { evidence: at }),
                senior(35, { evidence: at })],
    });

    expect(byPage[8].cards).toHaveLength(MAX_CARDS_PER_PAGE);
    expect(byPage[8].hidden).toBe(2);
    expect(byPage[8].total).toBe(5);
    // 잘려 나가는 것은 선배 쪽이다 — 내 질문이 먼저 서기 때문이다
    expect(byPage[8].cards.slice(0, 2).map((c) => c.kind)).toEqual(["mine", "mine"]);
  });

  it("아무것도 없으면 빈 묶음이다", () => {
    const { byPage, unplaced } = groupQuestionsByPage({ week: 5 });

    expect(byPage).toEqual({});
    expect(unplaced).toEqual([]);
  });
});
