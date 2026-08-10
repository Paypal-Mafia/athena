from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

from classes.urls import semester_urlpatterns
from qna.urls import class_urlpatterns as qna_class_urls
from qna.urls import question_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
    path("api/classes/", include((qna_class_urls, "qna-classes"))),
    path("api/questions/", include((question_urlpatterns, "qna-questions"))),
    path("api/semester/", include((semester_urlpatterns, "semester"))),
    # SPA 폴백 — api/admin/static 외 모든 경로는 React 라우터가 처리한다.
    # dev에서 프론트를 빌드한 적 없으면 이 라우트는 TemplateDoesNotExist(500)가 난다:
    # dev에서는 Vite(:5173)로 접속하는 것이 의도된 경로다 (README 참고).
    re_path(r"^(?!(?:api|admin|static)(?:/|$)).*$",
            TemplateView.as_view(template_name="index.html"), name="spa"),
]
