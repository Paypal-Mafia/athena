from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ClassOffering, Enrollment
from .serializers import ClassOfferingSerializer
from .services.semester import current_week
from .services.teaching import taught_by


def current_semester_queryset():
    year, semester = settings.CURRENT_SEMESTER
    return ClassOffering.objects.filter(year=year, semester=semester)


class ClassSearchView(APIView):
    """과목명 또는 학수번호로 현재 학기 카탈로그를 찾는다."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if not query:
            return Response([])
        found = current_semester_queryset().filter(
            Q(name__icontains=query) | Q(course_code__startswith=query)
        ).order_by("name", "section")[:50]
        return Response(ClassOfferingSerializer(found, many=True).data)


class MyClassesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        year, semester = settings.CURRENT_SEMESTER
        mine = ClassOffering.objects.filter(
            enrollments__user=request.user, year=year, semester=semester,
        ).order_by("name")
        return Response(ClassOfferingSerializer(mine, many=True).data)


class TeachingClassesView(APIView):
    """내가 가르치는 이번 학기 강좌.

    `/classes/mine`은 수강등록을 본다. 교수는 자기 수업에 등록하지 않으므로 그
    목록이 항상 비고, 리포트 화면까지 갈 길이 없다. 그래서 문을 따로 낸다.

    판정은 `services.teaching.taught_by` 하나로 한다 — 리포트 문(require_teaching)과
    같은 규칙이라 "목록에는 보이는데 안 열리는 강좌"가 생기지 않는다.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        taught = taught_by(request.user, current_semester_queryset()).order_by("name")
        return Response(ClassOfferingSerializer(taught, many=True).data)


class EnrollView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, class_id):
        offering = get_object_or_404(ClassOffering, id=class_id)
        if (offering.year, offering.semester) != settings.CURRENT_SEMESTER:
            return Response({"detail": "현재 학기 수업만 등록할 수 있습니다."},
                            status=status.HTTP_400_BAD_REQUEST)
        _, created = Enrollment.objects.get_or_create(
            user=request.user, class_offering=offering
        )
        if not created:
            return Response({"detail": "이미 등록한 수업입니다."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(ClassOfferingSerializer(offering).data,
                        status=status.HTTP_201_CREATED)

    def delete(self, request, class_id):
        enrollment = get_object_or_404(
            Enrollment, user=request.user, class_offering_id=class_id
        )
        enrollment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RelatedOfferingsView(APIView):
    """같은 과목(학수번호+학과)의 다른 학기 목록."""

    def get(self, request, class_id):
        offering = get_object_or_404(ClassOffering, id=class_id)
        return Response(
            ClassOfferingSerializer(offering.related_offerings(), many=True).data
        )


class CurrentSemesterView(APIView):
    """프론트가 질문 폼의 주차 초기값을 채울 때 쓴다."""

    def get(self, request):
        year, semester = settings.CURRENT_SEMESTER
        return Response({"year": year, "semester": semester, "week": current_week()})


# ── 에브리타임 시간표 캡처로 수강 과목 등록하기 ─────────────
import logging

from rest_framework.parsers import FormParser, MultiPartParser

from .services import timetable_scan

logger = logging.getLogger(__name__)


class TimetableScanView(APIView):
    """시간표 캡처 한 장 → 이번 학기 수강 과목 제안.

    **이미지는 저장하지 않는다.** 요청 메모리에서만 읽고 버린다. 시간표는 "이 사람이
    어느 요일 몇 시에 어느 건물에 있는지"를 알려주는 개인정보이고, 우리가 원하는 것은
    Enrollment 몇 줄뿐이다. 저장하지 않으면 파기 의무도 유출 위험도 생기지 않는다.

    `apply=true`를 함께 보내야 실제로 등록한다. 기본은 제안만 돌려준다 — 화면이
    보여주고 사람이 확인한 뒤 다시 부르는 흐름이다. 그리고 등록되는 것은 **시간표
    왕복 확인을 통과하고 후보가 하나로 좁혀진 과목**뿐이다(`auto`). 나머지는 후보를
    돌려주고 사람이 고른다.

    왜 이렇게까지 조심하나: 잘못 붙은 강좌는 Enrollment를 지워도 그 아래 쌓인
    질문·답변·자료를 데려가지 않는다. 자동 등록률은 낮아도 되고, 잘못 붙는 것은
    0건이어야 한다.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        image = request.FILES.get("image")
        if image is None:
            return Response({"detail": "시간표 캡처 이미지를 올려주세요."},
                            status=status.HTTP_400_BAD_REQUEST)
        if not (image.content_type or "").startswith("image/"):
            return Response({"detail": "이미지 파일만 올릴 수 있습니다."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            scanned = timetable_scan.read_capture(image.read(), image.content_type)
        except timetable_scan.ScanError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            # 원인을 감추면 "시간표를 못 읽는다"가 모델 장애인지 우리 버그인지 모른다.
            logger.exception("시간표 캡처를 읽지 못했다.")
            return Response({"detail": "시간표를 읽지 못했습니다. 잠시 뒤 다시 시도해주세요."},
                            status=status.HTTP_502_BAD_GATEWAY)

        offerings = list(current_semester_queryset())
        applying = str(request.data.get("apply", "")).lower() in {"1", "true", "yes", "on"}

        courses = []
        for course in scanned:
            proposal = timetable_scan.propose(course, offerings)
            enrolled = False
            if applying and proposal["auto"]:
                Enrollment.objects.get_or_create(
                    user=request.user, class_offering=proposal["candidates"][0]
                )
                enrolled = True
            courses.append({
                "read": {
                    "name": course.name,
                    "professor": course.professor,
                    "room": course.room,
                    "slots": [{"day": s.day, "start": s.start, "end": s.end} for s in course.slots],
                },
                "auto": proposal["auto"],
                "enrolled": enrolled,
                "matched_by": proposal["matched_by"],
                # 화면이 "무엇으로 확인했는지"를 사람에게 그대로 보여준다. 여기서
                # 참/거짓으로 접으면 "시간표가 어긋났다"와 "시간표가 없는 강좌라
                # 확인할 방법이 없었다"가 같은 말이 되고, 확인 페이지가 사람에게
                # 물어볼 근거를 잃는다.
                "schedule_checked": proposal["schedule_checked"],
                "candidates": ClassOfferingSerializer(proposal["candidates"], many=True).data,
            })

        return Response({"applied": applying, "courses": courses})
