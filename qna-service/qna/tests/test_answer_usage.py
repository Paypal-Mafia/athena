"""모델 응답에서 토큰 사용량을 뽑는다.

평가(계획 A)는 지연과 토큰을 지표로 쓰고, 캐시 관측(계획 B)은 이 중
cached_tokens 하나로 hit ratio를 낸다. 두 계획이 같은 지점을 쓴다.

SDK가 필드를 언제든 안 채워 보낼 수 있으므로, 없으면 조용히 0으로 두고
호출부가 터지지 않게 한다 — 관측이 본 기능을 망가뜨리면 안 된다.
"""
from qna.services.answer import extract_usage


class Meta:
    def __init__(self, **fields):
        for name, value in fields.items():
            setattr(self, name, value)


class Response:
    def __init__(self, usage_metadata=None):
        self.usage_metadata = usage_metadata


def test_토큰_수를_뽑는다():
    response = Response(Meta(prompt_token_count=6800, cached_content_token_count=6500,
                             candidates_token_count=120))
    assert extract_usage(response) == {"prompt_tokens": 6800, "cached_tokens": 6500,
                                       "output_tokens": 120}


def test_캐시_필드가_없으면_0으로_본다():
    """캐시를 안 쓰는 지금이 그 상태다. None이 아니라 0이어야 hit ratio가 계산된다."""
    response = Response(Meta(prompt_token_count=2600, candidates_token_count=90))
    assert extract_usage(response)["cached_tokens"] == 0


def test_usage_metadata가_아예_없어도_터지지_않는다():
    assert extract_usage(Response())["prompt_tokens"] == 0


def test_응답이_이상해도_터지지_않는다():
    assert extract_usage(None)["prompt_tokens"] == 0
