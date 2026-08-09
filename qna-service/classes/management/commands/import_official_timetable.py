"""공식 강의시간표 엑셀을 ClassOffering으로 적재한다.

사용법:
    python manage.py import_official_timetable \\
        ../arnav-server-starter/data/seed/2026-2강의시간표\\(한국어\\)_20260730.xlsx \\
        --year 2026 --semester 2학기

전체 95개 학과를 적재한다 (courses.json처럼 건물로 필터링하지 않는다 — 이 기능은
건물·위치와 무관하다). 5필드 키로 update_or_create 하므로 여러 번 실행해도 안전하다.
"""
import openpyxl
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from classes.models import ClassOffering

# 헤더 실측값이 "메인\n교수명"이라 줄바꿈 때문에 리터럴 매칭이 안 된다.
PROFESSOR_HEADER_HINT = "교수"

COL_COURSE_CODE = "학수번호"
COL_SECTION = "분반"
COL_DEPT = "개설학과전공"
COL_NAME = "교과목명"
COL_SCHEDULE = "요일 및 강의시간"
COL_ROOM = "강의실"


class Command(BaseCommand):
    help = "공식 강의시간표 엑셀을 카탈로그로 적재한다 (멱등)."

    def add_arguments(self, parser):
        parser.add_argument("xlsx_path", help="강의시간표 xlsx 경로")
        parser.add_argument("--year", type=int, required=True)
        parser.add_argument("--semester", required=True, choices=["1학기", "2학기"])

    def handle(self, *args, **options):
        year = options["year"]
        semester = options["semester"]

        workbook = openpyxl.load_workbook(options["xlsx_path"], read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        rows = sheet.iter_rows(values_only=True)

        header = [str(cell) if cell is not None else "" for cell in next(rows)]
        index = {name: position for position, name in enumerate(header)}
        for required in (COL_COURSE_CODE, COL_SECTION, COL_DEPT, COL_NAME):
            if required not in index:
                raise CommandError(f"엑셀에 '{required}' 컬럼이 없다. 헤더: {header}")
        try:
            professor_at = next(i for i, name in enumerate(header) if PROFESSOR_HEADER_HINT in name)
        except StopIteration:
            raise CommandError(f"'{PROFESSOR_HEADER_HINT}'가 들어간 컬럼이 없다. 헤더: {header}")

        created_count = 0
        updated_count = 0
        skipped_count = 0

        with transaction.atomic():
            for row in rows:
                if not any(row):
                    continue
                required_values = [row[index[COL_COURSE_CODE]], row[index[COL_SECTION]],
                                   row[index[COL_DEPT]], row[index[COL_NAME]]]
                if any(value is None or not str(value).strip() for value in required_values):
                    skipped_count += 1
                    continue
                _, created = ClassOffering.objects.update_or_create(
                    year=year,
                    semester=semester,
                    course_code=row[index[COL_COURSE_CODE]],
                    section=row[index[COL_SECTION]],
                    dept=row[index[COL_DEPT]],
                    defaults={
                        "name": row[index[COL_NAME]],
                        "professor": row[professor_at] or "",
                        "schedule": row[index[COL_SCHEDULE]] or "" if COL_SCHEDULE in index else "",
                        "room": row[index[COL_ROOM]] or "" if COL_ROOM in index else "",
                    },
                )
                if created:
                    created_count += 1
                else:
                    updated_count += 1

        summary = f"생성 {created_count}건, 갱신 {updated_count}건"
        if skipped_count:
            summary += f", 건너뜀 {skipped_count}건 (필수 칸 비어있음)"
        self.stdout.write(summary)
