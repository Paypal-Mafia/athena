from datetime import datetime
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.data_loader import DataStore
from app.main import app
from app.services import resolvers

# 실제 조사 데이터(professors.csv/courses.csv)는 더미 측량 좌표(tools/gen_dummy_survey.py)로
# 빌드돼서 poi_id가 실행마다 재배정될 수 있다 -> 하드코딩 대신 이름으로 조회해서 비교한다.
STORE = DataStore.load()


def _poi_id(name):
    return STORE.poi_by_alias(name)["id"]


def test_health():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"ok": True}


def test_bundle():
    with TestClient(app) as c:
        b = c.get("/data/bundle").json()
        assert {"nodes", "edges", "pois", "professors", "courses"} <= set(b)
        assert len(b["professors"]) == len(STORE.professors)
        assert {p["name"] for p in b["pois"]} >= {"센B112", "6층 화장실", "6층 화장실(별관)"}


def test_room_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "B112 어디야"}).json()
        assert r["intent"] == "find_room"
        assert r["destination"]["poi_id"] == _poi_id("센B112")


def test_professor_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "백경준 교수님 연구실 찾아줘"}).json()
        assert r["intent"] == "find_professor_office"
        assert r["destination"]["poi_id"] == STORE.professors["백경준"]["office_poi_id"]


def test_professor_query_newly_scraped():
    # professors.csv 스크래핑으로 새로 추가된 교수도 바로 검색돼야 함
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "권순일 교수님 연구실 찾아줘"}).json()
        assert r["intent"] == "find_professor_office"
        assert r["destination"]["poi_id"] == STORE.professors["권순일"]["office_poi_id"]


def test_class_query_ambiguous_returns_clarify():
    # "선형대수"는 여러 학과·교수·분반이 개설 -> 교수/분반 언급 없으면 되물어야 함
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "선형대수 어디서 해"}).json()
        assert r["intent"] == "clarify"
        assert len({cand["poi_id"] for cand in r["candidates"]}) > 1
        assert {"백경준", "박태순"} <= {cand["professor"] for cand in r["candidates"]}


def test_find_class_filters_by_professor():
    r = resolvers.find_class(STORE, "선형대수", professor="박태순")
    assert r["intent"] == "find_class"
    assert r["destination"]["poi_id"] == _poi_id("센604호")


def test_find_class_filters_by_section():
    # 학수번호(분반)는 학과마다 재사용되므로 section만으론 못 좁히고 교수명과 함께 줘야 특정됨.
    # 유영환 001분반은 주 2회(요일별로 행이 나뉨) 수업이지만 같은 강의실이라 바로 특정돼야 함.
    r = resolvers.find_class(STORE, "선형대수", professor="유영환", section="001")
    assert r["intent"] == "find_class"
    assert r["destination"]["poi_id"] == _poi_id("센B206")


def test_facility_query_returns_candidates():
    # 최근접 선택은 클라이언트 다익스트라 담당 (§6.3) — 서버는 candidates만 반환
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "가까운 화장실"}).json()
        assert r["intent"] == "find_nearest_facility"
        assert {cand["name"] for cand in r["candidates"]} == {"6층 화장실", "6층 화장실(별관)"}


def test_unknown():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "오늘 날씨 어때"}).json()
        assert r["intent"] == "unknown"


def _course(name, professor):
    return next(c for c in STORE.courses if c["name"] == name and c["professor"] == professor)


def test_find_empty_room_excludes_occupied(monkeypatch):
    # 선형대수(백경준) 001분반은 화 12:00-13:30 -> 2024-01-02(화) 12:30엔 그 강의실만 제외돼야 함
    course = _course("선형대수", "백경준")
    monkeypatch.setattr(resolvers, "_now_kst", lambda: datetime(2024, 1, 2, 12, 30, tzinfo=resolvers.KST))
    r = resolvers.find_empty_room(STORE)
    assert r["intent"] == "find_empty_room"
    assert course["poi_id"] not in {c["poi_id"] for c in r["candidates"]}


def test_find_empty_room_keyword_fallback():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "지금 빈 강의실 어디야"}).json()
        assert r["intent"] == "find_empty_room"


def test_professor_in_class_flag(monkeypatch):
    course = _course("선형대수", "백경준")  # 화 12:00-13:30

    monkeypatch.setattr(resolvers, "_now_kst", lambda: datetime(2024, 1, 2, 12, 30, tzinfo=resolvers.KST))
    assert resolvers.find_professor_office(STORE, course["professor"])["in_class"] is True

    monkeypatch.setattr(resolvers, "_now_kst", lambda: datetime(2024, 1, 2, 15, 0, tzinfo=resolvers.KST))
    assert resolvers.find_professor_office(STORE, course["professor"])["in_class"] is False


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
    assert r["destination"]["poi_id"] == _poi_id("센B112")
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
    assert r["destination"]["poi_id"] == _poi_id("센604호")
