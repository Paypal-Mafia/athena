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

    python -m pytest          # 백엔드 (344개)
    cd frontend && npm test   # 프론트 (137개)

## 강의자료에 없는 질문

자료에서 근거를 못 찾으면 **자료 밖 지식으로 다시 답한다**(2단계). 1단계는 조금도
바뀌지 않는다 — 근거 성립률이라는 우리 유일한 자동 잣대가 그 경로 위에서 재어진다.

화면은 두 경우를 구분해 보여준다:

| 칩 | 뜻 |
|---|---|
| (없음) | 강의자료에 근거가 있다. 왼쪽 자료에 그 구간이 칠해진다 |
| **인터넷 검색** + 출처 링크 | 검색으로 확인했다 |
| **강의자료 밖** | 검색을 못 쓰는 상태라 모델이 아는 것으로 답했다 |

**무료 티어에서는 검색 그라운딩 할당량이 0이다**(실측: 도구 없이 200, `google_search`를
붙이면 429). 그래서 지금은 대개 "강의자료 밖"으로 나간다. 유료 키를 넣으면 코드
변경 없이 출처가 붙기 시작한다. 끄려면 `QNA_WEB_SEARCH=0` — 동작이 이 기능 이전으로
정확히 돌아간다.

품질 평가는 이 단계를 **끈 채로** 돈다. 함정 문항이 재는 것이 "자료에 없으면
거절하는가"인데, 켜면 거절하지 않는 게 정답이 되어 잣대가 무의미해진다.

## 가입할 때 세종대 재학생인지 확인하기

세종대는 외부 서비스에 내주는 OAuth 제공자가 없다. `iml1111/sejong-univ-auth`가 하는 일은
학생이 준 포털 자격증명으로 학교 사이트에 대신 로그인해 보고, 되면 구성원으로 판정하는
것이다. 토큰이 아니라 비밀번호를 대신 들고 가는 방식이라 규칙이 셋 있다.

- **포털 비밀번호는 저장하지 않는다.** 확인에 한 번 쓰고 버린다. 우리 서비스 비밀번호는
  따로 받는다. `test_portal_password_is_never_stored_anywhere`가 저장된 행을 실제로 뒤진다.
- **확인은 가입 때 한 번뿐이다.** 로그인 경로는 세종대를 부르지 않는다. 매번 부르면
  비밀번호가 지나가는 횟수가 로그인 횟수만큼 늘고, 학교가 죽을 때 우리도 같이 죽는다.
- **거부(400)와 확인 불가(503)를 가른다.** 학교가 답을 못 준 것을 "비밀번호가 틀렸다"로
  돌려주면, 학교 서버가 흔들리는 동안 멀쩡한 학생이 자기 비밀번호를 의심한다.

확인되면 계정에 학교가 준 **이름·학과**가 붙는다(사람이 적어 낸 이름보다 우선한다).
남는 것은 그 둘과 확인 시각·확인 방식뿐이다.

    pip install sejong-univ-auth        # 없어도 서버는 뜬다. 그때 가입은 503이 된다
    QNA_SEJONG_AUTH=0                   # 확인을 끄면 예전처럼 아무 학번으로나 가입된다

`ClassicSession`은 기본 순서에서 빠져 있다 — 그 방식이 두드리는 `userLogin.do`가
2026-08-11 기준 404다. **주소가 살아 있는 것과 로그인이 뚫리는 것은 다르다.** 후자는
진짜 세종대 계정으로 한 번 넣어 봐야 확인된다. 자세한 것은
`accounts/services/sejong_member.py` docstring.

## 시간표 캡처로 수강 과목 등록하기

에브리타임 시간표 화면 캡처를 올리면 이번 학기 수강 과목 후보를 돌려준다.
세종대에는 개인 수강내역 공개 API가 없어서(`sejong-univ-auth`도 이름·학과·학년까지다)
캡처가 유일한 경로다.

    POST /api/classes/timetable-scan     (multipart: image=<png|jpg>, apply=true|false)

화면은 `/enroll/timetable`. **읽고 바로 등록하지 않는다** — "이렇게 읽었어요, 맞나요?"를
먼저 보여주고 사람이 켠 것만 등록한다. 등록은 새 API가 아니라 기존
`POST /api/classes/<id>/enroll`을 과목 수만큼 부른다(그래야 사람이 직접 고른 강좌도 등록된다).

- **이미지는 저장하지 않는다.** 요청 메모리에서만 읽고 버린다.
- `apply` 없이 부르면 **제안만** 한다. 화면은 이 경로만 쓴다.
- `auto: true` 의 조건은 **후보가 하나로 좁혀졌고**, 그 다음 둘 중 하나다.
  ① 캡처의 요일·시간이 그 강좌의 시간표와 일치(왕복 확인), 또는
  ② **카탈로그에 시간이 아예 없는 강좌**(K-MOOC 등 128행 / 5.1%). 확인할 방법이 없는 것과
  확인해 봤더니 틀린 것은 다르다. ②가 33.3% 함정을 다시 열지 않는 이유는 후보 1개 조건이
  앞에 있기 때문이다 — 시간표 없는 128행 중 이름이 유일한 것은 64행뿐이고 나머지는 여기서 걸린다.
- `schedule_checked` 는 3상태다: `true` 시간표로 확인 / `false` 어긋남 / `null` 확인할 방법 없음.
  화면이 사람에게 "무엇으로 확인했는지"를 말해 주려면 이 셋이 구별돼야 한다.
- **화면이 미리 체크해 두는 것은 `auto` 와 다르다.** `matched_by` 에 `강의실` 이 있으면
  체크를 켜 두지 않는다 — 이름·시간표가 모두 같아 **강의실만이 판별자**인 행이 카탈로그에
  518개 있고(캡스톤 6반이 그 경우), 거기서는 강의실 번호 한 글자 오독이 곧 다른 교수님
  수업으로의 오등록이 된다. 시간표 왕복 확인은 이걸 못 잡는다 — 시간표가 어차피 다 같으니까.
  `apply=true` 로 API를 직접 부르면 이 보호가 없다. 화면을 쓰는 편이 안전하다.
- 되돌리기는 기존 `DELETE /api/classes/<id>/enroll`.

## 학사일정 받아오기

    python manage.py sync_academic_calendar --dry-run     # 무엇이 바뀌는지만
    python manage.py sync_academic_calendar               # classes/data/ 갱신

크론으로 하루 한 번 부르면 되지만 **스케줄은 켜져 있지 않다.** `sejong.ac.kr/robots.txt`가
AI 크롤러를 전면 차단하고 모든 user-agent에 `Crawl-delay: 10`을 걸고 있어서, 우리 용도가
그 경계 안인지는 사람이 판단할 문제다. 자세한 것은 `classes/services/academic_calendar.py`
docstring.

## 답변 품질 재기

프롬프트나 모델을 고칠 때마다 무엇이 좋아지고 나빠졌는지 잰다. 30문항 · 6지표.
자세한 내용과 문항 추가 규칙은 [`qna/eval/README.md`](qna/eval/README.md).

    python manage.py evaluate --set qna/eval/algorithms-week5-6.json \
        --class-id <개설강좌 id> --owner <학번> --label baseline

**근거 성립률**이 이 중 가장 값지다 — 정답지 없이 자동으로 재지고, 환각의 직접
신호다. 모델이 자료에 없는 문장을 지어내면 원문에서 되찾을 수 없다.

## 강의자료 추출을 고쳤을 때

이미 올라온 자료는 옛 텍스트를 들고 있다. 보관된 PDF 원본에서 다시 뽑는다.

    python manage.py reextract_materials --dry-run   # 바뀌는 양만 확인
    python manage.py reextract_materials

## 배포

레포 루트의 `Dockerfile.qna` + Railway. 절차는
`docs/superpowers/plans/2026-08-09-qna-frontend.md`의 Task 8 체크리스트 참고.
