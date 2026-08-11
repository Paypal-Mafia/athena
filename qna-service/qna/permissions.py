from classes.models import ClassOffering, Enrollment
from classes.services.teaching import teaches
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied


def require_enrollment(user, class_id):
    """해당 강좌를 듣는 사용자만 통과. 아니면 403."""
    offering = get_object_or_404(ClassOffering, id=class_id)
    if not Enrollment.objects.filter(user=user, class_offering=offering).exists():
        raise PermissionDenied("수강 중인 수업만 볼 수 있습니다.")
    return offering


def require_teaching(user, class_id):
    """이 강좌의 교수만 통과. 아니면 403.

    판정은 `classes.services.teaching.teaches`가 한다 — 왜 계정 플래그가 아니라
    시간표 대조인지, 무엇이 남은 구멍인지는 그 모듈에 적혀 있다. 여기서 다시
    판정하지 않는 이유는 목록(`/classes/teaching`)과 이 문이 어긋나면 "보이는데
    안 열리는 강좌"가 생기기 때문이다.
    """
    offering = get_object_or_404(ClassOffering, id=class_id)
    if not teaches(user, offering):
        raise PermissionDenied("이 수업의 교수만 볼 수 있습니다.")
    return offering


def require_lineage_enrollment(user, class_id):
    """같은 계보(학수번호+학과)의 아무 학기에든 등록돼 있으면 통과.

    지금 학기에 듣고 있으면 지난 학기를 직접 수강하지 않았어도 그 질문을
    참고할 수 있게 한다는 설계 의도를 그대로 구현한 것이다.
    """
    offering = get_object_or_404(ClassOffering, id=class_id)
    in_lineage = Enrollment.objects.filter(
        user=user,
        class_offering__course_code=offering.course_code,
        class_offering__dept=offering.dept,
    ).exists()
    if not in_lineage:
        raise PermissionDenied("같은 과목을 수강한 적이 있어야 볼 수 있습니다.")
    return offering
