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


@pytest.mark.django_db
def test_upload_stores_original_pdf_and_still_extracts_text(
    auth_client, offering, enrollment, user, make_pdf
):
    """원본을 남기기로 했다고 텍스트 추출 경로가 깨지면 안 된다."""
    pdf_bytes = make_pdf(["Priority queue", "Selection sort"])
    response = _upload(auth_client, offering.id, pdf_bytes)

    assert response.status_code == 201
    assert response.json()["page_count"] == 2

    material = ClassMaterial.material_for(user, offering, week=5)
    assert "Priority queue" in material.page_text(1)
    assert bytes(material.original_pdf) == pdf_bytes


@pytest.mark.django_db
def test_material_detail_exposes_file_url_when_stored(
    auth_client, offering, enrollment, user, make_pdf
):
    """프론트가 PDF 뷰어와 텍스트 뷰어 중 고를 수 있도록 has_file/file_url을 내려준다."""
    _upload(auth_client, offering.id, make_pdf(["First"]))

    response = auth_client.get(f"/api/classes/{offering.id}/materials/5")

    assert response.status_code == 200
    body = response.json()
    assert body["has_file"] is True
    assert body["file_url"] == f"/api/classes/{offering.id}/materials/5/file"
    # 원본 바이트는 detail 응답에 담기지 않는다.
    assert "original_pdf" not in body


@pytest.mark.django_db
def test_owner_can_download_original_pdf(auth_client, offering, enrollment, user, make_pdf):
    pdf_bytes = make_pdf(["Priority queue"])
    _upload(auth_client, offering.id, pdf_bytes, name="5주차.pdf")

    response = auth_client.get(f"/api/classes/{offering.id}/materials/5/file")

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert "filename*=UTF-8''" in response["Content-Disposition"]
    assert response.content == pdf_bytes


@pytest.mark.django_db
def test_someone_elses_material_file_is_not_downloadable(
    offering, enrollment, user, other_user, make_pdf
):
    """다른 사람이 같은 주차에 올린 원본은 나에게 내려오지 않는다."""
    from classes.models import Enrollment
    from rest_framework.test import APIClient

    ClassMaterial.objects.create(
        owner=other_user, class_offering=offering, week=5,
        filename="theirs.pdf", pages={"1": "남의 자료"},
        original_pdf=b"%PDF-1.4 fake",
    )
    Enrollment.objects.create(user=other_user, class_offering=offering)

    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get(f"/api/classes/{offering.id}/materials/5/file")

    assert response.status_code in (403, 404)
    assert response.content != b"%PDF-1.4 fake"


@pytest.mark.django_db
def test_material_without_stored_file_gives_404_on_file_route(
    auth_client, offering, enrollment, user
):
    """텍스트만 있고 원본이 없는 (예전) 행은 파일 라우트에서 404, 텍스트 라우트는 그대로 동작."""
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="옛날자료.pdf", pages={"1": "옛날 텍스트"},
    )

    file_response = auth_client.get(f"/api/classes/{offering.id}/materials/5/file")
    text_response = auth_client.get(f"/api/classes/{offering.id}/materials/5")

    assert file_response.status_code == 404
    assert text_response.status_code == 200
    assert text_response.json()["has_file"] is False
    assert text_response.json()["file_url"] is None


@pytest.mark.django_db
def test_upload_rejects_oversized_file(auth_client, offering, enrollment):
    oversized = b"0" * (20 * 1024 * 1024 + 1)
    response = _upload(auth_client, offering.id, oversized, name="big.pdf")

    assert response.status_code == 400
    assert "20MB" in str(response.json())
    assert ClassMaterial.objects.count() == 0
