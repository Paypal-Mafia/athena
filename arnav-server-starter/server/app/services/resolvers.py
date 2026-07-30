"""의도 -> 응답 조립. LLM NLU와 룰 매칭이 공유하는 유일한 로직 (unified-tech-doc §7 계약)."""
from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
_WEEKDAY_KR = ["월", "화", "수", "목", "금", "토", "일"]


def _now_kst():
    return datetime.now(KST)


def _course_is_now(course, now):
    # 서버 시간(KST) 기준 요일·시간 겹침 판정. 빈 강의실/교수 재실 여부가 공유.
    if course["day"] != _WEEKDAY_KR[now.weekday()]:
        return False
    return course["start"] <= now.strftime("%H:%M") < course["end"]


def _dest(intent, store, poi, speech):
    node = store.nodes[poi["approach_node_id"]]
    return {
        "intent": intent,
        "destination": {
            "poi_id": poi["id"], "name": poi["name"],
            "approach_node_id": poi["approach_node_id"], "floor": node["floor"],
        },
        "speech": speech,
    }


def find_room(store, room, **_):
    poi = store.poi_by_alias(room)
    if not poi:
        return unknown(f"'{room}'을(를) 찾지 못했어요.")
    return _dest("find_room", store, poi, f"{poi['name']}은(는) {poi['floor']}층입니다. 안내를 시작할게요.")


def find_professor_office(store, name, **_):
    prof = store.professors.get(name)
    if not prof:
        return unknown(f"'{name}' 교수님 정보가 없어요.")
    poi = store.pois[prof["office_poi_id"]]
    in_class = any(c["professor"] == name and _course_is_now(c, _now_kst()) for c in store.courses)
    speech = f"{name} 교수님 연구실은 {poi['floor']}층 {poi['name']}입니다."
    speech += " 지금 수업 중이라 안 계실 수도 있어요." if in_class else " 안내를 시작할게요."
    result = _dest("find_professor_office", store, poi, speech)
    result["in_class"] = in_class
    return result


def find_class(store, course, professor=None, section=None, time=None, current_node=None, **_):
    # 같은 강의명을 여러 교수/분반이 개설할 수 있어 course만으론 특정이 안 될 수 있다.
    # 주어진 슬롯(professor/section/time)으로만 순서대로 좁히고, 그래도 여러 개면 사용자에게 되묻는다.
    matches = [c for c in store.courses if c["name"] == course]
    if professor:
        matches = [c for c in matches if c["professor"] == professor]
    if section:
        matches = [c for c in matches if c.get("section") == section]
    if time:
        matches = [c for c in matches if time in (c["start"], c["day"])]

    if not matches:
        return unknown(f"'{course}' 강의를 찾지 못했어요.")

    # 주 2회 이상 수업은 요일별로 행이 나뉘어 있을 뿐 같은 강의실이면 특정된 것 (중복 clarify 방지)
    if len({m["poi_id"] for m in matches}) > 1:
        return clarify_class(store, course, matches)

    c = matches[0]
    poi = store.pois[c["poi_id"]]
    return _dest("find_class", store, poi,
                 f"{course} 수업은 {c['day']} {c['start']}에 {poi['name']}에서 합니다. 안내를 시작할게요.")


def clarify_class(store, course, matches):
    candidates = []
    for c in matches:
        poi = store.pois[c["poi_id"]]
        candidates.append({
            "poi_id": poi["id"], "name": poi["name"], "approach_node_id": poi["approach_node_id"],
            "floor": poi["floor"], "professor": c["professor"], "section": c.get("section"),
            "dept": c.get("dept"), "day": c["day"], "start": c["start"], "end": c["end"],
        })
    return {"intent": "clarify", "course": course, "candidates": candidates,
            "speech": f"'{course}' 강의가 여러 개예요. 교수님 성함이나 분반을 말씀해주시겠어요?"}


def find_nearest_facility(store, type, current_node=None, **_):
    # 최근접 선택은 클라이언트 다익스트라 담당 (§6.3). 서버는 후보만 준다.
    candidates = [
        {"poi_id": p["id"], "name": p["name"], "approach_node_id": p["approach_node_id"], "floor": p["floor"]}
        for p in store.pois.values() if p["type"] == type
    ]
    if not candidates:
        return unknown(f"등록된 {type}이(가) 없어요.")
    return {"intent": "find_nearest_facility", "facility_type": type,
            "candidates": candidates, "speech": f"가까운 {type}을(를) 찾았어요. 안내를 시작할게요."}


def find_empty_room(store, current_node=None, **_):
    # 최근접 선택은 클라이언트 다익스트라 담당 (§6.3). 서버는 후보만 준다.
    now = _now_kst()
    occupied = {c["poi_id"] for c in store.courses if _course_is_now(c, now)}
    candidates = [
        {"poi_id": p["id"], "name": p["name"], "approach_node_id": p["approach_node_id"], "floor": p["floor"]}
        for p in store.pois.values() if p["type"] == "강의실" and p["id"] not in occupied
    ]
    if not candidates:
        return unknown("지금 비어있는 강의실이 없어요.")
    return {"intent": "find_empty_room", "candidates": candidates, "speech": "지금 비어있는 강의실을 찾았어요."}


def unknown(speech="찾으시는 곳을 이해하지 못했어요. 예: '센604', '백경준 교수님 연구실'"):
    return {"intent": "unknown", "speech": speech}
