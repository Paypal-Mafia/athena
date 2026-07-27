"""측량 JSON(data/survey-exports/*.json) + seed CSV -> 배포용 data/*.json 5종 생성.

측량 레코드 스키마 (Surveyor 씬 출력, unified-tech-doc §4.3):
  {"name","type","kind","floor","x","y","z","facing_yaw","portal_id","confidence","prev_node_id","map_id","local_id"}
  kind: corridor | approach | portal.  approach는 name/type으로 POI도 함께 생성된다.
  prev_node_id는 같은 파일의 local_id를 가리킨다(파일 하나 = 존 맵 하나) — 전역 id로 리맵해서 엣지를 만든다.
  name은 현장에서 방 번호만 찍으므로(예 604) data/seed/rooms.csv(number,name,type)로 정식 이름·유형을 붙인다.

사용: 레포 루트에서  python tools/build_data.py
"""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ZONE_MERGE_DIST_M = 0.5  # 존 경계 근접 병합 반경 (수평 x/z만, y는 무시)


def read_csv(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    surveys = sorted((DATA / "survey-exports").glob("*.json"))
    if not surveys:
        sys.exit("survey-exports/*.json 이 없습니다. 측량 후 실행하세요. (샘플 data/*.json은 그대로 유지)")

    nodes, edges, pois = [], [], []
    portal_nodes = {}          # portal_id -> [node_id, ...]
    node_file = {}             # node_id -> 출신 survey 파일명 (존 경계 병합 판단용, 출력에는 안 씀)
    next_id, next_poi = 1, 1
    id_errors = []

    for f in surveys:
        local_to_global = {}   # 이 파일의 local_id -> 전역 id (prev_node_id는 파일 내부에서만 유효)
        for rec in json.loads(f.read_text(encoding="utf-8")):
            node = {"id": next_id, "floor": rec["floor"], "x": rec["x"], "y": rec["y"], "z": rec["z"],
                    "kind": rec["kind"], "facing_yaw": rec.get("facing_yaw"),
                    "portal_id": rec.get("portal_id"), "confidence": rec.get("confidence", 0)}
            nodes.append(node)
            node_file[next_id] = f.name
            if rec.get("local_id") is not None:
                local_to_global[rec["local_id"]] = next_id
            if rec.get("prev_node_id") is not None:
                prev_id = local_to_global.get(rec["prev_node_id"])
                if prev_id is None:
                    id_errors.append(f"{f.name}: local_id={rec.get('local_id')} prev_node_id={rec['prev_node_id']} 를 같은 파일에서 찾을 수 없음")
                else:
                    edges.append({"from": prev_id, "to": next_id, "type": "corridor"})
            if rec["kind"] == "portal" and rec.get("portal_id"):
                portal_nodes.setdefault(rec["portal_id"], []).append(next_id)
            if rec["kind"] == "approach":
                pois.append({"id": f"P{next_poi:03d}", "name": rec["name"], "type": rec["type"],
                             "floor": rec["floor"], "approach_node_id": next_id, "aliases": []})
                next_poi += 1
            next_id += 1

    if id_errors:
        sys.exit("prev_node_id 리맵 오류 - 측량 파일을 확인하세요:\n  " + "\n  ".join(id_errors))

    # 같은 portal_id끼리 층간 포털 엣지 (§4.3)
    for pid, ids in portal_nodes.items():
        etype = "elevator" if pid.upper().startswith("ELEV") else "stairs"
        for a, b in zip(ids, ids[1:]):
            edges.append({"from": a, "to": b, "type": etype})

    # 존 경계 근접 병합: 다른 파일(존) 출신 + 같은 층 + 수평 0.5m 이내 corridor 쌍을 엣지로 연결
    # (prev_node_id 체이닝은 파일 내부에서만 유효해 존마다 그래프가 끊기므로 여기서 이어준다)
    corridor_nodes = [n for n in nodes if n["kind"] == "corridor"]
    merged = 0
    for i, a in enumerate(corridor_nodes):
        for b in corridor_nodes[i + 1:]:
            if node_file[a["id"]] == node_file[b["id"]] or a["floor"] != b["floor"]:
                continue
            if math.hypot(a["x"] - b["x"], a["z"] - b["z"]) <= ZONE_MERGE_DIST_M:
                edges.append({"from": a["id"], "to": b["id"], "type": "corridor"})
                merged += 1
    print(f"존 경계 근접 병합: {merged}쌍")
    if not merged:
        print("경고: 병합된 쌍이 0건 - 존 경계 겹침 지점을 안 찍었을 수 있음")

    # 방 번호 -> 정식 이름/유형 (현장에서는 번호만 찍으므로 rooms.csv로 채운다)
    rooms_path = DATA / "seed" / "rooms.csv"
    if rooms_path.exists():
        rooms_by_number = {row["number"]: row for row in read_csv(rooms_path)}
        for poi in pois:
            room = rooms_by_number.get(poi["name"])
            if room:
                poi["name"], poi["type"] = room["name"], room["type"]
            else:
                print(f"경고: rooms.csv에 번호 '{poi['name']}' 없음 - 번호를 이름으로 유지")
    else:
        print("경고: data/seed/rooms.csv 없음 - 방 번호를 이름으로 그대로 두고 진행")

    # 별칭 병합
    alias_rows = read_csv(DATA / "seed" / "aliases.csv")
    by_name = {p["name"]: p for p in pois}
    for row in alias_rows:
        if row["poi_name"] in by_name:
            by_name[row["poi_name"]]["aliases"].append(row["alias"])

    # 교수·강의 (poi 이름으로 참조 해석)
    professors, courses, errors = [], [], []
    for row in read_csv(DATA / "seed" / "professors.csv"):
        poi = by_name.get(row["office_poi"])
        if not poi:
            errors.append(f"professor {row['name']}: '{row['office_poi']}' POI 없음")
            continue
        professors.append({"name": row["name"], "office_poi_id": poi["id"], "dept": row["dept"]})
    for row in read_csv(DATA / "seed" / "courses.csv"):
        poi = by_name.get(row["room"])
        if not poi:
            errors.append(f"course {row['name']}: '{row['room']}' POI 없음")
            continue
        courses.append({"name": row["name"], "professor": row["professor"], "poi_id": poi["id"],
                        "day": row["day"], "start": row["start"], "end": row["end"]})
    if errors:
        sys.exit("참조 오류 — 수정 후 재실행:\n  " + "\n  ".join(errors))

    for name, obj in [("nodes", nodes), ("edges", edges), ("pois", pois),
                      ("professors", professors), ("courses", courses)]:
        (DATA / f"{name}.json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{name}.json: {len(obj)}건")


if __name__ == "__main__":
    main()
