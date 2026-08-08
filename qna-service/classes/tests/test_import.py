from io import StringIO
from pathlib import Path

import openpyxl
import pytest
from django.core.management import call_command

from classes.models import ClassOffering

# qna-service/classes/tests/test_import.py → parents[2] = qna-service → .parent = 레포 루트
SEED_XLSX = (
    Path(__file__).resolve().parents[2].parent
    / "arnav-server-starter" / "data" / "seed"
    / "2026-2강의시간표(한국어)_20260730.xlsx"
)

EXPECTED_ROWS = 2529
EXPECTED_DEPTS = 95


def run_import():
    out = StringIO()
    call_command(
        "import_official_timetable", str(SEED_XLSX),
        "--year", "2026", "--semester", "2학기", stdout=out,
    )
    return out.getvalue()


def test_seed_file_exists():
    assert SEED_XLSX.exists(), f"시드 엑셀을 찾을 수 없다: {SEED_XLSX}"


@pytest.mark.django_db
def test_import_loads_every_row():
    run_import()

    assert ClassOffering.objects.count() == EXPECTED_ROWS
    assert ClassOffering.objects.values("dept").distinct().count() == EXPECTED_DEPTS


@pytest.mark.django_db
def test_import_is_idempotent():
    """두 번 돌려도 중복이 쌓이지 않는다."""
    run_import()
    run_import()

    assert ClassOffering.objects.count() == EXPECTED_ROWS


@pytest.mark.django_db
def test_import_updates_changed_fields():
    """같은 5필드 키의 행은 갱신된다."""
    run_import()
    target = ClassOffering.objects.get(
        year=2026, semester="2학기", course_code="011839",
        section="001", dept="인문사회계열",
    )
    target.professor = "바뀐이름"
    target.save()

    run_import()

    target.refresh_from_db()
    assert target.professor == "김효숙"


@pytest.mark.django_db
def test_import_reads_professor_column_with_newline_in_header():
    """교수 컬럼 헤더는 "메인\\n교수명" — 줄바꿈이 들어있어 리터럴 매칭이 안 된다."""
    run_import()

    sample = ClassOffering.objects.get(
        year=2026, semester="2학기", course_code="011839",
        section="001", dept="인문사회계열",
    )
    assert sample.professor == "김효숙"
    assert sample.schedule == "화 18:00~19:00"
    assert sample.room == "집408"


@pytest.mark.django_db
def test_import_skips_rows_with_blank_key_cells(tmp_path):
    """필수 키 칸이 비어있는 행은 건너뛰고, 명령은 죽지 않는다."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["개설학과전공", "학수번호", "분반", "교과목명",
               "요일 및 강의시간", "강의실", "메인\n교수명"])
    ws.append(["컴퓨터공학과", "999001", "001", "정상 과목", "화 09:00~10:30", "센110", "김교수"])
    ws.append(["컴퓨터공학과", "999002", None, "분반 없는 과목", None, None, None])
    ws.append(["컴퓨터공학과", "999003", "001", "정상 과목 둘", None, None, None])
    path = tmp_path / "broken.xlsx"
    wb.save(path)

    out = StringIO()
    call_command("import_official_timetable", str(path),
                 "--year", "2026", "--semester", "2학기", stdout=out)

    assert ClassOffering.objects.count() == 2
    assert "건너뜀 1건" in out.getvalue()
