from django.conf import settings
from django.db import models

SEMESTER_CHOICES = [("1학기", "1학기"), ("2학기", "2학기")]


class ClassOffering(models.Model):
    """한 학기에 개설된 강좌 하나.

    공식 강의시간표 엑셀을 그대로 적재한다. 학수번호 하나를 여러 학과가
    공동 사용하는 경우가 실재하므로(011839를 53개 학과가 사용), 학과를
    키에서 빼면 서로 다른 수업의 질문이 한 곳에 섞인다.
    """

    year = models.IntegerField("연도")
    semester = models.CharField("학기", max_length=10, choices=SEMESTER_CHOICES)
    course_code = models.CharField("학수번호", max_length=20)
    section = models.CharField("분반", max_length=10)
    dept = models.CharField("개설학과전공", max_length=50)

    name = models.CharField("교과목명", max_length=100)
    professor = models.CharField("메인교수명", max_length=50, blank=True)
    # 엑셀 원본 문자열 그대로. "월 09:00~11:00, 화 목 09:00~10:30" 같은 값이 들어온다.
    # 요일 단위로 쪼개면 한 강좌가 여러 행이 되어 아래 5필드 유일성이 깨진다.
    schedule = models.CharField("요일 및 강의시간", max_length=100, blank=True)
    room = models.CharField("강의실", max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "개설강좌"
        constraints = [
            models.UniqueConstraint(
                fields=["year", "semester", "course_code", "section", "dept"],
                name="uniq_class_offering_key",
            )
        ]
        indexes = [models.Index(fields=["course_code", "dept"])]

    def __str__(self):
        return f"{self.year}-{self.semester} {self.name}({self.course_code}-{self.section} {self.dept})"

    def related_offerings(self):
        """같은 과목의 다른 학기. 분반·교수·학기가 달라도 동일 과목으로 취급한다."""
        return (ClassOffering.objects
                .filter(course_code=self.course_code, dept=self.dept)
                .exclude(id=self.id)
                .order_by("-year", "-semester"))


class Enrollment(models.Model):
    """어떤 학생이 어떤 강좌를 듣는지."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="enrollments")
    class_offering = models.ForeignKey(ClassOffering, on_delete=models.CASCADE,
                                       related_name="enrollments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "수강등록"
        constraints = [
            models.UniqueConstraint(fields=["user", "class_offering"], name="uniq_enrollment")
        ]

    def __str__(self):
        return f"{self.user.username} → {self.class_offering}"
