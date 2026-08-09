import { describe, expect, it } from "vitest";

import { groupEvidenceByItem, locateEvidenceInItems } from "./materialEvidence";

describe("locateEvidenceInItems", () => {
  it("띄어쓰기가 깨진 아이템들 사이에서 정상 띄어쓰기 인용문을 찾는다", () => {
    // pdf.js는 보통 한 단어/한 줄 단위로 아이템을 쪼갠다. 인용문은 모델이
    // 자연스럽게 띄어 쓴 것이라 아이템 경계와 맞아떨어지지 않는다.
    const items = ["PQ-Sort", "의일종", "이다"];

    const found = locateEvidenceInItems(items, "PQ-Sort의 일종");

    expect(found).toEqual([
      { itemIndex: 0, start: 0, end: 7 },
      { itemIndex: 1, start: 0, end: 3 },
    ]);
  });

  it("인용문을 통째로 못 찾으면 조각으로 쪼개 각각 찾는다", () => {
    // 모델이 떨어진 두 곳(우선순위 큐 ADT / 무순리스트로 구현)을 이어붙여
    // 인용했을 때, 통째로는 어느 아이템 나열에도 없지만 조각은 각각 있다.
    const items = ["우선순위 큐 ADT는", "무순리스트로", "구현한다"];

    const found = locateEvidenceInItems(items, "우선순위 큐 ADT, 무순리스트로 구현");

    expect(found).toEqual([
      { itemIndex: 0, start: 0, end: 10 },
      { itemIndex: 1, start: 0, end: 6 },
      { itemIndex: 2, start: 0, end: 2 },
    ]);
  });

  it("자료에 없는 인용문은 빈 배열을 돌려준다", () => {
    const items = ["관계없는 내용입니다"];

    expect(locateEvidenceInItems(items, "전혀 다른 인용문입니다")).toEqual([]);
  });

  it("너무 짧은 조각(MIN_FRAGMENT 미만)은 무시한다", () => {
    // "짧음"(공백 제거 후 3자)만 조각으로 쪼개지면 페이지 아무 데나 걸릴 수
    // 있어 하이라이트로 의미가 없다 — 서버 로직과 같은 기준(8자)을 쓴다.
    const items = ["짧음이라는 단어가 있는 페이지"];

    expect(locateEvidenceInItems(items, "짧음")).toEqual([]);
  });

  it("빈 인용문이나 빈 아이템 목록은 안전하게 빈 배열을 돌려준다", () => {
    expect(locateEvidenceInItems([], "아무거나")).toEqual([]);
    expect(locateEvidenceInItems(["텍스트"], "")).toEqual([]);
  });
});

describe("groupEvidenceByItem", () => {
  it("여러 인용문의 결과를 아이템 인덱스별로 모아 정렬한다", () => {
    const items = ["우선순위 큐를 무순리스트로 구현", "실행시간은 O(n)이다"];

    const byItem = groupEvidenceByItem(items, ["우선순위 큐를 무순리스트로 구현", "실행시간은 O(n)이다"]);

    expect(Array.from(byItem.keys()).sort()).toEqual([0, 1]);
    expect(byItem.get(0)).toEqual([[0, items[0].length]]);
    expect(byItem.get(1)).toEqual([[0, items[1].length]]);
  });

  it("근거가 없는 인용문은 결과에 아무 항목도 남기지 않는다", () => {
    const items = ["아무 내용"];

    expect(groupEvidenceByItem(items, ["전혀 다른 인용문입니다"]).size).toBe(0);
  });
});
