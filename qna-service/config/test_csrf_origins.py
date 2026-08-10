"""개발 서버(Vite)에서 오는 요청의 CSRF Origin 검사.

README의 로컬 실행법은 Vite(:5173)가 /api를 :8000으로 프록시하는 구조다. 프록시는
Origin 헤더를 그대로 넘기므로 Django의 Origin 검사가 걸린다. 로그인은 세션이 아직
없어 CSRF 검사를 타지 않고 통과하지만, 로그인 뒤의 모든 POST(질문 작성, 자료
업로드)가 403이 된다 — 실제로 브라우저로 돌려보고 잡은 문제다.
"""
from config.settings_helpers import trusted_csrf_origins


def test_env_origins_are_kept():
    assert trusted_csrf_origins("https://qna.up.railway.app", debug=False) == [
        "https://qna.up.railway.app"
    ]


def test_blank_env_yields_nothing_in_production():
    assert trusted_csrf_origins("", debug=False) == []


def test_dev_server_origin_is_trusted_while_debugging():
    origins = trusted_csrf_origins("", debug=True)

    assert "http://localhost:5173" in origins
    assert "http://127.0.0.1:5173" in origins


def test_production_never_trusts_the_dev_server():
    """DEBUG를 끈 배포에 개발 오리진이 새어들면 안 된다."""
    origins = trusted_csrf_origins("https://qna.up.railway.app", debug=False)

    assert not any("5173" in origin for origin in origins)


def test_env_origins_survive_alongside_dev_origins():
    origins = trusted_csrf_origins("https://preview.example.com", debug=True)

    assert "https://preview.example.com" in origins
    assert "http://localhost:5173" in origins


def test_no_duplicates_when_env_already_lists_the_dev_origin():
    origins = trusted_csrf_origins("http://localhost:5173", debug=True)

    assert origins.count("http://localhost:5173") == 1


def test_whitespace_around_commas_is_tolerated():
    """.env를 손으로 고치다 공백이 섞이면 Django가 조용히 오리진을 놓친다."""
    assert trusted_csrf_origins("https://a.example.com, https://b.example.com",
                                debug=False) == [
        "https://a.example.com", "https://b.example.com"
    ]
