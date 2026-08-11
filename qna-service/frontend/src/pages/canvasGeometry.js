/** 캔버스의 기하. 순수 함수만 둔다 — effect 안에 박혀 있으면 잴 수 없다.
 *  (viewerLayout.js가 같은 이유로 같은 자리에 있다.)
 *
 * 공간을 셋으로 나누고 섞지 않는다.
 *
 *   screen  뷰포트 px          포인터 이벤트가 사는 곳
 *   world   줌 무관 px         카메라가 사는 곳
 *   page    슬라이드 정규화 0~1  핀과 메모가 **저장되는** 곳
 *
 * page 공간에 저장하는 것이 이 모듈의 이유다. pdf.js를 다른 배율로 다시 그리는
 * 순간(줌 정착, 창 크기 변경, 다른 기기) 픽셀 좌표는 전부 거짓말이 된다.
 * spans를 픽셀이 아니라 문자 오프셋으로 잡은 것과 같은 규율이다.
 */

// 0.25배 아래로는 슬라이드가 글자를 못 읽을 만큼 작아지고, 4배 위로는 캔버스
// 래스터가 뭉개져 확대할 값이 없다.
export const ZOOM_MIN = 0.25;
export const ZOOM_MAX = 4;

export function clampZoom(zoom) {
  return Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom));
}

/** view = {x, y, zoom}. CSS `translate(x,y) scale(zoom)`과 같은 순서다. */
export function worldToScreen(point, view) {
  return { x: point.x * view.zoom + view.x, y: point.y * view.zoom + view.y };
}

export function screenToWorld(point, view) {
  return { x: (point.x - view.x) / view.zoom, y: (point.y - view.y) / view.zoom };
}

/** slide = {x, y, width, height} — world 단위. u는 왼쪽에서, v는 위에서 잰 비율. */
export function pageToWorld({ u, v }, slide) {
  return { x: slide.x + u * slide.width, y: slide.y + v * slide.height };
}

/** 슬라이드 크기를 아직 모르면 0으로 접는다. 나눗셈을 그대로 두면 NaN이 나오고,
 *  NaN이 앵커로 저장되면 그 핀은 영영 되살릴 수 없다. */
export function worldToPage(point, slide) {
  if (!(slide.width > 0) || !(slide.height > 0)) return { u: 0, v: 0 };
  return {
    u: (point.x - slide.x) / slide.width,
    v: (point.y - slide.y) / slide.height,
  };
}

/** 커서 아래 지점을 고정한 채 확대·축소한다.
 *
 * 고정하지 않으면 확대할 때마다 보던 곳이 화면 밖으로 달아난다 — 확대는 됐는데
 * 무엇을 확대했는지 모르게 되어 기능이 성립하지 않는다.
 *
 * 배율이 안 바뀌면(상한·하한) **같은 객체를 돌려준다.** 새 객체를 만들면 휠을
 * 굴리는 동안 매 이벤트마다 React가 다시 그린다.
 */
export function zoomAt(view, screenPoint, factor) {
  const zoom = clampZoom(view.zoom * factor);
  if (zoom === view.zoom) return view;
  const world = screenToWorld(screenPoint, view);
  return {
    zoom,
    x: screenPoint.x - world.x * zoom,
    y: screenPoint.y - world.y * zoom,
  };
}

/** 팬은 화면 픽셀 그대로 움직인다 — 손가락이 끄는 거리이므로 배율에 따라 속도가
 *  달라지면 손에 안 맞는다. */
export function panBy(view, { dx, dy }) {
  return { ...view, x: view.x + dx, y: view.y + dy };
}
