"""세종대 학과별 '교수소개' 공개 페이지를 크롤링해 data/seed/professors_scraped.csv로 저장.

학과마다 홈페이지 구조가 달라 학과별 파서가 각각 필요하다. 여기엔 실제 HTML을 받아 검증한
AI로봇학과 파서만 들어있음 — 다른 학과를 추가하려면 PARSERS에 파서 함수를 등록할 것
(같은 방식으로 각 학과 페이지의 실제 HTML을 먼저 확인하고 selector를 맞출 것 — 학과마다 다름).

office_poi 값(예: "AI센터 606호")은 실제 survey로 확정되는 POI 이름(예: "센604호")과 표기가
다를 수 있으니 data/seed/professors.csv에 병합하기 전 반드시 수동으로 맞춰야 한다.

사용법:
  pip install requests beautifulsoup4
  python tools/scrape_professors.py air          # AI로봇학과만
  python tools/scrape_professors.py air --building-only   # "AI센터"/"센" 사무실만(대양AI센터 추정)
"""
import argparse
import csv
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "Mozilla/5.0"}


def parse_air():
    """AI로봇학과: imc.sejong.ac.kr/myboard/p1 (정적 HTML, div.pl_member_list > ul > li 카드 구조)."""
    url = "https://imc.sejong.ac.kr/myboard/p1"
    html = requests.get(url, headers=HEADERS, timeout=30).text
    soup = BeautifulSoup(html, "html.parser")

    records = []
    for li in soup.select("div.pl_member_list ul li"):
        b = li.find("b")
        if not b:
            continue
        name = re.sub(r"교수\s*$", "", b.get_text(strip=True)).strip()
        office = None
        for p in li.select("p.name"):
            strong = p.find("strong")
            if strong and "교수실" in strong.get_text():
                office = p.get_text(" ", strip=True).split(":", 1)[-1].strip()
                break
        if name and office:
            records.append({"name": name, "office_poi": office, "dept": "AI로봇학과"})
    return records


PARSERS = {
    "air": parse_air,  # AI로봇학과
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dept", choices=sorted(PARSERS))
    ap.add_argument("--building-only", action="store_true",
                     help="office_poi에 'AI센터' 또는 '센'이 포함된 경우만 남김 (대양AI센터 추정)")
    args = ap.parse_args()

    records = PARSERS[args.dept]()
    if args.building_only:
        records = [r for r in records if "AI센터" in r["office_poi"] or r["office_poi"].startswith("센")]

    out = ROOT / "data" / "seed" / "professors_scraped.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["name", "office_poi", "dept"])
        w.writeheader()
        w.writerows(records)

    print(f"{out}: {len(records)}건 저장.")
    print("주의: office_poi 표기가 실제 POI 이름(측량 후 확정)과 다를 수 있음 — 병합 전 수동 검토 필수.")


if __name__ == "__main__":
    main()
