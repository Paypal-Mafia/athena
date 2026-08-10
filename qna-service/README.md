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

    python -m pytest          # 백엔드 (307개)
    cd frontend && npm test   # 프론트 (97개)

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
