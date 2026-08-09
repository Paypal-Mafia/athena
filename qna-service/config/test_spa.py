import pytest


@pytest.mark.django_db
def test_unknown_route_serves_spa_index(tmp_path, settings, client):
    """빌드된 index.html이 있으면 프론트 라우트가 그것을 받는다 (SPA 폴백)."""
    (tmp_path / "index.html").write_text("<div id='root'></div>", encoding="utf-8")
    templates = [dict(settings.TEMPLATES[0], DIRS=[tmp_path])]
    settings.TEMPLATES = templates

    response = client.get("/class/7")

    assert response.status_code == 200
    assert b"root" in response.content


@pytest.mark.django_db
def test_api_routes_are_not_swallowed_by_spa(client):
    """/api/ 는 폴백이 아니라 DRF가 받는다 — 미로그인 403이 그 증거다."""
    response = client.get("/api/classes/mine")

    assert response.status_code in (401, 403)
