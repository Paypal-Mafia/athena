"""아카이브를 개념으로 묶어 본다 — `manage.py concepts --class-id 1 --week 6`.

페이지 번호로 묶은 아카이브는 자료 판본이 바뀌면 어긋난다. 개념으로 묶으면
"선배들은 힙 순서 속성에서 막혔다"가 되어 학기·판본을 건너뛴다.

**아직 저장하지 않는다.** 이 분류가 쓸 만한지 눈으로 본 뒤에 스키마를 정한다.

**화면에 내보내는 글에는 em-dash(U+2014)를 쓰지 않는다.** 윈도우 콘솔 기본
코드페이지(cp949)에 그 글자가 없어서 리포트가 첫 줄에서 죽는다 — 실제로 터졌다.
가운뎃점(·)은 cp949에 있다. 주석과 이 독스트링은 화면으로 안 나가므로 상관없다.
"""
from django.core.management.base import BaseCommand, CommandError
from qna.models import ClassMaterial, Question
from qna.services.concepts import group_by_concept


class Command(BaseCommand):
    help = "한 수업 한 주차의 아카이브 질문을 개념 단위로 묶어 보여준다."

    def add_arguments(self, parser):
        parser.add_argument("--class-id", type=int, required=True)
        parser.add_argument("--week", type=int, required=True)

    def handle(self, *args, **options):
        class_id, week = options["class_id"], options["week"]

        questions = list(Question.objects
                         .filter(class_offering_id=class_id, week=week, archived=True)
                         .order_by("created_at", "id"))
        if not questions:
            raise CommandError(f"{week}주차에 아카이브된 질문이 없습니다.")

        # 자료는 올린 사람에게 매여 있다. 개념 이름을 자료의 용어로 뽑으려는 것이므로
        # 누구 것이든 같은 주차 자료면 된다.
        material = (ClassMaterial.objects
                    .filter(class_offering_id=class_id, week=week).first())
        if not material:
            raise CommandError(f"{week}주차 강의자료가 없어 개념을 뽑을 수 없습니다.")

        offering = questions[0].class_offering
        result = group_by_concept(offering, week, material.layout_map(), questions)
        if result is None:
            self.stdout.write("개념으로 묶지 못했습니다 (키가 없거나 모델 호출 실패).")
            return

        by_id = {question.id: question for question in questions}
        self.stdout.write(f"\n{offering.name} {week}주차 · 질문 {len(questions)}건\n")

        # 많이 막힌 개념이 위로. 아카이브의 힘이 바로 이 빈도다.
        ranked = sorted(result["concepts"], key=lambda c: -len(c["question_ids"]))
        for concept in ranked:
            ids = concept["question_ids"]
            self.stdout.write(f"\n■ {concept['name']} · {len(ids)}건")
            for question_id in ids:
                self.stdout.write(f"    · {by_id[question_id].archive_text}")

        if result["untagged"]:
            self.stdout.write(f"\n□ 개념 없음 · {len(result['untagged'])}건")
            for question_id in result["untagged"]:
                self.stdout.write(f"    · {by_id[question_id].archive_text}")
