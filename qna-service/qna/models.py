from datetime import datetime, time, timedelta

from classes.services.schedule import session_window
from classes.services.semester import MAX_WEEK, MIN_WEEK
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Question(models.Model):
    """수업 하나에 달린 질문.

    week를 함께 기록하는 이유: 학기가 달라 날짜가 안 맞아도 주차가 같으면
    진도가 비슷하다. 지난 학기 질문을 주차로 맞춰 비교할 수 있게 한다.
    """

    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="questions")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="questions")
    # 이 질문이 속한 대화. 기존 행에는 없으므로 null을 허용한다.
    conversation = models.ForeignKey("qna.Conversation", on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="questions")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    content = models.TextField("질문 내용")
    # 대화 중 나온 질문은 그대로는 아카이브에 쓸 수 없다("그럼 왜 O(n)이야?").
    # 수업이 끝날 때 앞뒤 맥락 없이 읽히도록 다시 쓴 것을 여기 담는다. 비어 있으면
    # 원문을 그대로 쓴다 — 대화 기능 이전에 쌓인 질문들이 그렇다.
    archived_content = models.TextField("아카이브용 질문", blank=True)
    # 사소하거나 중복이라 후배에게 보일 가치가 없다고 판단된 질문은 내린다.
    archived = models.BooleanField("아카이브 노출", default=True)
    # 학생이 슬라이드에서 가리킨 자리. {"week", "page", "u", "v", "text", "at"}
    #
    # 좌표는 픽셀이 아니라 **페이지 정규화 0~1**이다. pdf.js를 다른 배율로 다시
    # 그리는 순간(줌 정착, 창 크기 변경, 다른 기기) 픽셀 좌표는 전부 거짓말이
    # 된다 — spans를 픽셀이 아니라 문자 오프셋으로 잡은 것과 같은 이유다.
    #
    # 새 모델을 만들지 않는 이유: 질문과 1:1이고 따로 조회될 일이 없다.
    # null 허용은 기존 행과 기존 /class/:id 화면에서 온 질문 때문이다.
    anchor = models.JSONField("가리킨 자리", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "질문"
        # 같은 요청 안에서 연달아 만들면 created_at이 같을 수 있어 id를 보조 키로 둔다.
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["class_offering", "-created_at"]),
            models.Index(fields=["class_offering", "week"]),
        ]

    def __str__(self):
        return f"[{self.week}주차] {self.content[:30]}"

    @property
    def archive_text(self):
        """아카이브에 보일 질문 — 재작성이 있으면 그것, 없으면 원문."""
        return self.archived_content or self.content


class Conversation(models.Model):
    """한 사람이 한 수업에서 한 회차 동안 이어간 대화.

    대화 단위를 "오늘 수업 회차"로 잡는다. 시간표에 시작·종료가 이미 있어서
    경계가 공짜로 나오고, "수업 끝 → 오늘 질문 요약"이라는 흐름과 맞는다.

    수업 시간 밖 질문(복습·시험 전날)은 그날 단위로 따로 묶는다. 수업 중
    대화에 섞으면 요약이 뒤죽박죽이 된다. 시간표가 비어 있는 강좌(128건)도
    같은 방식으로 하루 한 대화가 된다.

    주차도 키에 넣는다 — 주차가 바뀌면 근거 자료가 바뀌므로, 맥락을 그대로
    이어받으면 엉뚱한 자료를 근거로 답하게 된다.
    """

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="conversations")
    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="conversations")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    started_at = models.DateTimeField("회차 시작")
    # 시간표를 모르는 대화는 언제 끝나는지 알 수 없다.
    ends_at = models.DateTimeField("회차 종료", null=True, blank=True)
    summary = models.TextField("수업 요약", blank=True)
    summarized_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "대화"
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "class_offering", "week", "started_at"],
                name="uniq_conversation_per_meeting",
            )
        ]
        indexes = [models.Index(fields=["owner", "class_offering", "-started_at"])]

    def __str__(self):
        return f"[{self.week}주차] {timezone.localtime(self.started_at):%Y-%m-%d %H:%M}"

    @classmethod
    def for_moment(cls, user, class_offering, week, when=None):
        """이 순간이 속한 대화. 없으면 만든다."""
        when = when or timezone.now()
        local = timezone.localtime(when)
        window = session_window(class_offering.schedule, local.replace(tzinfo=None))

        if window:
            started, ends = (timezone.make_aware(moment) for moment in window)
        else:
            # 수업 시간이 아니거나 시간표를 모른다 — 그날 하루를 한 대화로 본다.
            started = timezone.make_aware(datetime.combine(local.date(), time.min))
            ends = None

        conversation, _ = cls.objects.get_or_create(
            owner=user, class_offering=class_offering, week=week, started_at=started,
            defaults={"ends_at": ends},
        )
        return conversation

    def history(self):
        """[(질문, 답변)] 시간순. 답변이 없는 질문은 뺀다.

        "답변: " 뒤가 비어 있으면 모델이 그 자리를 채우려 들거나, 앞 질문이
        답을 못 받았다는 사실을 답변에 섞는다.
        """
        turns = (self.questions
                 .filter(answer__isnull=False)
                 .select_related("answer")
                 .order_by("created_at", "id"))
        return [(question.content, question.answer.content) for question in turns]

    def apply_summary(self, result):
        """요약 서비스가 돌려준 것을 저장한다.

        재작성이 채택된 질문만 아카이브에 남기고, 나머지는 내린다. 여러 번
        돌려도 결과가 같도록 매번 덮어쓴다.
        """
        self.summary = result["summary"]
        self.summarized_at = timezone.now()
        self.save(update_fields=["summary", "summarized_at"])

        for question_id, rewritten in result["rewrites"].items():
            self.questions.filter(id=question_id).update(
                archived_content=rewritten, archived=True)
        if result["dropped"]:
            self.questions.filter(id__in=result["dropped"]).update(archived=False)

    def is_over(self, when=None):
        """이 대화가 닫혔는가 — 요약을 내보낼 때가 됐는지 판단한다."""
        when = when or timezone.now()
        if self.ends_at:
            return when >= self.ends_at
        # 끝나는 시각을 모르면 날이 바뀐 것으로 닫는다.
        next_day = timezone.localtime(self.started_at).date() + timedelta(days=1)
        return timezone.localtime(when).date() >= next_day


class ClassMaterial(models.Model):
    """한 사람이 올린 한 주차의 강의자료.

    자료는 수업이 아니라 **올린 사람**에게 매인다. 강의자료는 교수 저작물이라
    학생끼리 공유하면 저작권 침해다. 원본은 올린 사람만 보고, 이 자료를 근거로
    만들어진 질문·답변만 수업 단위로 공유된다.

    PDF 원본은 보관하되, 내려받을 수 있는 사람은 올린 본인으로 제한한다.
    텍스트만 추출해 보여주면 뷰어가 나쁜 OCR처럼 보여서, 원본도 함께 남기기로
    했다 — 다만 저작권 전제(원본 비공개)는 그대로 지킨다.

    원본은 파일시스템이 아니라 이 행의 BinaryField에 담는다. Railway 컨테이너의
    디스크는 배포마다 지워지므로 FileField로 저장하면 재배포 때 조용히
    사라진다. Railway Volume을 쓰면 우리가 손댈 수 없는 대시보드 설정이
    필요하다. 파일이 몇 MB 수준이라 이 규모에서는 BinaryField로 행에 같이
    담는 편이 맞다.
    """

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="materials")
    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="materials")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    filename = models.CharField("파일명", max_length=255)
    # 읽기 순서대로 이어 붙인 텍스트. 근거 하이라이트와 화면이 이걸 기준으로 쓴다.
    pages = models.JSONField("페이지별 텍스트", default=dict)
    # 열 배치를 살린 텍스트. 모델에게 보내는 프롬프트만 쓴다. 표를 표로 남기려면
    # 필요하지만, 다단 슬라이드에서 문장이 끊겨 하이라이트 기준으로는 못 쓴다.
    # 옛 행에는 없으므로 비어 있으면 pages로 물러난다.
    layout_pages = models.JSONField("페이지별 텍스트(열 배치)", default=dict, blank=True)
    # 기존 행 중 원본 없이 텍스트만 있는 행이 있어 null 허용 — 마이그레이션 이후에도
    # 유효해야 한다.
    original_pdf = models.BinaryField("PDF 원본", null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "강의자료"
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "class_offering", "week"],
                name="uniq_material_per_owner_week",
            )
        ]

    def __str__(self):
        return f"[{self.week}주차] {self.filename}"

    @property
    def page_count(self):
        return len(self.pages)

    def page_text(self, number):
        """JSON 키는 문자열로 저장되므로 정수 페이지 번호를 문자열로 맞춰 찾는다."""
        return self.pages.get(str(number), "")

    def page_map(self):
        """{정수 페이지 번호: 텍스트}. 근거 검증과 화면이 쓰는 기준 텍스트."""
        return {int(number): text for number, text in self.pages.items()}

    def layout_map(self):
        """프롬프트에 실을 텍스트. 열 배치 판이 없는 옛 행은 기준 텍스트로 물러난다."""
        if not self.layout_pages:
            return self.page_map()
        return {int(number): text for number, text in self.layout_pages.items()}

    @classmethod
    def material_for(cls, user, class_offering, week):
        """이 사람이 이 주차에 올린 자료. 없으면 None."""
        return cls.objects.filter(
            owner=user, class_offering=class_offering, week=week
        ).first()


class WeekReport(models.Model):
    """한 강좌 한 주차의 교수용 리포트 — "학생들이 어디서 막혔나".

    `qna.services.concepts`가 돌려주는 개념 분류를 그대로 붙잡아 둔다. 열 때마다
    다시 부르지 않는 이유는 셋이다: 발표장에서 모델 응답을 기다리게 되고, 같은
    주차가 열 때마다 다르게 보이고, 모델이 한 번 실패하면 화면이 빈다.

    **질문 원문을 복사하지 않고 id만 담는다.** 이 서비스에는 대화 중 질문을
    아카이브용으로 다시 쓰는 경로가 있어(`Question.archived_content`) 원문을
    복사하면 두 벌이 갈라진다. id만 담으면 화면은 항상 지금의 질문을 읽는다.

    **요약문은 비어 있을 수 있다.** 집계는 개념 분류만으로 나오고 요약문은 그
    위에 얹는 한 문단이라, 요약이 실패해도 리포트는 성립한다. 둘을 한 덩어리로
    묶으면 문장 하나 때문에 집계 전체가 사라진다.
    """

    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="week_reports")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    # [{"name": "힙 순서 속성", "question_ids": [12, 15]}] — concepts.group_by_concept의
    # "concepts"를 그대로 담는다. 모양을 바꾸면 그 서비스와 여기가 따로 걷는다.
    concepts = models.JSONField("개념별 질문", default=list, blank=True)
    # 어느 개념에도 안 붙은 질문 id. 화면에는 개수만 쓰지만, 분류가 얼마나
    # 놓쳤는지를 나중에 재려면 어느 질문이었는지가 남아 있어야 한다.
    untagged = models.JSONField("개념 없는 질문", default=list, blank=True)
    summary = models.TextField("요약문", blank=True)
    # auto_now라서 다시 구울 때마다 갱신된다. 교수가 "언제 기준인가"를 알아야 한다.
    built_at = models.DateTimeField("만든 시각", auto_now=True)

    class Meta:
        verbose_name = "주차 리포트"
        ordering = ["week"]
        constraints = [
            models.UniqueConstraint(
                fields=["class_offering", "week"], name="uniq_week_report"
            )
        ]

    def __str__(self):
        return f"[{self.week}주차] {self.class_offering.name} 리포트"

    def concept_rows(self):
        """[{"name", "questions", "question_count", "student_count"}] — 많이 막힌 순.

        저장된 id 중 **지금 존재하는 질문만** 되살린다. 리포트를 만든 뒤 질문이
        지워질 수 있고, 그 자리에서 화면이 죽어선 안 된다.

        인원(`student_count`)과 건수(`question_count`)를 따로 센다. 건수로만 세면
        한 사람이 세 번 물은 개념이 세 명이 막힌 것처럼 보인다.

        저장된 JSON이 기대한 모양이 아니면 그 항목을 버린다 — 손으로 고쳐진 행이나
        옛 판이 화면을 무너뜨리지 않게 한다.
        """
        if not isinstance(self.concepts, list):
            return []

        wanted = set()
        for item in self.concepts:
            if isinstance(item, dict):
                wanted.update(i for i in (item.get("question_ids") or [])
                              if isinstance(i, int))
        found = {question.id: question
                 for question in Question.objects.filter(id__in=wanted)
                                                 .select_related("author")}

        rows = []
        for item in self.concepts:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            questions = [found[i] for i in (item.get("question_ids") or [])
                         if isinstance(i, int) and i in found]
            if not questions:
                continue  # 질문이 전부 사라진 개념은 "0명이 막혔다"로 남기지 않는다
            rows.append({
                "name": name,
                "questions": questions,
                "question_count": len(questions),
                "student_count": len({question.author_id for question in questions}),
            })
        # 많이 막힌 개념이 위로. 이 순서가 리포트의 요점이다. 인원이 같으면
        # 건수로 가른다 - 같은 인원이면 더 많이 물은 쪽이 더 막힌 자리다.
        rows.sort(key=lambda row: (-row["student_count"], -row["question_count"]))
        return rows

    def untagged_questions(self):
        """어느 개념에도 안 붙은 질문 — 저장된 순서대로, 지금 존재하는 것만.

        분류가 실패한 주차에는 **모든 질문**이 여기 있다. 그래서 이 목록이 비면
        "놓친 질문이 없다"이고, 가득하면 "개념으로는 못 묶었지만 질문은 있다"다.
        둘 다 교수가 봐야 하는 상태라 어느 쪽도 감추지 않는다.
        """
        if not isinstance(self.untagged, list):
            return []
        ids = [i for i in self.untagged if isinstance(i, int)]
        found = {question.id: question
                 for question in Question.objects.filter(id__in=ids)}
        return [found[i] for i in ids if i in found]


class Answer(models.Model):
    """질문당 AI 답변 1개. 생성에 실패하면 아예 만들지 않는다.

    근거는 페이지 번호와 짧은 인용문만 남긴다. 이 둘은 질문·답변과 함께
    공유되지만, 그것을 자료 위에 칠하는 일은 자기 자료를 가진 사람만 할 수
    있다 — 원본을 공유하지 않는다는 설계가 여기서도 지켜진다.

    자료에서 근거를 못 찾으면 인터넷 검색으로 답한다. 그때는 **어디서 온 답인지
    반드시 남긴다.** 시험은 교수 자료를 기준으로 나오는데, 검색으로 답한 것을
    자료 근거와 같은 모양으로 보여주면 학생이 자료에 없는 정의를 자료에 있는
    것으로 알고 외운다.
    """

    class Source(models.TextChoices):
        """qna.services.answer의 SOURCE_* 와 같은 문자열이어야 한다(테스트가 지킨다)."""

        MATERIAL = "material", "강의자료"
        WEB = "web", "인터넷 검색"

    question = models.OneToOneField(Question, on_delete=models.CASCADE,
                                    related_name="answer")
    content = models.TextField("답변 내용")
    # 근거가 있는 주차. None이면 질문의 주차다.
    #
    # 크로스위크 답변이 다른 주차 자료를 근거로 삼을 수 있게 되면서 필요해졌다.
    # 이게 없으면 화면이 질문의 주차를 근거 주차로 착각해 엉뚱한 슬라이드를 연다.
    # 기존 행은 전부 질문과 같은 주차였으므로 null이 그대로 맞다.
    evidence_week = models.PositiveSmallIntegerField("근거 주차", null=True, blank=True)
    evidence_page = models.PositiveSmallIntegerField("근거 페이지", null=True, blank=True)
    evidence_quote = models.TextField("근거 인용문", blank=True)
    # 옛 행은 모두 자료 기반이었으므로 기본값이 그대로 맞다.
    source = models.CharField("답변 근거", max_length=16,
                              choices=Source.choices, default=Source.MATERIAL)
    # [{"title", "uri"}] — 검색으로 답했을 때 모델이 실제로 참고한 문서.
    web_sources = models.JSONField("인터넷 출처", default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "답변"

    def __str__(self):
        return self.content[:30]
