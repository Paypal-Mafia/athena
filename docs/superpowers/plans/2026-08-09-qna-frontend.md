# 수업별 Q&A 챗봇 — 프론트엔드·서빙·배포 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 완성된 백엔드(61 tests) 위에 React 4개 화면을 올리고, Django가 빌드를 서빙하게 배선한 뒤, Railway에 서비스 ②로 배포한다.

**Architecture:** `qna-service/frontend/`에 Vite+React SPA를 만든다. 화면은 4개(로그인/수업등록/내수업/수업Q&A), 상태 라이브러리 없이 AuthContext 하나와 fetch 래퍼(`api.js`) 하나로 백엔드 계약(CSRF 헤더·두 가지 응답 형태·trailing slash 없음)을 캡슐화한다. 프로덕션은 Vite 빌드를 `collectstatic`으로 삼켜 WhiteNoise가 서빙하고(단일 오리진 — CORS 없음), 루트 `Dockerfile.qna` 멀티스테이지로 Railway 서비스 ②에 올린다.

**Tech Stack:** Vite 5 / React 18 (JSX, TypeScript 없음) / react-router-dom 6 / vitest 2 + Testing Library / WhiteNoise / Docker multistage / Railway

**설계 문서:** [2026-08-08-qna-django-design.md](../specs/2026-08-08-qna-django-design.md) §8(화면)·§9(에러·빈 상태)
**백엔드 인계:** [2026-08-08-qna-backend.md](2026-08-08-qna-backend.md) 하단 "최종 리뷰 인계" — 이 계획의 계약은 전부 거기서 온다

**결정 사항 (근거 포함, 재논의 불필요):**
- **디자인은 genesis-DESIGN.md 시스템** — 2026-08-09 사용자가 목업으로 확인 후 확정. 이슈 #2 §9의 미니멀 원칙(카드·라운드 금지)을 **대체**한다. 이슈와 어긋나는 결정이므로 PR 리뷰 시 팀 공유 필요
- **TypeScript를 쓰지 않는다** — 백업 프로젝트의 시간 제약. API 형태는 아래 계약 표로 고정돼 있어 타입 안전의 이득이 작다
- **UI 라이브러리를 쓰지 않는다** — Genesis 토큰을 전역 CSS 한 파일로 직접 구현하는 편이 라이브러리 기본값과 싸우는 것보다 빠르다
- **Dockerfile은 처음부터 레포 루트 `Dockerfile.qna`** — 설계 §13 열린 질문 1(`dockerfilePath`가 하위 디렉토리를 지원하는가)을 시험하지 않고 문서가 보증하는 형태로 직행한다. 열린 질문 1은 이로써 소멸
- **`/api/auth/me`를 백엔드에 추가한다** — 새로고침 후 세션 확인 수단이 없다(백엔드 계획의 누락). Task 2에서 뷰 1개+테스트 2개로 해결

---

## Global Constraints

- 작업 디렉토리는 `qna-service/frontend/` (npm 명령)와 `qna-service/` (pytest·manage.py). **`arnav-server-starter/` 아래 파일 생성·수정·삭제 금지.**
- **백엔드 파일 수정은 두 태스크에서만**: Task 2(`accounts/views.py`, `accounts/urls.py`, `accounts/tests/test_auth_api.py`) / Task 6(`config/settings.py`, `config/urls.py`, `config/test_spa.py`, `README.md`). 그 외 태스크는 백엔드에 손대지 않는다.
- Node 24 / npm 11 / Python 3.11 / Docker 29 사용 가능. 로컬 백엔드 서버는 `.env`(`DJANGO_DEBUG=True`)가 있어야 http에서 세션 쿠키가 동작한다 (`.env.example` 복사).
- 프론트 테스트는 실 네트워크·실 백엔드에 닿지 않는다 — `fetch` 또는 `../api` 모듈을 모킹한다.
- 커밋 메시지는 `feat(qna) : 한국어 제목` (콜론 앞 공백), 트레일러:
  ```
  Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
  ```

### API 계약 (백엔드 인계 — 전 태스크 공통)

| 항목 | 값 |
|---|---|
| 목록 응답 **bare array** | `GET /api/classes/search?q=` · `/api/classes/mine` · `/api/classes/{id}/related-offerings` |
| 목록 응답 **페이지네이션 객체** `{count,next,previous,results}` | `GET /api/classes/{id}/questions` · `/api/classes/{id}/related-questions?week=&page=` |
| CSRF | 로그인 응답이 `csrftoken` 쿠키를 굽는다. **GET 외 모든 요청에 쿠키 값을 `X-CSRFToken` 헤더로** 보낸다 |
| URL | **trailing slash 없음** — `/api/classes/mine/`은 404다 |
| 질문 | `content` ≤ 2000자 (400), `week` 1~16 (400) |
| 미로그인 | DRF가 **403** `{"detail": "자격 인증 데이터가 제공되지 않았습니다."}` 반환 → `/login`으로 보낸다 |
| 미수강 | 403 `{"detail": "수강 중인 수업만 볼 수 있습니다."}` |
| 답변 없음 | 질문 객체의 `answer`가 `null` → **"답변 준비 중"** 표시 |
| 오프링 객체 | `{id, year, semester, course_code, section, dept, name, professor, schedule, room}` |
| 질문 객체 | `{id, week, content, author_name, created_at, answer}` |
| 주차 기본값 | `GET /api/semester/current` → `{year, semester, week}` |

### 디자인 지침 (genesis-DESIGN.md — 전 화면 공통, 리뷰 게이트 항목)

2026-08-09 사용자 승인 목업(아티팩트) 기준. 이슈 §9를 대체한다.

- 색: Primary `#6366F1`(hover `#4F46E5`) — **인터랙티브 요소에만**, 화면·섹션당 필 버튼 1개. 텍스트 `#0A0A0A`/`#6B6B6B`/`#9C9C9C`, 보더 `#E8E8EC`, 배경 `#FAFAFA`, 서피스 `#FFFFFF`. 시맨틱: Success `#10B981`계열(답변 완료 칩), Warning `#F59E0B`계열(답변 준비 중 칩·배너), Error `#EF4444`(검증·에러)
- 라디우스 위계 고정: **카드 12px / 버튼·입력 6px / 칩·아바타 9999px(pill) / 답변 패널 8px** — 값을 섞지 않는다
- 그림자는 hover/focus에만: 버튼 hover `translateY(-1px)`(+프라이머리는 인디고 글로우), 입력 focus는 인디고 보더 + `0 0 0 3px rgba(99,102,241,.12)` 링. 정적 요소 그림자 금지
- 폰트: General Sans(헤딩, letter-spacing −0.03em) + DM Sans(본문) 웹폰트 로드, 한글은 Pretendard/맑은 고딕 폴백. 한 화면에 폰트 웨이트 2개까지
- 순수 `#000`/`#fff` 텍스트 금지 (버튼 위 흰 글자는 예외적으로 스펙 값)
- 답변 상태는 **칩으로 인코딩**: 답변 완료(Success)/답변 준비 중(Warning). 그라디언트·일러스트·장식 금지는 유지
- 상단에 48px 스티키 네비(로고 + 로그인 시 아바타·로그아웃)

---

## File Structure

```
qna-service/frontend/
├── index.html                  Vite 진입 HTML
├── package.json  package-lock.json
├── vite.config.js              dev 프록시(/api→8000) · prod base(/static/) · vitest 설정
└── src/
    ├── main.jsx                루트 마운트 + BrowserRouter
    ├── App.jsx                 라우트 4개 + RequireAuth 가드
    ├── api.js                  fetch 래퍼 — CSRF·에러 계약이 사는 유일한 곳
    ├── api.test.js
    ├── auth.jsx                AuthProvider/useAuth — 세션 상태의 유일한 소스
    ├── Nav.jsx                 48px 스티키 네비 — 로고 + (로그인 시) 아바타·로그아웃
    ├── styles.css              전역 스타일 — Genesis 토큰의 유일한 구현 지점
    ├── test-setup.js
    └── pages/
        ├── LoginPage.jsx       로그인/가입 토글
        ├── LoginPage.test.jsx
        ├── HomePage.jsx        내 수업 목록 (홈)
        ├── HomePage.test.jsx
        ├── EnrollPage.jsx      검색 → 등록
        ├── EnrollPage.test.jsx
        ├── QuestionList.jsx    질문 렌더링 — 현재/지난 학기 화면이 공유
        ├── ClassQnaPage.jsx    질문 목록·작성
        ├── ClassQnaPage.test.jsx
        ├── PastQuestions.jsx   지난 학기 섹션 (학기 선택 + 주차 필터)
        └── PastQuestions.test.jsx

백엔드에 추가되는 것 (해당 태스크에서만):
├── accounts/views.py·urls.py   MeView (+기존 파일 수정)         ← Task 2
├── config/settings.py·urls.py  WhiteNoise·SPA 폴백 (+수정)      ← Task 6
├── config/test_spa.py          SPA 폴백 테스트                   ← Task 6
├── README.md (qna-service/)    로컬 실행법                       ← Task 6
레포 루트:
├── Dockerfile.qna              멀티스테이지 (node → python)      ← Task 7
└── .dockerignore               node_modules 등 추가 (수정)       ← Task 7
```

**왜 이렇게 나누는가.** 백엔드와 대화하는 규칙(CSRF, 에러 형태, 페이지네이션)은 전부 `api.js` 한 파일에 산다 — 화면은 `api("GET", "/classes/mine")`만 안다. 세션 상태는 `auth.jsx` 하나가 소유하고 화면은 `useAuth()`로 읽는다. `QuestionList`는 현재 학기(Q&A 화면)와 지난 학기(PastQuestions)가 같은 질문 렌더링을 공유하는 지점이다.

---

## Task 1: Vite 골격 + 전역 스타일 + API 클라이언트

프론트의 모든 백엔드 계약이 들어가는 `api.js`를 TDD로 만든다. 스캐폴드·스타일은 이 태스크의 산출물이 돌아가는 데 필요하므로 함께 묶는다.

**Files:**
- Create: `qna-service/frontend/.gitignore` (node_modules가 커밋되면 레포가 50MB 불어난다 — 반드시 npm install **전에** 만들 것)
- Create: `qna-service/frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`
- Create: `qna-service/frontend/src/api.js`, `src/styles.css`, `src/test-setup.js`
- Test: `qna-service/frontend/src/api.test.js`

**Interfaces:**
- Consumes: 없음 (프론트 첫 태스크)
- Produces:
  - `api(method: string, path: string, body?: object) -> Promise<any>` — path는 `/api` 제외 (`"/auth/login"`), GET 외 요청에 `X-CSRFToken` 자동 첨부, 실패 시 `ApiError` throw
  - `ApiError` — `.status: number`, `.data: any`
  - `flattenErrors(data) -> string` — DRF 에러 본문(`{detail}` 또는 필드 사전)을 한 문장으로
  - `npm test` = vitest, `npm run dev` = :5173에서 `/api`를 :8000으로 프록시
  - `styles.css`의 클래스: `.top` `.logo` `.logo-dot` `.nav-right` `.avatar` `.page-head` `.card` `.card-pad` `.list` `.list-item` `.row` `.between` `.btn` `.btn-primary` `.btn-sm` `.btn-block` `.link` `.chip` `.chip-success` `.chip-warning` `.search` `.muted` `.caption` `.overline` `.error` `.qa-item` `.qa-meta` `.q` `.answer` `.empty`

- [ ] **Step 1: 패키지·설정 파일 작성**

`qna-service/frontend/.gitignore`:

```
node_modules/
dist/
coverage/
```

`qna-service/frontend/package.json`:

```json
{
  "name": "qna-frontend",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "test": "vitest run"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.26.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.4.8",
    "@testing-library/react": "^16.0.0",
    "@vitejs/plugin-react": "^4.3.1",
    "jsdom": "^25.0.0",
    "vite": "^5.4.0",
    "vitest": "^2.0.5"
  }
}
```

`qna-service/frontend/vite.config.js`:

```js
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  // 프로덕션 빌드는 Django WhiteNoise가 /static/ 아래서 서빙한다 (Task 6·7).
  // dev 서버까지 /static/에 묶이면 불편하므로 빌드에서만 적용.
  base: mode === "production" ? "/static/" : "/",
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.js",
    globals: true,
  },
}));
```

`qna-service/frontend/index.html`:

```html
<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>수업 Q&A</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&display=swap" rel="stylesheet" />
    <link href="https://api.fontshare.com/v2/css?f[]=general-sans@600,700&display=swap" rel="stylesheet" />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

(웹폰트는 한글 글리프가 없어 한글은 Pretendard/맑은 고딕 폴백 — 의도된 동작이다.)

`qna-service/frontend/src/test-setup.js`:

```js
import "@testing-library/jest-dom";
```

- [ ] **Step 2: 의존성 설치**

Run: `cd qna-service/frontend && npm install`
Expected: `package-lock.json` 생성. (lock 파일은 커밋한다 — Dockerfile의 `npm ci`가 요구한다.)

- [ ] **Step 3: 실패하는 테스트 작성**

`qna-service/frontend/src/api.test.js`:

```js
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, flattenErrors } from "./api";

const ok = (data) =>
  Promise.resolve(new Response(JSON.stringify(data), { status: 200 }));

describe("api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    document.cookie = "csrftoken=tok123";
  });
  afterEach(() => vi.unstubAllGlobals());

  it("경로 앞에 /api를 붙이고 trailing slash를 만들지 않는다", async () => {
    fetch.mockReturnValue(ok([]));
    await api("GET", "/classes/mine");
    expect(fetch.mock.calls[0][0]).toBe("/api/classes/mine");
  });

  it("GET 외 요청에 쿠키의 CSRF 토큰을 X-CSRFToken 헤더로 싣는다", async () => {
    fetch.mockReturnValue(ok({}));
    await api("POST", "/auth/logout");
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["X-CSRFToken"]).toBe("tok123");
  });

  it("GET에는 CSRF 헤더를 붙이지 않는다", async () => {
    fetch.mockReturnValue(ok([]));
    await api("GET", "/classes/mine");
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["X-CSRFToken"]).toBeUndefined();
  });

  it("본문이 있으면 JSON으로 직렬화하고 Content-Type을 단다", async () => {
    fetch.mockReturnValue(ok({}));
    await api("POST", "/auth/login", { student_id: "20211234", password: "pw" });
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(init.body).student_id).toBe("20211234");
  });

  it("실패 응답은 상태·본문을 담은 ApiError를 던진다", async () => {
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "수강 중인 수업만 볼 수 있습니다." }),
      { status: 403 },
    )));
    const err = await api("GET", "/classes/1/questions").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(403);
    expect(err.data.detail).toContain("수강 중인");
  });

  it("204처럼 본문 없는 응답은 null을 돌려준다", async () => {
    fetch.mockReturnValue(Promise.resolve(new Response(null, { status: 204 })));
    expect(await api("POST", "/auth/logout")).toBeNull();
  });
});

describe("flattenErrors", () => {
  it("detail 문자열을 그대로 편다", () => {
    expect(flattenErrors({ detail: "이미 등록한 수업입니다." }))
      .toBe("이미 등록한 수업입니다.");
  });

  it("필드 에러 사전을 문장으로 편다", () => {
    expect(flattenErrors({ week: ["이 값이 16보다 작거나 같은지 확인하세요."] }))
      .toContain("16보다");
  });

  it("빈 본문에는 기본 문구를 준다", () => {
    expect(flattenErrors(null)).toBe("요청이 실패했어요.");
  });
});
```

- [ ] **Step 4: 테스트가 실패하는지 확인**

Run: `cd qna-service/frontend && npm test`
Expected: FAIL — `Failed to resolve import "./api"` (파일 없음)

- [ ] **Step 5: api.js 구현**

`qna-service/frontend/src/api.js`:

```js
// 백엔드와의 계약이 사는 유일한 파일.
// - 경로는 /api 접두어 없이 받는다: api("GET", "/classes/mine")
// - trailing slash 금지 — 백엔드가 /api/classes/mine/ 을 404로 처리한다
// - GET 외 요청엔 csrftoken 쿠키를 X-CSRFToken 헤더로 되돌려준다 (Django 계약)
const API_BASE = "/api";

export class ApiError extends Error {
  constructor(status, data) {
    super(`API ${status}`);
    this.status = status;
    this.data = data;
  }
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? match[1] : null;
}

export async function api(method, path, body) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const token = csrfToken();
    if (token) headers["X-CSRFToken"] = token;
  }
  const response = await fetch(API_BASE + path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}

export function flattenErrors(data) {
  if (!data) return "요청이 실패했어요.";
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  return Object.values(data).flat().join(" ");
}
```

- [ ] **Step 6: 전역 스타일 작성**

`qna-service/frontend/src/styles.css`:

```css
/* Genesis 디자인 시스템 (genesis-DESIGN.md) — 2026-08-09 사용자 결정으로
   이슈 §9의 미니멀 원칙을 대체. 핵심 규칙:
   - 인디고(#6366F1)는 인터랙티브 요소에만, 화면·섹션당 프라이머리 버튼 1개
   - 라디우스 위계: 카드 12 / 버튼·입력 6 / 칩·아바타 pill / 답변 패널 8 — 섞지 않는다
   - 그림자는 hover/focus에만. 순수 #000/#fff 텍스트 금지 */
:root {
  --primary: #6366F1;
  --primary-hover: #4F46E5;
  --ink: #0A0A0A;
  --ink-2: #6B6B6B;
  --muted: #9C9C9C;
  --line: #E8E8EC;
  --bg: #FAFAFA;
  --surface: #FFFFFF;
  --success-bg: #D9F3E7;
  --success-ink: #067A57;
  --warning-bg: #FDEBCB;
  --warning-ink: #935E06;
  --error: #EF4444;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  font-family: "DM Sans", -apple-system, BlinkMacSystemFont, "Pretendard",
    "Malgun Gothic", "Apple SD Gothic Neo", sans-serif;
  color: var(--ink);
  background: var(--bg);
  line-height: 1.6;
  font-size: 15px;
}

main { max-width: 640px; margin: 0 auto; padding: 20px 16px 80px; }

h1 {
  font-family: "General Sans", "DM Sans", -apple-system, "Pretendard", sans-serif;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.03em;
  margin: 0 0 4px;
}

a { color: var(--primary); text-decoration: none; font-weight: 500; }
a:hover { color: var(--primary-hover); }

/* 네비게이션 */
.top {
  height: 48px;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  position: sticky;
  top: 0;
  z-index: 10;
}
.logo {
  font-family: "General Sans", "DM Sans", -apple-system, "Pretendard", sans-serif;
  font-weight: 700;
  font-size: 14px;
  letter-spacing: -0.02em;
  color: var(--ink);
}
.logo:hover { color: var(--ink); }
.logo-dot { color: var(--primary); }
.nav-right { display: flex; align-items: center; gap: 10px; }
.avatar {
  width: 26px;
  height: 26px;
  border-radius: 9999px;
  background: #EEF0FE;
  color: var(--primary-hover);
  font-size: 12px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.page-head { display: flex; justify-content: space-between; align-items: center; }

.muted { color: var(--ink-2); font-size: 13px; }
.caption { color: var(--muted); font-size: 12px; }
.overline {
  font-size: 11px;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted);
  font-weight: 600;
}
.error { color: var(--error); font-size: 13px; margin: 8px 0 0; }

/* 카드 — 12px, 정적 그림자 없음 */
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  margin-top: 16px;
  overflow: hidden;
}
.card-pad { padding: 20px; }

.list { list-style: none; margin: 0; padding: 0; }
.list-item { padding: 14px 16px; }
.list-item + .list-item { border-top: 1px solid var(--line); }
.list-item > a { display: block; color: var(--ink); font-weight: 500; }
.list-item:hover { background: var(--bg); }

.row { display: flex; gap: 8px; align-items: center; }
.between { justify-content: space-between; }

/* 입력 — 6px, focus 인디고 링 */
input, textarea, select {
  font: inherit;
  font-size: 14px;
  color: var(--ink);
  width: 100%;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
}
input::placeholder, textarea::placeholder { color: var(--muted); }
input:focus, textarea:focus, select:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.12);
}
textarea { min-height: 88px; resize: vertical; }
label { display: block; margin: 14px 0 0; font-size: 13px; font-weight: 500; }
select { width: auto; padding: 8px 12px; }

/* 버튼 — 6px, hover에서 1px 리프트 */
.btn {
  font: inherit;
  font-size: 14px;
  font-weight: 500;
  height: 38px;
  padding: 0 16px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 150ms, box-shadow 150ms, background 150ms;
}
.btn:hover { transform: translateY(-1px); }
.btn-primary { background: var(--primary); border-color: var(--primary); color: #fff; }
.btn-primary:hover {
  background: var(--primary-hover);
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.35);
}
.btn-sm { height: 32px; padding: 0 12px; font-size: 13px; }
.btn-block { width: 100%; }
.btn:disabled { opacity: 0.5; cursor: default; transform: none; box-shadow: none; }

.link {
  font: inherit;
  border: none;
  background: none;
  padding: 0;
  color: var(--ink-2);
  text-decoration: underline;
  cursor: pointer;
}

/* 칩 — pill. 상태(답변 완료/준비 중)를 칩으로 인코딩한다 */
.chip {
  display: inline-flex;
  align-items: center;
  border-radius: 9999px;
  background: #F1F1F4;
  color: #52525B;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 12px;
  white-space: nowrap;
}
.chip-success { background: var(--success-bg); color: var(--success-ink); }
.chip-warning { background: var(--warning-bg); color: var(--warning-ink); }

/* 검색 바 — 12px 라운드 */
.search {
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 2px 6px 2px 14px;
  margin-top: 16px;
}
.search input { border: none; padding: 10px 0; }
.search input:focus { box-shadow: none; }
.search:focus-within {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.12);
}

/* Q&A */
.qa-item { padding: 14px 16px; }
.qa-item + .qa-item { border-top: 1px solid var(--line); }
.qa-meta { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
.q { margin: 0; font-weight: 500; white-space: pre-wrap; }
.answer {
  margin-top: 10px;
  padding: 12px 14px;
  background: var(--bg);
  border: 1px solid var(--line);
  border-radius: 8px;
  font-size: 14px;
  white-space: pre-wrap;
}
.answer .caption { display: block; margin-bottom: 4px; }

.empty { text-align: center; padding: 28px 20px; }
.empty .title { font-weight: 500; }

@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; }
}
```

- [ ] **Step 7: 테스트가 통과하는지 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 9 passed (api 6 + flattenErrors 3)

- [ ] **Step 8: 커밋**

```bash
git add qna-service/frontend
git commit -m "feat(qna) : 프론트 골격과 API 클라이언트 — CSRF 계약 내장

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 2: 세션 확인 API(백엔드) + 인증 컨텍스트 + 로그인 화면

새로고침하면 프론트는 로그인 여부를 알 수 없다 — 백엔드에 `/api/auth/me`가 없기 때문(백엔드 계획의 누락). 뷰 1개를 추가하고, 그 위에 AuthProvider와 로그인/가입 화면을 올린다.

**Files:**
- Modify: `qna-service/accounts/views.py` (MeView 추가), `accounts/urls.py` (한 줄)
- Test(백엔드): `qna-service/accounts/tests/test_auth_api.py` (2개 추가)
- Create: `qna-service/frontend/src/auth.jsx`, `src/Nav.jsx`, `src/App.jsx`, `src/main.jsx`, `src/pages/LoginPage.jsx`
- Test(프론트): `qna-service/frontend/src/pages/LoginPage.test.jsx`

**Interfaces:**
- Consumes: `api`/`ApiError`/`flattenErrors` (Task 1), 백엔드 `_account_payload` (accounts/views.py에 이미 존재)
- Produces:
  - `GET /api/auth/me` → 200 `{student_id, name}` / 미로그인 403
  - `useAuth() -> {me, login, signup, logout}` — `me`: `undefined`(확인 중) | `null`(비로그인) | `{student_id, name}`
  - `login(studentId, password) -> Promise`, `signup(studentId, password, name) -> Promise`(가입 후 자동 로그인), `logout() -> Promise`
  - `Nav` (default export, `src/Nav.jsx`) — 모든 화면이 `<Nav />`를 상단에 렌더한다. 로그인 상태면 아바타(이름 첫 글자)+로그아웃
  - 라우트: `/login` `/`(홈) `/enroll` `/class/:id` — 뒤 3개는 `RequireAuth`로 보호 (Task 3·4의 화면이 여기 꽂힌다)

- [ ] **Step 1: 백엔드 실패 테스트 작성**

`qna-service/accounts/tests/test_auth_api.py` 끝에 추가:

```python
@pytest.mark.django_db
def test_me_returns_current_account(user):
    logged_in = APIClient()
    logged_in.force_authenticate(user=user)

    response = logged_in.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == {"student_id": "20211234", "name": "서현정"}


@pytest.mark.django_db
def test_me_requires_login(client):
    response = client.get("/api/auth/me")

    assert response.status_code in (401, 403)
```

- [ ] **Step 2: 백엔드 RED 확인**

Run: `cd qna-service && python -m pytest accounts/tests/test_auth_api.py -v`
Expected: 새 테스트 2개 FAIL (404 — 라우팅 없음), 기존 5개 PASS

- [ ] **Step 3: MeView 구현**

`qna-service/accounts/views.py` 끝에 추가:

```python
class MeView(APIView):
    """새로고침 후 프론트가 세션 유무를 확인하는 용도. 미로그인이면 DRF 기본 403."""

    def get(self, request):
        return Response(_account_payload(request.user))
```

(`permission_classes`를 지정하지 않는다 — 전역 기본 `IsAuthenticated`가 미로그인을 403으로 막는 것이 의도다.)

`qna-service/accounts/urls.py`의 urlpatterns에 추가, import도 갱신:

```python
from .views import LoginView, LogoutView, MeView, SignupView

urlpatterns = [
    path("signup", SignupView.as_view()),
    path("login", LoginView.as_view()),
    path("logout", LogoutView.as_view()),
    path("me", MeView.as_view()),
]
```

- [ ] **Step 4: 백엔드 GREEN 확인**

Run: `cd qna-service && python -m pytest accounts -v`
Expected: 12 passed (기존 10 + 신규 2)

- [ ] **Step 5: 프론트 실패 테스트 작성**

`qna-service/frontend/src/pages/LoginPage.test.jsx`:

```jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api";

const loginMock = vi.fn();
const signupMock = vi.fn();
vi.mock("../auth", () => ({
  useAuth: () => ({ login: loginMock, signup: signupMock }),
}));

import LoginPage from "./LoginPage";

const renderPage = () =>
  render(<MemoryRouter><LoginPage /></MemoryRouter>);

describe("LoginPage", () => {
  it("학번·비밀번호로 login을 호출한다", async () => {
    loginMock.mockResolvedValue({});
    renderPage();

    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20211234" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "로그인" }));

    await waitFor(() => expect(loginMock).toHaveBeenCalledWith("20211234", "pw1234"));
  });

  it("가입 모드로 바꾸면 이름 칸이 생기고 signup을 호출한다", async () => {
    signupMock.mockResolvedValue({});
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20219999" } });
    fireEvent.change(screen.getByLabelText("이름"), { target: { value: "최성재" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(signupMock).toHaveBeenCalledWith("20219999", "pw1234", "최성재"));
  });

  it("백엔드 에러 본문을 화면에 편다", async () => {
    signupMock.mockRejectedValue(
      new ApiError(400, { student_id: ["이미 가입된 학번입니다."] }));
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20211234" } });
    fireEvent.change(screen.getByLabelText("이름"), { target: { value: "서현정" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(screen.getByText(/이미 가입된 학번입니다/)).toBeInTheDocument());
  });
});
```

- [ ] **Step 6: 프론트 RED 확인**

Run: `cd qna-service/frontend && npm test`
Expected: LoginPage 테스트 FAIL — `Failed to resolve import "./LoginPage"`. Task 1의 9개는 PASS 유지.

- [ ] **Step 7: auth.jsx 구현**

`qna-service/frontend/src/auth.jsx`:

```jsx
import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // undefined = 세션 확인 중, null = 비로그인, 객체 = 로그인됨
  const [me, setMe] = useState(undefined);

  useEffect(() => {
    api("GET", "/auth/me").then(setMe).catch(() => setMe(null));
  }, []);

  const login = async (studentId, password) => {
    const user = await api("POST", "/auth/login", {
      student_id: studentId, password,
    });
    setMe(user);
    return user;
  };

  const signup = async (studentId, password, name) => {
    await api("POST", "/auth/signup", { student_id: studentId, password, name });
    return login(studentId, password); // 가입 직후 자동 로그인
  };

  const logout = async () => {
    await api("POST", "/auth/logout");
    setMe(null);
  };

  return (
    <AuthContext.Provider value={{ me, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
```

- [ ] **Step 8: Nav와 LoginPage 구현**

`qna-service/frontend/src/Nav.jsx`:

```jsx
import { Link } from "react-router-dom";
import { useAuth } from "./auth";

export default function Nav() {
  const { me, logout } = useAuth();
  return (
    <nav className="top">
      <Link to="/" className="logo">수업 Q&A<span className="logo-dot">.</span></Link>
      {me && (
        <span className="nav-right">
          <span className="avatar">{me.name ? me.name[0] : "?"}</span>
          <button type="button" className="link" onClick={logout}>로그아웃</button>
        </span>
      )}
    </nav>
  );
}
```

`qna-service/frontend/src/pages/LoginPage.jsx`:

```jsx
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, flattenErrors } from "../api";
import { useAuth } from "../auth";
import Nav from "../Nav";

export default function LoginPage() {
  const { login, signup } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [studentId, setStudentId] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    try {
      if (mode === "login") await login(studentId, password);
      else await signup(studentId, password, name);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    }
  };

  return (
    <>
      <Nav />
      <main>
        <div className="card card-pad" style={{ marginTop: 32 }}>
          <h1>{mode === "login" ? "로그인" : "가입"}</h1>
          <p className="muted">학번과 비밀번호로 시작하세요</p>

          <form onSubmit={submit}>
            <label>
              학번
              <input value={studentId} onChange={(e) => setStudentId(e.target.value)} required />
            </label>
            {mode === "signup" && (
              <label>
                이름
                <input value={name} onChange={(e) => setName(e.target.value)} required />
              </label>
            )}
            <label>
              비밀번호
              <input type="password" value={password}
                     onChange={(e) => setPassword(e.target.value)} required />
            </label>
            {error && <p className="error">{error}</p>}
            <p style={{ margin: "18px 0 0" }}>
              <button type="submit" className="btn btn-primary btn-block">
                {mode === "login" ? "로그인" : "가입"}
              </button>
            </p>
          </form>

          <p className="caption" style={{ textAlign: "center", marginTop: 12 }}>
            {mode === "login" ? "처음이면 " : "이미 계정이 있으면 "}
            <button type="button" className="link"
                    onClick={() => { setError(""); setMode(mode === "login" ? "signup" : "login"); }}>
              {mode === "login" ? "가입하기" : "로그인"}
            </button>
          </p>
        </div>
      </main>
    </>
  );
}
```

(가입 모드에서 토글 버튼 이름은 "로그인", 제출 버튼은 "가입"이라 `getByRole` 충돌이 없다. 로그인 모드에서는 토글 "가입하기" / 제출 "로그인".)

- [ ] **Step 9: App.jsx·main.jsx 구현**

`qna-service/frontend/src/App.jsx`:

```jsx
import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import ClassQnaPage from "./pages/ClassQnaPage";
import EnrollPage from "./pages/EnrollPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";

function RequireAuth({ children }) {
  const { me } = useAuth();
  if (me === undefined) return null; // 세션 확인 중 — 깜빡임 방지
  if (me === null) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<RequireAuth><HomePage /></RequireAuth>} />
        <Route path="/enroll" element={<RequireAuth><EnrollPage /></RequireAuth>} />
        <Route path="/class/:id" element={<RequireAuth><ClassQnaPage /></RequireAuth>} />
      </Routes>
    </AuthProvider>
  );
}
```

`qna-service/frontend/src/main.jsx`:

```jsx
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
);
```

App.jsx가 아직 없는 페이지 3개를 import하므로, 이 시점엔 **빈 껍데기 파일**을 함께 만든다 (Task 3·4·5가 채운다):

`qna-service/frontend/src/pages/HomePage.jsx`, `EnrollPage.jsx`, `ClassQnaPage.jsx` 각각:

```jsx
export default function HomePage() {
  return null; // Task 3에서 구현
}
```

```jsx
export default function EnrollPage() {
  return null; // Task 3에서 구현
}
```

```jsx
export default function ClassQnaPage() {
  return null; // Task 4에서 구현
}
```

- [ ] **Step 10: 프론트 GREEN 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 12 passed (Task 1의 9 + LoginPage 3)

- [ ] **Step 11: 수동 스모크 (선택이지만 권장)**

터미널 2개: `cd qna-service && python manage.py runserver` (`.env`에 `DJANGO_DEBUG=True` 필요) / `cd qna-service/frontend && npm run dev`. 브라우저 `http://localhost:5173/login` → 가입 → 홈(빈 화면)으로 이동하면 성공.

- [ ] **Step 12: 커밋**

```bash
git add qna-service/frontend qna-service/accounts
git commit -m "feat(qna) : 세션 확인 API와 로그인·가입 화면

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 3: 내 수업(홈) + 수업 등록 화면

**Files:**
- Modify: `qna-service/frontend/src/pages/HomePage.jsx` (껍데기 → 구현)
- Modify: `qna-service/frontend/src/pages/EnrollPage.jsx` (껍데기 → 구현)
- Test: `qna-service/frontend/src/pages/HomePage.test.jsx`, `EnrollPage.test.jsx`

**Interfaces:**
- Consumes: `api`/`ApiError`/`flattenErrors`, `useAuth`(me·logout), 라우트 `/enroll`·`/class/:id` (Task 2)
- Produces: 홈 리스트의 각 항목이 `/class/{id}`로 이동하며 `state: { offering }`을 실어 보낸다 — Task 4가 이 state를 읽는다

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/frontend/src/pages/HomePage.test.jsx`:

```jsx
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {},
  flattenErrors: () => "",
}));
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api } from "../api";
import HomePage from "./HomePage";

const OFFERING = {
  id: 1618, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "정보보호학과", name: "알고리즘및실습",
  professor: "Lewis Nkenyereye", schedule: "금 12:00~16:00", room: "센B208",
};

describe("HomePage", () => {
  it("등록한 수업이 없으면 안내와 등록 링크를 보여준다", async () => {
    api.mockResolvedValue([]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText(/등록한 수업이 없어요/)).toBeInTheDocument());
  });

  it("수업 목록을 /class/{id} 링크로 보여준다", async () => {
    api.mockResolvedValue([OFFERING]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("알고리즘및실습")).toBeInTheDocument());
    expect(screen.getByRole("link", { name: /알고리즘및실습/ }))
      .toHaveAttribute("href", "/class/1618");
  });
});
```

`qna-service/frontend/src/pages/EnrollPage.test.jsx`:

```jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
}));
// EnrollPage가 렌더하는 Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api } from "../api";
import EnrollPage from "./EnrollPage";

const OFFERING = {
  id: 1563, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "신동규", schedule: "화 13:00~15:00", room: "센B202",
};

const renderPage = () => render(<MemoryRouter><EnrollPage /></MemoryRouter>);

const search = async (keyword) => {
  fireEvent.change(screen.getByPlaceholderText(/과목명 또는 학수번호/),
    { target: { value: keyword } });
  fireEvent.click(screen.getByRole("button", { name: "검색" }));
};

describe("EnrollPage", () => {
  it("검색 결과가 없으면 '찾는 과목이 없어요'를 보여준다", async () => {
    api.mockResolvedValue([]);
    renderPage();

    await search("없는과목");

    await waitFor(() =>
      expect(screen.getByText("찾는 과목이 없어요.")).toBeInTheDocument());
  });

  it("검색어를 인코딩해 search API를 부르고 결과를 보여준다", async () => {
    api.mockResolvedValue([OFFERING]);
    renderPage();

    await search("알고리즘");

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET",
        `/classes/search?q=${encodeURIComponent("알고리즘")}`));
    expect(screen.getByText("알고리즘및실습")).toBeInTheDocument();
    expect(screen.getByText(/컴퓨터공학과/)).toBeInTheDocument();
  });

  it("등록 버튼이 enroll API를 부른다", async () => {
    api.mockResolvedValue([OFFERING]);
    renderPage();
    await search("알고리즘");
    await waitFor(() => screen.getByRole("button", { name: "등록" }));

    api.mockResolvedValue(OFFERING);
    fireEvent.click(screen.getByRole("button", { name: "등록" }));

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("POST", "/classes/1563/enroll"));
  });
});
```

- [ ] **Step 2: RED 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 새 테스트 5개 FAIL (껍데기가 null만 반환), 기존 12개 PASS

- [ ] **Step 3: HomePage 구현**

`qna-service/frontend/src/pages/HomePage.jsx` 전체 교체:

```jsx
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import Nav from "../Nav";

export default function HomePage() {
  const [classes, setClasses] = useState(null); // null = 불러오는 중

  useEffect(() => {
    api("GET", "/classes/mine").then(setClasses).catch(() => setClasses([]));
  }, []);

  return (
    <>
      <Nav />
      <main>
        <header className="page-head">
          <h1>내 수업</h1>
          <Link to="/enroll" className="btn btn-sm">+ 수업 등록</Link>
        </header>

        {classes === null ? null : classes.length === 0 ? (
          <div className="card card-pad empty">
            <div className="title">등록한 수업이 없어요</div>
            <p className="caption" style={{ margin: "4px 0 14px" }}>
              시간표의 수업을 검색해서 추가하세요
            </p>
            <Link to="/enroll" className="btn btn-primary btn-sm">수업 등록하러 가기</Link>
          </div>
        ) : (
          <div className="card">
            <ul className="list">
              {classes.map((offering) => (
                <li key={offering.id} className="list-item">
                  <Link to={`/class/${offering.id}`} state={{ offering }}>
                    <div className="row between">
                      <span>{offering.name}</span>
                      <span className="chip">{offering.dept}</span>
                    </div>
                    <div className="caption">
                      {offering.section}분반 · {offering.professor} · {offering.schedule}
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </main>
    </>
  );
}
```

(로그아웃·사용자 이름은 이제 Nav가 담당한다 — 홈 헤더에는 등록 버튼만.)

- [ ] **Step 4: EnrollPage 구현**

`qna-service/frontend/src/pages/EnrollPage.jsx` 전체 교체:

```jsx
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";

export default function EnrollPage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null); // null = 검색 전
  const [error, setError] = useState("");

  const search = async (event) => {
    event.preventDefault();
    setError("");
    setResults(await api("GET", `/classes/search?q=${encodeURIComponent(query)}`));
  };

  const enroll = async (offering) => {
    setError("");
    try {
      await api("POST", `/classes/${offering.id}/enroll`);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    }
  };

  return (
    <>
      <Nav />
      <main>
        <p className="muted"><Link to="/">← 내 수업</Link></p>
        <h1>수업 등록</h1>

        <form onSubmit={search} className="search">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#9C9C9C"
               strokeWidth="2.4" strokeLinecap="round" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <line x1="21" y1="21" x2="16.6" y2="16.6" />
          </svg>
          <input placeholder="과목명 또는 학수번호" value={query}
                 onChange={(e) => setQuery(e.target.value)} required />
          <button type="submit" className="btn btn-sm">검색</button>
        </form>
        {error && <p className="error">{error}</p>}

        {results !== null && (results.length === 0 ? (
          <p className="muted" style={{ marginTop: 16 }}>찾는 과목이 없어요.</p>
        ) : (
          <div className="card">
            <ul className="list">
              {results.map((offering) => (
                <li key={offering.id} className="list-item row between">
                  <div>
                    <div style={{ fontWeight: 500 }}>
                      {offering.name}{" "}
                      <span className="caption">{offering.course_code}-{offering.section}</span>
                    </div>
                    <div className="caption">
                      {offering.professor} · {offering.schedule} · {offering.room}
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <span className="chip">{offering.dept}</span>
                    </div>
                  </div>
                  <button type="button" className="btn btn-sm" onClick={() => enroll(offering)}>
                    등록
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </main>
    </>
  );
}
```

(등록은 세컨더리 버튼 — 이 화면의 유일한 프라이머리는 없다. 같은 학수번호가 여러 학과에 뜨므로 학과 칩이 구분을 짊어진다.)

- [ ] **Step 5: GREEN 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 17 passed

- [ ] **Step 6: 커밋**

```bash
git add qna-service/frontend
git commit -m "feat(qna) : 내 수업·수업 등록 화면

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 4: 수업 Q&A 화면 — 질문 목록·작성·답변 준비 중

핵심 화면. 질문 작성 → 로딩 → AI 답변 표시(또는 "답변 준비 중"), 주차 기본값은 `/api/semester/current`, 페이지네이션은 "더 보기".

**Files:**
- Create: `qna-service/frontend/src/pages/QuestionList.jsx` (공유 컴포넌트 — 별도 파일인 이유: ClassQnaPage 안에 두면 Task 5의 PastQuestions와 순환 import가 생긴다)
- Modify: `qna-service/frontend/src/pages/ClassQnaPage.jsx` (껍데기 → 구현)
- Test: `qna-service/frontend/src/pages/ClassQnaPage.test.jsx`

**Interfaces:**
- Consumes: `api`/`ApiError`/`flattenErrors`, 홈에서 넘어오는 `location.state.offering` (Task 3), 페이지네이션 객체 계약
- Produces:
  - `QuestionList({ questions })` — `pages/QuestionList.jsx`의 default export. Task 5의 PastQuestions가 재사용한다
  - "지난 학기 질문 보기" 토글 자리 — Task 5가 `<PastQuestions classId={id} />`를 꽂는다 (이 태스크에서는 토글 버튼과 자리만 만들고 임시로 null 렌더)

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/frontend/src/pages/ClassQnaPage.test.jsx`:

```jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => JSON.stringify(d),
}));
// ClassQnaPage가 렌더하는 Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api } from "../api";
import ClassQnaPage from "./ClassQnaPage";

const OFFERING = {
  id: 7, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "신동규", schedule: "화 13:00~15:00", room: "센B202",
};
const UNANSWERED = {
  id: 1, week: 2, content: "중간고사 범위가 어디까지인가요?",
  author_name: "서현정", created_at: "2026-09-10T10:00:00+09:00", answer: null,
};
const ANSWERED = {
  id: 2, week: 3, content: "퀵정렬 최악 시간복잡도가 왜 n^2인가요?",
  author_name: "최성재", created_at: "2026-09-17T10:00:00+09:00",
  answer: "피벗이 항상 최솟값/최댓값으로 뽑히면 분할이 1:n-1로 치우치기 때문입니다.",
};

function mockBackend({ questions = [UNANSWERED, ANSWERED], week = 3 } = {}) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/mine") return Promise.resolve([OFFERING]);
    if (path === "/semester/current")
      return Promise.resolve({ year: 2026, semester: "2학기", week });
    if (path === "/classes/7/questions" && method === "GET")
      return Promise.resolve({
        count: questions.length, next: null, previous: null, results: questions,
      });
    return Promise.resolve(null);
  });
}

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={["/class/7"]}>
      <Routes>
        <Route path="/class/:id" element={<ClassQnaPage />} />
      </Routes>
    </MemoryRouter>,
  );

describe("ClassQnaPage", () => {
  it("답변 없는 질문은 '답변 준비 중', 있는 질문은 답변 본문을 보여준다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("답변 준비 중")).toBeInTheDocument());
    expect(screen.getByText(/피벗이 항상/)).toBeInTheDocument();
  });

  it("주차 기본값을 학기 API에서 가져온다", async () => {
    mockBackend({ week: 5 });
    renderPage();

    await waitFor(() =>
      expect(screen.getByLabelText(/주차/)).toHaveValue("5"));
  });

  it("질문이 없으면 '첫 질문을 남겨보세요'를 보여준다", async () => {
    mockBackend({ questions: [] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/첫 질문을 남겨보세요/)).toBeInTheDocument());
  });

  it("질문을 제출하면 목록 맨 위에 새 질문이 붙는다", async () => {
    mockBackend({ questions: [] });
    renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    const created = { ...UNANSWERED, id: 9, content: "새 질문입니다" };
    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve(created)
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "새 질문입니다" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    await waitFor(() =>
      expect(screen.getByText("새 질문입니다")).toBeInTheDocument());
  });
});
```

- [ ] **Step 2: RED 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 새 4개 FAIL, 기존 17개 PASS

- [ ] **Step 3: QuestionList 구현**

`qna-service/frontend/src/pages/QuestionList.jsx`:

```jsx
export default function QuestionList({ questions }) {
  return (
    <ul className="list">
      {questions.map((question) => (
        <li key={question.id} className="qa-item">
          <div className="qa-meta">
            <span className="chip">{question.week}주차</span>
            {question.answer
              ? <span className="chip chip-success">답변 완료</span>
              : <span className="chip chip-warning">답변 준비 중</span>}
            <span className="caption">
              {question.author_name} ·{" "}
              {new Date(question.created_at).toLocaleDateString("ko-KR")}
            </span>
          </div>
          <p className="q">{question.content}</p>
          {question.answer && (
            <div className="answer">
              <span className="caption">AI 답변</span>
              {question.answer}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
```

(상태를 칩으로 인코딩 — 답변 완료(Success)/준비 중(Warning). 답변은 8px 패널.)

- [ ] **Step 4: ClassQnaPage 구현**

`qna-service/frontend/src/pages/ClassQnaPage.jsx` 전체 교체:

```jsx
import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import QuestionList from "./QuestionList";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

export default function ClassQnaPage() {
  const { id } = useParams();
  const location = useLocation();
  const [offering, setOffering] = useState(location.state?.offering ?? null);
  const [page, setPage] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [content, setContent] = useState("");
  const [week, setWeek] = useState(1);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [showPast, setShowPast] = useState(false);

  useEffect(() => {
    if (!location.state?.offering) {
      // 새로고침으로 들어오면 state가 없다 — 내 수업 목록에서 되찾는다
      api("GET", "/classes/mine").then((mine) =>
        setOffering(mine.find((c) => String(c.id) === id) ?? null));
    }
    api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    api("GET", `/classes/${id}/questions`).then((p) => {
      setPage(p);
      setQuestions(p.results);
    });
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadMore = async () => {
    const nextPage = new URL(page.next, "http://x").searchParams.get("page");
    const p = await api("GET", `/classes/${id}/questions?page=${nextPage}`);
    setPage(p);
    setQuestions((prev) => [...prev, ...p.results]);
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      const created = await api("POST", `/classes/${id}/questions`, { content, week });
      setQuestions((prev) => [created, ...prev]);
      setContent("");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <Nav />
      <main>
        <p className="muted"><Link to="/">← 내 수업</Link></p>
        <h1>{offering?.name ?? "수업"}</h1>
        {offering && (
          <p className="muted">
            {offering.section}분반 · {offering.professor} · {offering.schedule}
          </p>
        )}

        <div className="card" style={{ padding: 16 }}>
          <form onSubmit={submit}>
            <textarea placeholder="수업 중 궁금했던 것을 물어보세요" value={content}
                      maxLength={2000} onChange={(e) => setContent(e.target.value)} required />
            <div className="row between" style={{ marginTop: 10 }}>
              <label style={{ margin: 0 }}>
                주차{" "}
                <select value={week} onChange={(e) => setWeek(Number(e.target.value))}>
                  {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
                </select>
              </label>
              <button type="submit" className="btn btn-primary" disabled={sending}>
                {sending ? "답변 기다리는 중…" : "질문하기"}
              </button>
            </div>
            {error && <p className="error">{error}</p>}
          </form>
        </div>

        <p style={{ marginTop: 16 }}>
          <button type="button" className="link" onClick={() => setShowPast((v) => !v)}>
            {showPast ? "지난 학기 질문 닫기" : "지난 학기 질문 보기"}
          </button>
        </p>
        {showPast && null /* Task 5에서 <PastQuestions classId={id} /> 로 교체 */}

        {page && page.count === 0
          ? <p className="muted">아직 질문이 없어요. 첫 질문을 남겨보세요.</p>
          : <div className="card"><QuestionList questions={questions} /></div>}
        {page?.next && (
          <p><button type="button" className="btn btn-sm" onClick={loadMore}>더 보기</button></p>
        )}
      </main>
    </>
  );
}
```

- [ ] **Step 5: GREEN 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 21 passed

- [ ] **Step 6: 수동 스모크**

runserver + `npm run dev` 상태에서: 홈 → 수업 클릭 → 질문 작성 → "답변 준비 중"(키 없음) 확인. 새로고침해도 수업명이 살아있는지(mine 재조회 경로) 확인.

- [ ] **Step 7: 커밋**

```bash
git add qna-service/frontend
git commit -m "feat(qna) : 수업 Q&A 화면 — 질문 작성과 답변 준비 중

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 5: 지난 학기 질문 보기

**Files:**
- Create: `qna-service/frontend/src/pages/PastQuestions.jsx`
- Modify: `qna-service/frontend/src/pages/ClassQnaPage.jsx` (토글 자리의 null → `<PastQuestions classId={id} />`, import 추가)
- Test: `qna-service/frontend/src/pages/PastQuestions.test.jsx`

**Interfaces:**
- Consumes: `api`, `QuestionList` (Task 4의 `pages/QuestionList.jsx`), `/classes/{id}/related-offerings`(bare array)·`/classes/{id}/related-questions?week=`(페이지네이션 객체) 계약
- Produces: `PastQuestions({ classId })` — 읽기 전용 섹션

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/frontend/src/pages/PastQuestions.test.jsx`:

```jsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {},
  flattenErrors: () => "",
}));

import { api } from "../api";
import PastQuestions from "./PastQuestions";

const LAST_YEAR = {
  id: 41, year: 2025, semester: "2학기", course_code: "009954",
  section: "003", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "지난학기교수", schedule: "", room: "",
};
const PAST_Q = {
  id: 100, week: 3, content: "작년 3주차 질문",
  author_name: "졸업생", created_at: "2025-09-20T10:00:00+09:00", answer: "작년 답변",
};

describe("PastQuestions", () => {
  it("계보에 다른 학기가 없으면 '이전 학기 기록이 없어요'", async () => {
    api.mockResolvedValue([]);
    render(<PastQuestions classId="7" />);

    await waitFor(() =>
      expect(screen.getByText("이전 학기 기록이 없어요.")).toBeInTheDocument());
  });

  it("학기를 고르면 그 학기 질문을 불러온다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/7/related-offerings") return Promise.resolve([LAST_YEAR]);
      if (path === "/classes/41/related-questions")
        return Promise.resolve({ count: 1, next: null, previous: null, results: [PAST_Q] });
      return Promise.resolve(null);
    });
    render(<PastQuestions classId="7" />);
    await waitFor(() => screen.getByRole("combobox", { name: /학기/ }));

    fireEvent.change(screen.getByRole("combobox", { name: /학기/ }),
      { target: { value: "41" } });

    await waitFor(() =>
      expect(screen.getByText("작년 3주차 질문")).toBeInTheDocument());
    expect(screen.getByText("작년 답변")).toBeInTheDocument();
  });

  it("주차를 고르면 week 쿼리로 다시 불러온다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/7/related-offerings") return Promise.resolve([LAST_YEAR]);
      if (path.startsWith("/classes/41/related-questions"))
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      return Promise.resolve(null);
    });
    render(<PastQuestions classId="7" />);
    await waitFor(() => screen.getByRole("combobox", { name: /학기/ }));
    fireEvent.change(screen.getByRole("combobox", { name: /학기/ }),
      { target: { value: "41" } });
    await waitFor(() => screen.getByRole("combobox", { name: /주차/ }));

    fireEvent.change(screen.getByRole("combobox", { name: /주차/ }),
      { target: { value: "3" } });

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/41/related-questions?week=3"));
  });
});
```

- [ ] **Step 2: RED 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 새 3개 FAIL (`Failed to resolve import "./PastQuestions"`), 기존 21개 PASS

- [ ] **Step 3: PastQuestions 구현**

`qna-service/frontend/src/pages/PastQuestions.jsx`:

```jsx
import { useEffect, useState } from "react";
import { api } from "../api";
import QuestionList from "./QuestionList";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

export default function PastQuestions({ classId }) {
  const [offerings, setOfferings] = useState(null); // null = 불러오는 중
  const [selectedId, setSelectedId] = useState("");
  const [week, setWeek] = useState(""); // "" = 전체
  const [page, setPage] = useState(null);

  useEffect(() => {
    api("GET", `/classes/${classId}/related-offerings`).then(setOfferings);
  }, [classId]);

  useEffect(() => {
    if (!selectedId) { setPage(null); return; }
    const suffix = week ? `?week=${week}` : "";
    api("GET", `/classes/${selectedId}/related-questions${suffix}`).then(setPage);
  }, [selectedId, week]);

  if (offerings === null) return null;
  if (offerings.length === 0)
    return <p className="muted">이전 학기 기록이 없어요.</p>;

  return (
    <section style={{ marginTop: 4 }}>
      <span className="overline">지난 학기 · 읽기 전용</span>
      <div className="row" style={{ marginTop: 10 }}>
        <label style={{ margin: 0 }}>
          학기{" "}
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
            <option value="">학기 선택</option>
            {offerings.map((o) => (
              <option key={o.id} value={o.id}>
                {o.year}-{o.semester} {o.section}분반 {o.professor}
              </option>
            ))}
          </select>
        </label>
        <label style={{ margin: 0 }}>
          주차{" "}
          <select value={week} onChange={(e) => setWeek(e.target.value)}>
            <option value="">전체</option>
            {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
          </select>
        </label>
      </div>

      {page && (page.count === 0
        ? <p className="muted" style={{ marginTop: 12 }}>해당하는 질문이 없어요.</p>
        : <div className="card"><QuestionList questions={page.results} /></div>)}
    </section>
  );
}
```

- [ ] **Step 4: ClassQnaPage에 연결**

`qna-service/frontend/src/pages/ClassQnaPage.jsx`에서:

import에 추가:

```jsx
import PastQuestions from "./PastQuestions";
```

토글 자리 교체:

```jsx
      {showPast && <PastQuestions classId={id} />}
```

(기존 줄 `{showPast && null /* Task 5에서 ... */}` 을 지운다.)

- [ ] **Step 5: GREEN 확인**

Run: `cd qna-service/frontend && npm test`
Expected: 24 passed

- [ ] **Step 6: 커밋**

```bash
git add qna-service/frontend
git commit -m "feat(qna) : 지난 학기 질문 보기 — 학기·주차 필터

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 6: Django가 프론트 빌드를 서빙 — WhiteNoise + SPA 폴백

프로덕션에서 오리진을 하나로 만드는 배선. Vite 빌드 산출물(`frontend/dist/`)을 `collectstatic`이 수집하고, `/api/`·`/admin/`·`/static/`이 아닌 모든 경로는 `index.html`을 돌려준다.

**Files:**
- Modify: `qna-service/config/settings.py` (MIDDLEWARE·TEMPLATES·STATICFILES_DIRS·STORAGES)
- Modify: `qna-service/config/urls.py` (SPA 폴백 라우트)
- Create: `qna-service/README.md` (로컬 실행법)
- Test: `qna-service/config/test_spa.py`, `qna-service/config/__init__.py`는 이미 존재

**Interfaces:**
- Consumes: Vite 빌드가 `base: "/static/"`로 산출된다는 것 (Task 1의 vite.config.js)
- Produces: `GET /<프론트 라우트>` → index.html 200. Task 7의 Dockerfile이 `collectstatic`을 이 설정으로 실행한다

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/config/test_spa.py`:

```python
import pytest


@pytest.mark.django_db
def test_unknown_route_serves_spa_index(tmp_path, settings, client):
    """빌드된 index.html이 있으면 프론트 라우트가 그것을 받는다 (SPA 폴백)."""
    (tmp_path / "index.html").write_text("<div id='root'></div>", encoding="utf-8")
    templates = [dict(settings.TEMPLATES[0], DIRS=[tmp_path])]
    settings.TEMPLATES = templates

    response = client.get("/class/7")

    assert response.status_code == 200
    assert b"root" in response.content


@pytest.mark.django_db
def test_api_routes_are_not_swallowed_by_spa(client):
    """/api/ 는 폴백이 아니라 DRF가 받는다 — 미로그인 403이 그 증거다."""
    response = client.get("/api/classes/mine")

    assert response.status_code in (401, 403)
```

- [ ] **Step 2: RED 확인**

Run: `cd qna-service && python -m pytest config -v`
Expected: `test_unknown_route_serves_spa_index` FAIL (404 — 폴백 라우트 없음), 두 번째는 PASS

- [ ] **Step 3: settings.py 수정**

`qna-service/config/settings.py`에서 세 군데:

MIDDLEWARE의 SecurityMiddleware 바로 다음에 삽입:

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
```

TEMPLATES의 `"DIRS": []`를 다음으로:

```python
        "DIRS": [BASE_DIR / "frontend" / "dist"],
```

STATIC 설정 블록(`STATIC_URL` 근처)을 다음으로 교체:

```python
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Vite 빌드 산출물. 로컬에서 빌드한 적 없으면 폴더가 없다 — 그때는 빈 목록.
STATICFILES_DIRS = [d for d in [BASE_DIR / "frontend" / "dist"] if d.exists()]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Vite가 이미 파일명에 콘텐츠 해시를 박으므로 Manifest 스토리지는 불필요 —
    # gzip/brotli 압축본만 만들어 서빙한다.
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
```

- [ ] **Step 4: urls.py에 SPA 폴백 추가**

`qna-service/config/urls.py` 전체를 다음으로 교체:

```python
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

from classes.urls import semester_urlpatterns
from qna.urls import class_urlpatterns as qna_class_urls
from qna.urls import question_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
    path("api/classes/", include((qna_class_urls, "qna-classes"))),
    path("api/questions/", include((question_urlpatterns, "qna-questions"))),
    path("api/semester/", include((semester_urlpatterns, "semester"))),
    # SPA 폴백 — api/admin/static 외 모든 경로는 React 라우터가 처리한다.
    # dev에서 프론트를 빌드한 적 없으면 이 라우트는 TemplateDoesNotExist(500)가 난다:
    # dev에서는 Vite(:5173)로 접속하는 것이 의도된 경로다 (README 참고).
    re_path(r"^(?!api/|admin/|static/).*$",
            TemplateView.as_view(template_name="index.html"), name="spa"),
]
```

- [ ] **Step 5: GREEN 확인**

Run: `cd qna-service && python -m pytest config -v`
Expected: 2 passed

- [ ] **Step 6: 전체 백엔드 스위트 확인**

Run: `cd qna-service && python -m pytest -q`
Expected: 65 passed (63 + config 2 — Task 2에서 +2 됐음). 특히 기존 API 테스트가 SPA 폴백에 삼켜지지 않고 전부 통과해야 한다.

- [ ] **Step 7: 실제 빌드로 확인**

```bash
cd qna-service/frontend && npm run build
cd .. && python manage.py collectstatic --noinput
python manage.py runserver 127.0.0.1:8439
```

브라우저(또는 curl)로 `http://127.0.0.1:8439/` → 200 HTML, `/assets/`로 시작하는 스크립트가 `/static/assets/...`로 로드되는지 확인. 확인 후 서버 종료. (`.env`의 `DJANGO_DEBUG=True` 상태에서 확인 — WhiteNoise는 DEBUG에서도 동작한다.)

- [ ] **Step 8: README 작성**

`qna-service/README.md`:

```markdown
# qna-service — 수업별 Q&A

## 로컬 개발 (터미널 2개)

    # 1) 백엔드 — .env가 없으면 만들 것 (http에서 세션 쿠키가 동작하려면 DJANGO_DEBUG=True 필수)
    cp .env.example .env
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py import_official_timetable "../arnav-server-starter/data/seed/2026-2강의시간표(한국어)_20260730.xlsx" --year 2026 --semester 2학기
    python manage.py runserver

    # 2) 프론트 — /api는 :8000으로 프록시된다
    cd frontend && npm install && npm run dev
    # → http://localhost:5173

Django(:8000)로 직접 접속하는 것은 프로덕션 경로다 — `npm run build` + `collectstatic` 후에만 동작한다.

## 테스트

    python -m pytest          # 백엔드
    cd frontend && npm test   # 프론트

## 배포

레포 루트의 `Dockerfile.qna` + Railway. 절차는
`docs/superpowers/plans/2026-08-09-qna-frontend.md`의 Task 8 체크리스트 참고.
```

- [ ] **Step 9: 커밋**

```bash
git add qna-service/config qna-service/README.md
git commit -m "feat(qna) : Django가 프론트 빌드를 서빙 — WhiteNoise·SPA 폴백

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 7: Dockerfile.qna 멀티스테이지 + .dockerignore

**Files:**
- Create: `Dockerfile.qna` (레포 루트 — 설계 §3.2의 확정 폴백 형태)
- Modify: `.dockerignore` (레포 루트)

**Interfaces:**
- Consumes: `frontend/package-lock.json` (Task 1), `collectstatic` 배선 (Task 6), `requirements.txt`의 gunicorn·whitenoise
- Produces: `docker build -f Dockerfile.qna .` 가 레포 루트 컨텍스트에서 완주하는 이미지. 시드 엑셀을 `/seed`로 복사해 컨테이너 안에서 임포트 명령을 돌릴 수 있다 (Task 8이 사용)

- [ ] **Step 1: .dockerignore에 추가**

레포 루트 `.dockerignore` 끝에 추가:

```
**/node_modules/
**/db.sqlite3
**/staticfiles/
qna-service/frontend/dist/
```

- [ ] **Step 2: Dockerfile.qna 작성**

레포 루트 `Dockerfile.qna`:

```dockerfile
# Railway 서비스 ②(Q&A) — 컨텍스트는 레포 루트여야 한다:
# 시드 엑셀이 arnav-server-starter/data/seed/ 에 있기 때문 (설계 §3.2).
FROM node:22-slim AS frontend
WORKDIR /app
COPY qna-service/frontend/package.json qna-service/frontend/package-lock.json ./
RUN npm ci
COPY qna-service/frontend ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY qna-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY qna-service .
# 학기 시작 시 1회 실행용: railway에서
#   python manage.py import_official_timetable "/seed/<파일명>.xlsx" --year 2026 --semester 2학기
COPY arnav-server-starter/data/seed /seed
COPY --from=frontend /app/dist ./frontend/dist
RUN python manage.py collectstatic --noinput

CMD ["sh", "-c", "python manage.py migrate && gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 2"]
```

- [ ] **Step 3: 로컬에서 빌드 확인**

Run: `cd <레포 루트> && docker build -f Dockerfile.qna -t qna-test .`
Expected: 성공. `collectstatic` 단계 출력에 수집된 파일 수가 보인다.

- [ ] **Step 4: 컨테이너 기동 확인**

```bash
docker run --rm -d --name qna-smoke -p 8440:8000 qna-test
sleep 5
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8440/                       # 기대: 200 (SPA index)
curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8440/api/classes/mine      # 기대: 403 (DRF, SPA에 안 삼켜짐)
docker rm -f qna-smoke
```

`DJANGO_ALLOWED_HOSTS` 기본값에 `127.0.0.1`이 포함돼 있어 첫 요청은 200이다. (컨테이너는 DATABASE_URL이 없어 SQLite로 migrate하고 뜬다 — 기동 확인용으로 충분.)

- [ ] **Step 5: 커밋**

```bash
git add Dockerfile.qna .dockerignore
git commit -m "feat(qna) : Dockerfile.qna 멀티스테이지 빌드

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 8: Railway 배포 — 사람 개입 체크리스트

코드는 끝났다. 이 태스크는 Railway 대시보드 작업 + 배포 후 검증이며, **대시보드 단계는 사람이 수행**한다 (에이전트는 안내와 검증 명령을 제공).

**Files:**
- Modify: `qna-service/config/settings.py` — `SEMESTER_START`의 임시값(9월 1일)을 **세종대 2026-2학기 실제 개강일로 교정** (학사일정 확인 후). 설계 §13 열린 질문 3의 해소

**체크리스트 (순서대로):**

- [ ] **1. 개강일 교정**: 세종대 학사일정에서 2026-2학기 개강일 확인 → `settings.py`의 `SEMESTER_START = {(2026, "2학기"): date(2026, 9, 1)}` 날짜 수정 → `python -m pytest classes/tests/test_semester.py -v` (개강일이 바뀌면 `test_two_weeks_in_is_week_3` 등의 기준 날짜도 함께 수정) → 커밋 `feat(qna) : 2026-2학기 실제 개강일 반영`
- [ ] **2. Railway 서비스 생성** *(사람)*: 기존 프로젝트에 New Service → GitHub repo `Paypal-Mafia/arnav-server` 연결. **Root Directory는 비워두고**(레포 루트 컨텍스트 — 시드 엑셀 접근에 필수), Settings → Build → **Dockerfile Path: `Dockerfile.qna`**, **Watch Paths: `qna-service/**` + `Dockerfile.qna`**
- [ ] **3. Postgres 추가** *(사람)*: 같은 프로젝트에 Postgres 플러그인 → 서비스 ②에 `DATABASE_URL` 자동 주입 확인
- [ ] **4. 환경변수** *(사람)*: `DJANGO_SECRET_KEY`(50자 랜덤 — `python -c "import secrets; print(secrets.token_urlsafe(50))"`), `DJANGO_ALLOWED_HOSTS=<도메인>`, `CSRF_TRUSTED_ORIGINS=https://<도메인>` (**콤마 뒤 공백 금지**), `GEMINI_API_KEY`. 누락 시 `DJANGO_SECRET_KEY`는 부팅이 죽도록 만들어져 있다 — 로그에 ImproperlyConfigured가 보이면 이것
- [ ] **5. 첫 배포 확인**: 배포 로그에서 migrate 성공 확인 → `curl -s -o /dev/null -w "%{http_code}" https://<도메인>/` → 200
- [ ] **6. 카탈로그 적재** (1회): `railway run --service <서비스②> python manage.py import_official_timetable "/seed/2026-2강의시간표(한국어)_20260730.xlsx" --year 2026 --semester 2학기` → `생성 2529건, 갱신 0건`
- [ ] **7. E2E 스모크** *(사람 + 에이전트)*: 폰/브라우저에서 가입 → 로그인 → 수업 검색·등록 → 질문 작성. **실 Gemini 답변이 오는지 반드시 확인** — 키 오류·모델명 오타·리전 제한은 전부 "답변 준비 중"으로만 보여서 무키 상태와 구분이 안 된다 (백엔드 인계사항). 답변이 계속 "준비 중"이면 Railway 로그에서 `답변 생성 실패` exception을 확인
- [ ] **8. 기존 서비스 ① Watch Paths** *(사람, 여유 있을 때)*: `arnav-server-starter/**` + `Dockerfile` — Q&A 커밋마다 AR 챗봇이 재빌드되는 낭비 방지

---

## 완료 기준

- [ ] `cd qna-service/frontend && npm test` 전부 통과 (24개)
- [ ] `cd qna-service && python -m pytest` 전부 통과 (65개)
- [ ] `docker build -f Dockerfile.qna .` 성공 + 컨테이너 기동·SPA 200
- [ ] 설계 §8의 화면 4개 전부 존재: 로그인/회원가입 · 수업 등록(검색) · 내 수업 · 수업 Q&A(+지난 학기 토글)
- [ ] 에러·빈 상태: "찾는 과목이 없어요" · "첫 질문을 남겨보세요" · "답변 준비 중"(Warning 칩) · 주차 400 인라인 표시
- [ ] Genesis 준수: 인디고는 인터랙티브에만 + 화면당 프라이머리 1개 · 라디우스 위계(12/6/pill/8) · 정적 그림자 없음 · 순수 #000/#fff 텍스트 없음 · General Sans+DM Sans 로드(한글 Pretendard 폴백) · 답변 상태 칩 인코딩
- [ ] `arnav-server-starter/` 아래 파일 무변경
- [ ] Railway에서 실 도메인으로 가입→질문→실 AI 답변까지 확인 (Task 8-7)

## 이 계획이 소멸시키는 열린 질문 (설계 §13)

1. `dockerfilePath` 하위 경로 지원 여부 → **시험하지 않음.** 루트 `Dockerfile.qna`로 직행 (문서 보증 형태)
2. 서비스 ① Watch Paths 시점 → Task 8-8 (배포 마지막, 여유 시)
3. 2026-2학기 실제 개강일 → Task 8-1에서 교정
