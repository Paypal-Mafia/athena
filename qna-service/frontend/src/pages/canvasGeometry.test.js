/** 캔버스 기하. effect 안에 박혀 있으면 잴 수 없어서 순수 모듈로 뺐다.
 *  viewerLayout.js가 같은 이유로 이미 그렇게 되어 있다. */
import { describe, expect, it } from "vitest";

import {
  FALLBACK_SLIDE_WIDTH, MEMO_LANE, SLIDE_MIN, ZOOM_MAX, ZOOM_MIN,
  canvasFit, clampZoom, pageToWorld, panBy,
  screenToWorld, worldToPage, worldToScreen, zoomAt,
} from "./canvasGeometry";

const VIEW = { x: 120, y: -40, zoom: 1.5 };
const SLIDE = { x: 0, y: 0, width: 800, height: 600 };
const near = (a, b) => expect(a).toBeCloseTo(b, 6);

describe("screen ↔ world", () => {
  it("왕복하면 제자리로 돌아온다", () => {
    const point = { x: 317, y: 88 };
    const back = worldToScreen(screenToWorld(point, VIEW), VIEW);
    near(back.x, point.x);
    near(back.y, point.y);
  });

  it("줌이 1이고 이동이 없으면 화면 좌표가 곧 world 좌표다", () => {
    const identity = { x: 0, y: 0, zoom: 1 };
    expect(screenToWorld({ x: 10, y: 20 }, identity)).toEqual({ x: 10, y: 20 });
  });
});

describe("page ↔ world", () => {
  it("왕복하면 제자리로 돌아온다", () => {
    const page = { u: 0.42, v: 0.31 };
    const back = worldToPage(pageToWorld(page, SLIDE), SLIDE);
    near(back.u, page.u);
    near(back.v, page.v);
  });

  it("u는 왼쪽에서, v는 위에서 잰다 — CSS와 같은 방향이다", () => {
    expect(pageToWorld({ u: 0, v: 0 }, SLIDE)).toEqual({ x: 0, y: 0 });
    expect(pageToWorld({ u: 1, v: 1 }, SLIDE)).toEqual({ x: 800, y: 600 });
  });

  it("슬라이드 크기를 아직 모르면 0으로 접는다", () => {
    // 레이아웃 전에 좌표를 물으면 NaN이 나오고, NaN은 저장되면 되살릴 수 없다
    expect(worldToPage({ x: 5, y: 5 }, { x: 0, y: 0, width: 0, height: 0 }))
      .toEqual({ u: 0, v: 0 });
  });

  it("슬라이드 밖의 메모 자리도 표현된다", () => {
    // 메모 카드는 슬라이드 옆에 뜬다. 0~1 밖이 정상이다
    const outside = worldToPage({ x: 920, y: 180 }, SLIDE);
    expect(outside.u).toBeGreaterThan(1);
  });
});

describe("zoomAt", () => {
  it("커서 아래 지점이 제자리에 남는다", () => {
    // 이게 깨지면 확대할 때마다 보던 곳이 화면 밖으로 달아나 줌을 못 쓴다
    const cursor = { x: 400, y: 300 };
    const before = screenToWorld(cursor, VIEW);
    const after = screenToWorld(cursor, zoomAt(VIEW, cursor, 1.2));

    near(after.x, before.x);
    near(after.y, before.y);
  });

  it("상한·하한에서 멈춘다", () => {
    expect(zoomAt({ x: 0, y: 0, zoom: ZOOM_MAX }, { x: 0, y: 0 }, 2).zoom).toBe(ZOOM_MAX);
    expect(zoomAt({ x: 0, y: 0, zoom: ZOOM_MIN }, { x: 0, y: 0 }, 0.5).zoom).toBe(ZOOM_MIN);
  });

  it("배율이 안 바뀌면 뷰를 그대로 돌려준다", () => {
    // 새 객체를 만들면 React가 매 휠 이벤트마다 다시 그린다
    const capped = { x: 5, y: 5, zoom: ZOOM_MAX };
    expect(zoomAt(capped, { x: 0, y: 0 }, 2)).toBe(capped);
  });
});

describe("clampZoom", () => {
  it.each([
    [0.1, ZOOM_MIN], [10, ZOOM_MAX], [1, 1],
  ])("%s → %s", (input, expected) => expect(clampZoom(input)).toBe(expected));
});

describe("panBy", () => {
  it("배율과 무관하게 화면 픽셀만큼 움직인다", () => {
    // 팬은 손가락이 끄는 거리다. 줌에 따라 속도가 달라지면 손에 안 맞는다
    expect(panBy(VIEW, { dx: 10, dy: -5 })).toEqual({ x: 130, y: -45, zoom: 1.5 });
  });
});

/** 무대에 슬라이드를 채우는 계산. 폭·메모 자리·초기 뷰가 한 덩어리인 이유는
 *  **레인을 낼 수 있느냐가 셋을 동시에 정하기 때문이다** — 폭만 따로 구하면
 *  좁은 화면에서 카드가 화면 밖에 남는다. */
describe("canvasFit", () => {
  // 1440×900 노트북에서 무대에 남는 높이. nav 48 + head 41 + dock 64를 뺀 값이다.
  const STAGE = { stageWidth: 1440, stageHeight: 747 };
  const WIDE = 9 / 16;   // 요즘 강의 PPT 대다수
  const PAPER = 3 / 4;   // 옛 4:3 슬라이드·A4 가로

  it("16:9 자료는 레인을 남기고 폭을 다 쓴다", () => {
    // 1440 − 레인 300 − 여백 48 = 1092. 높이는 1092×0.5625 = 614로 무대(747)에 남는다
    const fit = canvasFit({ ...STAGE, aspect: WIDE });

    expect(fit.slideWidth).toBe(1092);
    expect(fit.slideHeight).toBeCloseTo(614.25, 1);
  });

  it("4:3 자료는 높이에 걸려 더 좁아진다", () => {
    // 폭을 1092까지 주면 높이가 819가 되어 무대(747 − 48)를 넘는다.
    // 두 축 중 빡빡한 쪽을 따라야 한 장이 통째로 보인다
    const fit = canvasFit({ ...STAGE, aspect: PAPER });

    expect(fit.slideHeight).toBeLessThanOrEqual(747 - 48);
    expect(fit.slideWidth).toBeLessThan(1092);
  });

  it("레인이 남으면 메모는 슬라이드 바깥에 선다", () => {
    // 이 화면의 불변식이다. 안으로 들어오면 카드 260px이 가리킨 줄을 덮는다
    const fit = canvasFit({ ...STAGE, aspect: WIDE });

    expect(fit.memoOverlay).toBe(false);
    expect(fit.memoOffsetU).toBeGreaterThan(1);
    // 카드 왼쪽 끝이 슬라이드 오른쪽 끝보다 정확히 gap(24)만큼 밖이다
    near(fit.memoOffsetU * fit.slideWidth - fit.slideWidth, 24);
  });

  it("레인을 낼 수 없으면 레인을 포기하고 메모를 얹는다", () => {
    // 빔 프로젝터 1024: 1024 − 300 − 48 = 676으로 슬라이드가 SLIDE_MIN 아래로
    // 쪼그라든다. 그때는 자료를 보는 쪽이 이기고 카드가 위로 올라간다
    const fit = canvasFit({ stageWidth: 1024, stageHeight: 706, aspect: WIDE });

    expect(fit.memoOverlay).toBe(true);
    expect(fit.memoOffsetU).toBeLessThan(1);
    expect(fit.slideWidth).toBe(1024 - 48);
  });

  it("레인 유지의 경계는 SLIDE_MIN이다", () => {
    // 경계를 상수로 못 박아 두지 않으면 다음 사람이 레인을 없애는 폭을 다시 고른다
    const edge = SLIDE_MIN + MEMO_LANE + 48;
    expect(canvasFit({ stageWidth: edge, stageHeight: 900, aspect: WIDE }).memoOverlay)
      .toBe(false);
    expect(canvasFit({ stageWidth: edge - 1, stageHeight: 900, aspect: WIDE }).memoOverlay)
      .toBe(true);
  });

  it("무대를 아직 못 재면 예전 고정폭으로 접는다", () => {
    // 레이아웃 전에는 clientWidth가 0이다. 0을 그대로 쓰면 슬라이드가 사라지고
    // memoOffsetU가 0/0 = NaN이 되어 카드 좌표가 영영 못 살아난다
    const fit = canvasFit({ stageWidth: 0, stageHeight: 0, aspect: WIDE });

    expect(fit.slideWidth).toBe(FALLBACK_SLIDE_WIDTH);
    expect(Number.isFinite(fit.memoOffsetU)).toBe(true);
  });

  it("비율을 아직 모르면 폭만으로 정한다", () => {
    // 첫 렌더에는 aspect가 없다(SlideBoard의 onReady가 렌더 뒤에 준다).
    // 높이 축을 포기하더라도 폭은 맞춰 두어야 그 한 프레임이 900으로 안 쪼그라든다
    const fit = canvasFit({ ...STAGE, aspect: 0 });

    expect(fit.slideWidth).toBe(1092);
  });

  it("fit은 배율 1이다 — 무대에 맞춘 것이 곧 기준 크기다", () => {
    // 0.8로 열면 "화면에 맞춘 상태"와 "100%"가 달라져, 확대했는데 원본보다
    // 작은 구간이 생긴다
    expect(canvasFit({ ...STAGE, aspect: WIDE }).view.zoom).toBe(1);
  });

  it("슬라이드와 레인을 한 덩어리로 보고 무대 가운데 놓는다", () => {
    // 슬라이드만 가운데 두면 레인이 오른쪽으로 넘쳐 카드가 잘린다
    const fit = canvasFit({ ...STAGE, aspect: WIDE });
    const content = fit.slideWidth + 24 + 260;

    near(fit.view.x, (1440 - content) / 2);
    near(fit.view.y, (747 - fit.slideHeight) / 2);
  });

  it("슬라이드가 무대보다 크면 여백으로 밀지 않는다", () => {
    // 좁고 낮은 창에서 가운데 정렬이 음수 좌표를 만들면 슬라이드 위쪽이
    // 무대 밖으로 잘려 첫 줄을 못 읽는다
    const fit = canvasFit({ stageWidth: 500, stageHeight: 200, aspect: PAPER });

    expect(fit.view.x).toBeGreaterThanOrEqual(0);
    expect(fit.view.y).toBeGreaterThanOrEqual(0);
  });
});
