"""시간표 캡처 창구 — 무엇을 등록하고 무엇을 등록하지 않는가.

모델 호출은 `_call_vision` 하나로 모여 있고 테스트는 그 함수를 갈아끼운다.
캡처 한 장 읽자고 무료 티어(분당 15회)를 쓰지 않는다.

이 파일이 지키는 성질은 하나다: **확인되지 않은 것은 등록하지 않는다.**
"""
import io
import json

import pytest

from classes.models import ClassOffering, Enrollment
from classes.services import timetable_scan

SCAN_URL = "/api/classes/timetable-scan"


def capture(name="시간표.png", content_type="image/png"):
    """PNG 헤더만 갖춘 최소 파일. 모델을 갈아끼우므로 내용은 읽히지 않는다."""
    data = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    data.name = name
    data.content_type = content_type
    return data


def reading(**over):
    course = {"name": "세종인을위한전공탐색", "professor": "", "room": "",
              "slots": [{"day": "화", "start": "13:00", "end": "15:00"}]}
    course.update(over)
    return json.dumps({"courses": [course]})


@pytest.fixture
def scanned(monkeypatch):
    """모델이 이렇게 읽었다고 치자 — 반환값을 테스트가 정한다."""
    def use(raw):
        monkeypatch.setattr(timetable_scan, "_call_vision",
                            lambda image, mime, model: raw)
    return use


@pytest.fixture
def timed_offering(offering):
    """conftest의 offering에 시간표를 달아 왕복 확인이 가능하게 만든다."""
    offering.schedule = "화 13:00~15:00"
    offering.save()
    return offering


@pytest.mark.django_db
def test_이미지가_없으면_400(auth_client):
    response = auth_client.post(SCAN_URL, {}, format="multipart")

    assert response.status_code == 400


@pytest.mark.django_db
def test_이미지가_아니면_400(auth_client, scanned):
    scanned(reading())
    pdf = io.BytesIO(b"%PDF-1.4")
    pdf.name = "시간표.pdf"
    pdf.content_type = "application/pdf"

    response = auth_client.post(SCAN_URL, {"image": pdf}, format="multipart")

    assert response.status_code == 400


@pytest.mark.django_db
def test_로그인하지_않으면_막는다(client):
    response = client.post(SCAN_URL, {"image": capture()})

    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_읽은_결과를_돌려준다(auth_client, scanned, timed_offering):
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    assert response.status_code == 200
    body = response.json()
    assert body["applied"] is False
    (course,) = body["courses"]
    assert course["read"]["name"] == "세종인을위한전공탐색"
    assert [row["id"] for row in course["candidates"]] == [timed_offering.id]
    assert course["auto"] is True


@pytest.mark.django_db
def test_기본은_제안만_하고_등록하지_않는다(auth_client, scanned, timed_offering):
    """화면이 보여주고 사람이 확인한 뒤 다시 부르는 흐름이다."""
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    assert response.json()["courses"][0]["enrolled"] is False
    assert Enrollment.objects.count() == 0


@pytest.mark.django_db
def test_apply를_주면_확인된_과목만_등록한다(auth_client, user, scanned, timed_offering):
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture(), "apply": "true"},
                                format="multipart")

    assert response.json()["courses"][0]["enrolled"] is True
    assert Enrollment.objects.filter(user=user, class_offering=timed_offering).exists()


@pytest.mark.django_db
def test_시간표가_어긋나면_apply여도_등록하지_않는다(auth_client, scanned, timed_offering):
    # 캡처는 수요일인데 카탈로그는 화요일이다. 같은 이름이라도 다른 강좌다.
    scanned(reading(slots=[{"day": "수", "start": "13:00", "end": "15:00"}]))

    response = auth_client.post(SCAN_URL, {"image": capture(), "apply": "true"},
                                format="multipart")

    course = response.json()["courses"][0]
    assert course["auto"] is False
    assert course["enrolled"] is False
    assert Enrollment.objects.count() == 0


@pytest.mark.django_db
def test_후보가_둘이면_등록하지_않고_둘_다_돌려준다(auth_client, scanned, timed_offering):
    ClassOffering.objects.create(
        year=timed_offering.year, semester=timed_offering.semester,
        course_code=timed_offering.course_code, section="002",
        dept="다른학과", name=timed_offering.name, schedule="화 13:00~15:00",
    )
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture(), "apply": "true"},
                                format="multipart")

    course = response.json()["courses"][0]
    assert course["auto"] is False
    assert course["enrolled"] is False
    assert len(course["candidates"]) == 2
    assert Enrollment.objects.count() == 0


@pytest.mark.django_db
def test_다른_학기_강좌는_후보에_안_들어간다(auth_client, scanned, timed_offering):
    ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=timed_offering.course_code,
        section="001", dept=timed_offering.dept, name=timed_offering.name,
        schedule="화 13:00~15:00",
    )
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    assert [row["id"] for row in response.json()["courses"][0]["candidates"]] == [timed_offering.id]


@pytest.mark.django_db
def test_시간표가_아닌_이미지면_빈_목록(auth_client, scanned, timed_offering):
    scanned(json.dumps({"courses": []}))

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    assert response.status_code == 200
    assert response.json()["courses"] == []


@pytest.mark.django_db
def test_모델이_이상한_것을_주면_400(auth_client, scanned, timed_offering):
    scanned("이건 JSON이 아니다")

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    assert response.status_code == 400


@pytest.mark.django_db
def test_모델_호출이_터지면_502(auth_client, monkeypatch, timed_offering):
    def boom(image, mime, model):
        raise RuntimeError("상류 장애")

    monkeypatch.setattr(timetable_scan, "_call_vision", boom)

    response = auth_client.post(SCAN_URL, {"image": capture()}, format="multipart")

    # 우리 잘못(400)과 상류 잘못(502)을 섞으면 원인을 못 가른다.
    assert response.status_code == 502


@pytest.mark.django_db
def test_이미_등록한_수업을_다시_올려도_터지지_않는다(auth_client, user, scanned, timed_offering):
    Enrollment.objects.create(user=user, class_offering=timed_offering)
    scanned(reading())

    response = auth_client.post(SCAN_URL, {"image": capture(), "apply": "true"},
                                format="multipart")

    assert response.status_code == 200
    assert Enrollment.objects.filter(user=user, class_offering=timed_offering).count() == 1
