import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(
        username="20211234", password="pw1234", name="서현정"
    )


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user(
        username="20219999", password="pw1234", name="최성재"
    )


@pytest.fixture
def professor(db):
    """`offering` 픽스처의 메인교수명·개설학과와 맞는 계정.

    학번 자리에 교번을 넣는다. 우리 쪽 구조는 학생과 다르지 않다 — 교수를
    가르는 것은 계정의 플래그가 아니라 시간표와의 대조다(qna/permissions.py).
    """
    return get_user_model().objects.create_user(
        username="P0001", password="pw1234", name="김효숙", major="컴퓨터공학과"
    )


@pytest.fixture
def offering(db):
    from classes.models import ClassOffering

    return ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
        professor="김효숙", schedule="화 18:00~19:00", room="집408",
    )


@pytest.fixture
def auth_client(user):
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def enrollment(user, offering):
    from classes.models import Enrollment

    return Enrollment.objects.create(user=user, class_offering=offering)


@pytest.fixture
def make_pdf():
    """각 페이지에 한 줄씩 넣은 최소 PDF 바이트를 만드는 함수 (ASCII만).

    실제 강의자료는 교수 저작물이라 레포에 넣지 않는다. 의존성 없이 바이트로
    조립해 추출 경로를 시험한다.
    """

    def build(lines):
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids "
            f"[{' '.join(f'{3 + i * 2} 0 R' for i in range(len(lines)))}] "
            f"/Count {len(lines)} >>".encode(),
        ]
        font_ref = 3 + len(lines) * 2
        for i, text in enumerate(lines):
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
                f"/Resources << /Font << /F1 {font_ref} 0 R >> >> "
                f"/Contents {4 + i * 2} 0 R >>".encode()
            )
            stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode("latin-1")
            objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for n, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
        xref_at = len(out)
        out += b"xref\n0 %d\n" % (len(objects) + 1) + b"0000000000 65535 f \n"
        for off in offsets:
            out += b"%010d 00000 n \n" % off
        out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
            len(objects) + 1, xref_at)
        return bytes(out)

    return build


@pytest.fixture(autouse=True)
def _no_real_sejong(monkeypatch):
    """테스트가 실제 세종대 로그인 페이지를 두드리지 못하게 막는다.

    제품에서는 가입 시 세종대 확인이 기본으로 켜져 있다. 여기서 끄지 않으면 가입을
    부르는 모든 테스트가 조용히 남의 학교 서버에 로그인을 시도한다 — 느린 것보다
    무례한 게 문제다. 확인을 보려는 테스트는 QNA_SEJONG_AUTH=1로 켜고 _call_auth를
    갈아끼운다(accounts/tests/test_signup_sejong.py).
    """
    from accounts.services import sejong_member

    monkeypatch.setenv("QNA_SEJONG_AUTH", "0")

    def _refuse(student_id, password):
        raise AssertionError("테스트가 실제 세종대 사이트를 부르려 했다")

    monkeypatch.setattr(sejong_member, "_call_auth", _refuse)


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch):
    """개발자 .env의 GEMINI_API_KEY가 테스트로 새어들지 않게 한다.

    키가 필요한 테스트는 본문에서 setenv로 덮어쓴다 — autouse가 먼저 돌므로 안전.

    인터넷 검색 폴백도 함께 끈다. 제품에서는 기본으로 켜져 있어서, 여기서 끄지
    않으면 자료 근거가 없는 수십 개 테스트가 조용히 실제 검색 API를 부른다.
    검색을 보려는 테스트는 QNA_WEB_SEARCH=1로 켜고 _call_web을 갈아끼운다.
    """
    from qna.services import websearch

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("QNA_WEB_SEARCH", "0")
    # 검색 그라운딩이 막혔다는 기억은 프로세스에 남는다(10분). 테스트가 서로에게
    # 그 상태를 흘리면 "검색을 시도했는가"를 재는 테스트가 순서에 따라 뒤집힌다.
    websearch.clear_grounding_cooldown()
