/** 슬라이드에서 가리킨 자리의 문장.
 *
 * 이 모듈이 있는 이유: 점 하나만 보면 단어 한 개가 걸려서 "이거"의 지시 대상이
 * 안 된다. 그 점이 속한 **줄 전체**를 잡아야 지시대명사가 통한다.
 *
 * pdf.js를 import하지 않는다. 필요한 것은 아이템 배열과 뷰포트라는 데이터뿐이고,
 * 행렬 곱은 6개 숫자 계산이라 직접 하는 편이 브라우저 없이 재기 쉽다.
 */
import { describe, expect, it } from "vitest";

import {
  MAX_ANCHOR, anchorTextAt, anchorTextFor, itemRects, multiply,
} from "./anchorText";

// 뒤집기 없는 단위 뷰포트 — 아이템 좌표가 그대로 화면 좌표가 된다
const VIEWPORT = { transform: [1, 0, 0, 1, 0, 0], scale: 1, width: 800, height: 600 };

/** 베이스라인 y, 왼쪽 x, 글자 높이 h인 아이템. pdf.js transform 규약과 같다. */
const item = (str, x, baseline, width, h = 12) =>
  ({ str, transform: [h, 0, 0, h, x, baseline], width, height: h });

const LINES = [
  item("우선순위 큐는 (키, 원소) 쌍으로", 40, 112, 200),
  item("항목을 저장하는 ADT이다", 250, 112, 160),
  item("응용: 탐색 대기자, 옥션", 40, 132, 180),
];

describe("multiply", () => {
  it("항등 행렬은 아무것도 안 바꾼다", () => {
    expect(multiply([1, 0, 0, 1, 0, 0], [2, 0, 0, 3, 4, 5])).toEqual([2, 0, 0, 3, 4, 5]);
  });

  it("이동이 합쳐진다", () => {
    expect(multiply([1, 0, 0, 1, 10, 20], [1, 0, 0, 1, 3, 4])).toEqual([1, 0, 0, 1, 13, 24]);
  });
});

describe("itemRects", () => {
  it("베이스라인을 글자 위쪽으로 되돌린다", () => {
    // transform의 f는 베이스라인이다. 그대로 top으로 쓰면 상자가 한 줄 아래로 밀린다
    const [rect] = itemRects([item("가", 40, 112, 20, 12)], VIEWPORT);

    expect(rect).toMatchObject({ str: "가", left: 40, top: 100, height: 12, width: 20 });
  });

  it("배율이 폭에 반영된다", () => {
    const [rect] = itemRects([item("가", 0, 12, 20, 12)],
                             { ...VIEWPORT, scale: 2 });

    expect(rect.width).toBe(40);
  });
});

describe("anchorTextAt", () => {
  const rects = itemRects(LINES, VIEWPORT);

  it("점이 속한 줄을 통째로 잡는다", () => {
    // 첫 줄 첫 아이템 위를 찍었는데 "우선순위"만 오면 지시대명사가 안 통한다
    const text = anchorTextAt(rects, { x: 60, y: 105 });

    expect(text).toContain("우선순위 큐는");
    expect(text).toContain("항목을 저장하는 ADT이다");
  });

  it("줄을 왼쪽부터 순서대로 잇는다", () => {
    const text = anchorTextAt(rects, { x: 60, y: 105 });

    expect(text.indexOf("우선순위")).toBeLessThan(text.indexOf("항목을"));
  });

  it("잡힌 줄이 짧으면 이웃 줄을 붙인다", () => {
    // "제목" 한 단어만 있는 줄을 찍으면 그것만으로는 물을 수 없다.
    // **아래** 줄을 먼저 붙인다 — 슬라이드는 제목 아래에 내용이 온다.
    // (베이스라인이 클수록 화면에서 아래다. itemRects가 m[5]를 화면 y로 읽는다.)
    const short = itemRects([item("정리", 40, 112, 30), item("그래서 무엇을 쓰는가", 40, 132, 170)],
                            VIEWPORT);
    const text = anchorTextAt(short, { x: 45, y: 105 });

    expect(text).toContain("정리");
    expect(text).toContain("그래서 무엇을 쓰는가");
  });

  it("위아래 이웃이 다 있으면 아래를 먼저 붙인다", () => {
    // 슬라이드는 제목 아래에 내용이 온다 — 제목을 찍었을 때 필요한 건 위가 아니라
    // 아래다. 이웃이 한쪽뿐인 픽스처로는 "아래 먼저"와 "있는 쪽 아무거나"가
    // 구분되지 않아, 우선순위가 뒤집혀도 안 잡힌다. 이 케이스가 그 자리를 막는다.
    const stacked = itemRects([
      item("앞 장 요약", 40, 92, 80),
      item("정리", 40, 112, 30),
      item("그래서 우선순위 큐를 어디에 쓰는가", 40, 132, 200),
    ], VIEWPORT);

    const text = anchorTextAt(stacked, { x: 45, y: 105 });

    expect(text).toContain("그래서 우선순위 큐를 어디에 쓰는가");
    expect(text).not.toContain("앞 장 요약");
  });

  it("길면 자른다", () => {
    const long = itemRects([item("가".repeat(900), 0, 112, 800)], VIEWPORT);

    expect(anchorTextAt(long, { x: 10, y: 105 }).length).toBeLessThanOrEqual(MAX_ANCHOR);
  });

  it("글자가 없으면 빈 문자열이다", () => {
    // 그림만 있는 자리를 찍었다. 질문을 막지 않고 앵커 없이 보낸다
    expect(anchorTextAt([], { x: 10, y: 10 })).toBe("");
  });

  it("아주 먼 곳을 찍어도 가장 가까운 줄을 준다", () => {
    // 슬라이드 여백을 찍는 일은 흔하다. 빈손으로 돌려주면 질문이 맥락을 잃는다
    expect(anchorTextAt(rects, { x: 60, y: 560 })).toContain("응용");
  });
});

describe("anchorTextFor", () => {
  it("정규화 좌표를 받아 같은 답을 준다", () => {
    // 저장되는 좌표는 0~1이므로, 화면 px를 아는 것은 이 함수뿐이어야 한다
    const text = anchorTextFor(LINES, VIEWPORT, { u: 60 / 800, v: 105 / 600 });

    expect(text).toContain("우선순위 큐는");
  });
});
