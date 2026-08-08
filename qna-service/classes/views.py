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
