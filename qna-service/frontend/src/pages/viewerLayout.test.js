import { describe, expect, it } from "vitest";

import { fitScale, mergeRects } from "./viewerLayout";

const rect = (left, top, width, height) => ({ left, top, width, height });

describe("fitScale", () => {
  it("가로가 빡빡하면 가로에 맞춘다", () => {
    // 16:9 슬라이드는 넓은 통에서도 세로가 남는다
    expect(fitScale({ containerWidth: 960, containerHeight: 650, pageWidth: 960, pageHeight: 540 }))
      .toBeCloseTo(1);
  });

  it("세로가 빡빡하면 세로에 맞춘다 — 이게 스크롤을 없앤다", () => {
    // A4 세로(595×842)를 972×650 통에. 가로만 맞추면 1.63배가 되어 1,375px,
    // 통보다 725px 넘쳐 스크롤이 생겼다. 그게 사용자가 본 그 스크롤이다.
    const scale = fitScale({ containerWidth: 972, containerHeight: 650, pageWidth: 595, pageHeight: 842 });

    expect(scale).toBeCloseTo(650 / 842, 5);
    expect(842 * scale).toBeLessThanOrEqual(650);
    expect(595 * scale).toBeLessThanOrEqual(972);
  });

  it("4:3 슬라이드도 통 안에 들어간다", () => {
    const scale = fitScale({ containerWidth: 972, containerHeight: 650, pageWidth: 1024, pageHeight: 768 });

    expect(768 * scale).toBeLessThanOrEqual(650);
  });

  it("높이를 모르면 예전처럼 가로만 맞춘다", () => {
    // 레이아웃 전이라 clientHeight가 0인 순간이 있다. 그때 0으로 나눠 페이지를
    // 사라지게 하느니, 아는 축 하나로 맞추는 편이 낫다.
    expect(fitScale({ containerWidth: 800, containerHeight: 0, pageWidth: 400, pageHeight: 600 })).toBe(2);
  });

  it("페이지 너비가 없으면 1배로 둔다", () => {
    expect(fitScale({ containerWidth: 800, containerHeight: 600, pageWidth: 0, pageHeight: 0 })).toBe(1);
  });
});

describe("mergeRects", () => {
  it("같은 줄에서 붙어 있는 조각을 하나로 잇는다", () => {
    // pdf.js는 띄어쓰기에서도 아이템을 나눈다. 합치지 않으면 단어마다 상자가 뜬다.
    const merged = mergeRects([rect(10, 100, 40, 12), rect(52, 100, 30, 12)]);

    expect(merged).toHaveLength(1);
    expect(merged[0]).toMatchObject({ left: 10, top: 100, width: 72, height: 12 });
  });

  it("같은 줄이라도 멀리 떨어져 있으면 잇지 않는다", () => {
    // 문장 사이의 진짜 공백까지 이으면 근거가 아닌 곳을 칠하게 된다.
    expect(mergeRects([rect(10, 100, 40, 12), rect(200, 100, 30, 12)])).toHaveLength(2);
  });

  it("줄이 다르면 잇지 않는다", () => {
    expect(mergeRects([rect(10, 100, 40, 12), rect(10, 130, 40, 12)])).toHaveLength(2);
  });

  it("같은 줄 판정은 top이 정확히 같지 않아도 된다", () => {
    // 첨자·기호가 섞이면 아이템 top이 1~2px 어긋난다. 그걸 다른 줄로 세면
    // 한 문장이 두 겹으로 그려진다.
    expect(mergeRects([rect(10, 100, 40, 12), rect(52, 101, 30, 12)])).toHaveLength(1);
  });

  it("크기가 0인 사각형은 버린다", () => {
    // jsdom처럼 레이아웃이 없는 환경에서는 전부 0으로 온다 — 그때는 상자를
    // 하나도 그리지 않고 기존 mark 배경으로 되돌아가야 한다.
    expect(mergeRects([rect(0, 0, 0, 0), rect(5, 5, 0, 10)])).toEqual([]);
  });

  it("합칠 것이 없으면 빈 목록", () => {
    expect(mergeRects([])).toEqual([]);
  });
});
