from fastapi.testclient import TestClient

from app.main import app


def test_health():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"ok": True}


def test_bundle():
    with TestClient(app) as c:
        b = c.get("/data/bundle").json()
        assert {"nodes", "edges", "pois", "professors", "courses"} <= set(b)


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


def test_class_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "12시에 선형대수 어디서 해"}).json()
        assert r["intent"] == "find_class"
        assert r["destination"]["poi_id"] == "PB112"


def test_facility_query():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "가까운 화장실", "current_node": 45}).json()
        assert r["intent"] == "find_nearest_facility"
        assert len(r["candidates"]) == 1


def test_unknown():
    with TestClient(app) as c:
        r = c.post("/query", json={"text": "오늘 날씨 어때"}).json()
        assert r["intent"] == "unknown"
