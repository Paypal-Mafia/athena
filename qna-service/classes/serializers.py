from django.utils import timezone
from rest_framework import serializers

from .models import ClassOffering
from .services.schedule import session_window


def _now():
    """지금. 테스트가 시각을 갈아끼울 수 있도록 한 겹 둔다."""
    return timezone.now()


class ClassOfferingSerializer(serializers.ModelSerializer):
    in_session = serializers.SerializerMethodField()

    class Meta:
        model = ClassOffering
        fields = ["id", "year", "semester", "course_code", "section", "dept",
                  "name", "professor", "schedule", "room", "in_session"]

    def get_in_session(self, obj):
        """지금이 이 수업 회차 안인가.

        홈에서 「질문하기」(수업용)와 「복습하기」 중 어느 쪽을 앞세울지가 이
        값에 걸린다. **자동으로 화면을 옮기지는 않는다** — 시간표가 빈 강좌가
        5%(128건) 있고, 판정이 틀리면 학생이 원하지 않은 화면에 떨어진다.
        이건 배지 하나를 켜는 값이다.

        시간표를 모르면 거짓이다. 모르는 것을 참이라 하지 않는다.
        """
        local = timezone.localtime(_now())
        return session_window(obj.schedule, local.replace(tzinfo=None)) is not None
