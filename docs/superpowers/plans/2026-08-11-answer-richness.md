# 답변 충실도 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 근거는 맞는데 한 줄로 나오는 답변을, 질문 유형에 따라 짧거나 단계로 나뉘게 만들고 그 향상을 측정할 잣대를 세운다.

**Architecture:** 프롬프트의 `global` 계층에 답변 규칙을 인용 규칙과 **대칭으로** 놓고, 두 블록에 필드 이름(`answer` / `evidence_quote`)을 박아 분리한다. 추가 LLM 호출은 없다. 측정은 `evaluation.py`에 요소 체크리스트 루브릭 심판을 붙여 `completeness_rate` 지표를 만든다. 심판 호출은 `run_suite`가 `ask`를 주입받는 것과 같은 방식으로 주입받는다.

**Tech Stack:** Django 5, pytest + pytest-django, google-genai SDK, React (Vite) 프론트

## Global Constraints

- **프롬프트 계층 규율을 지킨다.** 새 문구는 `prompt_layers()`의 한 계층에 들어가야 하고, `test_prompt_layers.py`가 이를 강제한다. `_ANSWER_RULES`는 `global` 계층이다.
- **캐싱을 건드리지 않는다.** `system_instruction` 분리도, `client.caches.create`도 이번 범위 밖이다. 이유는 스펙의 "캐싱은 왜 이번 범위가 아닌가" 참조.
- **`evaluation.py`는 LLM을 직접 부르지 않는다.** 심판 호출은 주입받는다. 이 규율이 깨지면 평가 테스트가 API 키 없이 못 돈다.
- **되돌림 조건:** `grounding_rate`가 3%p 이상 떨어지거나 `refusal_accuracy`가 떨어지면 이 변경은 실패다.
- **커밋 메시지는 `feat(scope) : 한국어 제목`** 형식이다 (콜론 앞에 공백). `git log`에 옛 규칙으로 적힌 것이 섞여 있으니 따라하지 않는다.
- **테스트 실행:** `qna-service/` 디렉터리에서 `python -m pytest`. 설정은 `pytest.ini`.
- **테스트 이름은 한국어**로 쓰고, 왜 그 경계가 중요한지 docstring에 적는다 — 기존 파일들의 관례다.

---

### Task 1: 답변 규칙을 프롬프트에 넣는다

이 작업의 본체다. 나머지는 이것을 측정하고 화면에 보이게 하는 일이다.

**Files:**
- Modify: `qna-service/qna/services/answer.py:42-67` (스키마 description), `:69-80` (`_QUOTE_RULES` 머리말), `:118-122` (`_GLOBAL_LAYER`)
- Test: `qna-service/qna/tests/test_prompt_layers.py`

**Interfaces:**
- Consumes: 없음 (첫 작업)
- Produces: `answer._ANSWER_RULES` (모듈 상수, str). `_GLOBAL_LAYER`가 `_ANSWER_RULES` → `_QUOTE_RULES` 순으로 조립된다. 다른 태스크가 이 상수를 import하지 않는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_prompt_layers.py`의 `TestLayerContents` 클래스 안에 추가한다.

```python
    def test_전역_계층에_답변_규칙과_인용_규칙이_둘_다_있다(self, layers):
        """인용 규칙만 있으면 모델이 답변까지 인용문처럼 짧게 쓴다.

        지시문 전체에서 '짧게·그대로·한 문장'이 다섯 번 나오고 '설명하라'는 한 번도
        안 나오던 것이 답변이 한 줄로 나온 원인이다.
        """
        assert "answer 규칙" in layers["global"]
        assert "evidence_quote 규칙" in layers["global"]

    def test_답변_규칙이_인용_규칙보다_먼저_온다(self, layers):
        """순서가 뒤집히면 모델이 마지막으로 읽는 말이 '60자 이내로 그대로
        복사하라'가 되어 두 규칙이 싸운다.
        """
        global_layer = layers["global"]

        assert global_layer.index("answer 규칙") < global_layer.index("evidence_quote 규칙")

    def test_인용_규칙이_자기가_answer용이_아님을_밝힌다(self, layers):
        """이 문장이 없으면 '60자 이내'가 answer에도 걸리는 것으로 읽힌다."""
        head = layers["global"].split("evidence_quote 규칙")[1][:120]

        assert "answer" in head
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd qna-service
python -m pytest qna/tests/test_prompt_layers.py -k "답변_규칙 or answer용이" -v
```

Expected: FAIL — `AssertionError` (`"answer 규칙"`이 `global` 계층에 없음). `index()`를 쓰는 테스트는 `ValueError: substring not found`로 터진다.

- [ ] **Step 3: `_ANSWER_RULES`를 추가한다**

`answer.py`의 `_QUOTE_RULES` 정의(69-80행) **바로 앞**에 넣는다.

```python
# 인용 규칙만 있던 동안 모델은 답변까지 인용문처럼 한 줄로 썼다. 지시문 전체에서
# "짧게·그대로·한 문장"이 다섯 번 나오고 "설명하라"는 한 번도 안 나왔기 때문이다.
# 규칙이 부족했던 것이 아니라 **두 값에 대한 규칙이 분리되지 않은 것**이 문제다.
#
# 마지막 줄이 안전장치다. "길게 쓰라"는 지시는 없는 내용을 지어내는 경로를 여는데,
# 그것을 여기서 막는다. 이 줄이 안 먹으면 grounding_rate가 떨어지고, 그게 이
# 변경의 실패 신호다.
_ANSWER_RULES = (
    "answer 규칙 (학생 화면에 본문으로 보이는 값):\n"
    "- 사실 하나를 묻는 질문(무엇/몇/얼마/어느)은 결론 한 문장과 그 이유 한두 "
    "문장으로 끝낸다. 늘리지 않는다.\n"
    "- 설명을 요구하는 질문(설명해/왜/어떻게/차이/비교/과정)은 단계나 항목으로 "
    "나눠 쓴다. 각 단계가 무엇을 하고 왜 그렇게 하는지 적는다.\n"
    "- 자료의 문장을 그대로 옮겨 적지 않는다. 처음 듣는 학생에게 말하듯 풀어 쓴다.\n"
    "- 자료 여러 쪽에서 가져왔으면 해당 문장 끝에 (8쪽)처럼 쪽수를 적는다.\n"
    "- 자료에 없는 내용으로 분량을 채우지 않는다. 자료에 있는 만큼만 쓴다.\n"
)
```

- [ ] **Step 4: `_QUOTE_RULES` 머리말을 고친다**

`answer.py:73`의 첫 줄만 바꾼다. 나머지 다섯 줄은 그대로 둔다 — 그 문구 덕분에 인용문 성립률이 3건 중 1건에서 6건 중 6건이 됐다.

바꾸기 전:
```python
    "evidence_quote 규칙 (엄격히 지킬 것):\n"
```

바꾼 후:
```python
    "evidence_quote 규칙 (answer와 다른 값이다 — 화면 하이라이트용이라 짧고 원문 "
    "그대로여야 한다. 아래는 answer에 적용되지 않는다):\n"
```

- [ ] **Step 5: `_GLOBAL_LAYER`를 조립한다**

`answer.py:118-122`를 바꾼다.

```python
_GLOBAL_LAYER = (
    "대학 수업의 강의자료에 근거해 학생의 질문에 답하세요. "
    "확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
    + _ANSWER_RULES + "\n"
    + _QUOTE_RULES + "\n"
)
```

- [ ] **Step 6: 스키마 description을 고친다**

`answer.py:45`를 바꾼다. 바로 아래 `evidence_quote`에는 "60자 이내"가 적혀 있는데 `answer`에는 아무 지침이 없어서, 구조화 출력 스키마만 봐도 짧은 쪽에만 신호가 있었다.

```python
        "answer": {
            "type": "STRING",
            "description": "학생 화면에 보이는 답변 본문. 사실형 질문은 2~3문장, "
                           "설명형 질문은 단계로 나눠 쓴다. evidence_quote와 달리 "
                           "길이 제한이 없고 자기 말로 풀어 쓴다.",
        },
```

- [ ] **Step 7: 새 테스트가 통과하는지 본다**

```bash
python -m pytest qna/tests/test_prompt_layers.py -v
```

Expected: 전부 PASS. 특히 기존 두 개가 중요하다 —
- `test_캐시_구간이_프롬프트의_대부분이다` (비율 > 0.7): 접두사가 커지는 방향이라 오히려 오른다
- `test_계층은_변경_주기가_느린_것부터_온다`: `evidence_quote`가 여전히 `global`에 있으므로 순서가 유지된다

- [ ] **Step 8: 전체 테스트로 회귀를 본다**

```bash
python -m pytest
```

Expected: 전부 PASS. 프롬프트 문자열에 의존하는 테스트가 있으면 여기서 걸린다 (`test_prompt_contents.py`, `test_anchor_prompt.py`, `test_answer_service.py`). 걸리면 **테스트를 느슨하게 고치지 말고** 무엇을 지키려던 테스트인지 읽고 판단한다.

- [ ] **Step 9: 커밋**

```bash
git add qna-service/qna/services/answer.py qna-service/qna/tests/test_prompt_layers.py
git commit -F - <<'EOF'
feat(qna) : 답변 규칙을 인용 규칙과 대칭으로 놓아 둘을 분리한다

인용 규칙 다섯 줄이 evidence_quote용인데 "이건 answer 얘기가 아니다"라고
적힌 곳이 없었다. 모델이 읽는 지시문 전체에서 "짧게·그대로·한 문장"이
다섯 번 나오고 "설명하라"는 없어서, 답변이 인용문처럼 한 줄로 나왔다.

두 블록 제목에 필드 이름을 박고 answer 규칙을 앞에 둔다. 순서가 뒤집히면
모델이 마지막으로 읽는 말이 "60자 이내로 복사하라"가 되어 규칙이 싸운다 -
테스트로 순서를 못 박았다.

답변 규칙 마지막 줄("자료에 없는 내용으로 분량을 채우지 않는다")이 안전장치다.
이 줄이 안 먹으면 grounding_rate가 떨어지고 그게 되돌림 신호다.
EOF
```

---

### Task 2: 복습·목록 화면이 줄바꿈을 살리게 한다

답변이 단계로 나뉘어도 화면이 개행을 접으면 한 줄로 뭉쳐 보인다. **채팅 화면은 손댈 것이 없다** — `ConversationPanel.jsx:89`가 쓰는 `.answer`에 이미 `white-space: pre-wrap`이 있다(`styles.css:297`).

**Files:**
- Modify: `qna-service/frontend/src/styles.css:111` (`.caption`), `qna-service/frontend/src/pages/canvas.css:190` (`.review-card-a`)

**Interfaces:**
- Consumes: 없음 (Task 1과 독립. 순서를 바꿔도 된다)
- Produces: 없음 (CSS만)

- [ ] **Step 1: 지금 상태를 눈으로 확인한다**

```bash
cd qna-service/frontend
npm run dev
```

복습(Canvas) 화면과 수업 목록 화면에서 답변이 붙은 문항을 찾는다. 브라우저 개발자도구로 그 요소에 `white-space: pre-wrap`을 임시로 넣어 보고, 줄바꿈이 살아나는지와 목록 레이아웃이 무너지지 않는지 **둘 다** 본다.

- [ ] **Step 2: `.caption`에 `pre-wrap`을 넣는다**

`styles.css:111`을 바꾼다.

바꾸기 전:
```css
.caption { color: var(--ink-2); font-size: 12px; }
```

바꾼 후:
```css
/* 답변이 단계로 나뉘어 오므로 개행을 살린다(CanvasPage·ClassQnaPage가 답변을
   이 클래스로 그린다). 채팅의 .answer는 이미 pre-wrap이다. */
.caption { color: var(--ink-2); font-size: 12px; white-space: pre-wrap; }
```

- [ ] **Step 3: `.review-card-a`도 같이 본다**

`canvas.css:190`의 `.review-card-a` 규칙에 `white-space: pre-wrap;`이 없으면 넣는다. 있으면 그대로 둔다.

- [ ] **Step 4: 목록이 무너지지 않는지 확인한다**

Step 1의 화면을 다시 본다. 답변이 길어져 목록이 세로로 늘어져 쓰기 어려워지면, 해당 자리에만 줄 수 제한을 건다. **줄바꿈을 못 살리는 것보다 접는 편이 낫다.**

```css
.caption.clamp {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
```
그리고 `CanvasPage.jsx:205`·`ClassQnaPage.jsx:257`의 `className="caption"`을 `"caption clamp"`로 바꾼다. **레이아웃이 실제로 무너질 때만 한다.**

- [ ] **Step 5: 프론트 테스트를 돌린다**

```bash
cd qna-service/frontend
npm test
```

Expected: 전부 PASS. Step 4를 했다면 `CanvasPage.test.jsx`가 className을 assert하는지 확인한다.

- [ ] **Step 6: 커밋**

```bash
git add qna-service/frontend/src/styles.css qna-service/frontend/src/pages/canvas.css
git commit -F - <<'EOF'
feat(qna-frontend) : 복습·목록 화면이 답변의 줄바꿈을 살린다

답변이 단계로 나뉘어 오기 시작하면 .caption이 개행을 접어 한 줄로 뭉친다.
채팅의 .answer는 이미 pre-wrap이라 손대지 않았다.
EOF
```

---

### Task 3: `call_contents_raw`가 스키마를 받는다

심판은 `answer`/`evidence_page` 모양이 아니라 자기 스키마로 답해야 한다. 지금은 `call_contents_raw`가 `RESPONSE_SCHEMA`를 못 박아 두고 있다.

**어댑터는 이미 준비돼 있다.** `mercury.call_contents`와 `openai_chat.call_contents`가 `schema=None`을 받고 없으면 `RESPONSE_SCHEMA`로 되돌린다. Gemini 분기만 통과시키면 된다.

**Files:**
- Modify: `qna-service/qna/services/answer.py:352-401` (`call_contents_raw`, `call_model_raw`)
- Test: `qna-service/qna/tests/test_answer_service.py`

**Interfaces:**
- Consumes: 없음 (Task 1·2와 독립)
- Produces:
  - `answer.call_contents_raw(contents, model=None, timeout_ms=60_000, cache_key=None, schema=None) -> (str, dict)`
  - `answer.call_model_raw(prompt, model=None, schema=None) -> (str, dict)`
  - `schema=None`이면 지금까지와 **동작이 조금도 같아야 한다** (`RESPONSE_SCHEMA` 사용).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_answer_service.py` 끝에 추가한다.

```python
class TestSchemaPassthrough:
    """심판이 자기 스키마로 답할 수 있어야 한다.

    조용히 RESPONSE_SCHEMA가 쓰이면 심판이 answer/evidence_page 모양으로 답하고,
    충실도 지표는 아무 값도 못 얻는다.
    """

    def test_스키마를_주면_어댑터까지_넘어간다(self, monkeypatch):
        from qna.services import answer

        seen = {}

        def fake(contents, model, timeout_ms=60_000, post=None, schema=None):
            seen["schema"] = schema
            return "{}", {}

        monkeypatch.setattr("qna.services.mercury.call_contents", fake)
        answer.call_model_raw("질문", model="mercury-2", schema={"type": "OBJECT"})

        assert seen["schema"] == {"type": "OBJECT"}

    def test_스키마를_안_주면_기본_스키마가_쓰인다(self, monkeypatch):
        """켜지 않으면 동작이 조금도 안 바뀐다 — 답변 경로가 이 인자를 안 쓴다."""
        from qna.services import answer

        seen = {}

        def fake(contents, model, timeout_ms=60_000, post=None, schema=None):
            seen["schema"] = schema
            return "{}", {}

        monkeypatch.setattr("qna.services.mercury.call_contents", fake)
        answer.call_model_raw("질문", model="mercury-2")

        # 어댑터가 None을 받아 스스로 RESPONSE_SCHEMA로 되돌린다 — 원본은 하나다.
        assert seen["schema"] is None
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd qna-service
python -m pytest qna/tests/test_answer_service.py::TestSchemaPassthrough -v
```

Expected: 첫 테스트가 `TypeError: call_model_raw() got an unexpected keyword argument 'schema'`로 FAIL. 둘째는 PASS(우연히) — 그래도 셋 다 있어야 회귀를 막는다.

- [ ] **Step 3: `call_contents_raw`에 `schema`를 넣는다**

`answer.py:352`의 시그니처와 본문 세 자리를 바꾼다.

```python
def call_contents_raw(contents, model=None, timeout_ms=60_000, cache_key=None,
                      schema=None):
```

docstring 끝에 한 문단을 더한다.

```python
    schema를 주면 그 모양으로 받는다. 기본은 RESPONSE_SCHEMA — 답변 경로는 이
    인자를 쓰지 않으므로 동작이 조금도 바뀌지 않는다. 평가의 LLM 심판이 이걸
    쓴다(evaluation.JUDGE_SCHEMA). 어댑터 둘은 이미 schema를 받고 없으면 스스로
    RESPONSE_SCHEMA로 되돌리므로, 여기서는 그대로 넘긴다.
```

분기 세 곳:

```python
    if mercury.handles(model):
        return mercury.call_contents(contents, model, timeout_ms=timeout_ms,
                                     schema=schema)
    if openai_chat.handles(model):
        return openai_chat.call_contents(contents, model, timeout_ms=timeout_ms,
                                         cache_key=cache_key, schema=schema)
```

Gemini config:

```python
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema or RESPONSE_SCHEMA,
        ),
```

- [ ] **Step 4: `call_model_raw`도 넘긴다**

`answer.py:399-401`을 바꾼다.

```python
def call_model_raw(prompt, model=None, schema=None):
    """텍스트 하나만 보내는 경우. 상류가 멈춰도 워커를 30초 이상 붙잡지 않는다."""
    return call_contents_raw([("text", prompt)], model=model, timeout_ms=30_000,
                             schema=schema)
```

- [ ] **Step 5: 통과를 확인한다**

```bash
python -m pytest qna/tests/test_answer_service.py -v && python -m pytest
```

Expected: 전부 PASS.

- [ ] **Step 6: 커밋**

```bash
git add qna-service/qna/services/answer.py qna-service/qna/tests/test_answer_service.py
git commit -F - <<'EOF'
feat(qna) : call_contents_raw가 스키마를 받는다

LLM 심판이 answer/evidence_page 모양이 아니라 자기 모양으로 답해야 한다.
어댑터 둘은 이미 schema를 받고 없으면 RESPONSE_SCHEMA로 되돌리므로 Gemini
분기만 통과시켰다.

기본값 None이면 동작이 조금도 안 바뀐다 - 답변 경로는 이 인자를 쓰지 않는다.
EOF
```

---

### Task 4: 충실도 심판 — 순수 함수

**Files:**
- Modify: `qna-service/qna/services/evaluation.py` (`JUDGE_SCHEMA`, `build_judge_prompt`, `judge_completeness` 추가)
- Test: `qna-service/qna/tests/test_evaluation_service.py`

**Interfaces:**
- Consumes: 없음 (LLM을 부르지 않는다 — 호출을 주입받는다)
- Produces:
  - `evaluation.JUDGE_SCHEMA` — `{"present": [bool, ...]}` 모양의 구조화 출력 스키마 (dict)
  - `evaluation.build_judge_prompt(elements: list[str], answer: str) -> str`
  - `evaluation.judge_completeness(elements, answer, ask_judge) -> float | None`
    - `ask_judge(prompt: str) -> str` — JSON 문자열을 돌려주는 호출자. Task 7이 이걸 만든다.
    - 반환은 0.0~1.0. `elements`가 비었거나 심판이 실패하면 `None`.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`qna-service/qna/tests/test_evaluation_service.py` 끝에 추가한다. import 줄도 고친다.

```python
from qna.services.evaluation import (aggregate, build_judge_prompt,
                                     judge_completeness, score_case)
```

```python
ELEMENTS = ["마지막 자리에 새 노드를 단다",
            "upHeap으로 부모와 비교하며 올린다",
            "힙순서가 회복되면 멈춘다"]


def judge_saying(*present):
    """요소마다 담겼는지를 정해둔 가짜 심판."""
    import json as _json

    def ask(prompt):
        return _json.dumps({"present": list(present)})

    return ask


class TestJudgeCompleteness:
    """충실도 — 이 지표가 없으면 이번 변경이 좋아졌는지 말할 수가 없다.

    기존 answer_accuracy는 부분문자열 매칭이라 키워드 든 한 줄이 만점이다. 지금
    잣대 위에서는 짧을수록 유리하고, 그것이 답변이 한 줄로 나온 이유다.
    """

    def test_요소를_다_담으면_1이다(self):
        assert judge_completeness(ELEMENTS, "긴 답변", judge_saying(True, True, True)) == 1.0

    def test_일부만_담으면_비율이다(self):
        result = judge_completeness(ELEMENTS, "짧은 답변", judge_saying(True, False, False))
        assert result == pytest.approx(1 / 3)

    def test_요소_목록이_없으면_재지_않는다(self):
        """함정 문항에는 담을 요소가 없다. 0.0으로 내면 '전부 놓쳤다'로 읽힌다."""
        assert judge_completeness([], "자료에 없습니다.", judge_saying()) is None
        assert judge_completeness(None, "자료에 없습니다.", judge_saying()) is None

    def test_심판이_터지면_재지_않는다(self):
        """관측이 본 평가를 죽이면 안 된다 — _blank와 같은 원칙이다."""
        def broken(prompt):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        assert judge_completeness(ELEMENTS, "답변", broken) is None

    def test_심판_응답이_JSON이_아니면_재지_않는다(self):
        assert judge_completeness(ELEMENTS, "답변", lambda p: "네 세 개 다 있어요") is None

    def test_심판이_요소_개수를_안_맞추면_재지_않는다(self):
        """요소 3개에 2개를 답하면 어느 요소를 말하는지 알 수 없다. 짝을 못 맞춘
        답으로 비율을 내면 그 숫자가 거짓이 된다.
        """
        assert judge_completeness(ELEMENTS, "답변", judge_saying(True, True)) is None


class TestJudgePrompt:
    def test_길이를_평가하지_말라고_못_박는다(self):
        """이 문구가 없으면 심판이 긴 답에 후해진다. 그러면 '길게 쓰라고 시켰더니
        심판이 길다고 칭찬한다'는 순환이 되어 지표가 뜻을 잃는다 — 이 지표의
        존재 이유가 무너지는 자리다.
        """
        prompt = build_judge_prompt(ELEMENTS, "답변")

        assert "길이" in prompt
        assert "평가하지" in prompt

    def test_요소와_답변을_둘_다_싣는다(self):
        prompt = build_judge_prompt(ELEMENTS, "insertItem은 세 단계로 돕니다.")

        assert "upHeap으로 부모와 비교하며 올린다" in prompt
        assert "insertItem은 세 단계로 돕니다." in prompt

    def test_표현이_달라도_되게_허용한다(self):
        """글자 일치를 요구하면 부분문자열 매칭과 같아진다. 그러면 LLM 심판을 쓸
        이유가 없다.
        """
        assert "표현이 달라도" in build_judge_prompt(ELEMENTS, "답변")
```

- [ ] **Step 2: 실패를 확인한다**

```bash
cd qna-service
python -m pytest qna/tests/test_evaluation_service.py -v
```

Expected: 수집 단계에서 `ImportError: cannot import name 'build_judge_prompt'`로 파일 전체가 FAIL.

- [ ] **Step 3: `evaluation.py`에 구현을 넣는다**

`GROUNDED_KINDS` 정의(36행) 아래에 넣는다.

```python
# ── 충실도 심판 ──────────────────────────────────────────────
#
# 기존 지표 넷 중 어느 것도 답변이 부실한 것에 벌점을 주지 않는다. answer_accuracy는
# 부분문자열 매칭이라 키워드 든 한 줄이 만점이다 — 짧을수록 유리한 잣대 위에서
# 튜닝해 온 것이 답변이 한 줄로 나온 이유다.
#
# **점수를 매기게 하지 않는다.** "잘 썼는가"를 물으면 심판은 긴 답에 후해지고,
# 그러면 "길게 쓰라고 시켰더니 심판이 길다고 칭찬한다"는 순환이 되어 지표가 뜻을
# 잃는다. 문항별로 담겨야 할 요소를 미리 적어두고 **몇 개를 담았는지만** 센다.
# 요소 목록 자체가 "자료에 있는 만큼"의 상한이 되므로, 길게만 쓴 답은 점수가 안 오른다.

JUDGE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "present": {
            "type": "ARRAY",
            "description": "요소 목록과 같은 순서로, 각 요소가 답변에 담겼는지",
            "items": {"type": "BOOLEAN"},
        },
    },
    "required": ["present"],
}


def build_judge_prompt(elements, answer):
    """심판에게 보낼 프롬프트. 요소 목록과 답변만 싣는다.

    자료 전문을 싣지 않는다. 심판이 할 일은 "답변에 이 요소가 있는가"이고,
    "요소가 자료에 있는가"는 요소를 적을 때 사람이 이미 판단한 것이다.
    """
    listed = "\n".join(f"{i}. {text}" for i, text in enumerate(elements, start=1))
    return (
        "학생 답변에 아래 요소가 담겼는지 판단하세요.\n\n"
        "- 길이·문체·친절함을 평가하지 마세요. 각 요소의 내용이 답변에 있는지만 봅니다.\n"
        "- 표현이 달라도 뜻이 같으면 담긴 것으로 봅니다.\n"
        "- 요소 목록과 같은 순서로 present 배열을 채웁니다.\n\n"
        f"=== 요소 ===\n{listed}\n=== 끝 ===\n\n"
        f"=== 학생 답변 ===\n{answer}\n=== 끝 ==="
    )


def judge_completeness(elements, answer, ask_judge):
    """담긴 요소 수 / 전체 요소 수. 못 재면 None.

    **심판 호출을 주입받는다.** run_suite가 ask를 주입받는 것과 같은 규율이다 —
    이 모듈이 LLM을 직접 부르면 평가 테스트가 API 키 없이 못 돈다.

    실패는 전부 None이다. 0.0으로 내면 '전부 놓쳤다'로 읽히고, 예외를 던지면
    관측이 본 평가를 죽인다(_blank와 같은 원칙).
    """
    if not elements:
        return None
    try:
        present = json.loads(ask_judge(build_judge_prompt(elements, answer or "")))["present"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("심판 호출·해석 실패 (%s) — 충실도를 재지 않는다.", exc)
        return None
    if not isinstance(present, list) or len(present) != len(elements):
        # 짝을 못 맞춘 답으로 비율을 내면 그 숫자가 거짓이 된다.
        logger.warning("심판이 요소 %d개에 %r을 답했다 — 충실도를 재지 않는다.",
                       len(elements), present)
        return None
    return sum(1 for hit in present if hit) / len(elements)
```

- [ ] **Step 4: 통과를 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_service.py -v
```

Expected: 전부 PASS.

- [ ] **Step 5: 커밋**

```bash
git add qna-service/qna/services/evaluation.py qna-service/qna/tests/test_evaluation_service.py
git commit -F - <<'EOF'
feat(qna) : 요소 체크리스트로 답변 충실도를 재는 심판

기존 지표 넷 중 어느 것도 부실한 답변에 벌점을 주지 않았다. answer_accuracy는
부분문자열 매칭이라 키워드 든 한 줄이 만점이고, 짧을수록 유리한 잣대 위에서
튜닝해 온 것이 답변이 한 줄로 나온 이유다.

점수를 매기게 하지 않는다 - "잘 썼는가"를 물으면 심판이 긴 답에 후해지고,
그러면 길게 쓰라고 시킨 변경을 그 심판으로 채점하는 순환이 된다. 담겨야 할
요소를 미리 적어두고 몇 개를 담았는지만 센다.

심판 호출은 주입받는다. evaluation.py가 LLM을 직접 부르면 평가 테스트가
API 키 없이 못 돈다.
EOF
```

---

### Task 5: 충실도를 채점·요약에 배선한다

**Files:**
- Modify: `qna-service/qna/services/evaluation.py` (`_mean` 추가, `_blank`, `score_case`, `_summarize`, `run_suite`)
- Test: `qna-service/qna/tests/test_evaluation_service.py`, `qna-service/qna/tests/test_evaluation_suite.py`

**Interfaces:**
- Consumes: `evaluation.judge_completeness` (Task 4)
- Produces:
  - `evaluation.score_case(case, outcome, pages, completeness=None) -> dict` — 결과에 `"completeness"` 키가 붙는다 (float | None)
  - `evaluation.run_suite(cases, materials, ask, judge=None) -> list[dict]` — `judge`가 있으면 문항마다 심판을 부른다
  - `_summarize` 결과에 `"completeness_rate"` (float | None)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_evaluation_service.py`의 `TestAggregate` 안에 추가한다.

```python
    def test_충실도는_문항별_비율의_평균이다(self):
        """요소 합으로 세면 요소가 많은 문항이 지표를 지배한다. 요소 5개를 다 담은
        문항과 1개를 놓친 문항은 50%여야 하고 83%가 아니다.
        """
        scores = [score_case(case(id="a"), outcome(), PAGES, completeness=1.0),
                  score_case(case(id="b"), outcome(), PAGES, completeness=0.0)]

        assert aggregate(scores)["completeness_rate"] == pytest.approx(0.5)

    def test_심판을_안_돌리면_충실도는_None이다(self):
        """0.0으로 내면 '답이 다 부실하다'로 읽힌다. 잰 적이 없는 것과 다르다."""
        scores = [score_case(case(id="a"), outcome(), PAGES)]

        assert aggregate(scores)["completeness_rate"] is None

    def test_유형별_충실도를_따로_본다(self):
        """설명형이 몰린 visual에서 향상이 보여야 한다. 전체 평균에 섞이면 묻힌다."""
        scores = [score_case(case(id="a", kind="general"), outcome(), PAGES, completeness=1.0),
                  score_case(case(id="b", kind="visual"), outcome(), PAGES, completeness=0.25)]
        by_kind = aggregate(scores)["by_kind"]

        assert by_kind["general"]["completeness_rate"] == pytest.approx(1.0)
        assert by_kind["visual"]["completeness_rate"] == pytest.approx(0.25)
```

`test_evaluation_suite.py`의 `TestRunSuite` 안에 추가한다.

```python
    def test_심판을_주면_문항마다_충실도를_잰다(self):
        def ask(week, question, history):
            return {"answer": "세 단계로 돕니다.", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        def judge(prompt):
            return json.dumps({"present": [True, False]})

        scores = run_suite([general(expect_elements=["가", "나"])], MATERIALS, ask,
                           judge=judge)

        assert scores[0]["completeness"] == pytest.approx(0.5)

    def test_심판을_안_주면_부르지_않는다(self):
        """기본이 꺼짐이어야 한다 - 심판은 문항당 호출을 하나 더해 무료 티어
        할당량에 두 배로 빨리 걸린다.
        """
        def ask(week, question, history):
            return {"answer": "답", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        scores = run_suite([general(expect_elements=["가", "나"])], MATERIALS, ask)

        assert scores[0]["completeness"] is None

    def test_터진_문항에는_충실도가_없다(self):
        def ask(week, question, history):
            raise RuntimeError("타임아웃")

        scores = run_suite([general(expect_elements=["가"])], MATERIALS, ask,
                           judge=lambda p: json.dumps({"present": [True]}))

        assert scores[0]["completeness"] is None
```

- [ ] **Step 2: 실패를 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_service.py qna/tests/test_evaluation_suite.py -v
```

Expected: `score_case() got an unexpected keyword argument 'completeness'`, `run_suite() got an unexpected keyword argument 'judge'`, `KeyError: 'completeness_rate'`로 FAIL.

- [ ] **Step 3: `_mean`을 추가한다**

`evaluation.py`의 `_rate` 정의 바로 아래에 넣는다.

```python
def _mean(values):
    """None을 뺀 평균. 값이 없으면 None — _rate와 같은 규율이다.

    비율이 아니라 평균인 것이 요점이다. 충실도는 참/거짓이 아니라 0~1 사이의
    값이고, 문항별 비율의 평균이어야 요소가 많은 문항이 지표를 지배하지 않는다.
    """
    counted = [value for value in values if value is not None]
    if not counted:
        return None
    return sum(counted) / len(counted)
```

- [ ] **Step 4: `_blank`에 키를 넣는다**

`evaluation.py`의 `_blank` 반환 dict에 `"completeness": None,`을 넣는다. 터진 문항은 어느 지표의 분모에도 들어가지 않는다.

```python
    return {"id": case.get("id"), "kind": case.get("kind", "general"),
            "grounded": None, "page_correct": None, "refused_correctly": None,
            "answer_correct": None, "completeness": None, "latency_ms": None,
            "prompt_tokens": None, "cached_tokens": None, "error": str(error)}
```

- [ ] **Step 5: `score_case`가 충실도를 받아 싣는다**

시그니처를 바꾼다.

```python
def score_case(case, outcome, pages, completeness=None):
```

docstring 끝에 한 문단을 더한다.

```python
    completeness는 **밖에서 재서 넣는다.** 이 함수는 순수해야 하고(문자열 매칭만
    한다) 심판은 LLM 호출이다. run_suite가 judge를 받아 여기 넘긴다.
```

반환 dict의 `"answer_correct"` 줄 아래에 넣는다.

```python
        "completeness": completeness,
```

- [ ] **Step 6: `_summarize`에 지표를 넣는다**

`"answer_accuracy"` 줄 아래에 넣는다.

```python
        # 담겨야 할 요소를 몇 할 담았는가. 문항별 비율의 평균이다 — 합으로 세면
        # 요소가 많은 문항이 지표를 지배한다.
        "completeness_rate": _mean([s.get("completeness") for s in scores]),
```

- [ ] **Step 7: `run_suite`가 심판을 받는다**

```python
def run_suite(cases, materials, ask, judge=None):
    """문항을 차례로 물어 채점 결과 목록을 돌려준다.

    ask(week, question, history) -> outcome. 모델 호출을 밖에서 주입받는 이유는
    이 루프가 모델·프롬프트 구성과 무관해야 하기 때문이다 — 계획 D에서 다른
    생성 방식으로 갈아끼울 때 여기를 건드리지 않는다.

    judge(prompt) -> JSON 문자열. 주면 문항마다 충실도를 잰다. **기본은 안 부른다** —
    문항당 호출이 하나 늘어 무료 티어 할당량에 두 배로 빨리 걸린다.
    """
    scores = []
    for case in cases:
        try:
            history = []
            # 맥락 질문은 이력을 만들기 위한 무대 장치다. 채점하지 않는다.
            for prior in case.get("context") or []:
                prior_outcome = ask(case["week"], prior, list(history))
                history.append((prior, prior_outcome.get("answer", "")))

            outcome = ask(case["week"], case["question"], list(history))
            completeness = (
                judge_completeness(case.get("expect_elements"),
                                   outcome.get("answer", ""), judge)
                if judge else None)
            scores.append(score_case(case, outcome, materials[case["week"]],
                                     completeness))
        except Exception as exc:  # noqa: BLE001 — 한 문항의 실패로 전체를 버리지 않는다
            logger.warning("[%s] 평가 실패: %s", case.get("id"), exc)
            scores.append(_blank(case, exc))
    return scores
```

- [ ] **Step 8: 통과를 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_service.py qna/tests/test_evaluation_suite.py -v && python -m pytest
```

Expected: 전부 PASS.

- [ ] **Step 9: 커밋**

```bash
git add qna-service/qna/services/evaluation.py qna-service/qna/tests/test_evaluation_service.py qna-service/qna/tests/test_evaluation_suite.py
git commit -F - <<'EOF'
feat(qna) : 충실도를 채점과 요약에 배선한다

completeness_rate는 문항별 비율의 평균이다. 요소 합으로 세면 요소가 많은
문항이 지표를 지배한다.

_rate 대신 _mean을 새로 뒀다 - 충실도는 참/거짓이 아니라 0~1 값이다.
못 잰 것은 전부 None이다. 0.0으로 내면 "답이 다 부실하다"로 읽히는데
그건 잰 적이 없는 것과 다르다.

run_suite가 judge를 받지만 기본은 안 부른다. 심판은 문항당 호출을 하나
더해 무료 티어 할당량에 두 배로 빨리 걸린다.
EOF
```

---

### Task 6: 함정 문항에 요소가 붙는 것을 막는다

`load_suite`가 세트의 계약을 지킨다. 틀린 잣대는 없는 잣대보다 나쁘다.

**Files:**
- Modify: `qna-service/qna/services/evaluation.py` (`load_suite`)
- Test: `qna-service/qna/tests/test_evaluation_suite.py`

**Interfaces:**
- Consumes: 없음
- Produces: `load_suite`가 `trap` + `expect_elements` 조합에 `ValueError`를 던진다. **비-trap 문항에 `expect_elements`를 요구하지는 않는다** (아래 이유).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_evaluation_suite.py`의 `TestLoadSuite` 안에 추가한다.

```python
    def test_함정에_요소가_있으면_거부한다(self, tmp_path):
        """거절이 정답인 문항에 담을 요소가 있다는 건 세트가 스스로 모순인 것이다.
        그런 문항은 충실도를 재려 들고, 잘 거절한 답이 0점을 받는다.
        """
        with pytest.raises(ValueError, match="expect_elements"):
            load_suite(write(tmp_path, [general(kind="trap", expect_pages=[],
                                                expect_elements=["가"])]))

    def test_요소가_없어도_적재된다(self, tmp_path):
        """요소 작성은 자료 접근을 요구하는 별도 작업이다. 없는 동안에도 기존
        지표는 그대로 돌아야 한다 — 필수로 만들면 세트가 못 열린다.
        """
        suite = load_suite(write(tmp_path, [general()]))

        assert suite["cases"][0].get("expect_elements") is None
```

- [ ] **Step 2: 실패를 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_suite.py -k "요소" -v
```

Expected: 첫 테스트가 `DID NOT RAISE ValueError`로 FAIL. 둘째는 PASS.

- [ ] **Step 3: `load_suite`에 검사를 넣는다**

`evaluation.py`의 `load_suite` 안, `expect_pages` 검사 블록 아래에 넣는다.

```python
        # 거절이 정답인 문항에는 담을 요소가 없다. 있으면 충실도를 재려 들고,
        # 잘 거절한 답이 0점을 받는다.
        if kind == "trap" and case.get("expect_elements"):
            raise ValueError(f"[{case_id}] 함정 문항에는 expect_elements가 "
                             f"없어야 합니다. 거절이 정답입니다.")
```

**비-trap에 `expect_elements`를 요구하지 않는다.** 요소 작성(Task 8)이 자료 접근을 요구하는 별도 작업이고, `--judge`는 옵트인이다. 필수로 만들면 요소가 채워지기 전에 세트가 안 열리고, 기존 지표까지 못 재게 된다.

- [ ] **Step 4: 통과를 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_suite.py -v
```

Expected: 전부 PASS.

- [ ] **Step 5: 커밋**

```bash
git add qna-service/qna/services/evaluation.py qna-service/qna/tests/test_evaluation_suite.py
git commit -F - <<'EOF'
feat(qna) : 함정 문항에 expect_elements가 붙는 것을 막는다

거절이 정답인 문항에 담을 요소가 있다는 건 세트가 스스로 모순인 것이다.
그대로 두면 잘 거절한 답이 충실도 0점을 받는다.

비-trap에 요소를 요구하지는 않는다 - 요소 작성은 자료 접근을 요구하는 별도
작업이고, 필수로 만들면 채워지기 전에 세트가 안 열려 기존 지표까지 못 잰다.
EOF
```

---

### Task 7: `manage.py evaluate --judge`

**Files:**
- Modify: `qna-service/qna/management/commands/evaluate.py` (`METRICS`, `add_arguments`, `handle`, `_report`)
- Test: `qna-service/qna/tests/test_evaluate_command.py`

**Interfaces:**
- Consumes: `evaluation.JUDGE_SCHEMA`, `evaluation.judge_completeness` (Task 4), `run_suite(..., judge=)` (Task 5), `answer.call_model_raw(..., schema=)` (Task 3)
- Produces: `--judge` 플래그. 환경변수 `QNA_JUDGE_MODEL` (없으면 `answer_service.DEFAULT_MODEL`).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_evaluate_command.py`를 고친다. **`fake_call`이 `schema`를 받게 하고 심판 호출을 구분한다.** Task 3 이후 `call_model_raw`가 `schema=`를 넘기므로 시그니처를 안 고치면 `TypeError`가 난다.

```python
SUITE = {
    "name": "tiny",
    "cases": [
        {"id": "g1", "week": 5, "kind": "general", "expect_pages": [2],
         "question": "둘째 페이지에 뭐가 있나요?",
         "expect_elements": ["힙순서 속성이 적혀 있다", "둘째 페이지다"]},
        {"id": "t1", "week": 5, "kind": "trap", "expect_pages": [],
         "question": "자료에 없는 것을 묻습니다."},
    ],
}

judged = []


def fake_call(contents, model=None, timeout_ms=None, cache_key=None, schema=None):
    """함정 질문에는 근거를 대지 않는, 잘 행동하는 모델. 심판 호출도 여기로 온다."""
    prompt = "".join(p for kind, p in contents if kind == "text")
    if "=== 요소 ===" in prompt:                       # 심판 호출이다
        judged.append(prompt)
        return json.dumps({"present": [True, False]}), {
            "prompt_tokens": 50, "cached_tokens": 0, "output_tokens": 5}
    if "자료에 없는 것" in prompt:
        body = {"answer": "자료에 없습니다.", "evidence_page": 0, "evidence_quote": ""}
    else:
        body = {"answer": "힙순서 속성입니다.", "evidence_page": 2,
                "evidence_quote": "힙순서 속성이 적혀 있습니다"}
    return json.dumps(body, ensure_ascii=False), {"prompt_tokens": 100,
                                                  "cached_tokens": 0, "output_tokens": 10}


@pytest.fixture(autouse=True)
def _clear_judged():
    judged.clear()
```

그리고 파일 끝에 테스트 두 개를 더한다.

```python
def test_심판을_켜면_충실도가_남는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    result = run(monkeypatch, suite_file, offering, user, tmp_path, judge=True)

    # g1은 요소 2개 중 1개 — 0.5. t1은 함정이라 요소가 없어 분모에서 빠진다.
    assert result["summary"]["completeness_rate"] == pytest.approx(0.5)
    assert judged, "심판을 부르지 않았다"


def test_심판을_안_켜면_부르지_않는다(
        monkeypatch, suite_file, offering, user, material, tmp_path):
    """기본이 꺼짐이어야 한다 — 심판은 문항당 호출을 하나 더해 무료 티어
    할당량(분당 15회)에 두 배로 빨리 걸린다.
    """
    result = run(monkeypatch, suite_file, offering, user, tmp_path)

    assert result["summary"]["completeness_rate"] is None
    assert judged == []
```

- [ ] **Step 2: 실패를 확인한다**

```bash
python -m pytest qna/tests/test_evaluate_command.py -v
```

Expected: `Unknown option(s) for evaluate command: judge`로 FAIL.

- [ ] **Step 3: import와 `METRICS`를 고친다**

`evaluate.py` 상단.

```python
import json
import os
import time
```

```python
from qna.services.evaluation import (JUDGE_SCHEMA, aggregate, load_suite,
                                     run_suite, with_retry)
```

`METRICS`의 `answer_accuracy` 줄 아래에 넣는다.

```python
    ("completeness_rate", "충실도", "ratio"),
```

- [ ] **Step 4: `--judge` 인자를 더한다**

`add_arguments`의 `--retries` 위에 넣는다.

```python
        parser.add_argument("--judge", action="store_true",
                            help="LLM 심판으로 충실도를 함께 잰다. 문항당 호출이 "
                                 "하나 늘어 무료 티어 할당량에 두 배로 빨리 걸린다. "
                                 "심판 모델은 QNA_JUDGE_MODEL로 바꾼다")
```

- [ ] **Step 5: 심판 호출자를 만든다**

`handle` 안, `chosen = ask_lines if cite == "lines" else ask` 바로 위에 넣는다.

```python
        # 심판은 answer 스키마가 아니라 자기 스키마로 답해야 한다. 자료 확인·자격
        # 확인과 같은 원칙으로 시작 전에 키를 본다 — 30문항을 다 태우고 나서
        # "키가 없습니다"를 보는 건 낭비다.
        judge = None
        if options.get("judge"):
            judge_model = os.environ.get("QNA_JUDGE_MODEL") or answer_service.DEFAULT_MODEL
            try:
                answer_service.check_credentials(judge_model)
            except RuntimeError as exc:
                raise CommandError(f"심판 모델({judge_model})을 부를 수 없습니다: {exc}")

            def judge(prompt):
                raw, _usage = answer_service.call_model_raw(
                    prompt, model=judge_model, schema=JUDGE_SCHEMA)
                return raw
```

- [ ] **Step 6: 머리글에 심판 여부를 적고 `run_suite`에 넘긴다**

머리글(132-133행)을 바꾼다. **결과 파일과 화면이 무엇을 잰 것인지 말해야 한다.**

```python
        judged = " · 심판 켬" if options.get("judge") else ""
        self.stdout.write(f"{suite['name']} · {len(cases)}문항 · {' → '.join(chain)} "
                          f"· {mode} · 인용 {how}{judged}\n")
```

`run_suite` 호출을 바꾼다.

```python
        scores = run_suite(cases, materials,
                           with_retry(chosen, retries=options["retries"]),
                           judge=judge)
```

- [ ] **Step 7: 충실도가 낮은 문항을 화면에 보여준다**

`_report`의 실패 목록에 더한다. 이 파일의 원칙이다 — *"실패 사례를 안 보이면 숫자만 남고 왜 틀렸는지는 영영 모른다."*

`failures` 조건에 한 줄 더한다.

```python
        failures = [s for s in scores
                    if s.get("error") or s["grounded"] is False
                    or s["page_correct"] is False or s["refused_correctly"] is False
                    or s.get("answer_correct") is False
                    or (s.get("completeness") is not None and s["completeness"] < 0.5)]
```

`why`를 만드는 `filter(None, [...])` 목록에 한 줄 더한다.

```python
                           f"충실도 {score['completeness'] * 100:.0f}%"
                           if (score.get("completeness") is not None
                               and score["completeness"] < 0.5) else "",
```

그리고 답을 보여주는 조건에 충실도를 더한다 — 무엇이 빠졌는지 보려면 답을 봐야 한다.

```python
                if (score.get("answer_correct") is False
                        or (score.get("completeness") is not None
                            and score["completeness"] < 0.5)):
                    self.stdout.write(f"      답: {score['answer'][:90]}")
                elif score.get("evidence_quote"):
                    self.stdout.write(f"      인용: {score['evidence_quote'][:70]}")
```

- [ ] **Step 8: 통과를 확인한다**

```bash
python -m pytest qna/tests/test_evaluate_command.py -v && python -m pytest
```

Expected: 전부 PASS.

- [ ] **Step 9: README의 환경변수 표에 한 줄 더한다**

`README.md:233` 근처의 표에 넣는다.

```markdown
| `QNA_JUDGE_MODEL` | `QNA_MODEL`의 기본값 | 충실도 심판 모델 (`evaluate --judge`에서만 쓴다) |
```

- [ ] **Step 10: 커밋**

```bash
git add qna-service/qna/management/commands/evaluate.py qna-service/qna/tests/test_evaluate_command.py README.md
git commit -F - <<'EOF'
feat(qna) : evaluate --judge로 충실도를 함께 잰다

기본은 꺼짐이다. 심판이 문항당 호출을 하나 더해 무료 티어 분당 15회에 두 배로
빨리 걸리고, 관측이 본 평가를 죽이면 안 된다.

자료·자격 확인과 같은 원칙으로 시작 전에 심판 모델 키를 본다. 30문항을 다
태우고 나서 "키가 없습니다"를 보는 건 낭비다.

충실도 50% 미만 문항은 답과 함께 화면에 보여준다 - 무엇이 빠졌는지 보려면
답을 봐야 한다.
EOF
```

---

### Task 8: 문항 세트에 `expect_elements`를 채운다

**이 태스크는 강의자료 접근이 필요하다.** 자료는 교수 저작물이라 레포에 없다(`conftest.py`의 `make_pdf` 주석 참조). 요소를 자료 없이 적으면 정답지가 추측이 되고, 그러면 지표 전체가 뜻을 잃는다.

**Files:**
- Modify: `qna-service/qna/eval/algorithms-week5-6.json` (trap 아닌 25문항)

**Interfaces:**
- Consumes: `load_suite`의 검사 (Task 6)
- Produces: 세트의 각 비-trap 문항에 `expect_elements: list[str]`

- [ ] **Step 1: 문항별 근거 쪽의 자료 텍스트를 뽑는다**

```bash
cd qna-service
python manage.py shell <<'EOF'
import json
from classes.models import ClassOffering
from django.contrib.auth import get_user_model
from qna.models import ClassMaterial

owner = get_user_model().objects.get(username="20211234")   # 자료를 올린 학번으로 바꾼다
offering = ClassOffering.objects.get(id=3)                   # 개설강좌 id로 바꾼다
suite = json.load(open("qna/eval/algorithms-week5-6.json", encoding="utf-8"))

for case in suite["cases"]:
    if case["kind"] == "trap":
        continue
    pages = ClassMaterial.material_for(owner, offering, case["week"]).page_map()
    print(f"\n===== [{case['id']}] {case['question']}")
    for page in case["expect_pages"]:
        print(f"--- {case['week']}주차 p.{page} ---")
        print(pages.get(page, "(그 쪽에 텍스트가 없다)"))
EOF
```

- [ ] **Step 2: 요소를 적는다**

문항마다 `expect_elements`를 넣는다. 규칙:

- **자료에 실제로 적힌 것만 적는다.** 요소 목록이 "자료에 있는 만큼"의 상한이다. 자료에 없는 요소를 넣으면 모델이 그걸 담을 유일한 방법이 환각이 되고, 지표가 환각을 보상한다.
- **내용을 적고 표현을 적지 않는다.** 심판이 "표현이 달라도 뜻이 같으면 담긴 것으로" 판단한다.
- **개수가 사실형/설명형의 프록시가 된다** — Task 9의 지연 판정이 이 개수를 쓴다.
  - 사실형("복잡도가 뭐야"): 1~2개
  - 설명형("설명해줘", "왜", "어떻게"): 3~5개
- **`trap` 5문항에는 넣지 않는다.** `load_suite`가 막는다.

설명형 문항 예시:

```json
{
  "id": "w5-v03",
  "week": 5,
  "kind": "visual",
  "expect_pages": [8],
  "question": "삽입 알고리즘 수도코드 설명해줘",
  "expect_elements": [
    "마지막 자리에 새 노드를 단다",
    "upHeap으로 부모와 비교하며 올린다",
    "힙순서가 회복되면 멈춘다"
  ]
}
```

사실형 문항 예시:

```json
{
  "id": "w5-g02",
  "week": 5,
  "kind": "general",
  "expect_pages": [7],
  "question": "선택 정렬의 전체 수행시간은 왜 O(n^2)인가요?",
  "expect_elements": [
    "removeMin을 n회 반복한다",
    "각 removeMin이 O(n)이다"
  ]
}
```

- [ ] **Step 3: 세트가 적재되는지 확인한다**

```bash
python -m pytest qna/tests/test_evaluation_suite.py -v
python manage.py shell -c "
from qna.services.evaluation import load_suite
s = load_suite('qna/eval/algorithms-week5-6.json')
n = [c for c in s['cases'] if c['kind'] != 'trap' and not c.get('expect_elements')]
print(f\"요소 없는 비-trap 문항: {[c['id'] for c in n]}\")
print(f\"요소 1~2개(사실형): {sum(1 for c in s['cases'] if 1 <= len(c.get('expect_elements') or []) <= 2)}\")
print(f\"요소 3개 이상(설명형): {sum(1 for c in s['cases'] if len(c.get('expect_elements') or []) >= 3)}\")
"
```

Expected: 요소 없는 비-trap 문항이 **빈 목록**. 사실형·설명형 개수 합이 25.

- [ ] **Step 4: 커밋**

```bash
git add qna-service/qna/eval/algorithms-week5-6.json
git commit -F - <<'EOF'
feat(qna) : 문항 25개에 담겨야 할 요소를 적는다

충실도 심판의 정답지다. 자료에 실제로 적힌 것만 적었다 - 자료에 없는 요소를
넣으면 모델이 그걸 담을 유일한 방법이 환각이 되고, 지표가 환각을 보상한다.

요소 개수가 사실형/설명형의 프록시가 된다(1~2개 사실형, 3개 이상 설명형).
kind는 자료 형태 구분이라 질문 유형을 못 가린다.

함정 5문항에는 넣지 않았다. 거절이 정답이라 담을 요소가 없다.
EOF
```

---

### Task 9: before/after를 재고 결과를 남긴다

**Files:**
- Create: `arnav_server/docs/qna/2026-08-11-answer-richness-results.md`

**Interfaces:**
- Consumes: Task 1(프롬프트), Task 7(`--judge`), Task 8(요소)이 전부 끝나 있어야 한다
- Produces: 결과 문서. 되돌림 판정의 근거.

- [ ] **Step 1: before를 3회 잰다**

Task 1을 되돌린 상태에서 재야 한다. 코드를 손으로 고치지 말고 커밋을 이용한다.

```bash
cd qna-service
git stash list   # 깨끗한지 확인
git log --oneline -1 --format=%H > /tmp/head.txt

# Task 1 커밋만 되돌린 임시 상태
git revert --no-commit <Task 1의 커밋 해시>

for i in 1 2 3; do
  python manage.py evaluate --set qna/eval/algorithms-week5-6.json \
      --class-id 3 --owner 20211234 --judge --label before-$i
done

git revert --abort 2>/dev/null || git reset --hard "$(cat /tmp/head.txt)"
```

**`--judge`를 반드시 켠다.** before에 충실도가 없으면 비교할 대상이 없다.

- [ ] **Step 2: after를 3회 잰다**

```bash
for i in 1 2 3; do
  python manage.py evaluate --set qna/eval/algorithms-week5-6.json \
      --class-id 3 --owner 20211234 --judge --label after-$i
done
```

- [ ] **Step 3: 사실형 지연이 안 올랐는지 문항별로 확인한다**

`by_kind` 평균으로는 못 잰다 — `kind`는 자료 형태 구분(`visual`은 표·수식)이지 질문 유형이 아니고, `general` 12문항 안에도 설명형이 섞여 있다.

```bash
python - <<'EOF'
import json, statistics
from pathlib import Path

def load(label):
    return json.loads(Path(f"eval-results/algorithms-week5-6-{label}.json")
                      .read_text(encoding="utf-8"))

suite = json.load(open("qna/eval/algorithms-week5-6.json", encoding="utf-8"))
elements = {c["id"]: len(c.get("expect_elements") or []) for c in suite["cases"]}

for name, want in (("사실형(요소 1~2개)", lambda n: 1 <= n <= 2),
                   ("설명형(요소 3개 이상)", lambda n: n >= 3)):
    for stage in ("before", "after"):
        values = [s["latency_ms"] for i in (1, 2, 3)
                  for s in load(f"{stage}-{i}")["scores"]
                  if s.get("latency_ms") and want(elements.get(s["id"], 0))]
        print(f"{name} {stage}: 중앙값 {statistics.median(values):,.0f}ms "
              f"({len(values)}건)")
EOF
```

- [ ] **Step 4: 결과 문서를 쓴다**

`docs/qna/2026-08-11-answer-richness-results.md`. **3회 값을 다 적는다.** 평균만 적으면 LLM 심판의 재현성 약점이 감춰진다 — 캐스케이드를 검증할 때(`docs/qna/2026-08-11-cascade-repeat-results.md`) 같은 방식으로 편차를 드러낸 선례가 있다.

```markdown
# 답변 충실도 — before/after

2026-08-11 · algorithms-week5-6 30문항 · <모델> · 각 3회

## 지표

| 지표 | before (3회) | after (3회) | 판정 |
|---|---|---|---|
| 충실도 | / / | / / | |
| 근거 성립률 | / / | / / | **3%p 이상 떨어지면 되돌림** |
| 거절 정확도 | / / | / / | **떨어지면 되돌림** |
| 근거 정확도 | / / | / / | |
| 답변 정확도 | / / | / / | |
| 캐시 hit ratio | / / | / / | 5주차가 문턱을 넘었는가 |

## 사실형 지연이 지켜졌는가

문항 id로 짝지어 요소 개수로 가른 결과. (Step 3 출력을 붙인다)

| | before 중앙값 | after 중앙값 |
|---|---|---|
| 사실형 (요소 1~2개) | | |
| 설명형 (요소 3개 이상) | | |

## 답변이 실제로 어떻게 바뀌었는가

같은 문항의 before/after 답변을 나란히 둔다. 숫자만 남기면 무엇이 좋아졌는지
사람이 판단할 수 없다.

## 캐싱 — explicit이 필요한가

before에서 5주차 hit ratio가 0%였던 이유는 최소 토큰 문턱 아래였기 때문이다.
`_ANSWER_RULES`가 global 층을 약 400자 늘렸는데 문턱을 넘었는가.
넘었다면 explicit 캐시(`client.caches.create`)의 값어치가 크게 준다.

## 판정
```

- [ ] **Step 5: 되돌림 조건을 확인한다**

`grounding_rate`가 3%p 이상 떨어졌거나 `refusal_accuracy`가 떨어졌으면 **Task 1을 되돌린다.** 근거가 헐거운 긴 답은 정확한 짧은 답보다 나쁘다 — 이 서비스가 파는 것이 근거다.

떨어졌다면 되돌리기 전에 `_ANSWER_RULES` 마지막 줄("자료에 없는 내용으로 분량을 채우지 않는다")을 강화해 한 번 더 재본다. 그래도 안 되면 되돌린다.

- [ ] **Step 6: 커밋**

```bash
git add docs/qna/2026-08-11-answer-richness-results.md
git commit -F - <<'EOF'
docs(qna) : 답변 충실도 before/after 3회 실측

3회 값을 다 적었다. 평균만 적으면 LLM 심판의 재현성 약점이 감춰진다.

사실형 지연은 by_kind 평균이 아니라 문항 id로 짝지어 요소 개수로 갈라
확인했다 - kind는 자료 형태 구분이라 질문 유형을 못 가린다.
EOF
```

---

## 자체 검토 결과

**스펙 커버리지**

| 스펙 항목 | 태스크 |
|---|---|
| A. `_ANSWER_RULES`를 인용 규칙과 대칭으로 | Task 1 |
| B. 스키마 `answer` description | Task 1 Step 6 |
| C. 캐시 규율 + 새 순서 테스트 | Task 1 Step 1·7 |
| D. 프론트 `.caption` 줄바꿈 | Task 2 |
| E. `expect_elements` / 심판 / `completeness_rate` / `--judge` | Task 4·5·6·7·8 |
| 검증 (3회, 성공 기준, 되돌림) | Task 9 |
| 캐싱을 건드리지 않음 | Global Constraints, Task 9 Step 4 |

스펙에 있으나 계획에 없던 것: `call_contents_raw`의 스키마 통과 — 스펙이 "심판이 자기 스키마로 답한다"를 전제하는데 그 배선이 빠져 있었다. **Task 3으로 추가했다.**

**타입 일관성**

- `judge_completeness(elements, answer, ask_judge) -> float | None` — Task 4 정의, Task 5(`run_suite`)에서 사용. 인자 순서 일치.
- `ask_judge(prompt) -> str` (JSON 문자열) — Task 4 계약, Task 7의 `judge(prompt)` 클로저가 구현. 일치.
- `score_case(case, outcome, pages, completeness=None)` — Task 5 정의, 테스트 호출부(`completeness=` 키워드) 일치.
- `run_suite(cases, materials, ask, judge=None)` — Task 5 정의, Task 7 호출부(`judge=judge`) 일치.
- `call_model_raw(prompt, model=None, schema=None)` — Task 3 정의, Task 7 호출부 일치.
- `JUDGE_SCHEMA` — Task 4에서 `evaluation.py`에 정의, Task 7이 import. 일치.
- Task 7의 `fake_call` 시그니처가 `schema=None`을 받는다 — Task 3이 `call_model_raw`에서 이걸 넘기므로 필수다. 반영됨.

**남은 의존성**

Task 8은 **강의자료 접근이 필요하다.** Task 1~7은 자료 없이 끝낼 수 있고, Task 9는 Task 8 없이는 충실도 지표가 전부 `None`이 되어 뜻이 없다.
