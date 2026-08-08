from django.contrib import admin
from django.urls import include, path

from qna.urls import class_urlpatterns as qna_class_urls
from qna.urls import question_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
    path("api/classes/", include((qna_class_urls, "qna-classes"))),
    path("api/questions/", include((question_urlpatterns, "qna-questions"))),
]
