"""노드 그래프를 층별로 시각화 -> tools/out/graph_floor{n}.png
측량 직후 돌려서 좌표 오류·연결 누락을 눈으로 검수한다 (반나절 투자로 디버깅 수일 절약).

사용: pip install matplotlib && python tools/graph_viz.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tools" / "out"
OUT.mkdir(exist_ok=True)

nodes = {n["id"]: n for n in json.loads((ROOT / "data/nodes.json").read_text(encoding="utf-8"))}
edges = json.loads((ROOT / "data/edges.json").read_text(encoding="utf-8"))
COLOR = {"corridor": "tab:blue", "approach": "tab:green", "portal": "tab:red"}

for floor in sorted({n["floor"] for n in nodes.values()}):
    fl = [n for n in nodes.values() if n["floor"] == floor]
    fig, ax = plt.subplots(figsize=(10, 8))
    for e in edges:
        a, b = nodes[e["from"]], nodes[e["to"]]
        if a["floor"] == floor and b["floor"] == floor:
            ax.plot([a["x"], b["x"]], [a["z"], b["z"]], "-", color="gray", lw=1)
    for n in fl:
        ax.scatter(n["x"], n["z"], c=COLOR.get(n["kind"], "black"), s=60, zorder=3)
        ax.annotate(str(n["id"]), (n["x"], n["z"]), fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.set_title(f"Floor {floor}  (blue=corridor, green=approach, red=portal)")
    ax.set_aspect("equal")
    fig.savefig(OUT / f"graph_floor{floor}.png", dpi=150, bbox_inches="tight")
    print(f"graph_floor{floor}.png: 노드 {len(fl)}개")
