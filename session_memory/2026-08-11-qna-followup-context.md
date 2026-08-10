# 세션 인수인계 — QnA "이어서 묻기" 설계 (2026-08-11)

여러 세션을 하나로 합치기 위한 문서. 이 파일 하나만 읽으면 직전 세션의 맥락을
그대로 이어받을 수 있어야 한다. 새 세션에서는 **이 파일을 먼저 읽고**, 아래
"지금 어디까지 왔나"의 다음 단계부터 이어간다.

---

## 0. 한 줄 요약

gyu가 `feat/qna-feedback` 브랜치에 남긴 기능 제안 2건을 분석했고, 그중
**2번(질문 이어서 묻기)** 을 골라 설계를 진행 중이다. 결정 5개가 확정됐고,
설계 섹션 1·2를 제시한 뒤 사용자 승인을 기다리는 상태에서 세션이 끊겼다.
1번(학생 직접 작성 노트)은 미착수 보류.

---

## 1. 작업 환경

| 항목 | 값 |
|---|---|
| 레포 | `c:\Users\shjsh\Desktop\학술제\arnav_server` |
| 리모트 | `https://github.com/Paypal-Mafia/arnav-server.git` |
| 현재 브랜치 | `feat/qna-service` |
| 서비스 루트 | `arnav_server/qna-service/` (Django) |
| 프론트 | `arnav_server/qna-service/frontend/` (React + Vite) |

**주의 — git root가 샌다.** `Desktop\학술제` 자체는 홈 폴더(`C:\Users\shjsh`)가
git root인 다른 레포 안에 들어 있다. 학술제 루트에서 `git status`를 치면 남의
레포의 삭제 목록 수백 줄이 뜬다. QnA 작업은 반드시 `arnav_server` 안에서 한다.

**커밋 컨벤션:** `feat(scope) : 한국어 제목` — 콜론 앞에 공백이 있다.
`git log`의 옛 커밋들은 이 규칙을 안 지키므로 **로그를 따라하면 틀린다.**

### 관련 브랜치

- `origin/feat/qna-feedback` — gyu 피드백. 우리 브랜치와의 merge-base는 `ec3fd0f`
- `origin/docs/qna-server-dong`, `origin/feat/knowledge-base`
- `feat/sen-sota`, `feat/sen-chatbot`, `feat/surveyor-pipeline`, `master`

---

## 2. gyu 피드백 브랜치의 실체

`origin/feat/qna-feedback` 에서 우리 브랜치에 없는 커밋:

| 커밋 | 내용 |
|---|---|
| `c5af8ad` | **docs(qna): 피드백 md파일 추가** — gyu 본인 커밋. `docs/qna/2026-08-10-feature-feedback.md` 28줄 신규. 이게 피드백 전부다 |
| `f5a9d4e` | dong의 `feat(data): 학사정보 질문 데이터 수집분 추가 (학생 관점 PART 2)` 548줄. 별개 작업이며 이번 논의와 무관 |
| `8b99f21`, `06d67f7` | PR 머지 커밋 |

### 피드백 원문의 골자

**제안 1 — 주차별 학생 직접 작성 요약·키워드**
- 지금 요약(`Conversation.summary`)은 AI 자동 생성뿐, 학생이 직접 쓴 정리를 남길
  칸이 없다
- 학생 본인 글이라 저작권 문제가 없어 공유·후배 열람이 가능하다 (교수 PDF와 다름)
- 새 모델 `WeekNote(owner, class_offering, week, content)`, 공개 범위 결정,
  `answer.py` 프롬프트에 포함, 프론트 화면

**제안 2 — 질문 이어서 질문하기 (과거 주차 포함)**
- 시험공부 중 몇 주 전 문답을 보다 후속 질문을 하고 싶은 경우가 흔하다
- 기존 `Conversation`은 **건드리지 않는다** — 요약 끝난 회차를 재사용하면 요약이
  낡거나 새 질문이 재요약 트리거가 없어 아카이브되지 않는다
- 대신 질문 단위 포인터 `Question.follow_up_to`(self FK)를 추가
- AI 맥락은 회차 전체가 아니라 그 질문 하나(+답변)만으로 충분
- 결정거리 2개: 후속 질문의 `week` 값 / 지난 학기 열람 노출 여부(기본 비노출 제안)

---

## 3. 코드와 대조한 검증 결과

### 사실 확인이 맞았던 것

- **"요약은 AI 자동 생성뿐"** — `Conversation.summary`
  ([models.py:79](../qna-service/qna/models.py)) 는 `summary.py` 의 `summarize()`
  → `apply_summary()` 로만 채워진다. 학생 입력 칸 없음. 노트류 모델도 없음
- **"같은 회차 안에서만 맥락이 이어진다"** — `views.py:56-59` 가 `for_moment` →
  `history()` 로 그 회차만 모으고, `answer.py:33` 의 `MAX_HISTORY_TURNS = 6` 상한
- **"과거 질문은 클릭해도 하이라이트만"** — `ClassQnaPage.jsx:117` 의
  `showEvidence` 가 `onSelect` 의 전부. 지난 학기 목록·회차 패널·수업 질문 목록
  셋 다 같은 핸들러를 쓴다

### 어긋났던 것 (중요)

**① "기존 Conversation 재사용 위험"은 현재 구조에서 성립하지 않는다.**
`Conversation.for_moment` ([models.py:97](../qna-service/qna/models.py)) 가
`started_at`(오늘 회차 창 또는 오늘 자정)으로 키를 잡으므로, 몇 주 전 회차 행을
다시 집을 경로가 애초에 없다. 일부러 `conversation=원본.conversation` 으로 박아야
생기는 일이다. → "건드리지 않는다"는 **결론은 맞지만 근거가 다르다**: 위험해서가
아니라 그럴 필요가 없어서다.

**② "재요약 트리거가 없어 영영 아카이브되지 않는다"는 방향이 뒤집혀 있다.**
`Question.archived` 기본값이 `True`(models.py:34)이고
`archive_text = archived_content or content`(models.py:52)이므로, 요약을 못 받은
질문은 아카이브에서 **빠지는 게 아니라 다듬어지지 않은 원문 그대로 후배에게
노출된다.** "그럼 왜 O(n)이야?" 가 맥락 없이 뜨는 상태 — `summary.py` 의 재작성
파이프라인이 막으려던 바로 그것. 결과가 gyu가 걱정한 것보다 나쁘다.
→ 그래서 "기본 비노출"은 취향이 아니라 필수다. 게다가 기본값만 바꾸면 안 새지
않는다: 후속 질문이 회차 대화에 들어가면 `apply_summary`(models.py:139-141)가
재작성 채택 시 `archived=True` 로 되돌린다.

**③ `week` 값의 파급이 gyu가 쓴 것보다 크다.** `views.py:55-73` 에서 `week` 하나가
세 가지를 동시에 결정한다: (a) 어느 주차 자료가 근거로 실리는지(`material_for`),
(b) 어느 Conversation 통에 들어가는지(`for_moment`), (c) 아카이브·지난 학기 비교의
값. 오늘 9주차에 5주차 질문을 이어 물으며 `week=9` 로 두면 **9주차 자료를 펴놓고
5주차 개념을 답하려 든다** — 근거 성립률이 무너진다.

**④ 지난 학기 선배 질문까지 허용하면 권한에 막힌다.** 후속 질문을 원본의
`class_offering`(지난 학기 강좌)으로 만들면 `require_enrollment`
([permissions.py:6](../qna-service/qna/permissions.py))가 403을 낸다. 내 현재
강좌에 만들고 `follow_up_to` 만 다른 학기를 가리키는 모양이어야 한다.
→ 범위를 "내 질문만"으로 정해 이 문제를 회피했다(결정 D2).

**⑤ (제안 1 관련) 노트를 근거로 인용하면 형광펜이 깨진다.**
`Answer.evidence_page/quote` 는 `ClassMaterial.pages` 좌표 위에서만 성립하고
(`serializers.py:40-60` 의 `locate_evidence`), `_QUOTE_RULES`(answer.py:52)는
"`=== 강의자료 ===` 블록에서 그대로 복사"를 못 박아 뒀다. 노트 블록을 그냥 추가하면
모델이 그 안에서 인용문을 골라 하이라이트가 실패한다 — 웹 검색 단계에서 자료
전문을 일부러 빼는 이유와 같은 함정. 덧붙여 노트를 `week` 계층에 넣으면 학생이
노트를 고칠 때마다 그 주차 prefix 캐시가 깨진다(실측 65% → 0).

---

## 4. 알아둬야 할 코드 구조 (검증된 사실만)

### `qna-service/qna/models.py`

- **`Question`** — `class_offering`, `author`, `conversation`(null 허용),
  `week`(1~16), `content`, `archived_content`(아카이브용 재작성문),
  `archived`(기본 `True`), `created_at`. `archive_text` 프로퍼티는
  `archived_content or content`
- **`Conversation`** — `owner`, `class_offering`, `week`, `started_at`, `ends_at`,
  `summary`, `summarized_at`. 유니크 제약 `(owner, class_offering, week, started_at)`.
  `for_moment()` 는 시간표 세션 창이 있으면 그 창, 없으면 그날 자정을 `started_at`
  으로 쓴다. `history()` 는 답변 있는 문답만 시간순. `apply_summary()` 는 재작성
  채택분 `archived=True`, 나머지 `archived=False`. `is_over()` 로 요약 시점 판단
- **`ClassMaterial`** — `owner` 소속(교수 저작물이라 학생 간 공유 금지). `pages`
  (하이라이트 기준 텍스트), `layout_pages`(프롬프트용 열 배치판),
  `original_pdf`(BinaryField — Railway 디스크가 배포마다 지워져서 행에 담는다).
  `material_for(user, offering, week)`
- **`Answer`** — `question` OneToOne, `content`, `evidence_page`, `evidence_quote`,
  `source`(`material` | `web`), `web_sources`

### `qna-service/qna/views.py`

- `ClassQuestionsView` — GET 목록(필터 없음, 페이지네이션), POST(L50-96):
  `for_moment` → `history()`(질문 생성 **전에** 모음) → `Question` 생성 →
  `material_for` → `generate_answer` → 성공 시에만 `Answer` 생성
- `ClassMaterialsView` / `ClassMaterialDetailView` / `ClassMaterialFileView` —
  업로드·뷰어·원본 PDF. 전부 올린 본인만
- `ClassConversationsView` — 조회할 때 요약을 만든다(크론 없음). 한 요청에 하나만
  (L197-205)
- `QuestionDetailView` — 계보 게이트
- `RelatedQuestionsView` — 지난 학기 질문. `archived=True` 필터 + 계보 게이트 +
  `week` 파라미터. `ArchivedQuestionSerializer` 로 재작성문을 내려준다

### `qna-service/qna/serializers.py`

- `QuestionSerializer.get_evidence`(L40-60) — `spans` 는 **읽는 사람 본인의
  자료**에서 계산한다. 자료가 없으면 빈 목록, 화면은 페이지 이동까지만
- `ArchivedQuestionSerializer` — `content` 를 `archive_text` 로 바꿔치기

### `qna-service/qna/permissions.py`

- `require_enrollment` — 그 강좌 수강자만
- `require_lineage_enrollment` — 같은 계보(`course_code` + `dept`)의 아무 학기에든
  등록돼 있으면 통과

### `qna-service/qna/services/answer.py`

- **프롬프트 계층** — `global`(인용 규칙·출력 형식) / `class` / `week`(자료 전문,
  가장 큼) / `history` / `question`. 변경 주기가 느린 것부터 쌓는다.
  `CACHEABLE_LAYERS = ("global", "class", "week")`. Gemini는 prefix 캐시라 앞쪽이
  조금만 바뀌면 아래 전체가 무효. **명시적 캐시 API를 쓰는 게 아니라 암묵 캐시이고,
  `cacheable_prefix()` 는 테스트가 계층 규율을 강제하는 용도**
  (`tests/test_prompt_layers.py`, `tests/test_prompt_contents.py`)
- `MAX_HISTORY_TURNS = 6`, `_history_block(history)` 는 `[(질문, 답변)]` 리스트를 받는다
- `_QUOTE_RULES` — 인용문은 자료에서 연속 구간을 그대로 복사, 60자 이내. 실측에서
  성립률 3건 중 1건 → 6건 중 6건으로 올린 문구
- **2단계 웹 검색** — 자료에 근거가 없을 때만. 1단계는 조금도 바꾸지 않는다.
  웹 단계 프롬프트에는 자료 전문과 인용 규칙을 싣지 않는다
- `DEFAULT_MODEL = "gemini-3.1-flash-lite"`, `QNA_MODEL` 환경변수, Mercury(diffusion
  LM) 분기는 `call_contents_raw` 한 곳에만
- `build_contents` — PDF 원본을 주차 계층 자리에 함께 싣는다(기호·표 손실 보완).
  텍스트는 절대 빼지 않는다 — 하이라이트가 추출 텍스트 좌표 위에서 돌기 때문

### `qna-service/qna/services/summary.py`

- `summarize(conversation)` → `{summary, rewrites, dropped}` 또는 None
- 한 번의 호출로 요약과 아카이브용 질문 재작성을 함께 받는다
- 질문 단위를 유지한다 — 아카이브의 힘은 질문 빈도("이 질문 ×7")에서 나오므로
  한 덩어리 요약으로 뭉치지 않는다
- `keep_rewrite()` 가 값싼 방어선: `MIN_REWRITE_CHARS = 6`, `MAX_REWRITE_RATIO = 3`

### 프론트 (`qna-service/frontend/src/pages/`)

- `ClassQnaPage.jsx` — 작업 공간. 왼쪽 자료 뷰어, 오른쪽 (선배 질문 토글 / 대화
  패널 / 질문 입력 폼), 아래 "이 수업의 질문" 목록. `showEvidence`(L117)가 근거
  페이지 이동 + 형광펜 + 자료로 스크롤. 주차 변경 시 자료·대화를 갈아끼우고
  **대화 목록의 `rows[0]`을 "지금 이어가는 대화"로 집는다**(L66-67)
- `PastQuestions.jsx` — 지난 학기 질문. `week` 를 받으면 "주차 고정 모드"(학기 자동
  선택, 접힌 토글, `COMPACT_LIMIT = 5`)
- 그 외 `ConversationPanel`, `QuestionList`, `MaterialViewer`, `materialEvidence.js`,
  `evidenceFirst.js`, `materialWeek.js`(파일명에서 주차 추론)

### 테스트

`qna-service/qna/tests/` 에 31개 파일. 이번 세션에서 **테스트를 실행하지는
않았다** — 코드를 읽어 확인만 했다.

---

## 5. 확정된 결정 5개

| # | 결정 | 근거 |
|---|---|---|
| **D1** | 후속 질문의 주차 = **원본 질문의 주차로 고정** | 주차가 근거 자료를 정한다. 오늘 주차로 두면 엉뚱한 자료로 답한다 |
| **D2** | 범위 = **내 질문만** (지난 학기 선배 질문 제외) | 내 자료가 있어 근거·형광펜이 동작하고 권한 문제가 없다. 시험공부 재방문 시나리오는 여기서 대부분 커버된다 |
| **D3** | 담는 자리 = **원본 질문의 꼬리**. 어떤 회차 대화에도 넣지 않는다 | 수업 회차 요약이 오염되지 않고, gyu의 "Conversation은 건드리지 말자"가 그대로 지켜진다. 대가: AI 사후 정리 혜택 없음 |
| **D4** | 화면 = 오른쪽에 **"이 주차 내 지난 질문" 목록 신설** + 아래 입력창이 "○○에 이어서" 모드로 바뀜 | 주차를 5로 바꾸면 내 5주차 질문이 모여 보인다. 하단 전체 목록(남의 질문 섞임, 주차 필터 없음)을 훑는 동선을 없앤다 |
| **D5** | 구현 = **전용 창구 신설**(B안) `POST /api/questions/{원본id}/follow-ups` | 주차를 클라이언트가 말할 방법 자체를 없앤다. A안(기존 창구 확장)은 "주차를 받지만 때로는 무시한다"는 암시가 생긴다 |

---

## 6. 제시했으나 승인 대기 중인 설계 (섹션 1·2)

### 섹션 1 — 질문에 꼬리표 하나 추가

`Question.follow_up_to` self FK 하나만 추가(null 허용, `on_delete=CASCADE`,
`related_name="follow_ups"`). 비어 있으면 평소 질문, 채워져 있으면 후속 질문.

후속 질문 행이 생길 때의 값:

| 항목 | 값 | 이유 |
|---|---|---|
| 주차 | 원본과 같게 | AI가 그 주차 자료를 펴고 답해야 함 |
| 수업 | 원본과 같게 | |
| 회차 대화 | 비움(`None`) | 수업 회차가 아니므로 요약 통에 안 들어감 |
| 후배 노출(`archived`) | `False` | 다듬어지지 않은 조각이 후배에게 새지 않게 |

### 섹션 2 — 전용 창구와 답변 만들기

`POST /api/questions/{원본id}/follow-ups`, 본문은 질문 내용만.
서버가 확인하는 것 2개: **원본이 내 질문인가**, **내가 그 수업 수강자인가**.
주차는 클라이언트가 말할 수 없다.

답변 생성:
- **근거 자료** = 내가 올린 원본 주차 자료 → 형광펜 그대로 동작. 자료가 없으면
  기존 웹 검색 경로로 넘어간다(새로 만들 것 없음)
- **맥락** = 꼬리표를 거슬러 올라가 원본까지의 문답을 순서대로. 첫 후속이면 한 쌍,
  체인이 길어지면 그만큼. 기존 6턴 상한을 그대로 적용
- 후속 질문에 또 이어 묻기 허용. 부모의 주차를 물려받으니 체인이 길어져도 주차는
  원본에 고정된 채 유지

**사용자에게 물어둔 것(미응답):** "후속에 또 이어 묻기 허용"과 "6턴 상한 그대로"
두 가지가 걸리면 지금 바꾸는 게 쉽다고 안내한 상태.

### 아직 제시하지 않은 섹션 3·4 (초안 — 다음 세션에서 다듬어 제시)

**섹션 3 — 화면과 목록 API**
- 오른쪽 새 목록에 쓸 서버 필터: 기존 질문 목록 뷰에 `week`, `mine` 파라미터 추가
  (또는 전용 경로)
- 원본에 딸린 후속 문답은 **시간순 평면 목록**으로 함께 내려준다(체인이라 중첩
  재귀로 내리면 깊이가 무한정 늘어난다)
- 하단 "이 수업의 질문" 전체 목록에서는 후속 질문을 **제외**한다 — 맥락 없는
  조각이 같은 수업 수강생에게 뜨지 않게

**섹션 4 — 경계와 테스트**
- `RelatedQuestionsView` 에 `follow_up_to__isnull=True` 필터 추가(후배 열람 제외).
  `archived=False` 기본값과 함께 이중 방어
- TDD로 갈 것. 최소 테스트: 주차가 원본에서 따라오는지 / 남의 질문에 못 붙는지 /
  후배 열람에 안 뜨는지 / 프롬프트 맥락에 원본 문답만 실리는지 / 자료 없는 주차에서
  웹 경로로 넘어가는지

---

## 7. 보류 — gyu 제안 1번 (학생 직접 작성 노트)

미착수. 착수 전 결정해야 할 것:
- **노트를 AI가 근거로 인용해도 되는가** (§3-⑤의 형광펜 충돌). 참고 맥락으로만
  쓰고 인용 금지를 프롬프트에 못 박든, `Answer.Source` 에 세 번째 값을 두든 결정
  필요. 이게 이 기능의 핵심이고 gyu 문서에 없다
- **공개 범위** — 본인만 / 같은 수업 수강생 / 후배까지. 기존 두 경계(`Question` 의
  계보 공유, `ClassMaterial` 의 owner 전용) 중 하나를 재사용하면 코드가 거의 안 는다
- 노트를 `week` 계층에 넣을지(캐시 깨짐 감수) 그 아래 별도 계층에 둘지

---

## 8. 지금 어디까지 왔나 / 다음 단계

`superpowers:brainstorming` 스킬의 체크리스트를 따르고 있다. 진행 상황:

- [x] 1. 프로젝트 맥락 파악
- [x] 2. (시각 컴패니언은 제안하지 않았다 — 터미널 ASCII 미리보기로 충분했다)
- [x] 3. 확인 질문 하나씩 — 범위 / 담는 자리 / 화면 동선
- [x] 4. 접근안 2개 제시 → B안 채택
- [ ] 5. **설계 제시 + 섹션별 승인** ← 여기. 섹션 1·2 제시 완료, 승인 대기.
      섹션 3·4 미제시
- [ ] 6. 설계 문서를 `docs/superpowers/specs/YYYY-MM-DD-qna-followup-design.md` 에
      쓰고 커밋
- [ ] 7. 스펙 자체 검토(빈칸·모순·모호함·범위)
- [ ] 8. 사용자가 스펙 검토
- [ ] 9. `superpowers:writing-plans` 로 구현 계획 작성

**HARD GATE:** 설계 승인 전에는 코드를 쓰지 않는다. 브레인스토밍 다음에 부를 수
있는 스킬은 `writing-plans` 뿐이다.

또한 이 대화는 `superpowers:receiving-code-review` 규칙 아래 진행했다 — 피드백은
검증 후 수용하고, 빈말 동의("좋은 지적입니다", 감사 표현)는 쓰지 않는다.

---

## 9. 사용자 취향 (이 세션에서 관찰)

- **쉬운 설명을 원한다.** 클래스명·필드명을 늘어놓기보다 무슨 일이 벌어지는지
  평상어로 먼저 말하고, 근거가 필요한 자리에만 파일·줄 번호를 붙인다
- 선택지를 줄 때 추천안을 먼저 놓고 이유를 한 줄로 붙이는 형식에 잘 반응했다
