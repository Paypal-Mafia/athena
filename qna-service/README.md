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
