"""주차별 강의자료 업로드와 조회.

자료는 올린 사람만 본다. API가 이 경계를 지키는지가 이 파일의 핵심이다.
"""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from qna.models import ClassMaterial


def _upload(client, offering_id, data, name="week5.pdf"):
    return client.post(
        f"/api/classes/{offering_id}/materials",
        {"week": 5, "file": SimpleUploadedFile(name, data, content_type="application/pdf")},
        format="multipart",
    )


@pytest.mark.django_db
def test_upload_extracts_text_per_page(auth_client, offering, enrollment, user, make_pdf):
    response = _upload(auth_client, offering.id, make_pdf(["Priority queue", "Selection sort"]))

    assert response.status_code == 201
    assert response.json()["week"] == 5
    assert response.json()["page_count"] == 2

    material = ClassMaterial.material_for(user, offering, week=5)
    assert "Priority queue" in material.page_text(1)
    assert "Selection sort" in material.page_text(2)


@pytest.mark.django_db
def test_upload_requires_enrollment(auth_client, offering, make_pdf):
    response = _upload(auth_client, offering.id, make_pdf(["x"]))

    assert response.status_code == 403
    assert ClassMaterial.objects.count() == 0


@pytest.mark.django_db
def test_upload_rejects_a_file_that_is_not_pdf(auth_client, offering, enrollment):
    response = _upload(auth_client, offering.id, b"just some text", name="notes.txt")

    assert response.status_code == 400
    assert ClassMaterial.objects.count() == 0


@pytest.mark.django_db
def test_upload_rejects_week_outside_range(auth_client, offering, enrollment, make_pdf):
    response = auth_client.post(
        f"/api/classes/{offering.id}/materials",
        {"week": 17, "file": SimpleUploadedFile("a.pdf", make_pdf(["x"]),
                                                content_type="application/pdf")},
        format="multipart",
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_uploading_again_replaces_the_week(auth_client, offering, enrollment, user, make_pdf):
    """자료를 고쳐 올리는 건 흔한 일이다. 한 주차에 둘이 남으면 근거가 모호해진다."""
    _upload(auth_client, offering.id, make_pdf(["Old version"]))
    response = _upload(auth_client, offering.id, make_pdf(["New version", "Page two"]))

    assert response.status_code == 201
    assert ClassMaterial.objects.filter(owner=user, class_offering=offering, week=5).count() == 1
    assert "New version" in ClassMaterial.material_for(user, offering, week=5).page_text(1)


@pytest.mark.django_db
def test_fetching_my_material_returns_pages(auth_client, offering, enrollment, make_pdf):
    _upload(auth_client, offering.id, make_pdf(["First", "Second"]))

    response = auth_client.get(f"/api/classes/{offering.id}/materials/5")

    assert response.status_code == 200
    body = response.json()
    assert body["page_count"] == 2
    assert "First" in body["pages"]["1"]


@pytest.mark.django_db
def test_fetching_a_week_without_material_is_404(auth_client, offering, enrollment):
    assert auth_client.get(f"/api/classes/{offering.id}/materials/5").status_code == 404


@pytest.mark.django_db
def test_someone_elses_material_is_not_visible(offering, enrollment, user, other_user, make_pdf):
    """다른 사람이 같은 수업 같은 주차 자료를 올려도 내 것으로 보이지 않는다.
    원본 비공개가 저작권 설계의 전제다."""
    from classes.models import Enrollment
    from rest_framework.test import APIClient

    ClassMaterial.objects.create(
        owner=other_user, class_offering=offering, week=5,
        filename="theirs.pdf", pages={"1": "남의 자료"},
    )
    Enrollment.objects.create(user=other_user, class_offering=offering)

    client = APIClient()
    client.force_authenticate(user=user)

    assert client.get(f"/api/classes/{offering.id}/materials/5").status_code == 404


@pytest.mark.django_db
def test_listing_my_uploaded_weeks(auth_client, offering, enrollment, user, make_pdf):
    """어느 주차에 자료를 올렸는지 알아야 화면이 주차 선택을 안내할 수 있다."""
    ClassMaterial.objects.create(owner=user, class_offering=offering, week=3,
                                 filename="a.pdf", pages={"1": "가"})
    ClassMaterial.objects.create(owner=user, class_offering=offering, week=7,
                                 filename="b.pdf", pages={"1": "나", "2": "다"})

    response = auth_client.get(f"/api/classes/{offering.id}/materials")

    assert response.status_code == 200
    assert [row["week"] for row in response.json()] == [3, 7]
    assert [row["page_count"] for row in response.json()] == [1, 2]
