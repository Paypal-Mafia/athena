"""교수용 주차 리포트를 미리 굽는다 - `manage.py build_reports --class-id 1`.

조회할 때 만드는 경로(`ClassWeekReportDetailView`)만 있으면 발표장에서 교수 화면을
처음 여는 그 순간에 모델 호출을 기다린다. 미리 구워 두면 그 대기가 사라지고, 모델이
그날 흔들려도 화면은 이미 만들어진 것을 읽는다.

**이미 있는 것도 다시 굽는다.** 프리워밍의 목적이 갱신이다. 건너뛰면 질문이 더
쌓인 뒤에도 낡은 리포트가 그대로 남는다.

**화면에 내보내는 글에는 em-dash(U+2014)를 쓰지 않는다.** 윈도우 콘솔 기본
코드페이지(cp949)에 그 글자가 없어서 첫 줄에서 죽는다. 가운뎃점(·)은 cp949에 있다.
"""
from classes.models import ClassOffering
from django.core.management.base import BaseCommand, CommandError
from qna.models import Question
from qna.services.week_report import build


class Command(BaseCommand):
    help = "한 강좌의 주차 리포트를 미리 만들어 둔다."

    def add_arguments(self, parser):
        parser.add_argument("--class-id", type=int, required=True)
        parser.add_argument("--week", type=int,
                            help="이 주차만 굽는다. 없으면 질문이 있는 모든 주차.")

    def handle(self, *args, **options):
        try:
            offering = ClassOffering.objects.get(id=options["class_id"])
        except ClassOffering.DoesNotExist:
            raise CommandError(f"{options['class_id']}번 강좌가 없습니다.")

        weeks = self._weeks_to_build(offering, options["week"])
        if not weeks:
            # 조용히 성공하면 시연 전에 "구웠다"고 믿게 된다.
            raise CommandError("아카이브된 질문이 있는 주차가 없습니다.")

        self.stdout.write(f"{offering.name} · {len(weeks)}개 주차")
        for week in weeks:
            report = build(offering, week)
            if report is None:
                # 위에서 골랐으니 여기 오면 그 사이에 질문이 사라진 것이다.
                self.stdout.write(f"  {week}주차 · 질문이 없어 건너뜀")
                continue
            concepts = len(report.concept_rows())
            note = f"개념 {concepts}개" if concepts else "개념 없음(자료 또는 키 부재)"
            summary = "요약 있음" if report.summary else "요약 없음"
            self.stdout.write(f"  {week}주차 · {note} · {summary}")

    @staticmethod
    def _weeks_to_build(offering, only_week):
        """질문이 있는 주차만. 없는 주차에 빈 리포트를 만들지 않는다."""
        questions = Question.objects.filter(class_offering=offering, archived=True)
        if only_week is not None:
            questions = questions.filter(week=only_week)
        return sorted(questions.values_list("week", flat=True).distinct())
