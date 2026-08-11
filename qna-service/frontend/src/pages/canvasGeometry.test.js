/** 캔버스 기하. effect 안에 박혀 있으면 잴 수 없어서 순수 모듈로 뺐다.
 *  viewerLayout.js가 같은 이유로 이미 그렇게 되어 있다. */
import { describe, expect, it } from "vitest";

import {
  ZOOM_MAX, ZOOM_MIN, clampZoom, pageToWorld, panBy,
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
