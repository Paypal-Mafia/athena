"""룰 기반 폴백 — 오프라인 데모의 생명줄. LLM 없이도 질의 대부분을 처리해야 한다 (§7.2).
리허설 때 이 폴백만으로 데모 전체가 돌아가는지 반드시 확인할 것."""
import re

from . import resolvers

FACILITY_KEYWORDS = {"화장실": "화장실", "음수대": "음수대", "편의점": "편의점", "투썸": "카페", "카페": "카페"}
ROOM_RE = re.compile(r"[A-Za-z비]?\d{3,4}호?")


def handle(store, text, current_node=None):
    for kw, ftype in FACILITY_KEYWORDS.items():
        if kw in text:
            return resolvers.find_nearest_facility(store, ftype, current_node=current_node)
    for name in store.professors:
        if name in text:
            return resolvers.find_professor_office(store, name)
    for c in store.courses:
        if c["name"] in text:
            return resolvers.find_class(store, c["name"])
    if m := ROOM_RE.search(text):
        if store.poi_by_alias(m.group()):
            return resolvers.find_room(store, m.group())
    if store.poi_by_alias(text.strip()):
        return resolvers.find_room(store, text.strip())
    return resolvers.unknown()
