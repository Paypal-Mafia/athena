# arnav-server — 백엔드 · 데이터 · 툴

대양AI센터 AR 길찾기의 서버(FastAPI NLU)와 **데이터 원본(data/)**, 데이터 툴. Unity 클라이언트는 [arnav-unity](../arnav-unity) 레포.

- 기준 문서: [docs/unified-tech-doc.md](docs/unified-tech-doc.md)
- **data/는 여기가 유일한 원본.** Unity에는 `python tools/sync_unity_data.py`로 복사한다.

## 빠른 시작 (Python 3.10+)

```bash
cd server
pip install -e ".[dev]"
pytest                        # 샘플 데이터로 7개 통과해야 정상
uvicorn app.main:app --reload
curl -X POST localhost:8000/query -H 'Content-Type: application/json' -d '{"text":"B112 어디야"}'
```

LLM NLU는 `.env`에 `ANTHROPIC_API_KEY` 설정 시 활성화, 없으면 룰 폴백만으로 동작 (오프라인 데모 모드).

## 규칙
- `data/survey-exports/`는 측량 직후 바로 커밋 (가장 비싼 자산)
- data JSON 수정 → CI가 참조 검증 → Unity 반영은 sync 스크립트로
