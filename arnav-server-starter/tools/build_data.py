"""측량 JSON(data/survey-exports/*.json) + seed CSV -> 배포용 data/*.json 5종 생성.

측량 레코드 스키마 (Surveyor 씬 출력, unified-tech-doc §4.3):
  {"name","type","kind","floor","x","y","z","facing_yaw","portal_id","confidence","prev_node_id"}
  kind: corridor | approach | portal.  approach는 name/type으로 POI도 함께 생성된다.

사용: 레포 루트에서  python tools/build_data.py
"""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    surveys = sorted((DATA / "survey-exports").glob("*.json"))
    if not surveys:
        sys.exit("survey-exports/*.json 이 없습니다. 측량 후 실행하세요. (샘플 data/*.json은 그대로 유지)")

    nodes, edges, pois = [], [], []
    portal_nodes = {}          # portal_id -> [node_id, ...]
    next_id, next_poi = 1, 1

    for f in surveys:
        for rec in json.loads(f.read_text(encoding="utf-8")):
            node = {"id": next_id, "floor": rec["floor"], "x": rec["x"], "y": rec["y"], "z": rec["z"],
                    "kind": rec["kind"], "facing_yaw": rec.get("facing_yaw"),
                    "portal_id": rec.get("portal_id"), "confidence": rec.get("confidence", 0)}
            nodes.append(node)
            if rec.get("prev_node_id"):
                edges.append({"from": rec["prev_node_id"], "to": next_id, "type": "corridor"})
            if rec["kind"] == "portal" and rec.get("portal_id"):
                portal_nodes.setdefault(rec["portal_id"], []).append(next_id)
            if rec["kind"] == "approach":
                pois.append({"id": f"P{next_poi:03d}", "name": rec["name"], "type": rec["type"],
                             "floor": rec["floor"], "approach_node_id": next_id, "aliases": []})
                next_poi += 1
            next_id += 1

    # 같은 portal_id끼리 층간 포털 엣지 (§4.3)
    for pid, ids in portal_nodes.items():
        etype = "elevator" if pid.upper().startswith("ELEV") else "stairs"
        for a, b in zip(ids, ids[1:]):
            edges.append({"from": a, "to": b, "type": etype})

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
    course_rows = read_csv(DATA / "seed" / "courses.csv") + read_csv(DATA / "seed" / "courses_scraped.csv")
    for row in course_rows:
        poi = by_name.get(row["room"])
        if not poi:
            errors.append(f"course {row['name']}: '{row['room']}' POI 없음")
            continue
        courses.append({"name": row["name"], "professor": row["professor"], "poi_id": poi["id"],
                        "day": row["day"], "start": row["start"], "end": row["end"],
                        "section": row.get("section", ""), "dept": row.get("dept", "")})
    if errors:
        sys.exit("참조 오류 — 수정 후 재실행:\n  " + "\n  ".join(errors))

    for name, obj in [("nodes", nodes), ("edges", edges), ("pois", pois),
                      ("professors", professors), ("courses", courses)]:
        (DATA / f"{name}.json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{name}.json: {len(obj)}건")


if __name__ == "__main__":
    main()
