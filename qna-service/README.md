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
