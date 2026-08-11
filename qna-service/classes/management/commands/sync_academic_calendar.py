"""학사일정 페이지를 읽어 classes/data/academic-calendar-<연도>.json 을 갱신한다.

크론으로 돌릴 수 있게 만들었지만 **스케줄을 이 코드가 스스로 켜지 않는다.**
이유는 academic_calendar 모듈의 docstring에 적었다 — sejong.ac.kr robots.txt가
AI 크롤러를 전면 차단하고 있고, 우리 용도가 그 경계 안인지는 사람이 판단할 일이다.

크론으로 돌리기로 하면(Railway Cron 등) 이 명령을 하루 한 번 부르면 된다.
`--dry-run`으로 먼저 무엇이 바뀌는지 보는 것을 권한다.
"""
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand

from classes.services import academic_calendar


class Command(BaseCommand):
    help = "세종대 학사일정을 받아 보관 파일을 갱신한다"

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, help="기본값은 현재 학기의 연도")
        parser.add_argument("--from-file", dest="from_file",
                            help="네트워크 대신 저장된 HTML 파일에서 읽는다")
        parser.add_argument("--dry-run", action="store_true", dest="dry_run",
                            help="파일에 쓰지 않고 무엇이 바뀌는지만 보여준다")

    def handle(self, *args, **options):
        year = options["year"] or settings.CURRENT_SEMESTER[0]

        if options["from_file"]:
            with open(options["from_file"], encoding="utf-8") as fh:
                html = fh.read()
            source = options["from_file"]
        else:
            html = academic_calendar.fetch_html()
            source = academic_calendar.CALENDAR_URL

        events = academic_calendar.parse_calendar(html, year)
        before = academic_calendar.load(year)

        # 가운뎃점(·)만 쓴다. 윈도우 콘솔이 cp949라 em-dash를 쓰면 첫 줄에서 죽는다.
        self.stdout.write(f"{year}년 학사일정 {len(events)}건 읽음 · 보관본 {len(before)}건")

        added = [e for e in events if e not in before]
        removed = [e for e in before if e not in events]
        for event in added:
            self.stdout.write(f"  + {event['start']}~{event['end']} {event['title']}")
        for event in removed:
            self.stdout.write(f"  - {event['start']}~{event['end']} {event['title']}")
        if not added and not removed:
            self.stdout.write("  달라진 것 없음")

        if options["dry_run"]:
            self.stdout.write("--dry-run 이라 파일은 그대로 둡니다.")
            return

        path = academic_calendar.save(
            year, events, source_url=source,
            fetched_at=datetime.now().replace(microsecond=0).isoformat(),
        )
        self.stdout.write(f"기록: {path}")
