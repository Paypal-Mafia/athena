"""data/*.json 5종을 arnav-unity의 StreamingAssets로 복사 (오프라인 내장용).
사용: python tools/sync_unity_data.py [unity레포경로]   (기본: ../arnav-unity)
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
unity = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "arnav-unity"
dest = unity / "Assets" / "StreamingAssets" / "data"
if not unity.exists():
    sys.exit(f"arnav-unity 레포를 찾지 못했습니다: {unity}")
dest.mkdir(parents=True, exist_ok=True)
for name in ["nodes", "edges", "pois", "professors", "courses"]:
    shutil.copy2(ROOT / "data" / f"{name}.json", dest / f"{name}.json")
    print(f"{name}.json -> {dest}")
print("완료. arnav-unity에서 변경분을 커밋하세요.")
