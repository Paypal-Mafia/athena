# 세션 인수인계 — impeccable 디자인 플러그인 도입 (2026-08-11)

여러 세션을 하나로 합치기 위한 문서. 이 파일 하나만 읽으면 이 세션의 맥락을 그대로
이어받을 수 있어야 한다.

**같은 폴더의 [`2026-08-11-qna-followup-context.md`](2026-08-11-qna-followup-context.md)와 짝이다.**
저쪽은 QnA "이어서 묻기" 기능 설계, 이쪽은 프론트 디자인 툴링. 겹치는 내용은 없고,
둘 다 브랜치 `feat/qna-service` 위에서 돌아간다.

---

## 0. 한 줄 요약

프론트엔드 디자인 품질 플러그인 **impeccable**을 조사하고 설치했다. 번들 스캐너
`detect`를 QnA 프론트에 돌려 **0건**을 얻었고 그게 진짜 0건인지까지 검증했다. 다만
**0건의 신뢰도는 생각보다 낮다**(§2.4) — 진짜 판정은 dev 서버를 띄우고 URL 스캔을
해야 나온다. AI 쪽 `/impeccable audit`은 **Claude Code 재시작 전까지 못 쓴다**.

---

## 1. 작업 환경

| 항목 | 값 |
|---|---|
| 레포 | `c:\Users\shjsh\Desktop\학술제\arnav_server` |
| 브랜치 | `feat/qna-service` (미푸시 8커밋, 워킹트리에 미커밋 다수 — §5) |
| 스캔 대상 | `qna-service/frontend/` |
| 플러그인 설치 위치 | `~/.claude/plugins/cache/impeccable/impeccable/4.0.4/` (user 스코프) |
| 이 세션의 CWD | `Desktop/학술제` — **git root가 홈 폴더인 남의 레포다**(§4.1) |

---

## 2. 이번 세션에 실제로 한 일

### 2.1 조사 결과 (사실)

| 항목 | 내용 |
|---|---|
| 저장소 | `pbakaus/impeccable` (Paul Bakaus) |
| 홈페이지 | https://impeccable.style |
| 라이선스 | Apache-2.0 |
| 규모 | ★ 57,661 · 포크 3,522 · 커밋 1,450+ (2026-08-10 GitHub API 실측) |
| 활동 | 2025-11-16 생성, 2026-08-10에도 푸시 — 매우 활발 |
| 버전 | 플러그인 **4.0.4** / npm 패키지 **3.5.0** (서로 다름, §3.3) |
| 구성 | 스킬 1개 + 커맨드 23개 + 결정론적 안티패턴 룰 59개 + 서브에이전트 4개 + 훅 |

무엇을 하는 물건인가: AI 에이전트가 반사적으로 뱉는 UI 슬롭(보라 그라디언트,
평평한 타이포 위계, 중첩 카드, Inter-on-dark)을 걷어내고, 사람과 에이전트가 공유하는
디자인 어휘를 심는다. Cursor·Codex·Copilot·Gemini CLI 등 14개 이상 하니스를 지원한다.

### 2.2 설치 — 완료됨 (되돌리려면 §7)

```bash
claude plugin marketplace add pbakaus/impeccable   # ✔ user settings에 등록
claude plugin install impeccable@impeccable        # ✔ v4.0.4, user 스코프
```

`~/.claude/plugins/known_marketplaces.json`과 `installed_plugins.json`이 수정됐다.
기존 설치분(caveman, superpowers, claude-md-management, ponytail)은 건드리지 않았다.

### 2.3 detect 스캔 결과 — 0건

대상: `qna-service/frontend/` 의 `src/`(jsx 24 + js 10 + css 2, CSS 508줄) + `index.html`.
`node_modules`·`dist` 제외.

```bash
cd qna-service/frontend
npx -y impeccable@latest detect src index.html              # 출력 없음, exit 0
npx -y impeccable@latest detect --no-config src index.html  # 동일 (DESIGN.md 억제 아님)
```

### 2.4 그 0건을 어디까지 믿을 수 있나 — **중요**

빈 출력이 "깨끗함"인지 "파일을 못 읽음"인지 구분이 안 돼서 두 가지를 검증했다.

**검증 1 — 파일에 도달하는가? → 예.**
실제 `src/styles.css`(457줄)를 복사해 끝에 슬롭 한 줄을 붙이고 재실행:

```
line 459: [overused-font] font-family: Inter
1 anti-pattern found.
```

459줄 = 붙인 줄. 즉 스캐너는 원본 457줄을 다 읽었고 걸릴 게 없었다.

**검증 2 — 대조군 HTML.** 일부러 만든 슬롭 HTML에서는 4건이 정상 검출됐다:
`low-contrast`(2.8:1) · `overused-font` · `nested-cards` · `ai-color-palette`.

**그런데 여기서 한계가 드러났다.** 검증 1에서 붙인 줄에는 Inter뿐 아니라
보라 그라디언트(`#667eea→#764ba2`)와 `color:#999`도 같이 있었는데 **그 둘은 안 잡혔다.**
슬롭 HTML에서는 잡힌 룰이다.

→ **엔진이 다르다.** `.css`/`.jsx` 같은 비-HTML 파일은 **regex 엔진**이라 룰이 적고,
커스텀 프로퍼티·셀렉터 매칭·계산된 대비를 평가하지 않는다. HTML 파일은 static-HTML
엔진, URL은 puppeteer 풀 브라우저 엔진으로 전부 본다.

**결론: 지금의 0건은 "regex 엔진 기준 0건"이다. 무죄 증명이 아니다.**
CLI 자신도 DEGRADED 모드에서 "findings are an undercount, not a clean bill of health"라고
경고한다. 진짜 판정을 원하면 **dev 서버를 띄우고 URL을 스캔해야 한다** → §6.

참고로 이 프로젝트가 룰을 피해간 데에는 실제 이유가 있어 보인다. `index.html`이
Inter가 아니라 **DM Sans + General Sans**를 쓴다(genesis-DESIGN.md 채택 결과).

### 2.5 아직 못 한 것 — `/impeccable audit`

**플러그인 스킬은 Claude Code 세션 시작 시점에 로드된다.** 방금 설치한 스킬은 이 세션에
없다 — `Skill(impeccable:impeccable)` → `Unknown skill`. detect CLI는 스킬 없이 도는
독립 도구라 §2.3 결과는 유효하다.

audit은 detect보다 훨씬 넓다. `reference/audit.md`를 직접 읽어 확인한 바로,
5개 축을 0–4점으로 채점하는 **코드 레벨 감사**다(디자인 비평이 아니라):

1. **접근성** — 대비, `prefers-reduced-motion`, ARIA, 키보드 내비, 시맨틱 HTML, alt, 폼 라벨
2. **성능** — 레이아웃 스래싱, 비싼 애니메이션, lazy loading, `will-change` 남용, 번들, 리렌더
3. **테마** — 하드코딩 색상, 다크모드, 토큰 일관성
4. **반응형** — 고정 폭, 터치 타겟 44×44, 가로 스크롤, 텍스트 스케일링, 브레이크포인트
5. **구현 정합성 (CRITICAL)** — **detector 결과를 문맥에서 재검증하고 오탐을 골라낸다**

즉 §2.3의 0건은 audit의 **입력 하나**일 뿐이다.

---

## 3. impeccable 레퍼런스 (다음 세션이 바로 쓰라고 남김)

### 3.1 커맨드 23개

스킬 하나(`impeccable`)로 통합. `/impeccable <동사> <대상>` 형태.

| 분류 | 커맨드 |
|---|---|
| 생성 | `craft`, `shape` |
| 평가 | `audit`, `critique` |
| 다듬기 | `animate`, `bolder`, `quieter`, `colorize`, `typeset`, `layout`, `delight`, `overdrive` |
| 단순화 | `adapt`, `clarify`, `distill` |
| 견고화 | `harden`, `onboard`, `optimize`, `polish` |
| 시스템 | `init`, `document`, `extract`, `live` |

`audit`/`critique`는 문서만 만들고 **고치지 않는다**. `polish`/`harden` 계열이 파일을 고친다.
레퍼런스 원문: `~/.claude/plugins/cache/impeccable/impeccable/4.0.4/skills/impeccable/reference/*.md`

### 3.2 detect CLI 사용법

```bash
npx -y impeccable@latest detect [옵션] <파일|디렉터리|URL>...

--json              JSON 출력 (CI용)
--quiet             건수만
--scope type,layout 특정 도메인만
--viewport 390x844  URL 스캔 뷰포트 (기본 1280x800)
--no-config         프로젝트 설정·ignore·DESIGN.md 전부 무시
--no-advisory       advisory findings 숨김
```

- **exit code: 0 = 0건, 2 = 검출됨.** CI 게이트로 바로 쓸 수 있다.
- **0건이면 아무것도 출력하지 않는다.** 빈 출력을 실패로 오해하지 말 것.
- advisory 룰(예: em-dash 남용)은 실패 카운트/exit code에 영향 없음.
- 인라인 억제: `/* impeccable-disable-line overused-font */`, `impeccable-disable-next-line`
- 프로젝트 설정: `.impeccable/config.json` (`detector.ignoreRules` 등)

### 3.3 밟은 함정 4개 (다시 밟지 말 것)

1. **플러그인 번들 detector를 직접 부르면 DEGRADED로 뜬다.**
   `.../skills/impeccable/scripts/detector/detect-antipatterns.mjs`는 파서 의존성
   (`htmlparser2`, `css-select`, `css-tree`, `domutils`)이 캐시에 없다. 경고 2줄만 찍고 끝난다.
   → **`npx impeccable detect`를 써라.** npm 패키지는 의존성을 번들한다.
2. **NODE_PATH로 의존성을 주입하려던 시도는 실패했다.** 스캐너가 `.mjs`(ESM)이고
   **ESM은 NODE_PATH를 무시한다.** 헛수고니 하지 말 것.
3. **npm 패키지 3.5.0 ≠ 플러그인 4.0.4.** 룰 개수가 다를 수 있다(README는 59개라 하고
   마켓플레이스 설명은 "curated"라고만 한다). 결과를 비교할 땐 어느 쪽으로 돌렸는지 적어라.
4. **Bash 도구를 병렬로 호출하면 CWD가 레이스한다.** 서로 다른 디렉터리를 기대한 두
   호출을 한 메시지에 넣었더니 한쪽이 엉뚱한 곳에서 실행돼 빈 출력이 나왔고, 하마터면
   그걸 "0건"으로 읽을 뻔했다. **cd가 걸린 명령은 순차로 보내라.**

---

## 4. 이월 맥락 — 출처는 memory, 이 세션에서 재검증하지 않음

아래는 내가 들고 있던 배경 지식이다. **날짜가 붙은 시점의 사실**이고 이 세션에서
확인하지 않았다. 코드/파일을 언급하는 부분은 쓰기 전에 존재 여부를 확인할 것.

### 4.1 프로젝트 지도와 git 함정 ★

- **정본 레포 2개** — `Desktop/학술제/arnav_unity` (AR 길찾기, 원격 `Paypal-Mafia/arnav_unity`),
  `Desktop/학술제/arnav_server` (원격 `Paypal-Mafia/arnav-server`). 각자 `.git`을 가진 독립 레포.
- **함정:** 상위 폴더 `Desktop/학술제` 자체는 레포가 아니고, **git root가 홈 폴더
  `C:/Users/shjsh`인 별개 레포**(`nonactress/SWAI-_-`, 브랜치 `hjseo`) 안에 있다.
  학술제를 CWD로 두고 `git add`하면 파일이 홈 레포로 샌다 — 2026-07-28까지 문서 54개가
  실제로 그렇게 샜다.
- 2026-07-28에 문서를 `arnav_unity`로 이관(`aff3abd`)하고 홈 레포에서 제거(`e1e0bcb`),
  홈 레포 `.git/info/exclude`에 `Desktop/학술제/`를 등록해 재발을 막았다.
- **적용:** git 명령은 **항상 CWD를 `arnav_server`/`arnav_unity`로**. 전역 `git add -A`/`git add .`
  금지, 경로 명시. 전체 지도는 `arnav_unity/docs/repo-overview.md`.

### 4.2 작업 줄기

| 줄기 | 위치 | 상태 (출처 날짜) |
|---|---|---|
| **QnA 서비스 프론트** | `arnav_server/qna-service/` | SDD 8태스크 + 최종 리뷰·픽스 완료. 백엔드 108 / 프론트 66 테스트 통과 (2026-08-09 실측) |
| **학술제 데모 = 강의자료 근거화** | 같은 곳 | 새 프로젝트 아님, QnA 위의 증분. **안 C** 채택 (2026-08-09) |
| **AR 길찾기** | `arnav_unity` | 브랜치 `feat/nav-core-placement`, 미푸시 0 (이 세션 실측) |
| **센 챗봇** | `arnav_server/arnav-server-starter/` | 맥락은 `docs/notion-index.md`·`pipeline.md`부터 |

**QnA 남은 사람 몫** (2026-08-09 기준): 계획 Task 8-2~8 = Railway 대시보드.
Root Directory 비우고 dockerfilePath `Dockerfile.qna`, Postgres 플러그인,
환경변수 4종(`CSRF_TRUSTED_ORIGINS` 콤마 뒤 공백 금지), 시드 임포트,
**실 Gemini 답변 확인**(키 오류가 "답변 준비 중"으로만 보여 무키와 구분이 안 된다).

**강의자료 근거화 = 안 C** (2026-08-09 결정): 주차(week 1~16) 스키마를 그대로 두고
① 주차별 PDF 업로드 ② 자료 전문을 프롬프트에 주입 ③ 근거 페이지·인용문을 JSON
구조화 출력으로 받아 ④ 왼쪽 뷰어에 하이라이트. **벡터DB·임베딩 안 만든다** — 주차 자료
1개는 컨텍스트에 통째로 들어간다. 페이지 단위 앵커는 버렸다(주차 = 그 주차 자료).

**심사 답변용 차별점 논리:** NotebookLM은 과목 단위로 쓰려면 강의자료 원본 공유가
필요한데 그게 저작권 침해라 성립하지 않는다. 우리는 원본 비공개·문답만 공유 →
합법적으로 축적 가능한 유일한 구조. 근거는 저작권법 25조(수업 목적은 "그 수업 수강생"까지).

**알려진 함정 (2026-08-09):** DRF SessionAuthentication은 미인증도 403이라 권한거부(미수강)와
구분이 안 됐다 → `config/exception_handler.py`가 NotAuthenticated만 401로 정정하고
프론트는 401에만 로그아웃한다. **이 구분을 깨면 미수강 학생이 로그아웃된다.**

### 4.3 지켜야 할 규칙 3개

1. **커밋 메시지** — `feat(reranker) : 리랭커 도입` 형식. conventional commits + **한국어 제목**,
   **콜론 앞에 공백 하나**. 본문에는 "왜 그렇게 했는지"를 길게 — 발표에서 설계 근거를 대야 해서
   본문이 자산이다. 끝에 `Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>`.
   ⚠️ **git log를 참고하면 옛 규칙(영문 명령형·prefix 없음)을 따라가게 된다.**
2. **Notion 산출물** — 「센 chat-bot」 페이지 맨 아래 **`claude thought` 토글** 안에 하위 페이지로만.
   토글 밖은 사용자 영역이라 건드리지 않는다. 토글 페이지 id `3af6a0bd-2d62-80d4-9f45-e90508e383e7`.
3. **센 챗봇 맥락** — Notion을 fetch하지 말고 `arnav-server-starter/docs/notion-index.md`부터.
   로컬이 원본이고, 고친 뒤 Notion에 반영한다(역방향 금지).

---

## 5. 이 세션에서 실측한 레포 상태 (2026-08-11) — 다른 세션 주의

`arnav_server`, 브랜치 `feat/qna-service`, **미푸시 8커밋**. 최근 커밋을 보면 강의자료
근거화(안 C)가 상당히 진행됐다:

```
0762699 docs(qna) : 줄 고르기 인용 실측 - 관문은 통과했고 채택하지 않는다
c5a9c6b feat(qna) : 줄 고르기 인용을 같은 30문항으로 잴 수 있게 한다
9a16c91 feat(qna) : 근거 우선 모드 설정과 펼침 비율 (화면 연결은 별도)
762bd79 feat(qna) : 아카이브를 페이지가 아니라 개념으로 묶어 본다
a9b9faf feat(qna) : 빠른 모델로 먼저 답하고, 근거가 성립하지 않을 때만 되묻는다
e7f4040 feat(qna) : 답변 품질을 30문항·6지표로 재는 평가 파이프라인
```

`docs/qna/`에 실측 문서 6개: `2026-08-10-decisions.md`, `-parser-comparison.md`,
`-presentation-base.md`, `-sota-survey.md`, `-tech-plan-results.md`, `2026-08-11-lineref-results.md`.

**⚠️ 워킹트리에 미커밋 변경이 많다.** 특히 신규 파일 `qna/services/websearch.py`,
`pages/AnswerSources.jsx`, 마이그레이션 `0009_answer_source_answer_web_sources.py` 등
**웹 검색 기능이 진행 중**이다. 과거에도 같은 브랜치를 다른 세션이 동시에 건드린 적이 있고,
**미커밋 파일을 스테이징하면 남의 미완성 RED가 함께 커밋된다.** `git add .` 절대 금지.

`session_memory/` 폴더 자체가 아직 untracked(`??`)다 — 커밋할지 gitignore할지 미정.

---

## 6. 다음 단계

**impeccable을 제대로 돌리려면 Claude Code 재시작이 필요하다.** 재시작 후 순서:

1. **URL 스캔으로 진짜 판정 받기** — §2.4가 이유다. regex 엔진 0건은 약한 신호다.
   ```bash
   cd qna-service/frontend && npm run dev        # vite
   npx -y impeccable@latest detect http://localhost:5173
   npx -y impeccable@latest detect --viewport 390x844 http://localhost:5173   # 모바일
   ```
   여기서 low-contrast·ai-color-palette·nested-cards가 처음으로 제대로 평가된다.
2. **`/impeccable extract`** — `/impeccable init`보다 이쪽이 맞을 수 있다. 이미
   genesis-DESIGN.md와 508줄 CSS가 있으니 기존 토큰을 뽑아 `DESIGN.md`를 만드는 게
   인터뷰로 새로 쓰는 것보다 정확하다. 없으면 그때 `init`.
3. **`/impeccable audit`** — 5축 채점. 문서만 만들고 고치지 않는다.
4. 결과 항목별로 `polish` / `harden` / `distill`.

**단, 3번까지는 안전하고 4번부터 파일을 고친다.** §5의 미커밋 웹검색 작업이 워킹트리에
그대로 있으므로, **`polish` 계열을 돌리기 전에 그 작업을 커밋하거나 stash해서
누구 변경인지 구분 가능한 상태로 만들어라.** 안 그러면 남의 미완성 코드와 impeccable의
수정이 한 덩어리로 섞인다.

---

## 7. 열린 질문 / 주의

- **데모 날짜가 지났다.** memory에는 "학술제 = 2026-08-10 데모"로 적혀 있는데 오늘이
  08-11이다. 데모가 끝났는지, 결과가 어땠는지, 남은 작업의 우선순위가 그대로인지
  **이 세션은 모른다.** 합칠 때 사용자에게 확인할 것.
- **§4의 이월 맥락은 최대 2026-08-09 기준**이고 §5를 보면 그 뒤로 코드가 많이 나갔다.
  충돌하면 §5와 `docs/qna/2026-08-1*.md`가 최신이다.
- **superpowers의 프론트엔드 디자인 스킬과 impeccable은 역할이 겹친다.** 둘 다 켜두면
  스킬 선택이 애매해진다. 웹 UI 폴리싱은 impeccable로 몰아주는 정리가 필요할 수 있다.
- **impeccable 되돌리기** (원하면):
  ```bash
  claude plugin uninstall impeccable@impeccable
  claude plugin marketplace remove impeccable
  ```
- 이 세션에서 **프로젝트 파일은 하나도 수정하지 않았다.** 변경한 것은 (a) `~/.claude/plugins/`
  아래 플러그인 설치 상태, (b) 이 문서, 둘뿐이다. 스캐너 검증에 쓴 임시 파일
  (`probe.css`, `slop.html`)은 전부 세션 scratchpad에 만들었고 레포에 없다.
