# 세션 인수인계 — 프론트 SDD 실행 · 배포 일원화 · PDF 원본 뷰어 (2026-08-08 ~ 08-11)

> 이 파일은 **한 세션이 실제로 만들고 실측한 것**만 담는다. 같은 폴더의
> `2026-08-11-impeccable-plugin-context.md`(디자인 플러그인)와
> `2026-08-11-qna-followup-context.md`(이어서 묻기 설계)는 다른 주제이므로
> 중복하지 않는다. 세 파일은 형제 문서다.
>
> 표기 규칙: **[실측]** = 이 세션에서 명령을 돌려 확인함. **[이월]** = 이전
> 맥락에서 가져왔고 이 세션에서 재검증하지 않음. 재검증 없이 인용하지 말 것.

---

## 0. 한 줄 요약

수업별 Q&A 서비스의 **프론트엔드 전체(화면 4개)를 서브에이전트로 구현**하고,
**배포를 단일 오리진으로 일원화**했으며, **강의자료 뷰어가 추출 텍스트가 아니라
실제 PDF 원본을 그리도록** 바꿨다. 코드는 끝났고 남은 것은 Railway 대시보드
클릭 2개(계정 주인 몫)와 푸시다.

---

## 1. 작업 환경

| | |
|---|---|
| 레포 | `Paypal-Mafia/arnav-server` (원격 `origin`) |
| 로컬 경로 | `c:\Users\shjsh\Desktop\학술제\arnav_server` |
| 작업 브랜치 | `feat/qna-service` |
| 기본 브랜치 | `master` |
| git 사용자 | hjseo / 커밋 author는 `서현진` |

**레포 안에 서비스가 둘 있다. 섞으면 안 된다.**

- `arnav-server-starter/` — 기존 **AR 길찾기 챗봇**. 루트 `Dockerfile`이 이
  서비스용이다. **불가침**: 이 세션 내내 한 번도 수정하지 않았고, 앞으로도
  건드리지 말 것. (시드 엑셀을 읽기만 한다.)
- `qna-service/` — **수업별 Q&A**(이 문서의 대상). 배포용 도커파일은 레포
  루트의 `Dockerfile.qna`.

**[이월] 상위 폴더 함정:** `학술제/` 자체는 홈 폴더가 root인 남의 레포 안에
있다. 작업·커밋은 반드시 `arnav_server/` 안에서 해야 커밋이 새지 않는다.

**[실측] PR #3은 이미 머지됨** (`5976cb6`). 이슈 #2도 그때 닫혔다. 지금
`feat/qna-service`에 쌓인 것은 그 이후 작업이다.

---

## 2. 이 세션이 실제로 한 일

### 2-1. 프론트엔드 8개 태스크 (계획 → 서브에이전트 실행)

계획: `docs/superpowers/plans/2026-08-09-qna-frontend.md`
실행 기록(진실의 원천): `.superpowers/sdd/2026-08-09-qna-frontend/progress.md`
— **git-ignored, 로컬 전용**. Task별 커밋 해시·리뷰 결과·판정 근거가 전부 있다.
같은 폴더에 `final-review.md`, `final-fix-report{,-2,-3}.md`,
`pdf-backend-report.md`, `pdf-frontend-report.md`도 있다.

| Task | 산출물 |
|---|---|
| 1 | Vite 골격, Genesis 스타일 토큰, `src/api.js` |
| 2 | `/api/auth/me`, 인증 컨텍스트(`auth.jsx`), 로그인·가입 화면 |
| 3 | 내 수업(HomePage), 수업 등록(EnrollPage) |
| 4 | 수업 Q&A(ClassQnaPage), `QuestionList.jsx` 분리 |
| 5 | 지난 학기 질문(PastQuestions) — 학기·주차 필터 |
| 6 | WhiteNoise + SPA 폴백, `qna-service/README.md` |
| 7 | 루트 `Dockerfile.qna` 멀티스테이지 + `.dockerignore` |
| 8 | 개강일 검증 + Railway 체크리스트 |

**태스크마다 리뷰에서 나온 지적을 픽스 라운드로 처리했고, 대부분이 계획서
코드 자체의 결함이었다.** 되풀이하지 않도록 기록한다:

- 에러 처리 누락 3건 — EnrollPage 검색, ClassQnaPage 마운트 fetch,
  PastQuestions의 두 effect. 전부 `.catch` 없이 `await`만 하고 있어서
  실패 시 unhandled rejection + 조용한 빈 화면이 됐다.
- PastQuestions는 스테일 응답 가드도 없었다 → `ignore` 플래그 추가.
- SPA 폴백 정규식이 `api/|admin/|static/`만 제외해서 **슬래시 없는 `/admin`을
  삼켰다** → `^(?!(?:api|admin|static)(?:/|$)).*$`.

### 2-2. 최종 전체 리뷰 + 픽스 3웨이브

리뷰(opus)가 Critical 1 / Important 5 / Minor 10을 냈고, 3웨이브로 처리했다.
값이 있는 것만:

- **`exec` 누락** — `CMD ["sh","-c","migrate && gunicorn ..."]`은 `sh`가
  PID 1로 남아 SIGTERM이 gunicorn에 안 닿는다. **[실측] A/B: `exec` 없이
  `docker stop` 22초(SIGKILL 강제), 붙이면 1초.**
- **gunicorn 타임아웃 = Gemini 타임아웃** — 둘 다 30초라 느린 답변에서 워커가
  죽어 502가 나고 질문만 답변 없이 남는다 → `--timeout 90 --threads 4`.
- **HomePage가 fetch 실패를 빈 목록으로 위장** — 학생이 "수업 없음"으로 보고
  재등록하러 갔다가 400에 막힌다 → 에러 상태 분리.
- **거짓 통과 테스트** — "질문 제출 후 목록에 뜬다" 테스트의
  `getByText("새 질문입니다")`가 **textarea의 텍스트 콘텐츠**를 매칭해서, 목록에
  안 떠도 통과했다. `within(findByRole("list"))`로 스코프를 좁히고 빈 상태 문구가
  사라지는 것까지 단언하도록 강화. **[실측] 조건을 옛 버그 형태로 되돌리면
  FAIL, 복원하면 PASS.**
- **세션 만료 복구 + 그 픽스가 만든 회귀** — 아래 3-3에 따로 적는다.

### 2-3. 배포 방식 일원화 (병합 커밋 `a5c0e19`)

**[실측]** master에 팀원(seunghun)이 올린 `ccf7962`는 **프론트를 Vercel에
따로 두는 전제**(django-cors-headers + `SameSite=None`)로 배포 설정을 넣었고,
그 상태로 실제 배포가 성공했다(2026-08-09 22:06 KST). 반면 이 브랜치의 프론트는
`api.js`가 `API_BASE = "/api"` 상대경로를 쓰는 **단일 오리진 구조**였다.

사용자 확인 결과 **도메인이 없다** → 단일 오리진으로 통일했다. 근거:

> `vercel.app` → `railway.app` 쿠키는 브라우저 기준 **서드파티**다. 사파리는
> 기본으로 차단하고 파이어폭스는 칸막이를 친다. 즉 **아이폰 학생은 로그인
> 버튼을 눌러도 아무 일이 안 일어난다 — 에러도 안 뜬다.** 학술제 데모는 관객이
> 자기 폰으로 들어오는 자리라 이게 치명적이다.
> (도메인이 있다면 `qna.x.com`/`api.x.com`처럼 성이 같아지므로 이 논리는
> 무너진다. 그때는 두 오리진도 괜찮다.)

병합에서 한 일:
- `corsheaders` 앱·미들웨어·`CORS_ALLOWED_ORIGINS` 제거, `django-cors-headers`
  의존성 제거
- `SESSION/CSRF_COOKIE_SAMESITE = "None"` 제거 → 기본 `Lax`(CSRF 방어에 더 안전)
- `qna-service/Dockerfile`·`railway.json`·`.dockerignore` 삭제 → 루트
  `Dockerfile.qna` 하나로
- 정적파일은 `CompressedStaticFilesStorage` 유지 (Vite가 이미 콘텐츠 해시를
  붙이므로 Manifest 불필요)
- master에서 온 `XFrameOptionsMiddleware`·`SECURE_SSL_REDIRECT`는 좋은 추가라
  그대로 채택

**[실측] 2026-08-11 현재도 유지되고 있다**: `corsheaders` 0건,
`qna-service/Dockerfile`·`railway.json` 없음, `Dockerfile.qna` 있음.

**병합 기법(다른 세션과 공존):** 그 시점에 다른 세션이 `settings.py`를 미커밋
상태로 편집 중이었다. 그래서 **워킹 트리는 건드리지 않고 인덱스에만** 내 해소본을
넣어 커밋했다 — `git hash-object -w` → `git update-index --cacheinfo`. 남의
변경을 삼키지 않고 병합만 끝내는 방법이니 기억해둘 만하다.

### 2-4. 강의자료 뷰어 = 실제 PDF 원본

사용자 지적: "OCR로 긁은 것처럼 텍스트만 보인다."

원래 설계는 의도적이었다 — `ClassMaterial` 주석에 *"강의자료는 교수 저작물이라
학생끼리 공유하면 저작권 침해다. 원본을 서버에 쌓지 않는 편이 낫다"*. 사용자가
원본 표시를 택했으므로 그 결정만 뒤집었다. **열람 권한(올린 본인만)은 그대로.**

- **DB에 저장했다** (`original_pdf = BinaryField`, 커밋 `1a3bf0a`).
  파일 시스템이 아닌 이유: **Railway 컨테이너 디스크는 재배포마다 초기화된다.**
  볼륨을 붙이면 되지만 그건 또 계정 주인에게 부탁해야 하는 일이다. 업로드는
  **20MB 제한**.
- 엔드포인트 `GET /api/classes/{id}/materials/{week}/file` — `application/pdf`,
  `Content-Disposition: inline; filename*=UTF-8''…`(한글 파일명), 소유자만.
  파일 없으면 404(500 아님).
- 상세 응답에 `has_file`(bool), `file_url`(string|null) 추가. 바이트는 어떤
  JSON에도 실리지 않는다.
- 프론트는 `pdfjs-dist` v6로 캔버스 렌더 + 텍스트 레이어에 근거 하이라이트.
  `has_file`이 false거나 로딩 실패면 **기존 텍스트 렌더로 폴백**(원본 없는 옛
  자료가 실제로 DB에 있다).

---

## 3. 검증된 코드 구조 / 계약

### 3-1. API 계약 (프론트가 의존하는 것)

- 목록 엔드포인트는 **맨 배열**(`/classes/mine`, `/classes/{id}/related-offerings`).
  질문 목록만 **페이지네이션 봉투** `{count, next, previous, results}`.
- **경로 끝에 슬래시 없음.** 모든 호출은 `src/api.js`의 `api()`를 통과해야
  한다(직접 `fetch` 금지) — CSRF 헤더·에러 규약이 거기 있다.
- `api()`는 비GET에 `X-CSRFToken`을 싣고, 실패 시 `ApiError(status, data)`를
  던진다. 비JSON 본문(502 HTML 등)에서 `JSON.parse`가 터지지 않도록 try/catch
  폴백이 들어 있다 — **지우지 말 것.**
- 질문 본문 최대 2000자, 주차는 1~16(범위 밖·비정수 전부 400).

### 3-2. 인증

- Django 세션 인증(토큰 없음). `login()`의 `rotate_token`이 `csrftoken` 쿠키를
  발급하고, 프론트가 그 값을 헤더로 되돌려준다.
- `auth.jsx`의 `me`는 **3상태**: `undefined`=불러오는 중, `null`=비로그인,
  객체=로그인. 이 구분이 `RequireAuth`의 전부다.
- 프록시 뒤 Origin 검증 때문에 `SECURE_PROXY_SSL_HEADER` 필수.
  `CSRF_TRUSTED_ORIGINS`는 콤마 구분이고 **콤마 뒤 공백 금지**.

### 3-3. 401 vs 403 분리 — 깨뜨리면 학생이 로그아웃된다

여기가 이 세션에서 가장 미묘했던 부분이다.

DRF의 `SessionAuthentication`은 `WWW-Authenticate` 헤더가 없어서 **미인증도
403**으로 내려준다. 그래서 세션 만료를 403으로 감지하도록 만들었더니,
`qna/permissions.py`가 던지는 **권한 거부도 403**이라 —

> `PermissionDenied("수강 중인 수업만 볼 수 있습니다.")`

— **수강하지 않은 수업을 열면 로그아웃돼 버리는 회귀**가 났다. 데모 시나리오
(미수강 403)와 정면 충돌.

해결: `config/exception_handler.py`가 `NotAuthenticated`/`AuthenticationFailed`
**만** 401로 정정하고 나머지(`PermissionDenied`, 404, validation, throttling)는
그대로 통과시킨다. 프론트는 **401에만** 전역 로그아웃한다. 추가 안전장치로
`/auth/login`·`/auth/signup`·`/auth/me`는 제외 집합(`AUTH_ENDPOINTS`)에 있다 —
없으면 로그인 실패가 상태를 지우는 루프가 된다.

기대 상태코드를 바꾼 백엔드 테스트는 **미인증 케이스 2건뿐**
(`test_me_requires_login`, `test_search_requires_login`). `PermissionDenied`
테스트 5건은 403 그대로다.

### 3-4. 도메인 모델

- **5필드 복합키**: `(year, semester, course_code, section, dept)`.
  **[이월]** 실제 xlsx 2,529행/95학과/중복 0으로 검증됐고, 학수번호 `009954`는
  컴퓨터공학과+정보보호학과가 공유한다 → **학과 칩이 화면에서 구분을 짊어진다.**
- **계보(lineage)** = `course_code + dept`. 지난 학기 질문 열람 게이트가 이걸
  쓴다(현재 학기 등록과는 별개 규칙).
- `schedule`은 **원문 문자열 그대로** 저장. 쪼개면 5필드 유일성이 깨진다.
- 학기·주차는 날짜로 추론하지 않고 설정 하나로 정의한다:
  `CURRENT_SEMESTER = (2026, "2학기")`,
  `SEMESTER_START = {(2026,"2학기"): date(2026,9,1)}`.
  **[실측]** 세종대 공식 학사일정(`sejong.ac.kr/kor/academics/academic-calendar.do`)에
  `09.01 2학기 개강` — 임시값이 실제와 일치해서 날짜 변경은 없었고 근거 주석만 넣었다.
- `ClassMaterial`은 **수업이 아니라 올린 사람에게 매인다**(저작권). 원본은
  본인만 보고, 그 자료를 근거로 만들어진 질문·답변만 수업 단위로 공유된다.
  → **다른 계정으로는 남의 자료가 안 보인다.** 데모 세팅할 때 이걸 잊으면
  "왜 자료가 없지?"로 헤맨다.
- LLM은 `qna/services/answer.py`에 격리(Gemini). 실패 시 `None`을 반환하고
  규칙 기반 폴백은 없다 → 화면엔 "답변 준비 중"으로만 보인다.

### 3-5. Vite 개발 프록시 CSRF 함정 (다른 세션이 잡음, 여기 기록만)

Vite(:5173)가 `/api`를 :8000으로 프록시하면서 `Origin: localhost:5173`을 그대로
넘겨 Django CSRF Origin 검사가 거부한다. **교묘한 건 로그인은 통과한다는 것** —
로그인 시점엔 세션이 없어 DRF가 CSRF 검사를 아예 안 탄다. 그래서 로그인까지
멀쩡하고 그 다음 POST가 전부 403이 된다. `config/settings_helpers.py`의
`trusted_csrf_origins()`가 DEBUG일 때만 Vite 오리진을 신뢰하도록 고쳤다.

---

## 4. 배포 — 남은 것은 클릭 2개

**[실측] Railway는 사용자 계정이 아니다.** CLI를 깔아봤지만
(`railway 5.35.0`) 로그인이 브라우저 인증이라 에이전트가 통과할 수 없다.

**루트에 `railway.json`을 넣는 우회는 쓰면 안 된다** — AR 챗봇 서비스가 루트
`Dockerfile`을 쓰므로 그 빌드를 가로챈다.

계정 주인에게 부탁할 것(문자 초안은 대화 기록에 있음):

1. Railway → Q&A 서비스 → Settings → Build
   - **Root Directory**: `qna-service` → **비우기**
   - **Dockerfile Path**: `Dockerfile.qna`
2. 환경변수에서 **`CORS_ALLOWED_ORIGINS` 삭제**(이제 안 씀). 나머지 유지:
   `DJANGO_SECRET_KEY`(없으면 부팅이 죽도록 만들어 뒀다),
   `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `GEMINI_API_KEY`
3. **순서 주의**: 설정 변경과 master 머지는 붙여서 해야 한다. 지금 Railway가
   보고 있는 `qna-service/Dockerfile`을 삭제했기 때문에, 사이에 배포가 한 번
   실패할 수 있다(자연히 복구됨).
4. 여유 있을 때: AR 서비스의 Watch Paths를 `arnav-server-starter/**` + `Dockerfile`로
   좁혀 Q&A 커밋마다 재빌드되는 낭비를 막기.
5. 시드 적재(학기당 1회):
   `railway run python manage.py import_official_timetable "/seed/2026-2강의시간표(한국어)_20260730.xlsx" --year 2026 --semester 2학기`
   → 기대 `생성 2529건, 갱신 0건`
6. **실 Gemini 답변이 오는지 반드시 눈으로 확인.** 키 오류·모델명 오타·리전
   제한이 전부 "답변 준비 중"으로만 보여서 무키 상태와 구분이 안 된다. 계속
   "준비 중"이면 Railway 로그에서 `답변 생성 실패` 예외를 본다.

**[실측] 컨테이너는 실제로 뜬다** (병합 HEAD를 클린 워크트리에서 빌드):
정적파일 157개 수집, `/` 200, `/enroll` 200(SPA 폴백), `/static/assets/*.js` 200,
`/api/classes/mine` 401, 정상 종료 1초.

---

## 5. 로컬 실행 · 데모 (실측 절차)

프로덕션과 같은 경로(단일 오리진)로 띄우는 것이 가장 안전하다. 이러면 Vite
프록시가 없어 CSRF 문제 자체가 발생하지 않는다.

```bash
cd qna-service/frontend && npm run build
cd .. && python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py runserver 127.0.0.1:8000 --noreload
# → http://127.0.0.1:8000
```

**함정 3개 — 전부 이 세션에서 실제로 밟았다:**

1. **`DJANGO_DEBUG=True`가 필요하다.** `SESSION_COOKIE_SECURE = not DEBUG`라서
   http에서는 DEBUG가 아니면 세션 쿠키가 붙지 않고 로그인 직후 403이 난다.
   `qna-service/.env`에 이미 `DJANGO_DEBUG=True`가 있다.
2. **프론트를 다시 빌드하면 Django를 재시작해야 한다.** WhiteNoise가 기동
   시점에 정적파일 목록을 캐시하므로, 재빌드만 하면 새 해시 번들이 404가 난다.
   (한참 헛돌게 만든 원인이다.)
3. **포트 8000을 다른 세션이 잡고 있으면 옛 코드가 응답한다.** 새로 띄운
   서버가 조용히 밀려서, 코드에 있는 라우트가 404로 보인다. 확인:
   ```powershell
   Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
     ForEach-Object { "$($_.ProcessId) | $($_.CreationDate) | $($_.CommandLine)" }
   ```
   `runserver 8000`(다른 세션 스타일)과 `runserver 127.0.0.1:8000`(내 스타일)이
   섞여 있으면 그게 원인이다.

### 데모 계정 · 데이터 [실측 2026-08-10]

| | |
|---|---|
| 학번 | `22011815` / 비밀번호는 **여기 적지 않는다**(아래 주의 참고) |
| 등록 수업 | **알고리즘** (신동규/컴퓨터공학과), offering id `2530` |
| 자료 | 5주차·1주차에 「강의05-우선순위 큐.pdf」 14쪽 |
| 계보 | 2025-2학기 같은 과목(id `2531`)에 선배 질문 6건 |
| 카탈로그 | 실제 시간표 2,531행 |

- 원본 PDF는 `C:\Users\shjsh\Desktop\강의05-우선순위 큐.pdf`에 있다. DB에 넣는
  방법은 `ClassMaterial.original_pdf`에 바이트를 직접 대입하면 된다.
- `90000001`(서현정)도 데모 계정이다. 원래 값을 몰라서 내가 비밀번호를 바꿔
  놓았다 — 다른 세션이 특정 비밀번호를 문서에 적어뒀다면 그쪽이 맞다.

> ⚠️ **비밀번호는 이 문서에서 걷어냈다 (2026-08-11).** 이 폴더를 커밋하기로
> 하면서 확인해 보니 실계정 학번과 비밀번호가 평문으로 적혀 있었다. 커밋된
> 비밀번호는 히스토리 재작성 없이는 못 지운다. 값이 필요하면 로컬 DB에서
> `python manage.py changepassword <학번>`으로 다시 정하고, **이 문서에는 다시
> 적지 않는다.** 로컬 스모크용 계정은 `90000003`이고 그 비밀번호는
> `2026-08-11-qna-grounding-and-web-answer-context.md` §9에 남아 있다 —
> 그쪽도 같은 이유로 정리 대상이다.
- 자료가 안 보이면 십중팔구 **소유자 문제**(3-4 참고)다.

### 브라우저로 실제 검증하는 방법

jsdom은 캔버스를 래스터화하지 못해서 PDF 렌더는 테스트로 증명할 수 없다.
시스템 Edge를 헤드리스로 붙이면 된다(브라우저 다운로드 없음):

```bash
npm i -D playwright-core     # 진단 끝나면 npm uninstall 로 지웠다
# chromium.launch({ channel: "msedge", headless: true })
# page.on("console"/"pageerror"/"requestfailed") 를 모아 찍는다
```

프로브 스크립트 두 개가 스크래치패드에 남아 있다(`probe.mjs`, `probe2.mjs`):
로그인 → 수업 진입 → 캔버스/폴백문구/mark 개수 세기 → 뷰어만 스크린샷.
**로그인 필드는 placeholder가 아니라 `<label>`이다** — `getByLabel("학번")`.

---

## 6. pdf.js v6 함정 모음

전부 이 세션에서 실제로 부딪힌 것이다. 다음에 pdf.js를 만지면 여기부터 보라.

1. **`getDocument`가 문자열 URL을 거부한다.**
   `getDocument(url)` → `Error: getDocument - expected either 'data', 'range',
   or 'url' parameter.` **반드시 `getDocument({ url })`.**
   → 이 실패가 `catch`에 삼켜져 화면엔 폴백 문구만 떴다. 그래서 catch에
   `console.error`를 남겨뒀다 — **지우지 말 것.** 없으면 진단이 불가능하다.
2. **테스트가 이 버그를 고정하고 있었다.** 문자열 호출을 정답으로 단언하고
   있어서 초록불인데 브라우저에선 100% 실패했다. 모킹 테스트는 "호출 형태"를
   단언할 때 실제 라이브러리 계약과 어긋날 수 있다.
3. **텍스트 레이어 CSS가 없으면 글자가 까맣게 겹쳐 보인다.** pdf.js는 위치만
   style로 박아주고 색은 CSS에 맡긴다. `src/pages/materialViewer.css`에
   분리해 뒀다(전역 `styles.css`에 넣지 않은 이유: pdf.js 전용 규칙이고 Genesis
   토큰과 무관하며, 그 파일은 다른 세션이 자주 만진다).
4. **`--total-scale-factor`를 컨테이너에 심어야 한다.** (v6 변수명. 예전
   `--scale-factor`가 아니다.) 없으면 글자가 좌상단에 뭉쳐 하이라이트가
   엉뚱한 곳에 찍힌다.
5. **워커는 모듈 워커다.** pdf.js가 `new Worker(t, {type:"module"})`로 만든다.
   Vite `?url` import로 번들에 포함시켜야 한다(CDN은 배포에서 조용히 깨진다).
   `src/pages/pdfWorker.js`가 그 배선이다.
6. **`import("pdfjs-dist")`는 동적이어야 한다.** 모듈 평가 시점에 `DOMMatrix`
   같은 브라우저 전역을 참조해서, 최상단 정적 import는 PDF를 쓰지 않는 화면의
   jsdom 테스트까지 깨뜨린다.
7. **하이라이트 매칭은 공백을 무시해야 한다.** 추출 텍스트는 띄어쓰기가
   깨지고("PQ-Sort의일종") 인용은 자연스럽게 띄어 쓰며, 한 인용이 여러 텍스트
   아이템에 걸친다. 서버 쪽 참조 구현이
   `qna-service/qna/services/material.py`의 `locate_evidence`이고, 프론트는
   `src/pages/materialEvidence.js`에서 같은 전략(공백 무시 + 조각 분할)을
   텍스트 아이템 배열 위에 반복한다.

**[실측] 최종 확인:** 「삽입 정렬은 언제 유리한가요?」 클릭 → 13쪽 자동 이동
→ 「초기 리스트가 완전히 또는 거의 정렬된 경우」 구간에 mark 19개가 원본 위에
찍혔다. 스크린샷으로 눈으로 확인했다.

---

## 7. 다중 세션 사고 기록 — 같은 레포에 세션이 여러 개면 반드시 읽어라

이번에 실제로 손해가 난 지점들이다.

- **미커밋 파일은 절대 건드리지 마라.** `git add`하면 남의 미완성 RED 테스트가
  함께 커밋된다. 서브에이전트를 보낼 때는 **금지 파일 목록을 프롬프트에 박아서**
  보냈고, 그게 실제로 사고를 막았다.
- **한 파일을 동시에 편집하면 순간적으로 깨진 상태가 관측된다.** 상대가
  `trusted_csrf_origins` 호출을 먼저 넣고 import를 나중에 넣는 찰나에 테스트가
  `NameError`로 죽었다.
- **병합이 걸려 있는 동안 상대가 커밋하면 남의 머지가 내 이름으로 완료된다.**
  그래서 워킹 트리를 놔두고 인덱스만 갱신하는 방법을 썼다(2-3 참고).
- **이미지 오염:** 중단된 서브에이전트가 더티 트리로 `docker build`를 다시
  해서, 다른 세션의 미커밋 코드(pypdf 미설치)가 들어간 이미지가 만들어졌다.
  → 검증 빌드는 **임시 워크트리(`git worktree add --detach HEAD`)**에서 해야
  커밋된 코드만 들어간다.
- **포트 충돌**은 5-3에 적었다.

## 8. 규약 (어기면 리뷰에서 되돌려야 한다)

- **커밋 메시지**: `feat(qna) : 한국어 제목` — **콜론 앞에 공백**. 트레일러
  `Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>`.
  `git log`에 옛 규칙(`feat(qna):` 공백 없음)이 섞여 있으니 따라하면 틀린다.
- **`git commit --amend` 금지.** (예외는 node_modules 사고 때 이미 소진했다.)
- **`git add -A` / `git add .` 금지.** 항상 경로를 명시.
- **파일 쓰기는 Write/Edit 도구로만.** PowerShell/Bash 히어독으로 쓰면 한글이
  깨지고 BOM이 붙는다 — 실제로 Task 1에서 한 번, `config/urls.py` BOM으로 또
  한 번 사고가 났다.
- **스테이징 금지 대상**: `node_modules`(한 번 5,099개 파일 53MB를 커밋하는
  사고가 있었다), `db.sqlite3`, `staticfiles/`, `frontend/dist/`.

## 9. 실측 수치 — 시효 주의

| 시점 | 백엔드 | 프론트 |
|---|---|---|
| 2026-08-10 (내 마지막 실측) | **121 passed** | **81 passed** |

**[주의]** 그 이후 다른 세션들이 대화 패널·웹 검색 출처·개념 아카이브·줄 고르기
인용 등을 추가했다. **위 숫자는 이미 낡았다.** 새 세션은 반드시 직접 돌려서
기준선을 다시 잡을 것:

```bash
cd qna-service && python -m pytest -q
cd qna-service/frontend && npm test
```

## 10. 지금 상태 / 다음 단계

**[실측 2026-08-11]**

- HEAD `0762699`, 브랜치 `feat/qna-service`, **origin/master 대비 미푸시 커밋 8개**,
  변경 파일 25개.
- 워킹 트리에 **다른 세션의 미커밋 작업이 많다** — `ConversationPanel`,
  `AnswerSources`, `websearch.py`, 마이그레이션 `0009_answer_source_answer_web_sources`
  등. **건드리지 말 것.**

남은 일:

1. **[사용자 요청, 중단됨] Q&A 위에 챗봇 얹기 계획.** 사용자 지시: *"주된
   main은 qna로 가자."* 즉 챗봇은 Q&A를 대체하는 게 아니라 그 위에 얹는
   보조 경로다. 계획 수립 전에 `2026-08-11-qna-followup-context.md`의
   "이어서 묻기" 설계와 반드시 대조할 것 — 주제가 겹친다.
2. Railway 대시보드 전환(4장) — 계정 주인 몫.
3. 미푸시 커밋 푸시. 다른 세션 작업이 함께 올라가므로 그쪽이 커밋을 끝낸 뒤에
   하는 게 깔끔하다.
4. **Genesis 디자인 채택은 이슈 #2 §9와 어긋난다** — PR 리뷰에서 팀 합의가
   필요하다는 메모가 설계 문서 §8에 남아 있다. 아직 미해결.

## 11. 사용자 취향 (이 세션에서 관찰)

- **"쉽게 설명해"를 자주 요청한다.** 표·비유·짧은 문장을 선호하고, 전문용어를
  늘어놓으면 다시 묻는다. 다만 **근거는 원한다** — 실측값·명령 출력·스크린샷을
  보여주면 바로 넘어간다.
- **전제를 의심한다.** "왜 두 레포를 바라보게 하려는 거야?", "왜 한 집이 맞다고
  생각해?" 처럼 이유를 캐물으므로, 권고에는 반대 논거와 뒤집히는 조건까지 함께
  적는 게 잘 통했다.
- **위임형이다.** "이젠 나에게 물어보지 말고 그냥 너가 다 진행하고 보고서에
  명시해놔" — 판정은 직접 내리고 근거를 기록으로 남기는 방식을 원한다. 다만
  **설계가 갈리는 분기**(저작권 있는 원본을 서버에 둘지 등)는 물어보는 게 맞았다.
- 결과를 **직접 눈으로 보고 싶어한다.** 로컬로 띄워 보여주는 흐름을 반복적으로
  요구했다.
