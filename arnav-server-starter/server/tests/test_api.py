from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.data_loader import DataStore
from app.main import app
from app.services import resolvers


def test_health():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"ok": True}


def test_bundle():
    with TestClient(app) as c:
        b = c.get("/data/bundle").json()
        assert {"nodes", "edges", "pois", "professors", "courses"} <= set(b)
        assert any(n["id"] == 45 for n in b["nodes"])
        assert {p["id"] for p in b["pois"]} >= {"PB112", "P604", "P6T", "P6T2"}


def test_room_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "B112 어디야"}).json()
        assert r["intent"] == "find_room"
        assert r["destination"]["poi_id"] == "PB112"


def test_professor_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "백경준 교수님 연구실 찾아줘"}).json()
        assert r["intent"] == "find_professor_office"
        assert r["destination"]["approach_node_id"] == 47


def test_class_query_ambiguous_returns_clarify():
    # 더미 데이터에 "선형대수"가 001(백경준)/002(박태순) 두 분반 -> 교수/분반 언급 없으면 되물어야 함
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "선형대수 어디서 해"}).json()
        assert r["intent"] == "clarify"
        assert len(r["candidates"]) == 2
        assert {cand["professor"] for cand in r["candidates"]} == {"백경준", "박태순"}


def test_find_class_filters_by_professor():
    store = DataStore.load()
    r = resolvers.find_class(store, "선형대수", professor="박태순")
    assert r["intent"] == "find_class"
    assert r["destination"]["poi_id"] == "P604"


def test_find_class_filters_by_section():
    store = DataStore.load()
    r = resolvers.find_class(store, "선형대수", section="001")
    assert r["intent"] == "find_class"
    assert r["destination"]["poi_id"] == "PB112"


def test_facility_query_returns_candidates():
    # 최근접 선택은 클라이언트 다익스트라 담당 (§6.3) — 서버는 current_node를 받아도 후보 전체만 반환
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "가까운 화장실", "current_node": 45}).json()
        assert r["intent"] == "find_nearest_facility"
        assert {cand["poi_id"] for cand in r["candidates"]} == {"P6T", "P6T2"}


def test_unknown():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "오늘 날씨 어때"}).json()
        assert r["intent"] == "unknown"


def _fake_gemini_interaction(name, arguments):
    step = MagicMock()
    step.type = "function_call"
    step.name = name
    step.arguments = arguments

    interaction = MagicMock()
    interaction.steps = [step]
    return interaction


def test_llm_path_with_mocked_gemini(monkeypatch):
    # 실제 API 키/네트워크 없이 LLM 경로(services/nlu.py의 handle)가 정상 동작하는지 검증.
    # GEMINI_API_KEY가 있어야 LLM 경로를 타므로 가짜 값을 넣고, google.genai.Client만 모킹한다.
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    fake_client = MagicMock()
    fake_client.interactions.create.return_value = _fake_gemini_interaction(
        "find_room", {"room": "B112"})

    with patch("google.genai.Client", return_value=fake_client):
        with TestClient(app) as c:
            r = c.post("/query", json={"text": "B112 어디야"}).json()

    assert r["intent"] == "find_room"
    assert r["destination"]["poi_id"] == "PB112"
    fake_client.interactions.create.assert_called_once()


def test_llm_path_extracts_professor_to_disambiguate_class(monkeypatch):
    # LLM이 발화에서 course뿐 아니라 professor까지 뽑아주면 clarify 없이 바로 특정돼야 함
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    fake_client = MagicMock()
    fake_client.interactions.create.return_value = _fake_gemini_interaction(
        "find_class", {"course": "선형대수", "professor": "박태순"})

    with patch("google.genai.Client", return_value=fake_client):
        with TestClient(app) as c:
            r = c.post("/query", json={"text": "박태순 교수님 선형대수 어디서 해"}).json()

    assert r["intent"] == "find_class"
    assert r["destination"]["poi_id"] == "P604"
