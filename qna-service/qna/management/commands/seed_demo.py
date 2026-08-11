"""데모용 지난 학기 문답을 채운다.

"선배들이 이 주차에 많이 한 질문"은 지난 학기 기록 위에서만 보인다. 새로 띄운
서비스는 그 기록이 비어 있어 차별점이 화면에 드러나지 않으므로, 같은 계보의
지난 학기 개설을 하나 만들고 그 주차에 문답을 넣는다.

내용은 우선순위 큐 5주차 강의자료에 맞춰 두었다. 다른 과목으로 데모할 때는
QUESTIONS를 갈아끼운다.
"""
from classes.models import ClassOffering
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from qna.models import Answer, ClassMaterial, Question
from qna.services.seed_evidence import pick_evidence

# 시드 작성자 — 실제 사용자와 섞이지 않게 학번 대역을 따로 쓴다.
SEED_AUTHORS = [
    ("90900001", "이지훈"),
    ("90900002", "박서연"),
    ("90900003", "정민우"),
]

QUESTIONS = [
    ("선택 정렬이 왜 O(n^2)인가요?",
     "removeMin을 n회 하면서 매번 최소 키를 찾느라 n+(n-1)+...+1에 비례하는 시간이 들기 때문입니다."),
    ("무순리스트랑 순서리스트 중 뭘 써야 하나요?",
     "삽입이 잦으면 무순리스트(insertItem O(1)), 최소 키를 자주 꺼내면 순서리스트(removeMin O(1))가 유리합니다."),
    ("제자리 정렬이 무슨 뜻인가요?",
     "정렬 대상 말고 추가로 상수 메모리만 쓰는 경우를 제자리에서 수행한다고 합니다."),
    ("삽입 정렬은 언제 유리한가요?",
     "초기 리스트가 거의 정렬돼 있으면 내부 반복문이 O(1)이라 전체가 O(n)에 가까워집니다."),
    ("시험에 의사코드를 직접 쓰라고 나오나요?",
     "강의자료의 inPlaceSelectionSort/inPlaceInsertionSort 흐름을 이해하면 대비가 됩니다."),
    ("swapElements가 비싸면 어느 쪽이 낫나요?",
     "선택 정렬이 낫습니다. 패스마다 교환이 O(1)인 반면 삽입 정렬은 최악에 O(n)입니다."),
]


class Command(BaseCommand):
    help = "지난 학기 문답을 만들어 '선배 질문' 섹션을 채운다 (데모용)"

    def add_arguments(self, parser):
        parser.add_argument("--class-id", type=int, required=True,
                            help="기준이 되는 현재 학기 개설강좌 id")
        parser.add_argument("--week", type=int, required=True, help="문답을 넣을 주차")

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            current = ClassOffering.objects.get(id=options["class_id"])
        except ClassOffering.DoesNotExist:
            raise CommandError(f"개설강좌 {options['class_id']}를 찾을 수 없습니다.")

        week = options["week"]
        User = get_user_model()

        # 같은 학수번호·학과여야 related_offerings가 지난 학기로 잡는다.
        past, _ = ClassOffering.objects.get_or_create(
            year=current.year - 1, semester=current.semester,
            course_code=current.course_code, section=current.section,
            dept=current.dept,
            defaults={"name": current.name, "professor": current.professor,
                      "schedule": current.schedule, "room": current.room},
        )

        authors = []
        for username, name in SEED_AUTHORS:
            author, created = User.objects.get_or_create(
                username=username, defaults={"name": name})
            if created:
                author.set_unusable_password()
                author.save(update_fields=["password"])
            authors.append(author)

        # 근거를 붙일 자료를 찾는다. **근거 없는 선배 질문은 화면에 뜨지 않는다** —
        # 서버가 인용문을 읽는 사람의 자료에서 되찾아 그 쪽에 올리는데, 인용문이
        # 없으면 되찾을 것이 없어 evidence가 null이 되고 화면이 그 질문을 버린다.
        # 쪽 번호로 물러나지 않기로 했기 때문이다(선배와 후배는 다른 PDF를 쓴다).
        #
        # 이 계보에서 **누가 올렸든** 그 주차 자료 하나를 기준으로 삼는다. 인용문은
        # 자료마다 다시 찾아지는 것이라, 여기서 어느 사본을 골랐는지는 상관없다 —
        # 필요한 것은 "이 강의자료에 실제로 있는 문장"이라는 사실뿐이다.
        source = (ClassMaterial.objects
                  .filter(week=week,
                          class_offering__course_code=current.course_code,
                          class_offering__dept=current.dept)
                  .first())
        pages = source.page_map() if source else {}

        added = grounded = 0
        for index, (content, answer_text) in enumerate(QUESTIONS):
            # 여러 번 돌려도 쌓이지 않게 내용으로 찾는다.
            question, created = Question.objects.get_or_create(
                class_offering=past, week=week, content=content,
                defaults={"author": authors[index % len(authors)]},
            )
            if created:
                added += 1

            evidence = pick_evidence(pages, index) if pages else None
            defaults = {"content": answer_text}
            if evidence:
                page, quote = evidence
                defaults.update(evidence_week=week, evidence_page=page,
                                evidence_quote=quote, source=Answer.Source.MATERIAL)
            answer, made = Answer.objects.get_or_create(
                question=question, defaults=defaults)
            # 이미 있던 답변이 근거 없이 만들어졌으면 여기서 채운다 — 옛 시드로
            # 만든 데이터가 영영 안 보이는 상태로 남지 않게 한다.
            if not made and evidence and not answer.evidence_page:
                page, quote = evidence
                answer.evidence_week = week
                answer.evidence_page = page
                answer.evidence_quote = quote
                answer.source = Answer.Source.MATERIAL
                answer.save(update_fields=["evidence_week", "evidence_page",
                                           "evidence_quote", "source"])
            if evidence:
                grounded += 1

        self.stdout.write(self.style.SUCCESS(
            f"{past.year}-{past.semester} {past.name} {week}주차: "
            f"질문 {added}건 추가 (전체 {len(QUESTIONS)}건), 근거 {grounded}건"))

        if not grounded:
            self.stdout.write(self.style.WARNING(
                f"근거를 붙이지 못했습니다 — {week}주차 강의자료가 이 계보에 없습니다. "
                "질문은 두 화면 모두에 뜨지만 **쪽 없는 목록**으로만 뜹니다"
                "(「쪽을 못 찾은 질문」). 슬라이드 옆에 붙이려면 자료를 올린 뒤 "
                "다시 실행하세요 — 이미 만든 답변에도 근거를 채워 넣습니다."))
