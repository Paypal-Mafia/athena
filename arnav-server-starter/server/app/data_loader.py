"""JSON 5종 로드 + 참조 검증 + 인덱스 빌드. 깨진 참조가 있으면 서버를 시작시키지 않는다 (FK 검증 대체)."""
import json
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class DataError(Exception):
    pass


def _norm(s: str) -> str:
    return s.replace(" ", "").lower()


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass
class DataStore:
    nodes: dict          # id -> node
    edges: list
    pois: dict           # id -> poi
    professors: dict     # 이름 -> record
    courses: list
    alias_index: dict    # 정규화된 별칭 -> poi id

    @classmethod
    def load(cls, data_dir: str | None = None) -> "DataStore":
        d = Path(data_dir or os.environ.get("DATA_DIR") or DEFAULT_DATA_DIR)
        nodes = {n["id"]: n for n in _read(d / "nodes.json")}
        edges = _read(d / "edges.json")
        pois = {p["id"]: p for p in _read(d / "pois.json")}
        professors = {p["name"]: p for p in _read(d / "professors.json")}
        courses = _read(d / "courses.json")

        for p in pois.values():
            if p["approach_node_id"] not in nodes:
                raise DataError(f"poi {p['id']}: approach_node_id {p['approach_node_id']} 없음")
        for e in edges:
            if e["from"] not in nodes or e["to"] not in nodes:
                raise DataError(f"edge {e}: 존재하지 않는 노드 참조")
        for pr in professors.values():
            if pr["office_poi_id"] not in pois:
                raise DataError(f"professor {pr['name']}: office_poi_id {pr['office_poi_id']} 없음")
        for c in courses:
            if c["poi_id"] not in pois:
                raise DataError(f"course {c['name']}: poi_id {c['poi_id']} 없음")

        alias_index = {}
        for p in pois.values():
            for a in [p["name"], *p.get("aliases", [])]:
                alias_index[_norm(a)] = p["id"]
        return cls(nodes, edges, pois, professors, courses, alias_index)

    def poi_by_alias(self, text: str):
        pid = self.alias_index.get(_norm(text))
        return self.pois.get(pid) if pid else None
