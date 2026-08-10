from django.urls import path

from .views import (
    ClassConversationsView,
    ClassMaterialDetailView,
    ClassMaterialFileView,
    ClassMaterialsView,
    ClassQuestionsView,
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
]

question_urlpatterns = [
    path("<int:question_id>", QuestionDetailView.as_view()),
]
