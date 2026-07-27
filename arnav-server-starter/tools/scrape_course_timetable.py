"""세종대 학사공지에 올라오는 학기별 '수강편람 및 강의시간표' 첨부 엑셀에서
강의실이 특정 접두어(기본 "센" = 대양AI센터)로 시작하는 강의만 뽑아
data/seed/courses_scraped.csv로 저장.

⚠️ www.sejong.ac.kr/robots.txt가 `Disallow: /*?mode=download`를 전체 크롤러에 명시하고 있고
ClaudeBot은 사이트 전체가 차단되어 있어, 첨부파일을 코드로 자동 다운로드하지 않는다.
대신 사람이 브라우저에서 직접(로그인 불필요) 엑셀을 내려받아 이 스크립트에 로컬 경로로 넘긴다.

파일 받는 법: 세종대 홈페이지 > 학사공지 에서 "YYYY-N학기 수강편람 및 강의시간표 안내" 게시물을
열고 한국어 강의시간표 .xlsx 첨부파일을 브라우저로 다운로드.

한 강의가 여러 시간대(콤마로 구분)에 걸치거나 한 시간대에 여러 요일이 묶여 있으면
(예: "화 09:00~10:30, 화 18:00~19:00" / "화 목 13:30~15:00") 요일 단위로 행을 쪼갠다.

사용법:
  pip install openpyxl
  python tools/scrape_course_timetable.py ~/Downloads/2026-1학기_강의시간표.xlsx
  python tools/scrape_course_timetable.py ~/Downloads/....xlsx --dept 컴퓨터공학과 AI로봇학과
"""
import argparse
import csv
import re
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]

SESSION_RE = re.compile(r"([월화수목금토일](?:\s[월화수목금토일])*)\s(\d{2}:\d{2})~(\d{2}:\d{2})")


def load_workbook(local_path):
    return openpyxl.load_workbook(local_path, read_only=True, data_only=True)


def parse_sessions(time_field, room_field):
    """콤마로 구분된 시간 세그먼트 <-> 같은 순서의 강의실 세그먼트를 매칭, 요일 단위로 펼침."""
    time_segs = [s.strip() for s in (time_field or "").split(",") if s.strip()]
    room_segs = [s.strip() for s in (room_field or "").split(",") if s.strip()]
    out = []
    for i, seg in enumerate(time_segs):
        m = SESSION_RE.match(seg)
        if not m:
            continue
        days, start, end = m.group(1).split(), m.group(2), m.group(3)
        room = room_segs[i] if i < len(room_segs) else (room_segs[0] if room_segs else "")
        for day in days:
            out.append((day, start, end, room))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx_path", help="브라우저로 직접 받은 강의시간표 xlsx의 로컬 경로")
    ap.add_argument("--room-prefix", default="센", help="이 문자열을 포함하는 강의실만 남김 (기본: 센)")
    ap.add_argument("--dept", nargs="*", help="개설학과전공 필터 (생략 시 전체 학과)")
    args = ap.parse_args()

    wb = load_workbook(args.xlsx_path)
    ws = wb[wb.sheetnames[0]]
    header = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
    idx = {h: i for i, h in enumerate(header)}
    prof_col = next(h for h in header if "교수" in h)

    rows_out = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        room_field = r[idx["강의실"]] or ""
        if args.room_prefix not in room_field:
            continue
        dept = r[idx["개설학과전공"]]
        if args.dept and dept not in args.dept:
            continue
        name = r[idx["교과목명"]]
        professor = r[idx[prof_col]]
        section = r[idx["분반"]] if "분반" in idx else ""
        for day, start, end, room in parse_sessions(r[idx["요일 및 강의시간"]], room_field):
            if args.room_prefix not in room:
                continue  # 같은 강의라도 세션별 강의실이 다를 수 있음 (예: 학대공연장, 센B107)
            rows_out.append({"name": name, "professor": professor, "room": room,
                             "day": day, "start": start, "end": end,
                             "section": section, "dept": dept})

    out = ROOT / "data" / "seed" / "courses_scraped.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["name", "professor", "room", "day", "start", "end", "section", "dept"])
        w.writeheader()
        w.writerows(rows_out)

    print(f"{out}: {len(rows_out)}건 저장.")
    print("주의: room 값이 courses.csv의 참조 대상인 POI 이름과 정확히 일치해야 build_data.py가 인식함 —")
    print("      병합 전 실제 survey POI 이름과 표기를 맞춰서 courses.csv에 반영할 것.")


if __name__ == "__main__":
    main()
