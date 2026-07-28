"""실측(Surveyor) 전에 백엔드만 먼저 테스트하기 위한 더미 좌표 생성기.

professors.csv/courses.csv(+courses_scraped.csv)에 나오는 모든 방과, 기존
data/pois.json에 있던 편의시설(화장실 등)을 모아 가짜 x,y,z를 붙인
survey-exports 파일을 만든다. 이 파일이 있으면 build_data.py가 정상 동작해서
data/*.json 5종을 CSV 내용 그대로(진짜 좌표만 가짜) 생성해준다.

⚠ 좌표는 전부 가짜다 — AR 렌더링용이 아니라 백엔드 NLU 테스트 전용.
실측 후에는 이 파일을 진짜 survey-exports/*.json으로 교체하고
build_data.py를 다시 돌리면 된다 (unified-tech-doc §4.4).

사용: 레포 루트에서  python tools/gen_dummy_survey.py
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "survey-exports" / "dummy-full.json"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def parse_floor(room_code):
    body = room_code.removeprefix("센")
    if body.startswith("B"):
        return 1  # 지하/저층 표기 — 기존 샘플(센B112 -> 1층) 관례를 따름
    m = re.match(r"0*(\d)", body)
    return int(m.group(1)) if m else 1


def main():
    # name -> type. dict라서 같은 이름(같은 방)은 자연히 한 번만 기록됨
    rooms: dict[str, str] = {}

    for row in read_csv(DATA / "seed" / "professors.csv"):
        rooms.setdefault(row["office_poi"], "연구실")

    for csv_name in ("courses.csv", "courses_scraped.csv"):
        for row in read_csv(DATA / "seed" / csv_name):
            rooms.setdefault(row["room"], "강의실")

    # 기존 pois.json의 편의시설(화장실 등)은 CSV로 조사하는 대상이 아니라서
    # 그대로 이어받는다 — 안 그러면 재생성할 때 화장실 데이터가 사라짐
    existing = json.loads((DATA / "pois.json").read_text(encoding="utf-8"))
    for p in existing:
        if p["type"] in {"화장실", "음수대", "편의점", "카페"}:
            rooms.setdefault(p["name"], p["type"])

    records = []
    for i, (name, ptype) in enumerate(sorted(rooms.items())):
        records.append({
            "name": name, "type": ptype, "kind": "approach",
            "floor": parse_floor(name),
            "x": float(i * 5), "y": 0.0, "z": 0.0,
            "facing_yaw": 0.0, "portal_id": None, "confidence": 0.1,
            "prev_node_id": None,
        })

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(records)}개 방(더미 좌표)")


if __name__ == "__main__":
    main()
