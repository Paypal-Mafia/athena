from django.urls import path

from .views import ClassQuestionsView, QuestionDetailView

class_urlpatterns = [
    path("<int:class_id>/questions", ClassQuestionsView.as_view()),
]

question_urlpatterns = [
    path("<int:question_id>", QuestionDetailView.as_view()),
]
