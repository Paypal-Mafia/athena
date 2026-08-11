from django.urls import path

from .views import (ClassSearchView, CurrentSemesterView, EnrollView,
                    MyClassesView, RelatedOfferingsView, TeachingClassesView,
                    TimetableScanView)

urlpatterns = [
    path("search", ClassSearchView.as_view()),
    # 시간표 캡처는 특정 강좌에 딸린 동작이 아니라 학기 전체를 다루므로 <class_id> 밖에 둔다.
    path("timetable-scan", TimetableScanView.as_view()),
    path("mine", MyClassesView.as_view()),
    # 교수 쪽 문. mine과 나란히 두되 근거가 다르다 — 수강등록이 아니라 시간표 대조.
    path("teaching", TeachingClassesView.as_view()),
    path("<int:class_id>/enroll", EnrollView.as_view()),
    path("<int:class_id>/related-offerings", RelatedOfferingsView.as_view()),
]

semester_urlpatterns = [
    path("current", CurrentSemesterView.as_view()),
]
