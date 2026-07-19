"""QR 폴백 마커 생성 -> tools/out/qr_node{id}.png  (내용: arnav://node/{id})
층 전환 지점(엘베 로비·계단 출구)의 portal/corridor 노드에 부착 (§6.5).

사용: pip install qrcode[pil] && python tools/qr_gen.py 45 48
"""
import json
import sys
from pathlib import Path

import qrcode

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tools" / "out"
OUT.mkdir(exist_ok=True)

nodes = {n["id"]: n for n in json.loads((ROOT / "data/nodes.json").read_text(encoding="utf-8"))}
ids = [int(a) for a in sys.argv[1:]] or sorted(nodes)

for nid in ids:
    if nid not in nodes:
        sys.exit(f"노드 {nid} 없음")
    qrcode.make(f"arnav://node/{nid}").save(OUT / f"qr_node{nid}.png")
    print(f"qr_node{nid}.png (floor {nodes[nid]['floor']})")
