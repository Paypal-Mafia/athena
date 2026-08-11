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
import { fitScale } from "./viewerLayout";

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

// 무대 안쪽 여백. 상·하·좌·우 공통이다 — 종이가 무대 벽에 붙으면 떠 있는 것으로
// 안 보인다(그림자가 잘린다).
export const PAD = 24;
// 카드 폭은 canvas.css의 .memo가 정한다. 여기서 다시 정하면 두 곳이 어긋난다.
export const MEMO_CARD = 260;
export const MEMO_GAP = 24;
// 카드 + 슬라이드와의 간격 + 오른쪽 여백. 슬라이드가 양보해야 하는 폭 전부다.
export const MEMO_LANE = MEMO_CARD + MEMO_GAP + 16;
/** 레인을 유지할지 포기할지 가르는 폭.
 *
 * 이 아래로 내려가면 자료가 읽히지 않는다 — 레인을 지키느라 슬라이드를 쪼그라뜨리면
 * "가리켜서 묻는다"의 앞쪽 절반(무엇을 가리킬지 읽기)이 먼저 죽는다. 그때는
 * 카드가 슬라이드 위로 올라간다(memoOverlay). 1024×768 빔 프로젝터가 이 경계
 * 아래다 — 발표 당일 실제로 타는 경로다.
 */
export const SLIDE_MIN = 720;
/** 무대를 아직 못 잰 동안 쓰는 폭. 예전 고정값 그대로다 — 레이아웃 전에 0을
 *  그대로 쓰면 슬라이드가 사라지고 memoOffsetU가 0/0 = NaN이 된다. */
export const FALLBACK_SLIDE_WIDTH = 900;
/** 비율을 아직 모를 때 높이 계산에만 쓰는 가정(4:3). 폭에는 쓰지 않는다 —
 *  아래 canvasFit의 주석을 보라. */
const FALLBACK_ASPECT = 0.75;
/** 레인을 포기했을 때 카드가 앵커에서 떨어지는 거리. 슬라이드 위에 얹히므로
 *  1 안쪽이다. 0이면 카드가 핀을 덮어 자기가 찍은 자리를 못 본다. */
const OVERLAY_OFFSET_U = 0.06;

/** 무대에 슬라이드를 채운다. 폭·메모 자리·초기 뷰를 **함께** 돌려준다.
 *
 * 셋을 한 함수에 둔 이유: 레인(메모가 설 오른쪽 띠)을 낼 수 있느냐가 셋을 동시에
 * 정한다. 폭만 따로 구하면 좁은 화면에서 슬라이드는 넓어지고 카드는 화면 밖에
 * 남는다 — 두 계산이 서로를 모르는 순간 그 조합이 생긴다.
 *
 *   stageWidth/Height  무대(.canvas-stage)의 clientWidth/Height. 못 쟀으면 0
 *   aspect             슬라이드 높이 ÷ 폭. 첫 렌더에는 없다(0)
 *
 * `aspect`를 폭과 높이에 다르게 쓰는 것이 유일한 비대칭이고, 의도한 것이다.
 * **폭**은 aspect를 모르면 폭 축만 보고 정한다(fitScale이 그렇게 접힌다) —
 * 모르는 값을 4:3으로 가정해 폭을 미리 좁히면 16:9 자료에서 첫 프레임이
 * 필요 없이 작게 뜨고, onReady 뒤에 커지며 화면이 튄다. **높이**는 배치에
 * 좌표가 있어야 하므로 그때만 4:3을 가정한다(onReady가 즉시 교정한다).
 */
export function canvasFit({ stageWidth, stageHeight, aspect }) {
  const measured = stageWidth > 0 && stageHeight > 0;
  // 못 쟀으면 레인이 있다고 본다. 없다고 보면 그 한 프레임 동안 카드가 슬라이드
  // 위로 올라가고, onReady 뒤에 밖으로 튀어나간다.
  const lane = !measured || stageWidth - MEMO_LANE - PAD * 2 >= SLIDE_MIN;

  const slideWidth = measured
    ? fitScale({
      containerWidth: stageWidth - (lane ? MEMO_LANE : 0) - PAD * 2,
      containerHeight: stageHeight - PAD * 2,
      // pageWidth를 1로 두면 fitScale이 돌려주는 배율이 곧 폭이다. 같은 계산을
      // 두 벌 두지 않으려고 이렇게 부른다 — 뷰어와 캔버스가 같은 규칙으로 맞춘다.
      pageWidth: 1,
      pageHeight: aspect,
    })
    : FALLBACK_SLIDE_WIDTH;

  const slideHeight = slideWidth * (aspect > 0 ? aspect : FALLBACK_ASPECT);
  const content = slideWidth + (lane ? MEMO_GAP + MEMO_CARD : 0);

  return {
    slideWidth,
    slideHeight,
    memoOverlay: !lane,
    memoOffsetU: lane ? (slideWidth + MEMO_GAP) / slideWidth : OVERLAY_OFFSET_U,
    view: {
      // 슬라이드와 레인을 한 덩어리로 보고 가운데 놓는다. 슬라이드만 가운데 두면
      // 레인이 오른쪽으로 넘쳐 카드가 잘린다.
      x: Math.max(PAD, (stageWidth - content) / 2),
      y: Math.max(PAD, (stageHeight - slideHeight) / 2),
      // 무대에 맞춘 것이 곧 기준 크기다. 0.8로 열면 "화면에 맞은 상태"와 "100%"가
      // 달라져, 확대했는데 원본보다 작은 구간이 생긴다.
      zoom: 1,
    },
  };
}
