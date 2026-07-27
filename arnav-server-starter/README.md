# arnav-server — 백엔드 · 데이터 · 툴

대양AI센터 AR 길찾기의 서버(FastAPI NLU)와 **데이터 원본(data/)**, 데이터 툴. Unity 클라이언트는 [arnav-unity](../arnav-unity) 레포.

- 기준 문서: [docs/unified-tech-doc.md](docs/unified-tech-doc.md)
- **data/는 여기가 유일한 원본.** Unity에는 `python tools/sync_unity_data.py`로 복사한다.

## 빠른 시작 (Python 3.10+)

```bash
cd server
pip install -e ".[dev]"
pytest                        # 샘플 데이터로 통과해야 정상
uvicorn app.main:app --reload
curl localhost:8000/data/bundle
curl -X POST localhost:8000/query -H 'Content-Type: application/json' -d '{"text":"B112 어디야"}'
curl -X POST localhost:8000/query -H 'Content-Type: application/json' -d '{"text":"가까운 화장실"}'
```

LLM NLU(`app/services/nlu.py`의 `handle()`)는 `.env`에 `GEMINI_API_KEY` 설정 시 활성화(Gemini Interactions API,
`google-genai` SDK, `.env`는 `python-dotenv`로 `main.py` 시작 시 자동 로드), 없거나 호출 실패 시
`app/services/nlu_fallback.py`의 룰 매칭으로 동작 (오프라인 데모 모드).

서버는 unified-tech-doc §7("서버는 NLU만") 원칙대로 얇게 유지한다: 그래프·A*·최근접 시설 다익스트라(§6.3)는
모두 클라이언트(Unity) 담당이며, `/query`는 `candidates`만 돌려준다.

## 규칙
- `data/survey-exports/`는 측량 직후 바로 커밋 (가장 비싼 자산)
- data JSON 수정 → CI가 참조 검증 → Unity 반영은 sync 스크립트로
