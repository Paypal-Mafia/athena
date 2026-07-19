"""의도 -> 응답 조립. LLM NLU와 룰 폴백이 공유하는 유일한 로직 (unified-tech-doc §7 계약)."""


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
    return _dest("find_professor_office", store, poi,
                 f"{name} 교수님 연구실은 {poi['floor']}층 {poi['name']}입니다. 안내를 시작할게요.")


def find_class(store, course, time=None, **_):
    for c in store.courses:
        if c["name"] == course:
            poi = store.pois[c["poi_id"]]
            return _dest("find_class", store, poi,
                         f"{course} 수업은 {c['day']} {c['start']}에 {poi['name']}에서 합니다. 안내를 시작할게요.")
    return unknown(f"'{course}' 강의를 찾지 못했어요.")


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


def unknown(speech="찾으시는 곳을 이해하지 못했어요. 예: '센604', '백경준 교수님 연구실'"):
    return {"intent": "unknown", "speech": speech}
