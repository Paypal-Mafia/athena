"""캐시가 실제로 걸리는지 잰다 — 계획 B의 미완성 조각.

    python manage.py cache_probe --class-id 2532 --owner 90000003 --week 5
    python manage.py cache_probe --class-id 2532 --owner 90000003 --week 5 \
        --model gpt-5.6 --cache-key auto

**왜 필요한가.** tech-plan-results.md에 `cache_report`로 계획됐지만 만들어지지
않았고, §7-1의 문턱 실험은 임시로 돌려서 **재현이 안 된다.** 5주차 0% / 6주차
65.4%를 다시 확인하거나 다른 업체에서 같은 것을 재려면 명령이 있어야 한다.

**어떻게 재는가.** 계층 1~3(전역·수업·주차+자료 전문)을 **글자까지 같게** 두고
질문만 바꿔 여러 번 부른다. 두 번째 호출부터 `cached_tokens`가 0이 아니면 캐시가
걸린 것이다. 첫 호출은 캐시를 **만드는** 호출이라 hit ratio 분모에서 뺀다 —
넣으면 비율이 절반으로 깎여 "안 걸린다"로 잘못 읽힌다.

이 한 번의 실행이 tech-plan-results.md의 스파이크 두 개를 답한다:
  1. 암묵 캐시가 자동으로 걸리는가
  5. 가변 부분(질문)이 뒤에 붙어도 앞부분 캐시가 유지되는가

**채점하지 않는다.** 답변 품질은 evaluate가 잰다. 여기서 나오는 건 토큰뿐이다.

**결과 파일에 프롬프트를 남기지 않는다.** 프롬프트에는 강의자료 전문이 들어 있고,
자료 원본은 올린 본인만 본다(§3-1). 관측 기록이 그 원칙을 새게 하면 안 된다.
남기는 것은 토큰 수와 글자 수뿐이다.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from classes.models import ClassOffering
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from qna.models import ClassMaterial
from qna.services import answer as answer_service


def probe_question(index):
    """질문만 매번 다르게 한다 — 앞부분이 같은데도 캐시가 유지되는지 보려면
    가변부가 실제로 변해야 한다. 같은 질문을 반복하면 프롬프트 전체가 같아져서
    '앞부분만' 캐시된 것인지 알 수 없다."""
    return f"캐시 관측용 {index}번째 요청입니다. '네'라고만 답하세요."


class Command(BaseCommand):
    help = "같은 앞부분을 질문만 바꿔 여러 번 보내고 캐시 적중을 잰다"

    def add_arguments(self, parser):
        parser.add_argument("--class-id", type=int, required=True, dest="class_id")
        parser.add_argument("--owner", required=True, help="자료를 올린 사용자의 학번")
        parser.add_argument("--week", type=int, required=True)
        parser.add_argument("--times", type=int, default=2,
                            help="호출 횟수 (기본 2 — 두 번째가 판정이다)")
        parser.add_argument("--model", help="모델을 갈아끼워 잰다")
        parser.add_argument("--cache-key", dest="cache_key",
                            help="'auto'면 class:<id>:week:<n>. OpenAI에만 있는 값이다")
        parser.add_argument("--out", help="결과 JSON 경로")

    def handle(self, *args, **options):
        times = options["times"]
        if times < 2:
            raise CommandError("한 번만 부르면 캐시가 걸렸는지 알 수 없습니다. --times 2 이상.")

        try:
            offering = ClassOffering.objects.get(id=options["class_id"])
        except ClassOffering.DoesNotExist:
            raise CommandError(f"개설강좌 {options['class_id']}를 찾을 수 없습니다.")
        try:
            owner = get_user_model().objects.get(username=options["owner"])
        except get_user_model().DoesNotExist:
            raise CommandError(f"사용자 {options['owner']}를 찾을 수 없습니다.")

        week = options["week"]
        material = ClassMaterial.material_for(owner, offering, week)
        if not material:
            raise CommandError(f"{owner.username}이(가) 올린 {week}주차 자료가 없습니다.")

        model = options.get("model") or answer_service.DEFAULT_MODEL
        # 자료 확인과 같은 원칙 — 반쯤 돌다 멈추면 시간과 할당량만 쓴다.
        try:
            answer_service.check_credentials(model)
        except RuntimeError as exc:
            raise CommandError(str(exc))

        cache_key = options.get("cache_key")
        if cache_key == "auto":
            cache_key = f"class:{offering.id}:week:{week}"

        # 서비스가 보내는 것과 같은 판(열 배치)이라야 잰 숫자가 실제 값이 된다.
        pages = material.layout_map()
        prefix = answer_service.cacheable_prefix(offering, week, pages)

        self.stdout.write(f"{offering.name} {week}주차 · {model} · {times}회"
                          + (f" · cache_key={cache_key}" if cache_key else ""))
        self.stdout.write(f"앞부분(계층 1~3) {len(prefix):,}자\n")

        calls = []
        for index in range(1, times + 1):
            contents = answer_service.build_contents(
                offering, probe_question(index), week, pages)
            started = time.perf_counter()
            try:
                _raw, usage = answer_service.call_contents_raw(
                    contents, model=model, cache_key=cache_key)
            except Exception as exc:  # noqa: BLE001 — 업체별 예외 종류가 열려 있다
                raise CommandError(f"{index}번째 호출 실패: {exc}")
            latency = int((time.perf_counter() - started) * 1000)

            prompt_tokens = usage.get("prompt_tokens") or 0
            cached = usage.get("cached_tokens") or 0
            calls.append({
                "n": index,
                "prompt_tokens": prompt_tokens,
                "cached_tokens": cached,
                "hit_ratio": (cached / prompt_tokens) if prompt_tokens else None,
                "latency_ms": latency,
            })

        # 첫 호출은 캐시를 만드는 호출이다. 분모에 넣으면 비율이 절반으로 깎인다.
        after_first = calls[1:]
        total_prompt = sum(c["prompt_tokens"] for c in after_first)
        total_cached = sum(c["cached_tokens"] for c in after_first)
        ratio = (total_cached / total_prompt) if total_prompt else None

        result = {
            "model": model,
            "week": week,
            "class_offering": f"{offering.year}-{offering.semester} {offering.name}",
            "cache_key": cache_key,
            # 프롬프트 본문은 남기지 않는다 — 강의자료 전문이 들어 있다(§3-1).
            "prefix_chars": len(prefix),
            "times": times,
            "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "calls": calls,
            "cache_hit_ratio_after_first": ratio,
        }

        out = Path(options["out"]) if options.get("out") else Path("eval-results") / (
            f"cache-probe-{model}-w{week}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

        self._report(calls, ratio)
        self.stdout.write(self.style.SUCCESS(f"\n결과: {out}"))

    def _report(self, calls, ratio):
        self.stdout.write(f"{'호출':<6}{'프롬프트':>10}{'캐시':>10}{'적중':>9}{'지연':>10}")
        self.stdout.write("-" * 45)
        for call in calls:
            hit = "못 잼" if call["hit_ratio"] is None else f"{call['hit_ratio'] * 100:.1f}%"
            self.stdout.write(f"{call['n']:<6}{call['prompt_tokens']:>10,}"
                              f"{call['cached_tokens']:>10,}{hit:>9}"
                              f"{call['latency_ms']:>9,}ms")

        # 판정을 사람이 눈으로 하게 둔다. 문턱 위인지 아래인지는 업체가 정하고,
        # 우리가 할 수 있는 말은 "걸렸다 / 안 걸렸다"까지다.
        #
        # 화면에 나가는 글자에 em-dash를 쓰지 않는다. 윈도우 콘솔 기본 코드페이지
        # (cp949)에 없어서 첫 줄에서 죽는다 — concepts 리포트가 실제로 그렇게 터졌다.
        # 가운뎃점(·)은 cp949에 있다. 테스트가 이걸 지킨다.
        verdict = ("첫 호출 뒤 캐시가 걸리지 않았다 · 문턱 아래이거나 앞부분이 갈렸다"
                   if not ratio else "첫 호출 뒤 캐시가 걸렸다")
        shown = "못 잼" if ratio is None else f"{ratio * 100:.1f}%"
        self.stdout.write(f"\n2회차 이후 적중률 {shown} · {verdict}")
