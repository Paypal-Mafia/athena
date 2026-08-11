# 캔버스 작업공간 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 강의 슬라이드 위의 한 지점을 가리키며 "이거 왜 이래?"라고 물으면, 그 자리의 텍스트가 질문과 함께 모델에 전달되어 답이 오는 캔버스 화면을 만든다.

**Architecture:** `/class/:id/canvas` 새 라우트. `transform: translate scale` 한 겹으로 팬/줌을 직접 구현하고(라이브러리 0), 그 안에 pdf.js 슬라이드와 메모 카드를 얹는다. 좌표는 페이지 정규화 0~1로 저장한다. 백엔드는 `Question.anchor` JSONField 하나와, 이번 주차에서 근거를 못 찾았을 때만 도는 크로스위크 캐스케이드 칸을 추가한다.

**Tech Stack:** React 18.3 / Vite 5 / react-router-dom 6 / pdfjs-dist 6 / Vitest + @testing-library/react + jsdom · Django + DRF / pypdf / Postgres

**설계 근거:** [docs/superpowers/specs/2026-08-11-qna-canvas-design.md](../specs/2026-08-11-qna-canvas-design.md). 이 계획은 그 스펙을 구현할 뿐 설계를 새로 정하지 않는다. 스펙과 어긋나 보이면 스펙이 옳다.

## Global Constraints

- **커밋 컨벤션:** `feat(scope) : 한국어 제목` — 콜론 앞에 공백. git log의 옛 커밋은 이 규칙 이전이므로 따라하지 않는다.
- **모든 사용자 문구는 한국어.** 어조는 평이하고 따뜻한 2인칭. 존댓말 중첩·느낌표 금지.
- **주석은 한국어로 *왜*를 적는다.** `/* 카드 배경 */` 같은 주석은 없느니만 못하다. 값이 그 값인 이유가 된 실패를 측정치와 함께 적는다.
- **기존 코드를 지우지 않는다.** `/class/:id`와 `MaterialViewer.jsx`의 하이라이트 사슬은 되돌아갈 길이다. 캔버스는 자기 렌더러를 따로 둔다.
- **`CACHEABLE_LAYERS`와 캐시 접두사를 건드리지 않는다.** 프롬프트 캐시가 조용히 깨지면 나중에 비싸다.
- **새 런타임 의존성 금지.** 캔버스 라이브러리도 임베딩 라이브러리도 넣지 않는다.
- **테스트는 기준선 이상.** 프론트 `npm test` 21파일 187개, 백엔드 `python manage.py test`. 이름이 바뀌어 깨진 테스트는 새 현실에 맞게 고치되 **단언을 약화시키지 않는다.**
- **작업 디렉터리:** 프론트 `qna-service/frontend`, 백엔드 `qna-service`.
- **레포가 살아 있다.** 다른 세션이 같은 브랜치를 편집 중이다. `git add -A` / `git checkout --` / `git stash` / `git commit -a` 금지. 본인이 만진 파일만 **경로를 명시해** 스테이징한다.

## 파일 구조

### 새로 만드는 것 (프론트)

| 파일 | 책임 |
|---|---|
| `src/pages/canvasGeometry.js` | screen↔world↔page 변환, 커서 기준 줌. DOM 없음 |
| `src/pages/anchorText.js` | pdf.js 텍스트 아이템 + 정규화 좌표 → 가리킨 자리의 문장. DOM 없음 |
| `src/pages/CanvasStage.jsx` | 뷰포트. 휠·포인터를 받아 `view` 상태를 굴린다 |
| `src/pages/SlideBoard.jsx` | pdf.js 캔버스 렌더 + `textContent.items`를 ref에 보관 |
| `src/pages/MemoCard.jsx` | 메모 한 장 — 입력 / 보내는 중 / 답변 / 실패 |
| `src/pages/BottomDock.jsx` | 주차 스트립 · 업로드 · 에이전트 상태 |
| `src/pages/CanvasPage.jsx` | 위를 조립하고 서버와 이야기한다 |
| `src/pages/canvas.css` | 캔버스 전용 규칙. `styles.css` 토큰을 쓴다 |

### 새로 만드는 것 (백엔드)

| 파일 | 책임 |
|---|---|
| `qna/services/retrieval.py` | `search_pages` — 다른 주차에서 관련 페이지 찾기. **통째 교체 대상** |

### 고치는 것

| 파일 | 무엇 |
|---|---|
| `qna/models.py` | `Question.anchor`, `Answer.evidence_week` |
| `qna/serializers.py` | 앵커 검증·직렬화, `evidence.week` |
| `qna/views.py` | POST가 앵커를 받아 넘긴다 |
| `qna/services/answer.py` | 앵커 층, 크로스위크 칸 |
| `src/App.jsx` | 라우트 한 줄 (**다른 세션이 만지는 파일 — 한 줄만 건드린다**) |

## 의존 관계와 병렬 실행

```
1파: A1  A2  B1  B3        ← 서로 완전히 독립. 동시에 간다
2파: A3(A1)  A4  B2(B1)
3파: A5(A2,A3,A4)  B4(B1,B3)
4파: A6(A5,B1)
```

---

### Task A1: 캔버스 기하 모듈

**Files:**
- Create: `qna-service/frontend/src/pages/canvasGeometry.js`
- Test: `qna-service/frontend/src/pages/canvasGeometry.test.js`

**Interfaces:**
- Consumes: 없음
- Produces:
  - `ZOOM_MIN = 0.25`, `ZOOM_MAX = 4`
  - `clampZoom(zoom) -> number`
  - `worldToScreen({x,y}, view) -> {x,y}` — `view = {x, y, zoom}`
  - `screenToWorld({x,y}, view) -> {x,y}`
  - `pageToWorld({u,v}, slide) -> {x,y}` — `slide = {x, y, width, height}` (world 단위)
  - `worldToPage({x,y}, slide) -> {u,v}`
  - `zoomAt(view, screenPoint, factor) -> view`
  - `panBy(view, {dx,dy}) -> view`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/canvasGeometry.test.js`:

```js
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
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/canvasGeometry.test.js`
Expected: FAIL — `Failed to resolve import "./canvasGeometry"`

- [ ] **Step 3: 구현한다**

`qna-service/frontend/src/pages/canvasGeometry.js`:

```js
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
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/canvasGeometry.test.js`
Expected: PASS — 11 tests

- [ ] **Step 5: 커밋**

```bash
git add qna-service/frontend/src/pages/canvasGeometry.js qna-service/frontend/src/pages/canvasGeometry.test.js
git commit -m "feat(qna-frontend) : 캔버스 좌표 변환을 순수 모듈로 세운다"
```

커밋 본문에 남길 것: 왜 page 공간(0~1)에 저장하는가, `zoomAt`이 커서를 고정하지 않으면 무엇이 깨지는가.

---

### Task A2: 가리킨 자리의 텍스트

**Files:**
- Create: `qna-service/frontend/src/pages/anchorText.js`
- Test: `qna-service/frontend/src/pages/anchorText.test.js`

**Interfaces:**
- Consumes: 없음 (pdf.js를 import하지 않는다 — 행렬 곱을 직접 한다)
- Produces:
  - `MIN_ANCHOR = 20`, `MAX_ANCHOR = 400`
  - `multiply(m1, m2) -> [6]` — 2×3 아핀 행렬 곱. pdf.js `Util.transform`과 같은 규약
  - `itemRects(items, viewport) -> [{str, left, top, width, height}]`
    - `items`: pdf.js `textContent.items` — `{str, transform:[6], width, height}`
    - `viewport`: `{transform:[6], scale, width, height}` — pdf.js 객체를 통째로 받지 않는 이유는 테스트에서 가짜를 만들기 위해서다
  - `anchorTextAt(rects, {x, y}) -> string` — 뷰포트 px 좌표
  - `anchorTextFor(items, viewport, {u, v}) -> string` — 위 둘을 합친 것. `CanvasPage`가 쓴다

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/anchorText.test.js`:

```js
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
  item("응용: 탐색 대기자, 옥션", 40, 92, 180),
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
    // "제목" 한 단어만 있는 줄을 찍으면 그것만으로는 물을 수 없다
    const short = itemRects([item("정리", 40, 112, 30), item("그래서 무엇을 쓰는가", 40, 92, 170)],
                            VIEWPORT);
    const text = anchorTextAt(short, { x: 45, y: 105 });

    expect(text).toContain("정리");
    expect(text).toContain("그래서 무엇을 쓰는가");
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
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/anchorText.test.js`
Expected: FAIL — `Failed to resolve import "./anchorText"`

- [ ] **Step 3: 구현한다**

`qna-service/frontend/src/pages/anchorText.js`:

```js
/** 슬라이드에서 가리킨 자리의 문장을 뽑는다.
 *
 * 이 모듈이 이 제품의 새로움 전부를 떠받친다. 학생이 "이거 왜 이래?"라고 쓸 수
 * 있으려면 "이거"가 무엇인지 질문과 함께 가야 한다.
 *
 * 점 하나만 보면 단어 한 개가 걸린다("우선순위"). 그것으로는 지시 대상이 안
 * 되므로 **그 점이 속한 줄 전체**를 잡는다. 줄 판정을 세로 겹침으로 하는 이유는
 * viewerLayout.js의 mergeRects와 같다 — 위첨자·아래첨자가 섞여 있어 top이
 * 정확히 같지 않다.
 *
 * pdf.js를 import하지 않는다. 필요한 것은 아이템 배열과 뷰포트라는 데이터뿐이고,
 * 행렬 곱은 숫자 6개 계산이라 직접 하는 편이 브라우저 없이 재기 쉽다.
 */

// 이보다 짧으면 그것만으로 물을 수 없다 — 제목 한 단어짜리 줄이 여기 걸린다.
export const MIN_ANCHOR = 20;
// 이보다 길면 "가리켰다"가 아니라 "페이지를 통째로 보냈다"가 된다. 서버의
// AnchorSerializer도 같은 값으로 막는다 — 둘이 어긋나면 400이 난다.
export const MAX_ANCHOR = 400;

/** 2×3 아핀 행렬 곱 [a,b,c,d,e,f]. pdf.js Util.transform과 같은 규약이다. */
export function multiply(m1, m2) {
  return [
    m1[0] * m2[0] + m1[2] * m2[1],
    m1[1] * m2[0] + m1[3] * m2[1],
    m1[0] * m2[2] + m1[2] * m2[3],
    m1[1] * m2[2] + m1[3] * m2[3],
    m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
    m1[1] * m2[4] + m1[3] * m2[5] + m1[5],
  ];
}

/** 텍스트 아이템을 뷰포트 좌표 사각형으로. viewport는 {transform, scale}만 쓴다. */
export function itemRects(items, viewport) {
  return (items || [])
    .filter((item) => item && typeof item.str === "string")
    .map((item) => {
      const m = multiply(viewport.transform, item.transform);
      // 세로 크기가 글자 높이다. m[5]는 **베이스라인**이라 그대로 top으로 쓰면
      // 상자가 한 줄 아래로 밀린다 — pdf.js 자신의 텍스트 레이어도 같은 보정을 한다.
      const height = Math.hypot(m[2], m[3]);
      return {
        str: item.str,
        left: m[4],
        top: m[5] - height,
        width: (item.width || 0) * (viewport.scale || 1),
        height,
      };
    });
}

/** 세로로 절반 이상 겹치면 같은 줄로 본다. [{top, bottom, rects}] 위에서 아래 순. */
function toLines(rects) {
  const lines = [];
  for (const rect of [...rects].sort((a, b) => a.top - b.top || a.left - b.left)) {
    const bottom = rect.top + rect.height;
    const line = lines.find((candidate) => {
      const overlap = Math.min(candidate.bottom, bottom) - Math.max(candidate.top, rect.top);
      return overlap > Math.min(candidate.bottom - candidate.top, rect.height) / 2;
    });
    if (line) {
      line.top = Math.min(line.top, rect.top);
      line.bottom = Math.max(line.bottom, bottom);
      line.rects.push(rect);
    } else {
      lines.push({ top: rect.top, bottom, rects: [rect] });
    }
  }
  return lines;
}

const lineText = (line) =>
  [...line.rects].sort((a, b) => a.left - b.left).map((rect) => rect.str).join("").trim();

/** 점에서 세로로 가장 가까운 줄의 번호. 안에 들어 있으면 거리 0이다. */
function nearestLine(lines, y) {
  let best = 0;
  let bestGap = Infinity;
  lines.forEach((line, i) => {
    const gap = y < line.top ? line.top - y : y > line.bottom ? y - line.bottom : 0;
    if (gap < bestGap) {
      best = i;
      bestGap = gap;
    }
  });
  return best;
}

/** 가리킨 자리의 문장. rects는 itemRects의 결과, point는 뷰포트 px. */
export function anchorTextAt(rects, point) {
  const lines = toLines(rects || []);
  if (lines.length === 0) return "";

  const at = nearestLine(lines, point.y);
  const picked = [at];
  let text = lineText(lines[at]);

  // 짧으면 아래 줄을 먼저 붙인다 — 슬라이드는 제목 아래에 내용이 오므로,
  // 제목을 찍었을 때 필요한 것은 위가 아니라 아래다.
  let below = at + 1;
  let above = at - 1;
  while (text.length < MIN_ANCHOR && (below < lines.length || above >= 0)) {
    if (below < lines.length) {
      picked.push(below);
      below += 1;
    } else {
      picked.unshift(above);
      above -= 1;
    }
    text = picked.map((i) => lineText(lines[i])).filter(Boolean).join("\n").trim();
  }

  return text.length > MAX_ANCHOR ? text.slice(0, MAX_ANCHOR).trimEnd() : text;
}

/** 저장되는 좌표(0~1)를 받는 바깥 문. 화면 px을 아는 곳은 여기 하나뿐이어야 한다. */
export function anchorTextFor(items, viewport, { u, v }) {
  return anchorTextAt(itemRects(items, viewport), {
    x: u * viewport.width,
    y: v * viewport.height,
  });
}
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/anchorText.test.js`
Expected: PASS — 11 tests

- [ ] **Step 5: 커밋**

```bash
git add qna-service/frontend/src/pages/anchorText.js qna-service/frontend/src/pages/anchorText.test.js
git commit -m "feat(qna-frontend) : 가리킨 자리의 문장을 뽑는다"
```

---

### Task B1: 앵커와 근거 주차를 저장할 자리

**Files:**
- Modify: `qna-service/qna/models.py` (`Question`, `Answer`)
- Modify: `qna-service/qna/serializers.py`
- Modify: `qna-service/qna/views.py:50-96`
- Create: `qna-service/qna/migrations/00XX_question_anchor_answer_evidence_week.py` (`makemigrations`가 만든다)
- Test: `qna-service/qna/tests/test_anchor.py`

**Interfaces:**
- Consumes: 없음
- Produces:
  - `Question.anchor` — `JSONField(null=True, blank=True)`. 모양: `{"week", "page", "u", "v", "text", "at": {"u","v"}}`
  - `Answer.evidence_week` — `PositiveSmallIntegerField(null=True, blank=True)`. `None`이면 질문의 주차
  - `AnchorSerializer` — 위 모양을 검증한다
  - `QuestionCreateSerializer`에 `anchor` (선택)
  - `QuestionSerializer`의 `evidence`에 `"week"` 키 추가

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_anchor.py`:

```python
"""슬라이드에서 가리킨 자리를 질문과 함께 저장한다.

이 필드가 있어야 "이거 왜 이래?"의 '이거'가 서버까지 간다. 좌표는 픽셀이 아니라
페이지 정규화 0~1이다 — 렌더 배율이 바뀌면 픽셀은 거짓말이 되기 때문이다.
"""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from qna.models import Answer, Question
from qna.tests.factories import make_enrolled_student, make_offering

ANCHOR = {
    "week": 5, "page": 3, "u": 0.42, "v": 0.31,
    "text": "우선순위 큐는 (키, 원소) 쌍으로 항목을 저장하는 ADT이다",
    "at": {"u": 1.15, "v": 0.28},
}


class AnchorSaveTests(APITestCase):
    def setUp(self):
        self.offering = make_offering()
        self.student = make_enrolled_student(self.offering)
        self.client.force_authenticate(self.student)
        self.url = reverse("class-questions", args=[self.offering.id])

    def test_앵커를_보내면_질문에_저장된다(self):
        self.client.post(self.url,
                         {"content": "이거 왜 이래?", "week": 5, "anchor": ANCHOR},
                         format="json")

        question = Question.objects.get()
        self.assertEqual(question.anchor["page"], 3)
        self.assertAlmostEqual(question.anchor["u"], 0.42)
        self.assertIn("우선순위 큐", question.anchor["text"])

    def test_앵커가_없어도_질문은_저장된다(self):
        # 기존 /class/:id 화면에서 온 질문에는 앵커가 없다. 막으면 옛 화면이 죽는다
        response = self.client.post(self.url, {"content": "정렬이 뭐야", "week": 5},
                                    format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(Question.objects.get().anchor)

    def test_400자를_넘는_앵커_텍스트는_거절한다(self):
        # 프론트 MAX_ANCHOR와 같은 값이다. 여기가 뚫리면 프롬프트가 통째로 실린다
        bad = {**ANCHOR, "text": "가" * 401}

        response = self.client.post(self.url,
                                    {"content": "왜?", "week": 5, "anchor": bad},
                                    format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_핀_좌표가_페이지_밖이면_거절한다(self):
        # 핀은 슬라이드 위에 꽂힌다. 0~1 밖이면 만들어진 좌표다
        bad = {**ANCHOR, "u": 4.2}

        response = self.client.post(self.url,
                                    {"content": "왜?", "week": 5, "anchor": bad},
                                    format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_메모_카드_자리는_슬라이드_밖이어도_된다(self):
        # 카드는 슬라이드 옆에 뜬다. at은 0~1 밖이 정상이다
        response = self.client.post(
            self.url,
            {"content": "왜?", "week": 5, "anchor": {**ANCHOR, "at": {"u": 1.4, "v": -0.2}}},
            format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class EvidenceWeekTests(APITestCase):
    def setUp(self):
        self.offering = make_offering()
        self.student = make_enrolled_student(self.offering)
        self.client.force_authenticate(self.student)

    def test_다른_주차_근거는_그_주차와_함께_내려간다(self):
        # 크로스위크 답변은 "3주차 12쪽"을 가리켜야 한다. 주차가 없으면 화면이
        # 질문의 주차를 근거 주차로 착각해 엉뚱한 슬라이드를 연다
        question = Question.objects.create(
            class_offering=self.offering, author=self.student, week=5, content="왜?")
        Answer.objects.create(question=question, content="답",
                              evidence_week=3, evidence_page=12, evidence_quote="인용")

        response = self.client.get(reverse("class-questions", args=[self.offering.id]))

        evidence = response.data["results"][0]["evidence"]
        self.assertEqual(evidence["week"], 3)
        self.assertEqual(evidence["page"], 12)

    def test_주차가_비어_있으면_질문의_주차로_읽는다(self):
        # 기존 행에는 evidence_week가 없다. null은 "이번 주차"라는 뜻이다
        question = Question.objects.create(
            class_offering=self.offering, author=self.student, week=5, content="왜?")
        Answer.objects.create(question=question, content="답",
                              evidence_page=2, evidence_quote="인용")

        response = self.client.get(reverse("class-questions", args=[self.offering.id]))

        self.assertEqual(response.data["results"][0]["evidence"]["week"], 5)
```

> **주의:** `qna/tests/factories.py`의 실제 헬퍼 이름을 먼저 확인하고 맞춘다. 없으면 같은 앱의 다른 테스트가 쓰는 방식을 그대로 따른다. **테스트 픽스처를 새로 만들지 않는다.**

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service && python manage.py test qna.tests.test_anchor -v 2`
Expected: FAIL — `Question() got unexpected keyword arguments: 'anchor'` 또는 `KeyError: 'week'`

- [ ] **Step 3: 모델을 고친다**

`qna/models.py`의 `Question`, `created_at` 위에:

```python
    # 학생이 슬라이드에서 가리킨 자리. {"week", "page", "u", "v", "text", "at"}
    #
    # 좌표는 픽셀이 아니라 **페이지 정규화 0~1**이다. pdf.js를 다른 배율로 다시
    # 그리는 순간(줌 정착, 창 크기 변경, 다른 기기) 픽셀 좌표는 전부 거짓말이
    # 된다 — spans를 픽셀이 아니라 문자 오프셋으로 잡은 것과 같은 이유다.
    #
    # 새 모델을 만들지 않는 이유: 질문과 1:1이고 따로 조회될 일이 없다.
    # null 허용은 기존 행과 기존 /class/:id 화면에서 온 질문 때문이다.
    anchor = models.JSONField("가리킨 자리", null=True, blank=True)
```

`qna/models.py`의 `Answer`, `evidence_page` **위에**:

```python
    # 근거가 있는 주차. None이면 질문의 주차다.
    #
    # 크로스위크 답변이 다른 주차 자료를 근거로 삼을 수 있게 되면서 필요해졌다.
    # 이게 없으면 화면이 질문의 주차를 근거 주차로 착각해 엉뚱한 슬라이드를 연다.
    # 기존 행은 전부 질문과 같은 주차였으므로 null이 그대로 맞다.
    evidence_week = models.PositiveSmallIntegerField("근거 주차", null=True, blank=True)
```

- [ ] **Step 4: 마이그레이션을 만든다**

```bash
cd qna-service && python manage.py makemigrations qna
```

생성된 파일을 열어 두 필드만 들어 있는지 확인한다. **다른 세션의 모델 변경이 섞여 들어오면 그 부분을 빼고 다시 만든다.**

- [ ] **Step 5: 직렬화를 고친다**

`qna/serializers.py` — `QuestionCreateSerializer` 위에 추가:

```python
class AnchorAtSerializer(serializers.Serializer):
    """메모 카드가 놓인 자리. 슬라이드 **밖**이 정상이다 — 카드는 옆에 뜬다."""

    u = serializers.FloatField(min_value=-10, max_value=10)
    v = serializers.FloatField(min_value=-10, max_value=10)


class AnchorSerializer(serializers.Serializer):
    """학생이 가리킨 자리.

    text는 프롬프트에 그대로 실린다. 길이 상한이 곧 프롬프트 예산이므로
    프론트의 MAX_ANCHOR(anchorText.js)와 **같은 값이어야 한다** — 어긋나면
    학생이 정상적으로 찍은 자리가 400으로 튕긴다.
    """

    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    page = serializers.IntegerField(min_value=1)
    # 핀은 슬라이드 위에 꽂힌다. 0~1 밖이면 화면이 만들어낸 좌표가 아니다.
    u = serializers.FloatField(min_value=0, max_value=1)
    v = serializers.FloatField(min_value=0, max_value=1)
    text = serializers.CharField(max_length=400, allow_blank=True, trim_whitespace=False)
    at = AnchorAtSerializer(required=False)
```

`QuestionCreateSerializer`에 한 줄:

```python
class QuestionCreateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=2000)
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    # 캔버스에서 온 질문만 앵커가 있다. 기존 화면은 안 보낸다.
    anchor = AnchorSerializer(required=False)
```

`QuestionSerializer.get_evidence`를 다음으로 바꾼다:

```python
    def get_evidence(self, obj):
        """근거 주차·페이지·인용문과, 읽는 사람의 자료에서 칠할 구간.

        spans는 **읽는 사람 본인의 자료**에서 계산한다. 자료를 안 올렸거나 남의
        질문을 보는 경우 빈 목록이 되고, 화면은 페이지 이동까지만 한다.
        """
        answer = getattr(obj, "answer", None)
        if not answer or not answer.evidence_page:
            return None

        # 근거가 다른 주차에 있을 수 있다(크로스위크). 그때 질문의 주차에서
        # 구간을 찾으면 엉뚱한 페이지의 글자를 칠한다.
        week = answer.evidence_week or obj.week
        material = (self.context.get("materials") or {}).get(week)
        spans = []
        if material:
            spans = locate_evidence(
                material.page_text(answer.evidence_page), answer.evidence_quote
            )
        return {
            "week": week,
            "page": answer.evidence_page,
            "quote": answer.evidence_quote,
            "spans": [list(span) for span in spans],
        }
```

- [ ] **Step 6: 뷰가 앵커를 받게 한다**

`qna/views.py` `ClassQuestionsView.post` — `Question.objects.create(...)` 호출에 한 줄 추가:

```python
        question = Question.objects.create(
            class_offering=offering,
            author=request.user,
            conversation=conversation,
            week=week,
            content=form.validated_data["content"],
            anchor=form.validated_data.get("anchor"),
        )
```

그리고 응답의 materials 컨텍스트를 고친다 — 근거가 다른 주차일 수 있으므로 한 주차만 넘기면 안 된다:

```python
        question.refresh_from_db()
        return Response(
            QuestionSerializer(
                question,
                # 근거가 다른 주차일 수 있다(크로스위크). 한 주차만 넘기면
                # 그 경우 spans가 조용히 비고, 옛 화면이 근거를 못 칠한다.
                context={"materials": _my_materials(request.user, offering)},
            ).data,
            status=status.HTTP_201_CREATED,
        )
```

- [ ] **Step 7: 통과를 확인한다**

Run: `cd qna-service && python manage.py test qna -v 2`
Expected: PASS — 새 테스트 7개 포함, 기존 테스트 전부 통과

- [ ] **Step 8: 커밋**

```bash
git add qna-service/qna/models.py qna-service/qna/serializers.py qna-service/qna/views.py qna-service/qna/migrations/ qna-service/qna/tests/test_anchor.py
git commit -m "feat(qna) : 가리킨 자리와 근거 주차를 저장한다"
```

---

### Task B3: 다른 주차에서 관련 페이지 찾기

**Files:**
- Create: `qna-service/qna/services/retrieval.py`
- Test: `qna-service/qna/tests/test_retrieval.py`

**Interfaces:**
- Consumes: `ClassMaterial.layout_map()` (이미 있음), `ClassMaterial.week`
- Produces: `search_pages(materials, query, k=3, exclude_week=None) -> [{"week", "page", "text", "score"}]` — score 내림차순, 동점은 (week, page) 오름차순

> **이 모듈은 통째 교체 대상이다.** 임베딩 검색은 별도 사이클에서 다른 작업자가 `search_pages` **하나만** 갈아끼운다. 계약은 스펙 §검색기 이음매에 고정돼 있다. `answer.py`를 건드리지 않는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_retrieval.py`:

```python
"""다른 주차 자료에서 질문과 가까운 페이지를 찾는다.

이 테스트는 **계약만** 검증한다. 구현이 키워드든 임베딩이든 같은 테스트가
돌아야 교체가 안전하다 — 그것이 이 모듈을 따로 둔 이유다.
"""
from django.test import SimpleTestCase

from qna.services.retrieval import search_pages


class FakeMaterial:
    """layout_map()과 week만 있으면 된다 — search_pages가 그 둘만 본다."""

    def __init__(self, week, pages):
        self.week = week
        self._pages = pages

    def layout_map(self):
        return self._pages


MATERIALS = [
    FakeMaterial(3, {
        1: "힙은 완전이진트리이고 힙순서 성질을 만족한다",
        2: "상향식 힙생성은 O(n) 시간에 끝난다",
    }),
    FakeMaterial(5, {
        1: "우선순위 큐는 키와 원소 쌍을 저장하는 ADT이다",
        2: "선택정렬과 삽입정렬은 PQ정렬의 특수한 경우다",
    }),
    FakeMaterial(6, {1: ""}),   # 빈 페이지
]


class SearchPagesTests(SimpleTestCase):
    def test_질문과_가까운_페이지를_먼저_준다(self):
        hits = search_pages(MATERIALS, "상향식 힙생성이 왜 O(n)이야", k=2)

        self.assertEqual((hits[0]["week"], hits[0]["page"]), (3, 2))

    def test_계약한_모양으로_돌려준다(self):
        # 호출부는 랭킹 방식을 모른다. 이 모양만 안다
        hit = search_pages(MATERIALS, "힙", k=1)[0]

        self.assertEqual(set(hit), {"week", "page", "text", "score"})
        self.assertIsInstance(hit["score"], float)

    def test_점수_내림차순이다(self):
        hits = search_pages(MATERIALS, "힙 우선순위 큐 정렬", k=5)

        self.assertEqual([h["score"] for h in hits],
                         sorted((h["score"] for h in hits), reverse=True))

    def test_k개를_넘지_않는다(self):
        self.assertLessEqual(len(search_pages(MATERIALS, "힙 정렬 큐", k=2)), 2)

    def test_이미_실패한_주차는_빼고_찾는다(self):
        # 5주차로 답하다 실패해서 여기 온 것이다. 같은 자료를 다시 넣으면 낭비다
        hits = search_pages(MATERIALS, "우선순위 큐가 뭐야", k=5, exclude_week=5)

        self.assertNotIn(5, [hit["week"] for hit in hits])

    def test_빈_페이지는_후보가_아니다(self):
        hits = search_pages(MATERIALS, "아무거나", k=10)

        self.assertTrue(all(hit["text"] for hit in hits))

    def test_걸리는_게_없으면_빈_목록이다(self):
        # 여기서 아무거나 돌려주면 모델에게 관계없는 자료를 근거라고 들이민다
        self.assertEqual(search_pages(MATERIALS, "zzzqqqxxx 뷁뷁뷁", k=3), [])

    def test_자료가_없으면_빈_목록이다(self):
        self.assertEqual(search_pages([], "힙", k=3), [])

    def test_질문이_비면_빈_목록이다(self):
        self.assertEqual(search_pages(MATERIALS, "   ", k=3), [])

    def test_동점은_주차_페이지_순으로_고정된다(self):
        # 순서가 흔들리면 프롬프트가 매번 달라져 재현이 안 된다
        same = [FakeMaterial(2, {1: "같은 글", 2: "같은 글"}),
                FakeMaterial(1, {1: "같은 글"})]

        hits = search_pages(same, "같은 글", k=3)

        self.assertEqual([(h["week"], h["page"]) for h in hits], [(1, 1), (2, 1), (2, 2)])
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service && python manage.py test qna.tests.test_retrieval -v 2`
Expected: FAIL — `ModuleNotFoundError: No module named 'qna.services.retrieval'`

- [ ] **Step 3: 구현한다**

`qna-service/qna/services/retrieval.py`:

```python
"""다른 주차 강의자료에서 질문과 가까운 페이지를 찾는다.

**이 모듈은 통째 교체를 전제로 한다.** 임베딩 검색은 별도 사이클에서 오고,
그때 갈아끼우는 것은 search_pages 하나뿐이다. 호출부(answer.py)는 랭킹 방식을
모르고 알 필요도 없다. 계약은 docs/superpowers/specs/2026-08-11-qna-canvas-design.md
§검색기 이음매에 있다.

왜 임베딩이 아니라 문자 n-gram인가.

- 한 학생의 한 수업 전체 텍스트가 수백 KB다. 파이썬에서 훑어도 밀리초다.
- 새 의존성 0, 벡터 저장소 0, 인덱스 갱신 0. 자료는 업로드마다 바뀌는데
  임베딩을 쓰면 그때마다 재색인이 필요하다.
- **공백 기준 토큰화는 이 텍스트에서 그냥 안 된다.** 추출된 PPT 텍스트는
  "PQ-Sort의일종"처럼 붙어 나온다(material.py의 관측 참조). 형태소 분석기를
  들이면 의존성이 늘고, 문자 n-gram은 둘 다 피하면서 붙어 있는 말도 걸린다.

재현율은 임베딩이 낫다. MVP에서 그 값을 지불할 이유가 아직 없다.
"""
import re
from collections import Counter
from math import log

# 2-gram인 이유: 한국어는 2음절에 의미가 실린다("힙생", "생성"). 1-gram은
# 아무 데나 걸리고, 3-gram은 조사 하나만 달라도 못 찾는다.
GRAM = 2

# 공백처럼 없는 셈 치는 글자. material.py의 _BULLETS와 같은 목록이다 — 추출된
# PPT에 남는 글머리 기호가 n-gram 경계를 엉뚱하게 만든다.
_IGNORABLE = re.compile(r"[\s◼◆•▪‣▶※□○◦]+")


def _grams(text):
    """공백·불릿을 지운 뒤의 문자 2-gram 집합."""
    flat = _IGNORABLE.sub("", (text or "")).lower()
    if len(flat) < GRAM:
        return set()
    return {flat[i:i + GRAM] for i in range(len(flat) - GRAM + 1)}


def search_pages(materials, query, k=3, exclude_week=None):
    """다른 주차 자료에서 질문과 가장 가까운 페이지 k개.

    materials    [ClassMaterial]  이 사람이 이 수업에 올린 전부
    query        str              학생 질문 + 앵커 텍스트
    k            int              최대 개수
    exclude_week int | None       이미 실패한 주차. 다시 넣지 않는다

    → [{"week", "page", "text", "score"}] — score 내림차순, 동점은 (week, page) 순

    text는 layout_map()에서 온다. 프롬프트에 실릴 텍스트이므로 표가 표로 남아야
    한다 — 근거 판정용 page_map()과 다르다(material.py 참조).
    """
    docs = []
    for material in materials or []:
        if exclude_week is not None and material.week == exclude_week:
            continue
        for page, text in sorted(material.layout_map().items()):
            if text and text.strip():
                docs.append((material.week, int(page), text, _grams(text)))

    wanted = _grams(query)
    if not docs or not wanted:
        return []

    # 문서 빈도로 가중한다. 모든 페이지에 나오는 조각("이다", "하는")은 변별력이
    # 0인데, 가중하지 않으면 흔한 조각을 많이 가진 긴 페이지가 늘 이긴다.
    df = Counter(gram for _, _, _, grams in docs for gram in (wanted & grams))
    total_docs = len(docs)
    weights = {gram: log(1 + total_docs / (1 + df[gram])) for gram in wanted}
    budget = sum(weights.values()) or 1.0

    scored = []
    for week, page, text, grams in docs:
        hit = sum(weights[gram] for gram in (wanted & grams))
        if hit > 0:
            scored.append({"week": week, "page": page, "text": text,
                           "score": hit / budget})

    # 동점을 (week, page)로 깬다. 순서가 흔들리면 프롬프트가 매번 달라져
    # 재현이 안 되고, 캐시도 못 탄다.
    scored.sort(key=lambda row: (-row["score"], row["week"], row["page"]))
    return scored[:k]
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service && python manage.py test qna.tests.test_retrieval -v 2`
Expected: PASS — 10 tests

- [ ] **Step 5: 커밋**

```bash
git add qna-service/qna/services/retrieval.py qna-service/qna/tests/test_retrieval.py
git commit -m "feat(qna) : 다른 주차 자료에서 관련 페이지를 찾는다"
```

커밋 본문에 남길 것: 왜 임베딩이 아니라 문자 n-gram인가(공백 토큰화가 이 텍스트에서 안 되는 것), 이 모듈이 통째 교체 대상이라는 것.

---

### Task A3: 팬·줌 무대

**Files:**
- Create: `qna-service/frontend/src/pages/CanvasStage.jsx`
- Create: `qna-service/frontend/src/pages/canvas.css`
- Test: `qna-service/frontend/src/pages/CanvasStage.test.jsx`

**Interfaces:**
- Consumes: `canvasGeometry.js` — `panBy`, `zoomAt`, `screenToWorld`
- Produces: `<CanvasStage view={view} onViewChange={fn} onBackgroundPointerDown={fn}>{children}</CanvasStage>`
  - `view = {x, y, zoom}`
  - `children`은 world 안에 놓인다
  - 배경 드래그 = 팬, 휠 = 커서 기준 줌

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/CanvasStage.test.jsx`:

```jsx
/** 팬·줌 무대.
 *
 * jsdom에는 레이아웃이 없어 **화면에서 실제로 맞는지는 이 층에서 증명할 수
 * 없다.** MaterialViewerBoxes.test.jsx가 같은 한계를 이미 문서화하고 있다.
 * 여기서 재는 것은 "어떤 입력이 어떤 view 변화를 부르는가"라는 배선이고,
 * 그 변화가 맞는지는 canvasGeometry.test.js가 이미 지킨다.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import CanvasStage from "./CanvasStage";

const VIEW = { x: 0, y: 0, zoom: 1 };

const renderStage = (props = {}) => {
  const onViewChange = vi.fn();
  const utils = render(
    <CanvasStage view={VIEW} onViewChange={onViewChange} {...props}>
      <div data-testid="child">슬라이드</div>
    </CanvasStage>,
  );
  return { onViewChange, ...utils };
};

describe("CanvasStage", () => {
  it("자식을 world 안에 그린다", () => {
    renderStage();

    expect(screen.getByTestId("child")).toBeInTheDocument();
  });

  it("view를 transform으로 옮긴다", () => {
    const { container } = render(
      <CanvasStage view={{ x: 10, y: 20, zoom: 2 }} onViewChange={vi.fn()}>
        <div />
      </CanvasStage>,
    );

    expect(container.querySelector(".canvas-world").style.transform)
      .toBe("translate(10px, 20px) scale(2)");
  });

  it("배경을 끌면 팬한다", () => {
    const { container, onViewChange } = renderStage();
    const stage = container.querySelector(".canvas-stage");

    fireEvent.pointerDown(stage, { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerMove(stage, { clientX: 130, clientY: 90 });

    expect(onViewChange).toHaveBeenCalledWith({ x: 30, y: -10, zoom: 1 });
  });

  it("끌기를 놓으면 더 이상 안 따라간다", () => {
    const { container, onViewChange } = renderStage();
    const stage = container.querySelector(".canvas-stage");

    fireEvent.pointerDown(stage, { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerUp(stage, { clientX: 100, clientY: 100 });
    onViewChange.mockClear();
    fireEvent.pointerMove(stage, { clientX: 200, clientY: 200 });

    expect(onViewChange).not.toHaveBeenCalled();
  });

  it("휠을 굴리면 줌한다", () => {
    const { container, onViewChange } = renderStage();

    fireEvent.wheel(container.querySelector(".canvas-stage"),
                    { deltaY: -100, clientX: 0, clientY: 0 });

    expect(onViewChange).toHaveBeenCalled();
    expect(onViewChange.mock.calls[0][0].zoom).toBeGreaterThan(1);
  });

  it("자식 위에서 시작한 끌기는 팬이 아니다", () => {
    // 메모를 쓰려고 누른 것이 화면을 끄는 것으로 읽히면 아무것도 못 쓴다
    const { onViewChange } = renderStage();

    fireEvent.pointerDown(screen.getByTestId("child"),
                          { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerMove(screen.getByTestId("child"), { clientX: 200, clientY: 200 });

    expect(onViewChange).not.toHaveBeenCalled();
  });

  it("배경을 누르면 알려준다", () => {
    // 쓰다 만 메모를 닫는 신호다
    const onBackgroundPointerDown = vi.fn();
    const { container } = renderStage({ onBackgroundPointerDown });

    fireEvent.pointerDown(container.querySelector(".canvas-stage"),
                          { clientX: 5, clientY: 5, button: 0, isPrimary: true });

    expect(onBackgroundPointerDown).toHaveBeenCalled();
  });
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/CanvasStage.test.jsx`
Expected: FAIL — `Failed to resolve import "./CanvasStage"`

- [ ] **Step 3: 구현한다**

`qna-service/frontend/src/pages/CanvasStage.jsx`:

```jsx
/** 팬·줌 무대. transform 한 겹이 이 화면의 카메라 전부다.
 *
 * 라이브러리를 안 쓰는 이유: 필요한 것이 팬과 줌 둘뿐인데, 캔버스 라이브러리는
 * 선택·미니맵·스냅을 함께 들고 오고 그 안에 pdf.js 캔버스를 끼워 넣으며 싸워야
 * 한다. 여기서 하는 일은 포인터 델타를 view에 더하는 것뿐이다.
 *
 * 좌표 계산은 전부 canvasGeometry.js에 있다 — effect 안에 박힌 기하는 잴 수 없다.
 */
import { useRef } from "react";

import { panBy, zoomAt } from "./canvasGeometry";
import "./canvas.css";

// 휠 한 칸에 이 비율만큼 확대한다. 1.0015^100 ≈ 1.16 — 한 번 굴려 16%다.
// 더 키우면 트랙패드에서 한 번에 튀고, 줄이면 휠 마우스로는 굴려도 안 움직인다.
const WHEEL_BASE = 1.0015;

export default function CanvasStage({
  view, onViewChange, onBackgroundPointerDown, children,
}) {
  const stageRef = useRef(null);
  // 끌기 상태를 state가 아니라 ref에 둔다. 포인터가 움직일 때마다 다시 그리면
  // 슬라이드 캔버스까지 함께 그려져 끌기가 끊긴다.
  const dragRef = useRef(null);

  function handlePointerDown(event) {
    // 자식(슬라이드·메모) 위에서 시작한 것은 팬이 아니다. 메모를 쓰려고 누른 것이
    // 화면을 끄는 것으로 읽히면 아무것도 못 쓴다.
    if (event.target !== stageRef.current) return;
    if (!event.isPrimary || event.button !== 0) return;

    onBackgroundPointerDown?.(event);
    dragRef.current = { x: event.clientX, y: event.clientY };
    stageRef.current.setPointerCapture?.(event.pointerId);
  }

  function handlePointerMove(event) {
    const from = dragRef.current;
    if (!from) return;
    dragRef.current = { x: event.clientX, y: event.clientY };
    onViewChange(panBy(view, { dx: event.clientX - from.x, dy: event.clientY - from.y }));
  }

  function endDrag(event) {
    if (!dragRef.current) return;
    dragRef.current = null;
    stageRef.current?.releasePointerCapture?.(event.pointerId);
  }

  function handleWheel(event) {
    const box = stageRef.current?.getBoundingClientRect();
    const cursor = {
      x: event.clientX - (box?.left ?? 0),
      y: event.clientY - (box?.top ?? 0),
    };
    onViewChange(zoomAt(view, cursor, WHEEL_BASE ** -event.deltaY));
  }

  return (
    <div
      ref={stageRef}
      className="canvas-stage"
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onWheel={handleWheel}
    >
      <div
        className="canvas-world"
        style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.zoom})` }}
      >
        {children}
      </div>
    </div>
  );
}
```

`qna-service/frontend/src/pages/canvas.css`:

```css
/* 캔버스 전용 규칙. 색·간격은 styles.css의 토큰을 그대로 쓴다 —
   캔버스라고 다른 디자인 시스템을 세우면 두 개를 유지하게 된다. */

.canvas-stage {
  position: relative;
  /* 하단 독(64px)과 상단 네비(48px)를 뺀 나머지를 무대가 다 쓴다. */
  height: calc(100vh - 112px);
  overflow: hidden;
  background: var(--bg);
  /* 끌기 중 텍스트가 선택되면 파란 덩어리가 화면을 덮는다. */
  user-select: none;
  touch-action: none;
  cursor: grab;
}
.canvas-stage:active { cursor: grabbing; }

/* transform-origin이 기본값(50% 50%)이면 zoomAt이 가정한 좌표계와 어긋나
   커서 고정이 깨진다. 좌상단이 원점이어야 한다. */
.canvas-world {
  position: absolute;
  top: 0;
  left: 0;
  transform-origin: 0 0;
  will-change: transform;
}

@media (prefers-reduced-motion: reduce) {
  .canvas-world { will-change: auto; }
}
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/CanvasStage.test.jsx`
Expected: PASS — 7 tests

- [ ] **Step 5: 전체 테스트로 회귀를 확인한다**

Run: `cd qna-service/frontend && npm test`
Expected: 기존 187개 + 새 테스트 전부 통과

- [ ] **Step 6: 커밋**

```bash
git add qna-service/frontend/src/pages/CanvasStage.jsx qna-service/frontend/src/pages/canvas.css qna-service/frontend/src/pages/CanvasStage.test.jsx
git commit -m "feat(qna-frontend) : 팬·줌 무대를 라이브러리 없이 세운다"
```

---

### Task A4: 슬라이드 보드

**Files:**
- Create: `qna-service/frontend/src/pages/SlideBoard.jsx`
- Test: `qna-service/frontend/src/pages/SlideBoard.test.jsx`

**Interfaces:**
- Consumes: `pdfWorker.js`의 `loadPdfjs` (이미 있음), `viewerLayout.js`의 `fitScale` (이미 있음)
- Produces: `<SlideBoard fileUrl page width onReady onError />`
  - `onReady({ items, viewport })` — `items`는 `textContent.items`, `viewport`는 `{transform, scale, width, height}`. `CanvasPage`가 이걸 ref에 담아 앵커 추출에 쓴다
  - 렌더된 슬라이드의 world 크기는 `width`와 종횡비가 정한다

> **`MaterialViewer.jsx`를 고치지 않는다.** 그 파일은 기존 `/class/:id`가 쓰는 되돌아갈 길이다. `SlideBoard`는 투명 텍스트 레이어도 `<mark>`도 상자 레이어도 만들지 않는다 — 앵커 추출에 필요한 것은 DOM이 아니라 아이템 배열이라는 **데이터**뿐이다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/SlideBoard.test.jsx`:

```jsx
/** 캔버스의 슬라이드. PdfPage보다 단순하다 — 투명 텍스트 레이어를 안 만든다.
 *
 * jsdom은 canvas 래스터화를 못 하므로 pdfWorker를 통째로 모킹한다. 여기 로직은
 * 실제 렌더 여부와 무관하게 끝까지 실행된다(MaterialViewer.test.jsx와 같은 방식).
 */
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import SlideBoard from "./SlideBoard";

const { fakePdfjsLib } = vi.hoisted(() => ({
  fakePdfjsLib: { getDocument: vi.fn(), GlobalWorkerOptions: {} },
}));

vi.mock("./pdfWorker", () => ({ default: vi.fn(() => Promise.resolve(fakePdfjsLib)) }));

const ITEMS = [{ str: "우선순위 큐 ADT", transform: [12, 0, 0, 12, 40, 112], width: 120 }];

function fakePdf() {
  const page = {
    getViewport: ({ scale }) => ({
      width: 800 * scale, height: 600 * scale, scale,
      transform: [scale, 0, 0, -scale, 0, 600 * scale],
    }),
    render: () => ({ promise: Promise.resolve() }),
    getTextContent: () => Promise.resolve({ items: ITEMS }),
  };
  return { getPage: () => Promise.resolve(page) };
}

describe("SlideBoard", () => {
  beforeEach(() => {
    fakePdfjsLib.getDocument.mockReset();
    fakePdfjsLib.getDocument.mockReturnValue({ promise: Promise.resolve(fakePdf()) });
  });

  it("불러오는 동안 자리를 알려준다", () => {
    // 빈 화면은 로딩 상태가 아니다. 아무 말도 없으면 고장으로 읽힌다
    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={vi.fn()} onError={vi.fn()} />);

    expect(screen.getByText(/불러오는 중/)).toBeInTheDocument();
  });

  it("텍스트 아이템과 뷰포트를 넘겨준다", async () => {
    // 앵커 추출에 필요한 것은 DOM이 아니라 이 데이터다
    const onReady = vi.fn();
    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={onReady} onError={vi.fn()} />);

    await waitFor(() => expect(onReady).toHaveBeenCalled());
    const { items, viewport } = onReady.mock.calls[0][0];
    expect(items).toHaveLength(1);
    expect(viewport.width).toBeGreaterThan(0);
    expect(viewport.transform).toHaveLength(6);
  });

  it("투명 텍스트 레이어를 만들지 않는다", async () => {
    // 이게 없어서 줌에서 좌표가 어긋나는 위험이 코드 자체로 사라진다
    const { container } = render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                                             onReady={vi.fn()} onError={vi.fn()} />);

    await waitFor(() => expect(container.querySelector("canvas")).toBeInTheDocument());
    expect(container.querySelector(".pdf-text-layer")).toBeNull();
    expect(container.querySelectorAll("mark")).toHaveLength(0);
  });

  it("불러오지 못하면 알린다", async () => {
    const onError = vi.fn();
    fakePdfjsLib.getDocument.mockReturnValue({ promise: Promise.reject(new Error("boom")) });

    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={vi.fn()} onError={onError} />);

    await waitFor(() => expect(onError).toHaveBeenCalled());
  });
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/SlideBoard.test.jsx`
Expected: FAIL — `Failed to resolve import "./SlideBoard"`

- [ ] **Step 3: 구현한다**

`qna-service/frontend/src/pages/SlideBoard.jsx`:

```jsx
/** 캔버스 위의 슬라이드 한 장.
 *
 * MaterialViewer.jsx의 PdfPage는 캔버스 + 투명 텍스트 레이어 + <mark> + 상자
 * 레이어의 4층이다. 여기는 두 가지만 한다.
 *
 *   1. 캔버스에 페이지를 그린다
 *   2. textContent.items와 viewport를 onReady로 넘긴다 — 앵커 추출용
 *
 * **투명 텍스트 레이어를 만들지 않는다.** 앵커 추출에 필요한 것은 DOM이 아니라
 * 아이템 배열과 뷰포트라는 데이터뿐이다. 그 결과 --total-scale-factor 의존도,
 * 화면 좌표를 되읽는 코드도 이 경로에는 없다 — 줌에서 하이라이트 좌표가 어긋나던
 * 문제가 코드 자체로 사라진다.
 *
 * 대가: 슬라이드 위 텍스트를 드래그해 복사할 수 없다. 이 화면의 조작은
 * "가리켜서 묻기"이고 복사는 원래 흐름에 없으므로 받아들인다.
 */
import { useEffect, useRef, useState } from "react";

import loadPdfjs from "./pdfWorker";

export default function SlideBoard({ fileUrl, page, width, onReady, onError }) {
  const canvasRef = useRef(null);
  const pdfCacheRef = useRef({ url: null, promise: null });
  const [status, setStatus] = useState("loading"); // loading | ready

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");

    (async () => {
      try {
        const pdfjsLib = await loadPdfjs();
        if (cancelled) return;

        if (pdfCacheRef.current.url !== fileUrl) {
          // pdf.js 6부터 getDocument는 문자열 URL을 받지 않는다 —
          // { url } / { data } / { range } 중 하나를 가진 객체여야 한다.
          pdfCacheRef.current = {
            url: fileUrl,
            promise: pdfjsLib.getDocument({ url: fileUrl }).promise,
          };
        }
        const pdf = await pdfCacheRef.current.promise;
        if (cancelled) return;

        const pdfPage = await pdf.getPage(page);
        if (cancelled) return;

        // 캔버스에서는 배율을 **폭 하나로** 정한다. 통 높이에 맞추던 fitScale의
        // 두 번째 축이 여기서는 의미가 없다 — 화면 밖으로 나간 부분은 팬으로 보면
        // 되고, 통에 맞추면 줌이 할 일을 배율이 미리 해버린다.
        const unscaled = pdfPage.getViewport({ scale: 1 });
        const viewport = pdfPage.getViewport({ scale: width / unscaled.width });

        const canvas = canvasRef.current;
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        await pdfPage.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
        if (cancelled) return;

        const textContent = await pdfPage.getTextContent();
        if (cancelled) return;

        setStatus("ready");
        onReady({
          items: textContent.items.filter((item) => item.str !== undefined),
          // pdf.js viewport 객체를 통째로 넘기지 않는다. anchorText.js가 쓰는
          // 네 값만 넘겨야 그쪽이 pdf.js를 몰라도 되고, 테스트에서 가짜를 만들 수 있다.
          viewport: {
            transform: viewport.transform,
            scale: viewport.scale,
            width: viewport.width,
            height: viewport.height,
          },
        });
      } catch (err) {
        // 원인 없이 실패하면 진단이 불가능하다 — 콘솔에는 남긴다.
        console.error("캔버스 슬라이드 렌더 실패:", err);
        if (!cancelled) onError(err);
      }
    })();

    return () => { cancelled = true; };
    // onReady/onError는 매 렌더 새 함수라 참조로 비교하면 무한 루프가 된다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fileUrl, page, width]);

  return (
    <div className="slide-board">
      {status === "loading" && <p className="muted slide-board-status">자료를 불러오는 중…</p>}
      <canvas ref={canvasRef} style={{ display: "block" }} />
    </div>
  );
}
```

`canvas.css` 끝에 추가:

```css
/* 슬라이드는 캔버스 위에 종이 한 장처럼 놓인다. 그림자를 정적으로 쓰는 유일한
   자리다 — 캔버스에는 "표면"이 없어서 테두리만으로는 종이가 안 떠 보인다. */
.slide-board {
  position: relative;
  background: #fff;
  border-radius: 4px;
  box-shadow: 0 2px 16px rgba(10, 10, 10, 0.12);
}
.slide-board-status { padding: 24px; margin: 0; }
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/SlideBoard.test.jsx`
Expected: PASS — 4 tests

- [ ] **Step 5: 커밋**

```bash
git add qna-service/frontend/src/pages/SlideBoard.jsx qna-service/frontend/src/pages/SlideBoard.test.jsx qna-service/frontend/src/pages/canvas.css
git commit -m "feat(qna-frontend) : 캔버스 슬라이드를 텍스트 레이어 없이 그린다"
```

---

### Task B2: 앵커를 프롬프트에 싣는다

**Files:**
- Modify: `qna-service/qna/services/answer.py` (`prompt_layers` 주변, `build_prompt`, `_ask_once`, `generate_answer`)
- Modify: `qna-service/qna/views.py:77-78`
- Test: `qna-service/qna/tests/test_anchor_prompt.py`

**Interfaces:**
- Consumes: `Question.anchor` (Task B1)
- Produces:
  - `_anchor_layer(anchor) -> str`
  - `prompt_layers(class_offering, question_text, week, pages=None, history=None, anchor=None)` — `("anchor", ...)`가 `week`와 `history` 사이
  - `build_prompt(..., anchor=None)`, `generate_answer(..., anchor=None)`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_anchor_prompt.py`:

```python
"""가리킨 자리를 프롬프트에 싣는다 — 캐시 접두사는 건드리지 않고.

앵커를 week 층에 넣으면 질문마다 접두사가 달라져 프롬프트 캐시가 통째로 죽는다.
그 손해는 조용히 나고, 나중에 알면 비싸다. 그래서 테스트가 지킨다.
"""
from django.test import SimpleTestCase

from qna.services.answer import (
    CACHEABLE_LAYERS, build_prompt, cacheable_prefix, prompt_layers,
)


class FakeOffering:
    name = "자료구조"
    professor = "김교수"
    dept = "컴퓨터공학과"


ANCHOR = {"week": 5, "page": 3, "u": 0.4, "v": 0.3,
          "text": "우선순위 큐는 (키, 원소) 쌍으로 항목을 저장하는 ADT이다"}
PAGES = {1: "우선순위 큐 ADT", 2: "힙 순서 성질"}


class AnchorLayerTests(SimpleTestCase):
    def test_앵커_층이_week와_history_사이에_있다(self):
        names = [name for name, _ in
                 prompt_layers(FakeOffering(), "왜?", 5, PAGES, anchor=ANCHOR)]

        self.assertEqual(names.index("anchor"), names.index("week") + 1)
        self.assertLess(names.index("anchor"), names.index("history"))

    def test_앵커_텍스트가_프롬프트에_실린다(self):
        prompt = build_prompt(FakeOffering(), "이거 왜 이래?", 5, PAGES, anchor=ANCHOR)

        self.assertIn("우선순위 큐는 (키, 원소) 쌍으로", prompt)

    def test_지시대명사를_어디에_연결할지_모델에게_말한다(self):
        # 텍스트만 던지면 모델은 그것이 인용인지 질문인지 모른다
        prompt = build_prompt(FakeOffering(), "이거 왜 이래?", 5, PAGES, anchor=ANCHOR)

        self.assertIn("가리키", prompt)

    def test_앵커가_없으면_층이_비어_있다(self):
        prompt_without = build_prompt(FakeOffering(), "왜?", 5, PAGES)
        prompt_with_empty = build_prompt(FakeOffering(), "왜?", 5, PAGES,
                                         anchor={**ANCHOR, "text": "  "})

        self.assertEqual(prompt_without, prompt_with_empty)

    def test_앵커는_캐시_대상이_아니다(self):
        self.assertNotIn("anchor", CACHEABLE_LAYERS)

    def test_앵커가_있어도_캐시_접두사는_글자까지_같다(self):
        # 이게 깨지면 캐시 적중률이 0이 되고, 그 손해는 화면에 안 보인다
        before = cacheable_prefix(FakeOffering(), 5, PAGES)

        build_prompt(FakeOffering(), "이거 왜?", 5, PAGES, anchor=ANCHOR)

        self.assertEqual(cacheable_prefix(FakeOffering(), 5, PAGES), before)
        self.assertNotIn("우선순위 큐는 (키, 원소)", before)
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service && python manage.py test qna.tests.test_anchor_prompt -v 2`
Expected: FAIL — `prompt_layers() got an unexpected keyword argument 'anchor'`

- [ ] **Step 3: 구현한다**

`qna/services/answer.py` — `_week_layer` 아래에 추가:

```python
def _anchor_layer(anchor):
    """학생이 슬라이드에서 가리킨 자리. 없으면 빈 문자열.

    **캐시 접두사에 넣지 않는다.** week 층에 넣으면 질문마다 접두사가 달라져
    프롬프트 캐시가 통째로 죽는다. 질문 층 앞에 따로 두면 비용 증가가 앵커
    텍스트 400자뿐이다.

    지시대명사를 어디에 연결할지 명시하는 문장이 핵심이다. 텍스트만 던지면
    모델은 그것이 인용인지 질문의 일부인지 모른다.
    """
    text = (anchor or {}).get("text") if isinstance(anchor, dict) else None
    text = (text or "").strip()
    if not text:
        return ""
    page = (anchor or {}).get("page")
    where = f"{page}쪽" if page else "자료"
    return ("학생이 강의자료의 다음 부분을 가리키며 물었습니다. 질문의 '이거', "
            "'여기', '이 부분'은 모두 아래를 뜻합니다.\n\n"
            f"=== 가리킨 곳 ({where}) ===\n{text}\n=== 끝 ===\n\n")
```

`prompt_layers`를 바꾼다:

```python
def prompt_layers(class_offering, question_text, week, pages=None, history=None,
                  anchor=None):
    """[(계층 이름, 텍스트)] — 변경 주기가 느린 것부터."""
    return [
        ("global", _GLOBAL_LAYER),
        ("class", _class_layer(class_offering)),
        ("week", _week_layer(week, pages)),
        ("anchor", _anchor_layer(anchor)),
        ("history", _history_block(history)),
        ("question", f"질문: {question_text}"),
    ]
```

`build_prompt`:

```python
def build_prompt(class_offering, question_text, week, pages=None, history=None,
                 anchor=None):
    return "".join(text for _, text in
                   prompt_layers(class_offering, question_text, week, pages, history,
                                 anchor))
```

`_ask_once`와 `generate_answer`에 `anchor`를 통과시킨다:

```python
def _ask_once(class_offering, question_text, week, pages, history, model, anchor=None):
    """모델 한 번 호출해 초안을 만든다. 실패하면 None."""
    prompt = build_prompt(class_offering, question_text, week, pages, history, anchor)
```

`generate_answer` 시그니처에 `anchor=None`을 더하고, `cascade` 호출의 람다를 바꾼다:

```python
    draft, used = cascade(
        models,
        lambda model: _ask_once(class_offering, question_text, week, pages,
                                history, model, anchor),
        verify_pages if verify_pages is not None else pages,
    )
```

`qna/views.py:77-78`:

```python
        draft = generate_answer(offering, question.content, question.week, pages,
                                history, verify_pages=verify_pages,
                                anchor=question.anchor)
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service && python manage.py test qna -v 2`
Expected: PASS. **`test_prompt_layers.py`가 계층 규율을 지키고 있다** — 새 층이 그 테스트에 걸리면 그 테스트를 새 현실에 맞게 고치되, "캐시 대상은 global/class/week뿐"이라는 단언은 **약화시키지 않는다.**

- [ ] **Step 5: 커밋**

```bash
git add qna-service/qna/services/answer.py qna-service/qna/views.py qna-service/qna/tests/test_anchor_prompt.py
git commit -m "feat(qna) : 가리킨 자리를 캐시 접두사 밖의 층으로 싣는다"
```

---

### Task B4: 크로스위크 캐스케이드 칸

**Files:**
- Modify: `qna-service/qna/services/answer.py` (`_ask_once`, `generate_answer`)
- Modify: `qna-service/qna/views.py:70-78`
- Test: `qna-service/qna/tests/test_cross_week.py`

**Interfaces:**
- Consumes: `retrieval.search_pages` (B3), `Answer.evidence_week` (B1), `_anchor_layer` (B2)
- Produces:
  - `_cross_week_layer(hits) -> str`
  - `generate_answer(..., cross_materials=None)` — `[ClassMaterial]`. 비어 있으면 이 칸을 건너뛴다
  - 반환 dict에 `"evidence_week"` 추가

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_cross_week.py`:

```python
"""이번 주차에서 근거를 못 찾으면 다른 주차를 뒤진다.

**평소에는 돌지 않는다.** 16주 자료를 전부 캐시 접두사에 넣으면 토큰이 터지고,
주차를 골라 넣으면 캐시가 죽는다. 이미 실패한 뒤에만 도는 칸이라 평시 비용
증가가 0이다 — 이 순서가 이 설계의 전부이므로 테스트가 지킨다.
"""
from unittest.mock import patch

from django.test import SimpleTestCase

from qna.services import answer as answer_service


class FakeOffering:
    name = "자료구조"
    professor = "김교수"
    dept = "컴퓨터공학과"


class FakeMaterial:
    def __init__(self, week, pages):
        self.week = week
        self._pages = pages

    def layout_map(self):
        return self._pages

    def page_map(self):
        return self._pages


THIS_WEEK = {1: "우선순위 큐 ADT", 2: "선택정렬과 삽입정렬"}
OTHER = [FakeMaterial(3, {12: "상향식 힙생성은 O(n) 시간에 끝난다"})]


def draft(content, page=0, quote="", week=None):
    return {"content": content, "evidence_page": page, "evidence_quote": quote,
            "evidence_week": week}


class CrossWeekTests(SimpleTestCase):
    def setUp(self):
        patcher = patch.object(answer_service, "check_credentials", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)
        models = patch.object(answer_service, "cascade_models", return_value=["m"])
        models.start()
        self.addCleanup(models.stop)

    def test_이번_주차로_답이_되면_다른_주차를_안_뒤진다(self):
        # 평시 비용 증가 0이 이 설계의 전제다
        with patch.object(answer_service, "_ask_once",
                          return_value=draft("답", 1, "우선순위 큐 ADT")) as ask, \
             patch.object(answer_service, "search_pages") as search:
            result = answer_service.generate_answer(
                FakeOffering(), "큐가 뭐야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        search.assert_not_called()
        self.assertEqual(result["evidence_page"], 1)
        self.assertIsNone(result["evidence_week"])
        self.assertGreaterEqual(ask.call_count, 1)

    def test_이번_주차에서_실패하면_다른_주차를_뒤진다(self):
        drafts = [draft("모르겠습니다"), draft("O(n)입니다", 12,
                                            "상향식 힙생성은 O(n) 시간에 끝난다", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts):
            result = answer_service.generate_answer(
                FakeOffering(), "상향식 힙생성이 왜 O(n)이야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        self.assertEqual(result["evidence_week"], 3)
        self.assertEqual(result["evidence_page"], 12)
        self.assertEqual(result["source"], answer_service.SOURCE_MATERIAL)

    def test_다른_주차에서도_근거가_없으면_그_답을_안_쓴다(self):
        # 인용문이 그 페이지에서 안 찾아지면 지어낸 것이다. 웹으로 넘긴다
        drafts = [draft("모르겠습니다"), draft("아무말", 12, "자료에 없는 문장", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts):
            result = answer_service.generate_answer(
                FakeOffering(), "뭐야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        self.assertIsNone(result["evidence_page"])
        self.assertIsNone(result["evidence_week"])

    def test_이미_실패한_주차는_다시_안_넣는다(self):
        with patch.object(answer_service, "_ask_once", return_value=draft("모르겠습니다")), \
             patch.object(answer_service, "search_pages", return_value=[]) as search:
            answer_service.generate_answer(FakeOffering(), "뭐야", 5, THIS_WEEK,
                                           cross_materials=OTHER, allow_web=False)

        self.assertEqual(search.call_args.kwargs["exclude_week"], 5)

    def test_다른_주차_자료가_없으면_칸을_건너뛴다(self):
        with patch.object(answer_service, "_ask_once", return_value=draft("모르겠습니다")), \
             patch.object(answer_service, "search_pages") as search:
            answer_service.generate_answer(FakeOffering(), "뭐야", 5, THIS_WEEK,
                                           cross_materials=[], allow_web=False)

        search.assert_not_called()

    def test_크로스위크가_웹보다_먼저다(self):
        # 순서가 바뀌면 자료에 있는 답을 웹에서 가져오게 된다 — 시험은 자료에서 나온다
        drafts = [draft("모르겠습니다"), draft("O(n)입니다", 12,
                                            "상향식 힙생성은 O(n) 시간에 끝난다", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts), \
             patch.object(answer_service, "_web_answer") as web:
            answer_service.generate_answer(FakeOffering(), "힙생성", 5, THIS_WEEK,
                                           cross_materials=OTHER, allow_web=True)

        web.assert_not_called()
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service && python manage.py test qna.tests.test_cross_week -v 2`
Expected: FAIL — `generate_answer() got an unexpected keyword argument 'cross_materials'`

- [ ] **Step 3: 구현한다**

`qna/services/answer.py` 상단 import에 추가:

```python
from qna.services.retrieval import search_pages
```

`_anchor_layer` 아래에 추가:

```python
def _cross_week_layer(hits):
    """다른 주차에서 찾아온 페이지들. week 층과 달리 **캐시 대상이 아니다.**

    이 층은 이번 주차에서 실패했을 때만 만들어진다. 평소 경로에 끌어들이면
    프롬프트 캐시 접두사가 질문마다 달라져 이 설계의 전제가 무너진다.
    """
    if not hits:
        return ""
    body = "\n\n".join(f"[{hit['week']}주차 p.{hit['page']}]\n{hit['text']}"
                       for hit in hits)
    return ("이번 주차 자료에서는 근거를 찾지 못했습니다. 아래는 같은 수업의 다른 "
            "주차 자료에서 찾은 부분입니다. 여기에 근거가 있으면 그것으로 답하고 "
            "evidence_week에 그 주차 번호를, evidence_page에 그 쪽수를 적으세요. "
            "여기에도 없으면 모른다고 답하세요.\n\n"
            f"=== 다른 주차 자료 ===\n{body}\n=== 끝 ===\n\n")
```

`_ask_once`가 `evidence_week`를 읽고 크로스 층을 받도록 바꾼다:

```python
def _ask_once(class_offering, question_text, week, pages, history, model, anchor=None,
              extra=""):
    """모델 한 번 호출해 초안을 만든다. 실패하면 None.

    extra는 크로스위크 층처럼 질문 바로 앞에 한 번만 끼우는 텍스트다. 계층
    목록에 넣지 않는 이유는 이 층이 캐시 판정과 무관하고, 한 번 쓰이고 사라지기
    때문이다.
    """
    prompt = build_prompt(class_offering, question_text, week, pages, history, anchor)
    if extra:
        # 질문 바로 앞에 끼운다 — 자료 블록 뒤, 질문 앞이어야 모델이 이것을
        # 근거 후보로 읽는다.
        head, _, tail = prompt.rpartition("질문: ")
        prompt = f"{head}{extra}질문: {tail}"
    try:
        raw = _call_model(prompt, model)
    except Exception:
        logger.exception("답변 생성 실패 (%s) — 질문만 저장한다.", model)
        return None

    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        logger.warning("모델 응답이 JSON이 아니다 (%s) — 답변을 만들지 않는다.", model)
        return None
    if not isinstance(data, dict):
        return None

    content = str(data.get("answer") or "").strip()
    if not content:
        return None
    return {"content": content,
            "evidence_page": data.get("evidence_page") or 0,
            "evidence_quote": str(data.get("evidence_quote") or "").strip(),
            "evidence_week": data.get("evidence_week") or None}
```

`generate_answer`에 칸을 넣는다. `page, quote = ...` 정리 **직후**, 웹 검색 **직전**:

```python
def generate_answer(class_offering, question_text, week, pages=None, history=None,
                    verify_pages=None, allow_web=True, anchor=None,
                    cross_materials=None):
```

(기존 docstring 끝에 한 문단 추가:)

```
    자료에서 근거를 못 찾으면 **먼저 다른 주차를 뒤지고**(cross_materials), 그
    다음에 인터넷 검색으로 넘어간다. 순서가 바뀌면 자료에 있는 답을 웹에서
    가져오게 되는데, 시험은 교수 자료에서 나온다.
```

본문 — `if not pages or page not in pages: page, quote = None, ""` 다음:

```python
    evidence_week = None

    # 이번 주차에서 실패했다. 다른 주차를 뒤진다 — **여기서만** 돈다.
    if not page and cross_materials:
        hits = search_pages(cross_materials, f"{question_text}\n{_anchor_text(anchor)}",
                            k=CROSS_WEEK_PAGES, exclude_week=week)
        if hits:
            cross = _ask_once(class_offering, question_text, week, pages, history,
                              cascade_models()[-1], anchor, _cross_week_layer(hits))
            accepted = _accept_cross(cross, hits)
            if accepted:
                logger.info("다른 주차에서 근거를 찾았다: %s주차 p.%s",
                            cross["evidence_week"], cross["evidence_page"])
                return {"content": cross["content"],
                        "evidence_week": cross["evidence_week"],
                        "evidence_page": cross["evidence_page"],
                        "evidence_quote": cross["evidence_quote"],
                        "source": SOURCE_MATERIAL, "web_sources": []}
```

그리고 웹 분기와 마지막 return에 `evidence_week`를 채운다:

```python
            return {"content": web["content"], "evidence_week": None,
                    "evidence_page": None,
                    "evidence_quote": "", "source": SOURCE_WEB,
                    "web_sources": web["sources"]}

    return {"content": draft["content"], "evidence_week": evidence_week,
            "evidence_page": page, "evidence_quote": quote,
```

(마지막 return의 나머지 키는 기존 그대로 둔다.)

모듈 상단 상수와 헬퍼 둘을 추가한다:

```python
# 다른 주차에서 실어 오는 페이지 수. 이 칸은 이미 실패한 뒤의 재시도라 지연이
# 사용자 대기 시간에 그대로 더해진다 — 넓게 긁을수록 느려진다. 3에서 시작해
# 실측으로 조정한다.
CROSS_WEEK_PAGES = 3


def _anchor_text(anchor):
    """검색어에 보탤 앵커 텍스트. 가리킨 자리가 곧 무엇을 찾는지의 단서다."""
    if not isinstance(anchor, dict):
        return ""
    return (anchor.get("text") or "").strip()


def _accept_cross(draft, hits):
    """다른 주차 답을 그대로 내보내도 되는가.

    이번 주차 판정(_accept)과 규칙이 다르다. 저기서는 "근거를 주장하지 않았으면
    통과"지만, 여기서는 **근거가 없으면 실패다** — 이 칸에 온 이유가 근거를 찾기
    위해서인데 근거 없는 답을 받으면 웹 검색으로 갈 기회를 날린 것이 된다.
    """
    if not draft:
        return False
    quote = (draft.get("evidence_quote") or "").strip()
    week, page = draft.get("evidence_week"), draft.get("evidence_page")
    if not quote or not week or not page:
        return False
    for hit in hits:
        if hit["week"] == week and hit["page"] == page:
            return bool(locate_evidence(hit["text"], quote))
    # 실어 보내지 않은 페이지를 가리켰다 — 지어낸 것이다.
    return False
```

`qna/views.py` — 다른 주차 자료를 넘긴다:

```python
        material = ClassMaterial.material_for(request.user, offering, question.week)
        pages = material.layout_map() if material else None
        verify_pages = material.page_map() if material else None
        # 이번 주차에서 실패했을 때만 쓰인다. 목록을 넘기는 비용은 쿼리 하나다.
        cross_materials = list(
            ClassMaterial.objects.filter(owner=request.user, class_offering=offering)
            .exclude(week=question.week))

        draft = generate_answer(offering, question.content, question.week, pages,
                                history, verify_pages=verify_pages,
                                anchor=question.anchor,
                                cross_materials=cross_materials)
        if draft:
            Answer.objects.create(
                question=question,
                content=draft["content"],
                evidence_week=draft["evidence_week"],
                evidence_page=draft["evidence_page"],
                evidence_quote=draft["evidence_quote"],
                source=draft["source"],
                web_sources=draft["web_sources"],
            )
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service && python manage.py test qna -v 2`
Expected: PASS. **`generate_answer`의 반환 dict에 키가 하나 늘었으므로 기존 호출부·테스트가 깨질 수 있다.** 깨진 곳은 새 키를 반영해 고치되 단언을 약화시키지 않는다.

- [ ] **Step 5: 커밋**

```bash
git add qna-service/qna/services/answer.py qna-service/qna/views.py qna-service/qna/tests/test_cross_week.py
git commit -m "feat(qna) : 이번 주차에서 실패했을 때만 다른 주차를 뒤진다"
```

---

### Task A5: 메모지

**Files:**
- Create: `qna-service/frontend/src/pages/MemoCard.jsx`
- Test: `qna-service/frontend/src/pages/MemoCard.test.jsx`
- Modify: `qna-service/frontend/src/pages/canvas.css`

**Interfaces:**
- Consumes: 없음 (표시 전용 — 서버와의 대화는 `CanvasPage`가 한다)
- Produces: `<MemoCard memo onSubmit onCancel onShowSource />`
  - `memo = {id, at:{u,v}, content, status, answer, evidence, source, sources, error}`
  - `status`: `"editing" | "sending" | "answered" | "failed"`
  - `onSubmit(text)` / `onCancel()` / `onShowSource(evidence)`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/MemoCard.test.jsx`:

```jsx
/** 메모 한 장의 네 가지 상태.
 *
 * 빈 화면은 상태가 아니다. 보내는 중인지, 답이 온 건지, 실패한 건지가 각각
 * 눈에 다르게 보여야 한다 — 안 그러면 학생이 같은 질문을 두 번 보낸다.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import MemoCard from "./MemoCard";

const MEMO = { id: "m1", at: { u: 1.1, v: 0.3 }, content: "", status: "editing" };
const ANSWERED = {
  ...MEMO, status: "answered", content: "이거 왜 이래?",
  answer: "우선순위 큐는 키와 원소 쌍을 저장하는 ADT입니다.",
  evidence: { week: 5, page: 3, quote: "우선순위 큐는 (키, 원소) 쌍" },
  source: "material", sources: [],
};

describe("MemoCard — 쓰는 중", () => {
  it("바로 쓸 수 있게 열린다", () => {
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("textbox")).toBeInTheDocument();
  });

  it("비어 있으면 보낼 수 없다", () => {
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("button", { name: "묻기" })).toBeDisabled();
  });

  it("쓰고 누르면 보낸다", () => {
    const onSubmit = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={onSubmit} onCancel={vi.fn()} />);

    fireEvent.change(screen.getByRole("textbox"), { target: { value: "이거 왜 이래?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(onSubmit).toHaveBeenCalledWith("이거 왜 이래?");
  });

  it("Esc를 누르면 없던 일이 된다", () => {
    // 클릭이 곧 생성이라 실수로 꽂히는 일이 잦다. 빠져나갈 길이 있어야 한다
    const onCancel = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={onCancel} />);

    fireEvent.keyDown(screen.getByRole("textbox"), { key: "Escape" });

    expect(onCancel).toHaveBeenCalled();
  });

  it("Ctrl+Enter로도 보낸다", () => {
    const onSubmit = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={onSubmit} onCancel={vi.fn()} />);

    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "왜?" } });
    fireEvent.keyDown(box, { key: "Enter", ctrlKey: true });

    expect(onSubmit).toHaveBeenCalledWith("왜?");
  });
});

describe("MemoCard — 보내는 중", () => {
  const SENDING = { ...MEMO, status: "sending", content: "이거 왜 이래?" };

  it("무슨 일이 일어나는지 말한다", () => {
    render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByText(/자료를 찾는 중/)).toBeInTheDocument();
  });

  it("답이 올 자리를 미리 잡아둔다", () => {
    // 자리를 안 잡으면 답이 도착할 때 메모가 튀어 옆 메모까지 밀린다
    const { container } = render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(container.querySelector(".memo-answer-slot")).toBeInTheDocument();
  });

  it("도착을 스크린리더에 알린다", () => {
    const { container } = render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(container.querySelector("[aria-live='polite']")).toBeInTheDocument();
  });
});

describe("MemoCard — 답이 왔을 때", () => {
  it("질문과 답을 함께 보여준다", () => {
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByText("이거 왜 이래?")).toBeInTheDocument();
    expect(screen.getByText(/키와 원소 쌍을 저장하는 ADT/)).toBeInTheDocument();
  });

  it("어느 주차 몇 쪽에서 왔는지 밝힌다", () => {
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("button", { name: /5주차 3쪽/ })).toBeInTheDocument();
  });

  it("출처를 누르면 그 슬라이드로 데려간다", () => {
    const onShowSource = vi.fn();
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()}
                     onShowSource={onShowSource} />);

    fireEvent.click(screen.getByRole("button", { name: /5주차 3쪽/ }));

    expect(onShowSource).toHaveBeenCalledWith(ANSWERED.evidence);
  });

  it("인터넷 검색으로 답한 것은 그렇다고 밝힌다", () => {
    // 시험은 교수 자료에서 나온다. 둘이 같아 보이면 학생이 자료에 없는 정의를
    // 자료에 있는 것으로 알고 외운다
    render(<MemoCard onSubmit={vi.fn()} onCancel={vi.fn()}
                     memo={{ ...ANSWERED, source: "web", evidence: null,
                             sources: [{ title: "wikipedia.org", uri: "https://e.test" }] }} />);

    expect(screen.getByText("인터넷 검색")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "wikipedia.org" })).toBeInTheDocument();
  });
});

describe("MemoCard — 실패했을 때", () => {
  it("무엇이 잘못됐는지 말하고 다시 할 길을 준다", () => {
    // 빈 메모로 남으면 학생은 자기가 안 보낸 줄 안다
    render(<MemoCard onSubmit={vi.fn()} onCancel={vi.fn()}
                     memo={{ ...MEMO, status: "failed", content: "왜?",
                             error: "서버에 연결할 수 없어요." }} />);

    expect(screen.getByText("서버에 연결할 수 없어요.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "다시 묻기" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/MemoCard.test.jsx`
Expected: FAIL — `Failed to resolve import "./MemoCard"`

- [ ] **Step 3: 구현한다**

`qna-service/frontend/src/pages/MemoCard.jsx`:

```jsx
/** 캔버스에 꽂힌 메모 한 장.
 *
 * 상태가 넷이고 넷이 눈에 다르게 보여야 한다. 빈 화면은 상태가 아니다 —
 * 보내는 중인지 실패한 건지 구별이 안 되면 학생이 같은 질문을 두 번 보낸다.
 *
 * 서버와의 대화는 CanvasPage가 한다. 여기는 받은 것을 그릴 뿐이다.
 */
import { useEffect, useRef, useState } from "react";

import AnswerSources from "./AnswerSources";

export default function MemoCard({ memo, onSubmit, onCancel, onShowSource }) {
  const [text, setText] = useState(memo.content || "");
  const boxRef = useRef(null);
  const editing = memo.status === "editing" || memo.status === "failed";

  // 꽂자마자 쓸 수 있어야 한다. 한 번 더 눌러야 하면 조작이 두 단계가 된다.
  useEffect(() => {
    if (memo.status === "editing") boxRef.current?.focus();
  }, [memo.status]);

  function send() {
    const trimmed = text.trim();
    if (trimmed) onSubmit(trimmed);
  }

  function handleKeyDown(event) {
    if (event.key === "Escape") {
      onCancel();
    } else if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="memo">
      {editing ? (
        <>
          {memo.status === "failed" && <p className="error memo-error">{memo.error}</p>}
          <textarea
            ref={boxRef}
            className="memo-input"
            value={text}
            maxLength={2000}
            placeholder="가리킨 곳에 대해 물어보세요"
            aria-label="가리킨 곳에 대한 질문"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={handleKeyDown}
          />
          <div className="memo-actions">
            <button type="button" className="link" onClick={onCancel}>지우기</button>
            <button type="button" className="btn btn-primary btn-sm"
                    disabled={!text.trim()} onClick={send}>
              {memo.status === "failed" ? "다시 묻기" : "묻기"}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="memo-q">{memo.content}</p>
          {/* 답이 올 자리를 미리 잡아둔다. 안 잡으면 도착할 때 메모가 튀어
              옆 메모까지 밀리고, 눈이 방금 읽던 줄을 잃는다. */}
          <div className="memo-answer-slot" aria-live="polite">
            {memo.status === "sending" ? (
              <p className="muted memo-waiting">자료를 찾는 중…</p>
            ) : (
              <div className="answer">{memo.answer}</div>
            )}
          </div>
          {memo.evidence?.page && (
            <button type="button" className="memo-source"
                    onClick={() => onShowSource?.(memo.evidence)}>
              근거 · {memo.evidence.week}주차 {memo.evidence.page}쪽
            </button>
          )}
          <AnswerSources source={memo.source} sources={memo.sources} />
        </>
      )}
    </div>
  );
}
```

`canvas.css` 끝에 추가:

```css
/* 메모지. 슬라이드(흰 종이)와 구별되어야 하므로 표면을 살짝 노랗게 둔다 —
   포스트잇의 은유가 조작을 설명한다. 근거 상자에 쓰던 호박색과는 다른 값이다:
   저건 "여기가 근거", 이건 "이건 내가 쓴 것". */
.memo {
  width: 260px;
  padding: 12px;
  background: #FFFDF5;
  border: 1px solid var(--line);
  border-radius: 8px;
  box-shadow: 0 2px 12px rgba(10, 10, 10, 0.10);
  font-size: 14px;
  /* 캔버스는 user-select:none인데 답변은 읽고 복사해야 한다. */
  user-select: text;
}

.memo-input { min-height: 64px; font-size: 14px; }
.memo-error { margin: 0 0 8px; }
.memo-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

/* 한국어 산문. keep-all이 없으면 긴 질문이 음절 단위로 쪼개진다. */
.memo-q, .memo .answer, .memo-waiting {
  word-break: keep-all;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.memo-q { margin: 0 0 8px; font-weight: 500; }

/* 답이 올 자리. 최소 높이를 미리 주어 도착할 때 카드가 안 튄다. */
.memo-answer-slot { min-height: 72px; }
.memo-waiting { margin: 0; padding: 8px 0; }

.memo-source {
  font: inherit;
  font-size: 12px;
  margin-top: 8px;
  padding: 4px 8px;
  color: var(--ink-2);
  background: none;
  border: 1px solid var(--line);
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
}
.memo-source:hover { background: var(--hover); color: var(--primary-hover); }
.memo-source:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
```

- [ ] **Step 4: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/MemoCard.test.jsx`
Expected: PASS — 13 tests

- [ ] **Step 5: 커밋**

```bash
git add qna-service/frontend/src/pages/MemoCard.jsx qna-service/frontend/src/pages/MemoCard.test.jsx qna-service/frontend/src/pages/canvas.css
git commit -m "feat(qna-frontend) : 메모지의 네 가지 상태를 그린다"
```

---

### Task A6: 캔버스 조립과 라우트

**Files:**
- Create: `qna-service/frontend/src/pages/BottomDock.jsx`
- Create: `qna-service/frontend/src/pages/CanvasPage.jsx`
- Test: `qna-service/frontend/src/pages/CanvasPage.test.jsx`
- Modify: `qna-service/frontend/src/App.jsx` (**다른 세션이 만지는 파일 — 라우트 한 줄과 import 한 줄만**)
- Modify: `qna-service/frontend/src/pages/canvas.css`

**Interfaces:**
- Consumes: A1~A5 전부, `api.js`, B1의 `anchor` 필드
- Produces: `/class/:id/canvas` 라우트

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/frontend/src/pages/CanvasPage.test.jsx`:

```jsx
/** 캔버스 화면 전체.
 *
 * jsdom에는 레이아웃이 없어 **핀이 화면에서 글자 위에 놓이는지는 이 층에서
 * 증명할 수 없다.** 여기서 재는 것은 배선이다 — 클릭이 메모를 만드는가,
 * 전송이 앵커를 싣는가, 답이 화면에 오는가.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import CanvasPage from "./CanvasPage";
import { api } from "../api";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal()),
  api: vi.fn(),
}));

vi.mock("./SlideBoard", () => ({
  default: ({ onReady }) => {
    // 실제 pdf.js 대신 앵커 추출이 쓸 데이터만 흘려준다
    const items = [{ str: "우선순위 큐 ADT", transform: [12, 0, 0, 12, 40, 112], width: 120 }];
    setTimeout(() => onReady({
      items,
      viewport: { transform: [1, 0, 0, 1, 0, 0], scale: 1, width: 800, height: 600 },
    }), 0);
    return <div data-testid="slide" style={{ width: 800, height: 600 }} />;
  },
}));

const MATERIAL = { week: 5, filename: "5주차.pdf", page_count: 3, has_file: true,
                   file_url: "/api/f", pages: { 1: "a", 2: "b", 3: "c" } };

const CREATED = {
  id: 7, week: 5, content: "이거 왜 이래?", answer: "ADT입니다.",
  evidence: { week: 5, page: 3, quote: "우선순위 큐는", spans: [] },
  source: "material", sources: [],
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/class/9/canvas"]}>
      <Routes><Route path="/class/:id/canvas" element={<CanvasPage />} /></Routes>
    </MemoryRouter>,
  );
}

describe("CanvasPage", () => {
  beforeEach(() => {
    api.mockReset();
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (path.includes("/semester/")) return Promise.resolve({ week: 5 });
      if (path.includes("/mine")) return Promise.resolve([{ id: 9, name: "자료구조" }]);
      if (path.includes("/questions")) return Promise.resolve(CREATED);
      return Promise.resolve(null);
    });
  });

  it("슬라이드를 클릭하면 메모가 생긴다", async () => {
    renderPage();
    await screen.findByTestId("slide");

    await userEvent.click(screen.getByTestId("slide"));

    expect(await screen.findByRole("textbox")).toBeInTheDocument();
  });

  it("아무것도 안 쓰고 나가면 메모가 안 남는다", async () => {
    // 클릭이 곧 생성이라 실수로 꽂히는 일이 잦다. 쓰레기가 쌓이면 안 된다
    renderPage();
    await screen.findByTestId("slide");
    await userEvent.click(screen.getByTestId("slide"));
    await screen.findByRole("textbox");

    await userEvent.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByRole("textbox")).not.toBeInTheDocument());
  });

  it("보내면 가리킨 자리를 함께 싣는다", async () => {
    // 이게 이 화면의 존재 이유다. 앵커가 안 실리면 그냥 리스킨이다
    renderPage();
    await screen.findByTestId("slide");
    await userEvent.click(screen.getByTestId("slide"));

    await userEvent.type(await screen.findByRole("textbox"), "이거 왜 이래?");
    await userEvent.click(screen.getByRole("button", { name: "묻기" }));

    await waitFor(() => {
      const post = api.mock.calls.find(([method]) => method === "POST");
      expect(post[2].anchor).toMatchObject({ week: 5, page: 1 });
      expect(post[2].anchor.text).toContain("우선순위 큐");
      expect(post[2].anchor.u).toBeGreaterThanOrEqual(0);
      expect(post[2].anchor.u).toBeLessThanOrEqual(1);
    });
  });

  it("답이 오면 메모에 붙는다", async () => {
    renderPage();
    await screen.findByTestId("slide");
    await userEvent.click(screen.getByTestId("slide"));
    await userEvent.type(await screen.findByRole("textbox"), "이거 왜 이래?");
    await userEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByText("ADT입니다.")).toBeInTheDocument();
  });

  it("보내는 동안 무슨 일인지 말한다", async () => {
    let settle;
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (method === "POST") return new Promise((resolve) => { settle = resolve; });
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();
    await screen.findByTestId("slide");
    await userEvent.click(screen.getByTestId("slide"));
    await userEvent.type(await screen.findByRole("textbox"), "왜?");
    await userEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByText(/자료를 찾는 중/)).toBeInTheDocument();
    settle(CREATED);
  });

  it("실패하면 다시 물을 수 있다", async () => {
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (method === "POST") return Promise.reject(new Error("down"));
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();
    await screen.findByTestId("slide");
    await userEvent.click(screen.getByTestId("slide"));
    await userEvent.type(await screen.findByRole("textbox"), "왜?");
    await userEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByRole("button", { name: "다시 묻기" })).toBeInTheDocument();
  });

  it("자료가 없으면 무엇을 하면 되는지 가르쳐준다", async () => {
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.reject(new Error("none"));
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();

    expect(await screen.findByText(/강의자료를 올리면/)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/CanvasPage.test.jsx`
Expected: FAIL — `Failed to resolve import "./CanvasPage"`

- [ ] **Step 3: `BottomDock`을 만든다**

`qna-service/frontend/src/pages/BottomDock.jsx`:

```jsx
/** 하단 독 — 어느 주차 자료가 이 수업에 있고 지금 무엇을 보고 있는지.
 *
 * transform **밖**에 있다. 안에 두면 줌할 때 UI가 함께 커져서, 슬라이드를 키워
 * 보려던 조작이 버튼까지 키운다.
 *
 * 크로스위크가 도는 동안 뒤진 주차를 켠다 — 에이전트가 일하는 것이 눈에 보여야
 * "다른 주차까지 찾아봤다"가 학생에게 전달된다.
 */
export default function BottomDock({
  weeks, week, onWeekChange, pageCount, page, onPageChange, searching, uploading, onUpload,
}) {
  return (
    <div className="dock">
      <span className="overline">수업자료</span>

      <div className="dock-weeks" role="group" aria-label="주차 고르기">
        {weeks.map((number) => (
          <button
            key={number}
            type="button"
            className={`dock-week${number === week ? " is-current" : ""}`
                       + (searching.includes(number) ? " is-searching" : "")}
            aria-pressed={number === week}
            onClick={() => onWeekChange(number)}
          >
            {number}주차
          </button>
        ))}
        {weeks.length === 0 && <span className="caption">아직 올린 자료가 없어요</span>}
      </div>

      {pageCount > 0 && (
        <div className="dock-pager">
          <button type="button" className="btn btn-sm" aria-label="이전 쪽"
                  disabled={page <= 1} onClick={() => onPageChange(page - 1)}>‹</button>
          <span className="caption">{page} / {pageCount}</span>
          <button type="button" className="btn btn-sm" aria-label="다음 쪽"
                  disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>›</button>
        </div>
      )}

      <label className="btn btn-sm dock-upload" htmlFor="dock-file">
        {uploading ? "읽는 중…" : "자료 올리기"}
      </label>
      <input id="dock-file" type="file" accept="application/pdf"
             className="dock-file" onChange={onUpload} disabled={uploading} />
    </div>
  );
}
```

`canvas.css` 끝에 추가:

```css
.dock {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 64px;
  padding: 0 16px;
  background: var(--surface);
  border-top: 1px solid var(--line);
  overflow-x: auto;
}
.dock-weeks { display: flex; gap: 6px; }

.dock-week {
  font: inherit;
  font-size: 12px;
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: 9999px;
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  white-space: nowrap;
}
.dock-week:hover { background: var(--hover); }
.dock-week:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
/* 지금 보고 있는 주차. 색만으로 구별하지 않는다 — 테두리도 함께 진해진다. */
.dock-week.is-current {
  border-color: var(--primary);
  color: var(--primary-hover);
  font-weight: 600;
}
/* 크로스위크가 이 주차를 뒤지는 중. 테두리를 호박색으로 바꾼다 —
   "근거를 찾는 중"이라는 뜻이라 근거 색을 쓴다. 깜빡이지 않는다. */
.dock-week.is-searching { border-color: var(--evidence-line); color: var(--evidence-ink); }

.dock-pager { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.dock-upload { margin: 0; cursor: pointer; }
.dock-file {
  position: absolute;
  width: 1px; height: 1px;
  padding: 0; margin: -1px;
  overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0;
}
```

- [ ] **Step 4: `CanvasPage`를 만든다**

`qna-service/frontend/src/pages/CanvasPage.jsx`:

```jsx
/** 캔버스 작업공간 — 슬라이드 위의 한 지점을 가리키며 묻는다.
 *
 * 기존 /class/:id를 대체하지 않고 옆에 선다(스펙 결정 4). 캔버스가 서면 그때
 * 갈아끼운다 — 학술제 데모 직전이라 되돌릴 길을 남긴다.
 */
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import { anchorTextFor } from "./anchorText";
import BottomDock from "./BottomDock";
import CanvasStage from "./CanvasStage";
import { screenToWorld, worldToPage } from "./canvasGeometry";
import MemoCard from "./MemoCard";
import SlideBoard from "./SlideBoard";
import { weekFromFilename } from "./materialWeek";
import "./canvas.css";

// 슬라이드가 world에서 차지하는 폭. 줌은 이 위에서 논다.
const SLIDE_WIDTH = 900;
// 메모는 슬라이드 오른쪽에 뜬다. 핀 위에 겹치면 가리킨 것을 메모가 가린다.
const MEMO_OFFSET_U = 0.06;

let memoSeq = 0;
const nextMemoId = () => `memo-${(memoSeq += 1)}`;

export default function CanvasPage() {
  const { id } = useParams();
  const [offering, setOffering] = useState(null);
  const [week, setWeek] = useState(1);
  const [weeks, setWeeks] = useState([]);
  const [material, setMaterial] = useState(null);
  const [page, setPage] = useState(1);
  const [view, setView] = useState({ x: 80, y: 40, zoom: 0.8 });
  const [memos, setMemos] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  // 슬라이드의 텍스트 아이템. 앵커 추출이 쓴다 — 상태로 두면 매번 다시 그린다.
  const slideRef = useRef({ items: [], viewport: null });
  const slideElRef = useRef(null);

  useEffect(() => {
    api("GET", "/classes/mine")
      .then((mine) => setOffering(mine.find((c) => String(c.id) === id) ?? null))
      .catch(() => {});
    api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    api("GET", `/classes/${id}/materials`)
      .then((rows) => setWeeks((rows ?? []).map((row) => row.week).sort((a, b) => a - b)))
      .catch(() => setWeeks([]));
  }, [id]);

  useEffect(() => {
    let ignore = false;
    setPage(1);
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    return () => { ignore = true; };
  }, [id, week]);

  /** 슬라이드 위의 화면 좌표 → 페이지 정규화 좌표. */
  function pointAt(event) {
    const box = slideElRef.current?.getBoundingClientRect();
    if (!box || !(box.width > 0)) return { u: 0.5, v: 0.5 };
    return {
      u: (event.clientX - box.left) / box.width,
      v: (event.clientY - box.top) / box.height,
    };
  }

  function addMemo(event) {
    event.preventDefault();
    const at = pointAt(event);
    const { items, viewport } = slideRef.current;
    setMemos((prev) => [
      // 쓰다 만 메모는 하나만 있으면 된다. 두 개가 열려 있으면 어느 쪽에 쓰는지 모른다.
      ...prev.filter((memo) => memo.status !== "editing"),
      {
        id: nextMemoId(),
        status: "editing",
        content: "",
        anchor: {
          week, page, u: Math.min(1, Math.max(0, at.u)), v: Math.min(1, Math.max(0, at.v)),
          text: viewport ? anchorTextFor(items, viewport, at) : "",
          at: { u: at.u + MEMO_OFFSET_U, v: at.v },
        },
      },
    ]);
  }

  /** 안 쓴 메모는 남기지 않는다 — 클릭이 곧 생성이라 쓰레기가 금방 쌓인다. */
  const dropEmpty = () =>
    setMemos((prev) => prev.filter((memo) => memo.status !== "editing"));

  const patch = (memoId, changes) =>
    setMemos((prev) => prev.map((memo) =>
      (memo.id === memoId ? { ...memo, ...changes } : memo)));

  async function ask(memo, text) {
    patch(memo.id, { status: "sending", content: text, error: "" });
    try {
      const created = await api("POST", `/classes/${id}/questions`,
                                { content: text, week, anchor: memo.anchor });
      patch(memo.id, {
        status: "answered",
        answer: created.answer,
        evidence: created.evidence,
        source: created.source,
        sources: created.sources,
      });
    } catch (err) {
      patch(memo.id, {
        status: "failed",
        error: err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.",
      });
    }
  }

  /** 근거 슬라이드로 데려간다. 칠하지 않고 가리킨다(스펙 결정 6). */
  function showSource(evidence) {
    if (evidence.week && evidence.week !== week) setWeek(evidence.week);
    setPage(evidence.page);
  }

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError("");
    setUploading(true);
    const target = weekFromFilename(file.name) ?? week;
    try {
      const form = new FormData();
      form.append("week", String(target));
      form.append("file", file);
      await api("POST", `/classes/${id}/materials`, form);
      setWeek(target);
      setMaterial(await api("GET", `/classes/${id}/materials/${target}`));
      setWeeks((prev) => (prev.includes(target) ? prev : [...prev, target].sort((a, b) => a - b)));
      setPage(1);
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "자료를 올리지 못했어요.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  const slideHeight = SLIDE_WIDTH * 0.75;

  return (
    <>
      <Nav />
      <div className="canvas-page">
        <div className="canvas-head">
          <Link to="/" className="caption">← 내 수업</Link>
          <span className="canvas-title">{offering?.name ?? "수업"}</span>
          <Link to={`/class/${id}`} className="caption">목록으로 보기</Link>
        </div>
        {error && <p className="error canvas-error">{error}</p>}

        <CanvasStage view={view} onViewChange={setView} onBackgroundPointerDown={dropEmpty}>
          {material?.has_file ? (
            <div
              ref={slideElRef}
              className="canvas-slide"
              style={{ width: SLIDE_WIDTH }}
              onClick={addMemo}
              onContextMenu={addMemo}
            >
              <SlideBoard
                fileUrl={material.file_url}
                page={page}
                width={SLIDE_WIDTH}
                onReady={(ready) => { slideRef.current = ready; }}
                onError={() => setError("자료를 불러오지 못했어요.")}
              />
            </div>
          ) : (
            <div className="canvas-empty card card-pad" style={{ width: 420 }}>
              <p>{week}주차 강의자료를 올리면 슬라이드 위에 바로 물어볼 수 있어요.</p>
              <p className="caption">🔒 올린 자료는 본인만 봅니다. 공유되는 것은 질문과 답변뿐입니다.</p>
            </div>
          )}

          {memos.map((memo) => (
            <div
              key={memo.id}
              className="canvas-memo"
              style={{
                left: memo.anchor.at.u * SLIDE_WIDTH,
                top: memo.anchor.at.v * slideHeight,
              }}
            >
              <MemoCard
                memo={{ ...memo, at: memo.anchor.at }}
                onSubmit={(text) => ask(memo, text)}
                onCancel={() => setMemos((prev) => prev.filter((m) => m.id !== memo.id))}
                onShowSource={showSource}
              />
            </div>
          ))}
        </CanvasStage>

        <BottomDock
          weeks={weeks}
          week={week}
          onWeekChange={setWeek}
          pageCount={material?.page_count ?? 0}
          page={page}
          onPageChange={setPage}
          searching={[]}
          uploading={uploading}
          onUpload={upload}
        />
      </div>
    </>
  );
}
```

`canvas.css` 끝에 추가:

```css
.canvas-page { display: flex; flex-direction: column; }
.canvas-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 16px;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}
.canvas-title { font-weight: 600; }
.canvas-error { padding: 0 16px; }

/* 슬라이드와 메모는 world 안에서 절대배치된다. */
.canvas-slide { position: absolute; left: 0; top: 0; cursor: crosshair; }
.canvas-memo { position: absolute; }
.canvas-empty { position: absolute; left: 0; top: 0; }
```

- [ ] **Step 5: 라우트를 잇는다**

`qna-service/frontend/src/App.jsx` — **다른 세션이 이 파일을 만지고 있다. import 한 줄과 `<Route>` 한 줄만 더한다. 다른 줄은 손대지 않는다.**

```jsx
import CanvasPage from "./pages/CanvasPage";
```

`RequireAuth`로 감싼 라우트 목록 안, `/class/:id` 바로 아래:

```jsx
          <Route path="/class/:id/canvas" element={<CanvasPage />} />
```

- [ ] **Step 6: 통과를 확인한다**

Run: `cd qna-service/frontend && npx vitest run src/pages/CanvasPage.test.jsx`
Expected: PASS — 7 tests

- [ ] **Step 7: 전체 회귀와 빌드**

```bash
cd qna-service/frontend && npm test && npm run build
```
Expected: 기존 187개 + 새 테스트(약 53개) 전부 통과, 빌드 성공

- [ ] **Step 8: 눈으로 본다**

헤드리스 크롬으로 실제 화면을 찍는다. jsdom이 증명 못 하는 것이 여기 있다.

```bash
cd qna-service/frontend && npm run build
# Django를 띄우고 /class/<id>/canvas 를 연 뒤:
"/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --force-device-scale-factor=2 --window-size=1280,900 \
  --screenshot=canvas.png --virtual-time-budget=5000 "http://localhost:8000/class/1/canvas"
```

확인할 것: 슬라이드가 종이처럼 놓이는가 · 클릭한 자리에 메모가 뜨는가 · 메모가 핀을 가리지 않는가 · 1280px과 360px에서 독이 안 잘리는가.

- [ ] **Step 9: 커밋**

```bash
git add qna-service/frontend/src/pages/CanvasPage.jsx qna-service/frontend/src/pages/BottomDock.jsx qna-service/frontend/src/pages/CanvasPage.test.jsx qna-service/frontend/src/pages/canvas.css qna-service/frontend/src/App.jsx
git commit -m "feat(qna-frontend) : 슬라이드 위에 질문을 꽂는 캔버스 화면"
```

---

## 완료 판정

```
[ ] npm test            → 21+6 파일 / 187+53 통과
[ ] npm run build       → 성공, 새 런타임 의존성 0
[ ] python manage.py test qna → 전부 통과
[ ] 캐시 접두사          → 앵커가 있어도 cacheable_prefix가 글자까지 동일
[ ] 크로스위크 순서      → 자료 → 크로스 → 웹. 평시 search_pages 호출 0
[ ] 앵커 왕복           → 클릭한 자리의 문장이 POST 본문에 실린다
[ ] 되돌릴 길           → /class/:id가 그대로 동작한다
[ ] 눈으로              → 헤드리스 크롬 1280px · 360px
[ ] git status          → 내가 만진 파일만 스테이징. App.jsx는 두 줄만
```

## 자기 점검 결과

계획을 스펙에 대고 다시 읽으며 찾은 것 — 이미 위에 반영돼 있다.

1. **`Answer.evidence_week`가 스펙에 없었다.** 크로스위크 답변이 "3주차 12쪽"을 가리키려면 주차를 저장할 데가 있어야 하는데 모델에 필드가 없었다. Task B1에 넣었다.
2. **`get_evidence`가 질문의 주차로만 자료를 찾고 있었다.** 근거가 다른 주차면 엉뚱한 페이지에서 구간을 찾아 조용히 빈 목록이 된다. Task B1 Step 5에서 고친다.
3. **POST 응답의 materials 컨텍스트가 한 주차만 넘기고 있었다.** 같은 이유로 크로스위크 답변의 spans가 조용히 빈다. Task B1 Step 6에서 고친다.
4. **`_accept`를 크로스위크에 그대로 쓰면 안 된다.** 저기는 "근거를 주장하지 않았으면 통과"인데, 크로스 칸은 근거를 찾으러 온 자리라 근거 없는 답을 받으면 웹으로 갈 기회를 날린다. `_accept_cross`를 따로 뒀다.
5. **`MAX_ANCHOR`가 프론트·백엔드 두 곳에 있다.** 어긋나면 정상적으로 찍은 자리가 400으로 튕긴다. 양쪽 주석에 서로를 적어뒀다.
