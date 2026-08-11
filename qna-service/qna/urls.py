from django.urls import path

from .views import (
    ClassConversationsView,
    ClassMaterialDetailView,
    ClassMaterialFileView,
    ClassMaterialsView,
    ClassQuestionsView,
    ClassWeekReportDetailView,
    ClassWeekReportsView,
    QuestionDetailView,
    RelatedQuestionsView,
)

class_urlpatterns = [
    path("<int:class_id>/questions", ClassQuestionsView.as_view()),
    path("<int:class_id>/conversations", ClassConversationsView.as_view()),
    path("<int:class_id>/related-questions", RelatedQuestionsView.as_view()),
    path("<int:class_id>/materials", ClassMaterialsView.as_view()),
    path("<int:class_id>/materials/<int:week>", ClassMaterialDetailView.as_view()),
    path("<int:class_id>/materials/<int:week>/file", ClassMaterialFileView.as_view()),
    # 교수 전용. 학생 쪽 라우트와 같은 자리에 두되 문(require_teaching)이 다르다.
    path("<int:class_id>/week-reports", ClassWeekReportsView.as_view()),
    path("<int:class_id>/week-reports/<int:week>", ClassWeekReportDetailView.as_view()),
]

question_urlpatterns = [
    path("<int:question_id>", QuestionDetailView.as_view()),
]
