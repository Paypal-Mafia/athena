<a id="readme-top"></a>

<!-- PROJECT SHIELDS -->
<div align="center">

[![Python][python-shield]][python-url]
[![Django][django-shield]][django-url]
[![DRF][drf-shield]][drf-url]
[![React][react-shield]][react-url]
[![Vite][vite-shield]][vite-url]
[![Tests][tests-shield]](#-테스트)

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1>📚 QnA Service</h1>

  <p align="center">
    <b>강의자료에 근거를 대는 수업별 Q&A</b>
    <br />
    답변의 모든 인용문은 원문에서 <i>실제로 되찾아지는지</i> 서버가 검증한다 —
    <br />
    "자료에 근거한다"는 주장이 말이 아니라 코드다.
    <br />
    <br />
    <b>근거 성립률 100%</b> · <b>지연 p50 1.3초</b> · <b>테스트 481개</b> — 전부 재서 얻은 숫자다.
    <br />
    <br />
    <a href="qna-service/README.md"><strong>운영 문서 보기 »</strong></a>
    <br />
    <br />
    <a href="#-시작하기">시작하기</a>
    &middot;
    <a href="#-품질을-어떻게-재는가">품질 평가</a>
    &middot;
    <a href="docs/qna/2026-08-10-decisions.md">판단 기록</a>
  </p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>목차</summary>
  <ol>
    <li><a href="#-프로젝트-소개">프로젝트 소개</a></li>
    <li><a href="#-pain-point--how-to-solve">Pain Point → How to Solve</a></li>
    <li><a href="#-기술-하이라이트">기술 하이라이트</a></li>
    <li><a href="#-핵심-기능">핵심 기능</a></li>
    <li><a href="#-동작-원리">동작 원리</a></li>
    <li><a href="#-기술-스택">기술 스택</a></li>
    <li><a href="#-시작하기">시작하기</a></li>
    <li><a href="#-사용법">사용법</a></li>
    <li><a href="#-품질을-어떻게-재는가">품질을 어떻게 재는가</a></li>
    <li><a href="#-실측으로-내린-결정들">실측으로 내린 결정들</a></li>
    <li><a href="#-테스트">테스트</a></li>
    <li><a href="#-프로젝트-구조">프로젝트 구조</a></li>
    <li><a href="#-배포">배포</a></li>
    <li><a href="#-문서">문서</a></li>
    <li><a href="#-데이터-규칙">데이터 규칙</a></li>
  </ol>
</details>

---

## 🎯 프로젝트 소개

수업 중에 손을 들기 어려운 질문을, 학생이 **강의자료에 대고** 묻는 서비스다.
모델은 답과 함께 **원문 인용문과 페이지 번호**를 내고, 화면은 그 구간을 왼쪽
자료 뷰어 위에 하이라이트로 칠한다.

여느 챗봇과 다른 점은 하나다:

* **인용문이 원문에서 실제로 찾아지는지 서버가 검증한다.** 모델이 자료에 없는
  문장을 지어내면 원문에서 되찾을 수 없다 — 환각이 그대로 실패로 잡힌다.
* **못 찾으면 정확한 모델로 되묻는다** (캐스케이드). 그래도 근거가 없으면 화면이
  "강의자료 밖"이라고 정직하게 표시한다.
* **프롬프트·모델을 고칠 때마다 30문항 · 6지표로 잰다.** "좋아진 것 같다"가 아니라
  숫자로 말한다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 💡 Pain Point → How to Solve

> **수업을 들으면서 LLM에게 물어보면, 답을 기다리는 사이에 교수님의 진도를 놓친다.**
> 그렇다고 대충 빠른 답을 받으면 이번엔 교재와 다른 소리를 한다.
> 원하는 것은 하나다 — **수업 자료에 근거하면서, 최대한 빠르고, 퀄리티 있는 답변.**
> 그리고 그 셋은 보통 서로를 맞바꾼다.

이 서비스의 모든 설계는 이 트레이드오프를 깨는 데서 나왔다.

| Pain | How to Solve | 결과 |
|---|---|---|
| ⏱️ **답을 기다리다 진도를 놓친다** | 빠른 dLLM이 먼저 답하는 **2-모델 캐스케이드**. 병렬 디코딩이라 순차 생성보다 2배 빠르다 | 지연 p50 **2,184 → 1,303ms** |
| 📖 **빠른 답은 교재와 다른 소리를 한다** | 빠른 모델의 인용문을 **원문에서 역탐색**해, 안 찾아지면 그 답을 버리고 정확한 모델로 되묻는다. 심판(검증기)은 하이라이터를 재사용해 비용 0 | 근거 성립률 **82.7% → 100%** |
| 🤔 **"근거 있다"는 말을 어떻게 믿나** | 근거 구간을 자료 위에 **하이라이트로 칠해서** 보여준다. 검증을 통과 못 한 답은 근거 있는 답처럼 보이지 않게 칩(`강의자료 밖`)으로 가른다 | 환각이 화면에서 위장 불가 |
| 🧮 **자료의 표·수식에서 유독 틀린다** | 원인은 모델이 아니라 추출기였다 — Symbol 폰트 기호 복구 + 레이아웃 보존 텍스트로 해결. 멀티모달(지연 4.2배)은 재보고 버렸다 | visual 정확도 **75 → 100%**, 지연 증가 0 |
| 🔄 **질문하느라 수업 흐름이 끊긴다** | 질문을 **슬라이드 위에 메모로 꽂아두고** 수업을 계속 듣는다. 답은 준비되는 대로 그 자리에 붙고, 복습 때 캔버스에서 자료·근거와 함께 다시 본다 | 기다림이 UX에서 사라진다 |

"수업 중 몇 초 안에 답 받고 복귀"가 이 서비스의 전제라서, 정확도를 12.5%p 올려주는
멀티모달조차 지연 4.2배라는 이유로 기각됐다 — 판단의 기준선이 항상 이 pain point였다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 🏆 기술 하이라이트

이 레포가 기술적으로 내세우는 것들. 각각의 근거 수치와 과정은
<a href="#-실측으로-내린-결정들">실측으로 내린 결정들</a>과
[판단 기록](docs/qna/2026-08-10-decisions.md)에 전부 남아 있다.

| | 무엇이 특별한가 |
|---|---|
| 🔍 **환각이 지표가 아니라 런타임 이벤트다** | 보통의 RAG는 "근거를 댄다"에서 끝난다. 우리는 모델이 낸 인용문을 **원문에서 역탐색**해, 안 찾아지면 그 답을 그 자리에서 기각한다. 화면 하이라이터로 만든 코드가 그대로 검증기다 |
| ⚖️ **심판이 공짜라서, 지연과 정확도를 둘 다 이겼다** | 위 검증기의 비용이 0이라 가능한 설계 — 빠른 dLLM(Mercury)이 먼저 답하고 검증 실패한 20%만 정확한 모델로 되묻는다. 지연 p50 **2,184 → 1,303ms(-40%)** 와 근거 성립률 **98.7 → 100%** 를 동시에. 보통은 맞바꾸는 두 값이다 |
| 🔬 **SOTA를 붙이는 대신, 재보고 버렸다** | 멀티모달은 정확도 +12.5%p를 주지만 지연 4.2배·토큰 4.6배였다. 그 측정이 근본 원인을 파게 했고 — 수식 기호는 사라진 게 아니라 **Symbol 폰트 사설영역(U+F0xx)에 숨어 있었다** — 매핑표 하나로 **지연 증가 0에 정확도 100%**. 재봤기 때문에 안 붙일 수 있었다 |
| 📏 **잣대를 기능보다 먼저 만들었다** | 평가 파이프라인(30문항·6지표)이 첫 실행에서 우리 버그를 잡았고(성립률 90.9→100%), layout 추출이 성립률을 **100→68%로 무너뜨린 회귀**를 눈에 보이게 했다. 잣대가 없었으면 "정확도가 올랐다"만 보고 넘어갔을 것이다 |
| 📸 **판독 결과를 믿지 않는 시간표 판독** | 에브리타임 캡처를 비전 모델로 읽어 수강 과목을 등록한다 — 단, **읽은 것을 그대로 믿지 않는다.** 자동 확정은 후보가 1개로 좁혀지고 캡처의 요일·시간이 그 강좌 시간표와 **왕복으로 일치**할 때만. 이름·시간표가 같아 **강의실만이 판별자인 518개 강좌**(캡스톤 6반 등)에서는 미리 체크조차 꺼둔다 — 강의실 한 글자 오독이 곧 다른 교수님 수업 오등록이 되는 자리라서. 확인 수단이 없는 것(`null`)과 확인했더니 틀린 것(`false`)도 가른다. 이미지는 저장하지 않는다 |
| 📐 **규율이 아니라 테스트가 지킨다** | "캐시 구간에 질문·이력 금지"(캐시는 조용히 깨진다), "포털 비밀번호 저장 금지"(DB를 실제로 뒤진다), "두 벌 텍스트를 합치지 말 것", "호버색 대비 ≥ 1.10:1"(CSS를 읽어 계산) — 481개 테스트가 숫자가 아니라 **불변식**이다 |
| 🧭 **모든 결정에 되돌리는 법이 붙어 있다** | 혼자 내린 판단 전부를 무엇을/왜/버린 대안/되돌리는 법 네 칸으로 기록했다. 채택하지 않은 것(멀티모달, dLLM 단독, layout 단일본)도 코드와 함께 남아 플래그 하나로 재현된다 |

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## ✨ 핵심 기능

| 기능 | 설명 |
|---|---|
| 📌 **근거 하이라이트** | 답변 인용문의 위치를 서버가 원문 좌표로 계산, pdf.js 뷰어 위에 칠한다 |
| 🖼️ **캔버스 화면** | 슬라이드를 무대에 펼치고 그 위에 질문 메모를 꽂는다 — 팬·줌은 라이브러리 없이 직접 구현 |
| ⚡ **2-모델 캐스케이드** | 빠른 dLLM(Mercury)이 먼저 답하고, 인용문 검증에 실패할 때만 Gemini로 되묻는다. 지연 p50 **2,184ms → 1,303ms**, 근거 성립률 **100%** |
| 🌐 **자료 밖 질문 2단계** | 자료에서 근거를 못 찾으면 자료 밖 지식으로 다시 답한다. 화면 칩이 `인터넷 검색`(출처 링크) / `강의자료 밖`을 구분한다 |
| 🔤 **수식 기호 복구** | PowerPoint가 Symbol 폰트로 넣은 `←` `≥` `⌊⌋` 등이 PDF 사설영역(U+F0xx)에 숨는 것을 매핑표로 복구 — visual 문항 정확도 **75% → 100%**, 지연 증가 0 |
| 🎓 **세종대 재학생 확인** | 가입 시 1회, 포털 자격증명으로 구성원 판정. **비밀번호는 저장하지 않는다** (테스트가 DB를 실제로 뒤져 확인) |
| 📅 **시간표 캡처 등록** | 에브리타임 캡처를 올리면 수강 과목 후보를 제안 — 읽고 바로 등록하지 않고 사람이 확인한 것만 등록한다 |
| 📊 **평가 파이프라인** | `manage.py evaluate` — 30문항 · 6지표, 모델 이름만 바꿔 어떤 모델이든 같은 잣대로 잰다 |

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## ⚙️ 동작 원리

```mermaid
flowchart TD
    Q[학생 질문] --> R["검색 (2-gram)<br/>이번 주차 자료 → 실패 시 다른 주차"]
    R --> P["계층화 프롬프트<br/>전역 / 수업 / 주차 / 질문<br/>(캐시 구간은 테스트가 지킨다)"]
    P --> F["⚡ 빠른 모델 (Mercury dLLM)<br/>*허용된 학번만*"]
    F --> V{"인용문이 원문에서<br/>되찾아지는가?"}
    V -- 성립 --> A[답 + 페이지 + 하이라이트 좌표]
    V -- 실패 --> G["🎯 정확한 모델 (Gemini)로 되묻기"]
    G --> V2{근거 성립?}
    V2 -- 성립 --> A
    V2 -- "모델 스스로 '자료에 없다'" --> W["🌐 2단계: 자료 밖 지식으로 답변<br/>(검색 가능하면 출처 링크 동봉)"]
    W --> A2["답 + '강의자료 밖' 칩"]
```

설계의 뼈대 세 가지:

1. **검증기는 공짜다.** 화면에 근거를 칠하려고 만든 `locate_evidence`가 그대로
   답변 검증기가 된다 — 캐스케이드의 심판 비용이 0이라, 보통 맞바꾸는
   지연과 정확도를 **둘 다** 이겼다.
2. **텍스트는 두 벌이다.** 같은 PDF에서 읽기 순서용(`pages`, 하이라이트·화면)과
   레이아웃 보존용(`layout_pages`, 모델 프롬프트)을 따로 뽑는다. 한 벌로 합치면
   표가 뭉개지거나 인용 매칭이 죽는다 — 테스트로 못 박아뒀다.
3. **프롬프트는 계층이다.** `prompt_layers()`가 전역/수업/주차/질문 계층을 내고,
   캐시 구간에 질문·이력이 섞이면 테스트가 막는다. 캐시는 조용히 깨지기 때문이다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 🛠 기술 스택

**백엔드**

* [![Django][django-shield]][django-url] + [![DRF][drf-shield]][drf-url] — API 서버, 세션 인증
* [![Python][python-shield]][python-url] — pypdf(텍스트 추출 + Symbol 폰트 복구), openpyxl(공식 시간표 임포트)
* LLM — Gemini(`google-genai`) 기본, Mercury dLLM(OpenAI 호환) 캐스케이드, `--model` 플래그로 교체 가능

**프론트엔드**

* [![React][react-shield]][react-url] + [![Vite][vite-shield]][vite-url] + React Router
* [![pdf.js][pdfjs-shield]][pdfjs-url] — 자료 뷰어 + 텍스트 레이어 위 근거 하이라이트
* 상태 관리·UI 라이브러리 없음 — 캔버스 팬·줌까지 직접 구현

**인프라**

* Railway + Docker (단일 컨테이너: Django가 빌드된 프론트를 WhiteNoise로 서빙)
* PostgreSQL (Railway 주입) / 로컬은 SQLite

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 🚀 시작하기

### 사전 준비

* Python 3.11+ · Node.js 22+
* [Gemini API 키](https://aistudio.google.com/) — 없어도 서버는 뜬다 (답변 없이 질문만 저장, "답변 준비 중" 표시)

### 설치

터미널 2개로 백엔드·프론트를 각각 띄운다.

1. 저장소를 받는다
   ```sh
   git clone https://github.com/Paypal-Mafia/arnav-server.git
   cd arnav-server/qna-service
   ```
2. 환경 파일을 만든다 — http에서 세션 쿠키가 동작하려면 `DJANGO_DEBUG=True` 필수
   ```sh
   cp .env.example .env
   # GEMINI_API_KEY=<발급받은 키>
   ```
3. 백엔드 (터미널 ①)
   ```sh
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py import_official_timetable \
       "../arnav-server-starter/data/seed/2026-2강의시간표(한국어)_20260730.xlsx" \
       --year 2026 --semester 2학기
   python manage.py runserver
   ```
4. 프론트 (터미널 ②) — `/api`는 :8000으로 프록시된다
   ```sh
   cd frontend
   npm install
   npm run dev        # → http://localhost:5173
   ```

> [!NOTE]
> Django(:8000)로 직접 접속하는 것은 프로덕션 경로다 — `npm run build` + `collectstatic` 후에만 동작한다.

### 환경변수 (전체 목록·설명은 [.env.example](qna-service/.env.example))

| 변수 | 기본 | 설명 |
|---|---|---|
| `GEMINI_API_KEY` | — | 답변 생성. 없으면 질문만 저장 |
| `QNA_MODEL` | `gemini-3.1-flash-lite` | 기본 답변 모델 |
| `QNA_JUDGE_MODEL` | `QNA_MODEL`의 기본값 | 충실도 심판 모델 (`evaluate --judge`에서만 쓴다) |
| `QNA_FAST_MODEL` | (꺼짐) | 캐스케이드의 빠른 모델. **비워두면 동작이 조금도 안 바뀐다** |
| `QNA_FAST_MODEL_USERS` | 전원 | 빠른 모델을 받을 학번 화이트리스트 (데모에서 발표자만 실험 경로에 두는 값) |
| `QNA_WEB_SEARCH` | `1` | 자료 밖 질문 2단계 답변. `0`이면 "자료에 없습니다"로 끝 |
| `QNA_SEJONG_AUTH` | `1` | 가입 시 재학생 확인. `0`이면 아무 학번으로나 가입된다 |
| `DATABASE_URL` | SQLite | Railway가 Postgres 주소를 자동 주입 |

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 📖 사용법

### 화면 흐름

1. **가입** — 학번 + 포털 비밀번호로 재학생 확인 (확인 후 비밀번호는 버린다)
2. **수강 과목 등록** — 검색으로 직접, 또는 `/enroll/timetable`에 에브리타임 캡처 업로드
3. **질문** — 수업 → 주차 자료를 열고 질문. 캔버스에서는 슬라이드 위 원하는 자리에 메모를 꽂는다
4. **답변 확인** — 근거 구간이 자료에 칠해진다. 칩이 없으면 자료 근거, `강의자료 밖`이면 모델 지식

### API

| 메서드 | 경로 | 설명 |
|---|---|---|
| `POST` | `/api/auth/signup` · `login` · `logout` | 가입(재학생 확인 포함) / 세션 로그인 |
| `GET` | `/api/auth/me` | 내 정보 |
| `GET` | `/api/classes/search` | 개설강좌 검색 |
| `POST` | `/api/classes/timetable-scan` | 시간표 캡처 → 수강 과목 후보 (이미지는 저장하지 않는다) |
| `POST/DELETE` | `/api/classes/<id>/enroll` | 수강 등록 / 취소 |
| `GET/POST` | `/api/classes/<id>/questions` | 질문 목록 / 새 질문 (답변 생성) |
| `GET` | `/api/classes/<id>/conversations` | 대화(문답 스레드) 목록 |
| `GET` | `/api/classes/<id>/materials/<week>` | 주차 자료 (페이지 텍스트 + 하이라이트 좌표) |
| `GET` | `/api/classes/<id>/materials/<week>/file` | PDF 원본 (업로더 본인만) |
| `GET` | `/api/semester/current` | 현재 학기 (학사일정 기반) |

### 관리 커맨드

```sh
python manage.py import_official_timetable <xlsx> --year 2026 --semester 2학기   # 공식 시간표 적재
python manage.py evaluate --set qna/eval/algorithms-week5-6.json --class-id <id> --owner <학번> --label baseline
python manage.py reextract_materials --dry-run    # 추출 로직을 고친 뒤 보관된 PDF에서 재추출
python manage.py sync_academic_calendar --dry-run # 학사일정 갱신 (스케줄러는 의도적으로 미등록)
python manage.py cache_probe --class-id <id> --owner <학번> --week 5              # 캐시 문턱 관측
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 📏 품질을 어떻게 재는가

프롬프트나 모델을 고칠 때마다 **30문항 · 6지표**로 잰다. 문항은 유형 4종 —
general 12 / followup 5 / **trap 5**(자료에 없으니 거절해야 정답) / **visual 8**
(표·수식·의사코드 — 텍스트 추출이 실제로 깨진 자리만 골랐다).

| 지표 | 무엇을 재나 | 정답지 |
|---|---|---|
| **근거 성립률** ⭐ | 인용문이 원문에서 실제로 찾아지는 비율 — **환각의 직접 신호** | 불필요 (자동) |
| 근거 정확도 | 모델이 고른 페이지가 정답 페이지인가 | 필요 |
| 답변 정확도 | 답 내용이 맞는가 (답이 하나로 정해지는 문항만) | 필요 |
| 거절 정확도 | 자료에 없는 질문에 근거를 대지 않는가 | 문항 설계에 포함 |
| 지연 p50/p95 · 토큰 · 캐시 hit | 사용자가 실제로 겪는 비용 (되묻기까지 합산) | 불필요 |

자세한 규칙(분모 설계, 문항 추가법)은 [qna/eval/README.md](qna-service/qna/eval/README.md).

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 🔬 실측으로 내린 결정들

이 프로젝트에서 가장 값진 산출물이다. 전체 기록(무엇을/왜/버린 대안/되돌리는 법)은
[docs/qna/2026-08-10-decisions.md](docs/qna/2026-08-10-decisions.md).

### ① 멀티모달을 재보고 → 더 싼 해법으로 갈아탔다

| | 텍스트만 | PDF 동봉 | **기호 복구 (채택)** |
|---|---|---|---|
| visual 답변 정확도 | 75.0% | 87.5% | **100%** |
| 지연 p50 | 2,177ms | 9,110ms (**4.2배**) | **~2,000ms (증가 0)** |
| 프롬프트 토큰 | 4,629 | 21,335 (4.6배) | 1.28배 |

멀티모달은 효과가 있었지만 9초는 "수업 중 몇 초 안에 답 받고 복귀"라는 전제를
깬다. 원인을 파 보니 기호는 사라진 게 아니라 **Symbol 폰트 사설영역(U+F0xx)에
남아 있었고 추출기가 버리고 있었다** — 두 자료 전수 조사에서 14종 83회
(`←` 48회, `≥`/`≤` 9회, `⌊⌋` 4회 …). 매핑표 하나로 같은 문제를 지연 없이 풀었다.
**재봤기 때문에 안 붙일 수 있었다.**

### ② diffusion LM을 실서비스 답변 경로에 넣었다 — 단독이 아니라 캐스케이드로

우리 캐스케이드의 첫 응답자는 **diffusion 언어 모델(Mercury 2)** 이다. 데모용
장식이 아니라 실제 답변 경로에 켜져 있고, `QNA_FAST_MODEL_USERS` 학번
화이트리스트로 운영 계정부터 이 경로를 쓴다 — 검증된 Gemini 단독 경로와
실험 경로를 계정 단위로 갈라서, 실사용과 안전을 동시에 가져간다.

**왜 dLLM이 더 빠른가 (이론).** 지금의 LLM은 자기회귀(autoregressive) —
다음 토큰이 직전 토큰들에 조건부라, 출력이 n토큰이면 **n번의 순차 forward
pass**가 필요하고 지연이 출력 길이에 비례한다. diffusion LM은 이미지
diffusion처럼 **시퀀스 전체를 노이즈에서 시작해 고정된 k번의 스텝으로 병렬로
다듬는다** (k ≪ n). 한 스텝에서 모든 위치의 토큰이 동시에 갱신되므로, 같은
하드웨어에서 지연이 출력 길이가 아니라 스텝 수에 묶인다.

```text
자기회귀:  [t₁] → [t₂] → [t₃] → … → [tₙ]      n번 순차 — 지연 ∝ 출력 길이
diffusion: [노이즈 시퀀스] ─(병렬 다듬기 × k)→ [완성]   k번 병렬 (k ≪ n)
```

실측도 이론과 맞았다 — 같은 문항에서 **2.09배** 빨랐다(1,047ms vs 2,184ms,
각 3회, 추론 강도까지 맞춘 공정 비교). 다만 공짜가 아니다: 병렬로 채우는
생성은 "원문의 한 구간을 왼쪽부터 그대로 옮기기"라는 순차적 제약에 약해
보인다 — 실패가 전부 삽입·혼입이었다(가설로만 기록). 그게 인용 검증과
캐스케이드가 필요한 이유다.

미리 못 박은 기준 — *"근거 성립률이 떨어지면 속도가 얼마든 채택하지 않는다"*
— 때문에 **단독 채택은 기각**했고, 대신 검증기 뒤에 세웠다:

| 각 3회 평균 | Gemini만 | Mercury(dLLM)만 | **캐스케이드 (채택)** |
|---|---|---|---|
| 근거 성립률 | 98.7% | 82.7% ❌ | **100%** |
| 답변 정확도 | 94.4% | 92.6% | **100%**¹ |
| 지연 p50 | 2,184ms | **1,047ms** | **1,303ms** |

Mercury가 지는 곳은 원문 그대로 복사 하나뿐인데, **그게 우리가 런타임에 공짜로
검증할 수 있는 유일한 것**이다. 빠른 모델이 먼저 답하고 인용문 검증에 실패한
20%만 Gemini로 되물었더니 — 보통 맞바꾸는 지연과 정확도가 **함께** 좋아졌다.

¹ 캐스케이드는 1회 측정 (무료 크레딧 절약). 되묻기 비율 20%는 Mercury 성립률과 일관된다.

### ③ 그 밖의 발견

* **layout 추출이 성립률을 100% → 68%로 무너뜨렸다** — 다단 슬라이드의 두 단을
  한 줄에 섞어서. 그래서 텍스트를 두 벌(`pages`/`layout_pages`)로 나눴다.
* **캐싱은 "도입"한 게 아니다** — 이미 걸리고 있었고(암묵 캐시, 문턱 5,118~5,977
  토큰), 우리가 한 것은 관측 가능하게 만들고 계층화로 안 깨지게 지킨 것이다.
* **평가 파이프라인이 첫 실행에서 우리 버그를 잡았다** — PPT 불릿(`◼`)이 인용
  매칭을 깨고 있었다. 근거 성립률 90.9% → 100%.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## ✅ 테스트

```sh
cd qna-service
python -m pytest          # 백엔드 344개
cd frontend && npm test   # 프론트 137개 (vitest)
```

숫자만이 아니라 **불변식**을 지킨다. 예를 들어:

* `test_portal_password_is_never_stored_anywhere` — 포털 비밀번호가 저장된 행을 DB에서 실제로 뒤진다
* `test_prompt_layers` — 캐시 구간에 질문·이력이 들어가면 실패한다
* `test_material_two_views` — 두 벌 텍스트를 한 벌로 합치면 실패한다
* `styles.hover.test.js` — CSS를 읽어 호버색이 배경과 같으면(대비 < 1.10:1) 실패한다

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 📁 프로젝트 구조

```
qna-service/
├── accounts/            # 가입·로그인 + 세종대 재학생 확인 (services/sejong_member.py)
├── classes/             # 개설강좌·수강·학기 (공식 시간표 임포트, 시간표 캡처 스캔, 학사일정)
├── qna/                 # 질문·답변·자료
│   ├── services/
│   │   ├── answer.py        #   프롬프트 계층 + 모델 호출 + 캐스케이드
│   │   ├── material.py      #   PDF 추출 (Symbol 폰트 복구, 두 벌 텍스트)
│   │   ├── retrieval.py     #   2-gram 검색, 주차 밖 확장
│   │   ├── spans.py         #   인용문 → 원문 좌표 (검증기 겸 하이라이터)
│   │   ├── websearch.py     #   자료 밖 질문 2단계
│   │   └── mercury.py       #   dLLM 어댑터 (OpenAI 호환)
│   ├── eval/            # 문항 세트 + 평가 규칙 (README 참고)
│   └── management/      # evaluate, reextract_materials, cache_probe …
├── frontend/            # React + Vite (pdf.js 뷰어, 캔버스, 문답 패널)
└── config/              # settings, SPA 폴백 라우팅

docs/
├── qna/                 # 판단 기록·실측 결과·발표 자료
└── superpowers/         # 설계 스펙 · 실행 계획
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 🚢 배포

Railway + [Dockerfile.qna](Dockerfile.qna). **빌드 컨텍스트는 레포 루트**여야 한다 —
학기 시드 엑셀이 `arnav-server-starter/data/seed/`에 있기 때문이다.

```sh
docker build -f Dockerfile.qna -t qna-service .
```

멀티스테이지 빌드: Node가 프론트를 빌드 → Python 이미지가 `collectstatic`으로
받아 단일 컨테이너에서 서빙(WhiteNoise). 마이그레이션은 컨테이너 시작 시 자동.
배포 체크리스트는 [plans/2026-08-09-qna-frontend.md](docs/superpowers/plans/2026-08-09-qna-frontend.md)의 Task 8.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

## 📚 문서

| 문서 | 내용 |
|---|---|
| [docs/qna/2026-08-10-decisions.md](docs/qna/2026-08-10-decisions.md) | **판단 기록** — 결정 전부: 무엇을/왜/버린 대안/되돌리는 법 |
| [qna-service/README.md](qna-service/README.md) | 운영 문서 — 로컬 개발·기능별 동작·주의사항 |
| [qna-service/qna/eval/README.md](qna-service/qna/eval/README.md) | 평가 잣대 — 지표 정의, 문항 추가 규칙 |
| [docs/superpowers/specs/](docs/superpowers/specs/) | 설계 스펙 (백엔드 · 캔버스 · 화면 역할) |
| [docs/qna/2026-08-10-sota-survey.md](docs/qna/2026-08-10-sota-survey.md) | SOTA 조사 |

## 🔒 데이터 규칙

* **강의자료 PDF는 커밋하지 않는다.** 타인(교수) 저작물이다. 루트 `.gitignore`가
  `*.pdf`를 막는다 — 정말 필요한 PDF는 `git add -f`로 의도를 밝힌다.
* **평가 결과 JSON도 커밋하지 않는다.** 모델이 고른 인용문이 원문 조각이라 같은 선이다.
* **포털 비밀번호는 확인에 한 번 쓰고 버린다.** 어디에도 저장하지 않는다 (테스트가 지킨다).
* **시간표 캡처 이미지는 저장하지 않는다.** 요청 메모리에서 읽고 버린다.
* API 키·자격증명은 `.env`에만 — `.env.example`이 필요한 키를 설명한다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[python-shield]: https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[django-shield]: https://img.shields.io/badge/Django-5.0-092E20?style=for-the-badge&logo=django&logoColor=white
[django-url]: https://www.djangoproject.com/
[drf-shield]: https://img.shields.io/badge/DRF-3.15-A30000?style=for-the-badge
[drf-url]: https://www.django-rest-framework.org/
[react-shield]: https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black
[react-url]: https://react.dev/
[vite-shield]: https://img.shields.io/badge/Vite-5-646CFF?style=for-the-badge&logo=vite&logoColor=white
[vite-url]: https://vitejs.dev/
[pdfjs-shield]: https://img.shields.io/badge/pdf.js-6-red?style=for-the-badge
[pdfjs-url]: https://mozilla.github.io/pdf.js/
[tests-shield]: https://img.shields.io/badge/tests-344%20%2B%20137%20passing-brightgreen?style=for-the-badge
