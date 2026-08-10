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

  // pdf.js 텍스트 레이어는 Symbol 폰트 글자를 사설영역(U+F0xx) 코드포인트 그대로
  // 준다. 서버는 그걸 ← ≥ 같은 기호로 되돌려 pages에 담으므로, 인용문에는 기호가
  // 들어 있고 아이템에는 사설영역 문자가 들어 있다. 양쪽을 같은 표로 맞춰야
  // 하이라이트가 걸린다. (서버 qna/services/material.py의 SYMBOL_PUA와 짝)
  it("사설영역으로 남은 Symbol 폰트 글자를 기호로 보고 찾는다", () => {
    const items = ["key(v) ", "\uf0b3", " key(parent(v))"];

    const found = locateEvidenceInItems(items, "key(v) ≥ key(parent(v))");

    expect(found).toEqual([
      { itemIndex: 0, start: 0, end: 7 },
      { itemIndex: 1, start: 0, end: 1 },
      { itemIndex: 2, start: 0, end: 15 },
    ]);
  });

  it("의사코드의 배정 화살표도 찾는다", () => {
    const items = ["1. k \uf0ac key(root())"];

    expect(locateEvidenceInItems(items, "1. k ← key(root())")).toEqual([
      { itemIndex: 0, start: 0, end: 18 },
    ]);
  });

  it("표에 없는 사설영역 문자는 없는 셈 친다", () => {
    // 서버가 지우는 글자다. 여기서 남기면 서버 인용문과 길이가 어긋난다.
    const items = ["상향식 힙생성은\uf0d3 O(n) 시간에 수행"];

    expect(locateEvidenceInItems(items, "상향식 힙생성은 O(n) 시간에 수행")).toEqual([
      { itemIndex: 0, start: 0, end: items[0].length },
    ]);
  });

  it("글머리 기호는 공백처럼 건너뛴다", () => {
    // 서버와 같은 판단. 모델은 화면에 보이는 대로 불릿을 건너뛰고 이어 읽는다.
    const items = ["정렬된 경우 ◼ insertion-sort가 빠르다"];

    expect(locateEvidenceInItems(items, "정렬된 경우 insertion-sort가 빠르다")).toEqual([
      { itemIndex: 0, start: 0, end: items[0].length },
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
