"""한 PDF에서 두 가지 텍스트를 뽑는다 — 목적이 정반대이기 때문이다.

    plain   읽기 순서대로 이어 붙인다.  근거 하이라이트와 화면이 쓴다.
    layout  열 배치를 공백으로 살린다.  모델에게 보내는 프롬프트가 쓴다.

**실측으로 갈렸다.** layout만 쓰자 성능 요약 표가 표로 남아 visual 답변 정확도가
75%→100%로 올랐다. 그런데 다단 슬라이드에서 왼쪽·오른쪽 단이 같은 줄에 섞이며
문장이 끊겨 **근거 성립률이 100%→68%로 무너졌다** — 실패 8건 중 6건이 plain
추출본에서는 그대로 찾아졌다. 반대로 plain만 쓰면 표를 잃는다.

둘 다 필요하다는 것이 결론이다. 이 파일은 그 갈래가 실수로 합쳐지지 않게 막는다.
"""
import io

import pytest

from qna.models import ClassMaterial
from qna.services.material import EXTRACTORS, extract_pages


class TestExtractionModes:
    def test_두_가지_모드를_고를_수_있다(self):
        assert set(EXTRACTORS) == {"plain", "layout"}

    def test_기본은_plain이다(self, make_pdf):
        """기존 호출부가 말없이 layout으로 바뀌면 하이라이트가 깨진다."""
        pdf = make_pdf(["first page", "second page"])
        assert extract_pages(io.BytesIO(pdf)) == extract_pages(io.BytesIO(pdf),
                                                               mode="plain")

    def test_layout_모드도_같은_페이지_수를_낸다(self, make_pdf):
        pdf = make_pdf(["one", "two", "three"])
        assert set(extract_pages(io.BytesIO(pdf), mode="layout")) == {1, 2, 3}


@pytest.mark.django_db
class TestMaterialViews:
    def test_프롬프트용과_하이라이트용이_따로_나온다(self, user, offering):
        material = ClassMaterial.objects.create(
            owner=user, class_offering=offering, week=5, filename="w5.pdf",
            pages={"1": "연결 O(1) O(log n) 순차 O(1) O(1)"},
            layout_pages={"1": "연결   O(1)   O(log n)\n순차   O(1)   O(1)"},
        )

        assert "\n" not in material.page_map()[1]
        assert "\n" in material.layout_map()[1]

    def test_열배치_판이_없는_옛_자료는_기준_텍스트로_물러난다(self, user, offering):
        """이 필드가 생기기 전에 올라온 자료가 답을 못 받으면 안 된다."""
        material = ClassMaterial.objects.create(
            owner=user, class_offering=offering, week=5, filename="old.pdf",
            pages={"1": "옛 방식으로 뽑힌 텍스트"},
        )

        assert material.layout_map() == material.page_map()
