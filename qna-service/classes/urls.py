from django.urls import path

from .views import (ClassSearchView, CurrentSemesterView, EnrollView,
                    MyClassesView, RelatedOfferingsView)

urlpatterns = [
    path("search", ClassSearchView.as_view()),
    path("mine", MyClassesView.as_view()),
    path("<int:class_id>/enroll", EnrollView.as_view()),
    path("<int:class_id>/related-offerings", RelatedOfferingsView.as_view()),
]

semester_urlpatterns = [
    path("current", CurrentSemesterView.as_view()),
]
