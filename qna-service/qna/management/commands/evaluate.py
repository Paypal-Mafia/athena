"""답변 품질을 문항 세트로 재고 결과를 파일로 남긴다.

    python manage.py evaluate --set qna/eval/algorithms-week5-6.json \
        --class-id 3 --owner 20211234 --label baseline

**왜 generate_answer를 쓰지 않는가.** 그 함수는 모델이 없는 페이지를 가리키면
조용히 지운다(사용자에게 보여줄 값으로는 옳다). 평가기가 그 값을 채점하면
'페이지를 지어낸 사건'이 '근거 없음'으로 위장된다. 여기서는 모델이 낸 날것을
그대로 채점한다.

**결과를 파일로 남기는 이유.** 이 숫자들의 쓸모는 절대값이 아니라 before/after
차이에 있다. 남겨두지 않으면 비교할 대상이 없다.
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from classes.models import ClassOffering
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from qna.models import ClassMaterial
from qna.services import answer as answer_service
from qna.services import lineref
from qna.services.evaluation import (JUDGE_SCHEMA, aggregate, load_suite,
                                     run_suite, with_retry)

METRICS = [
    ("grounding_rate", "근거 성립률", "ratio"),
    ("page_accuracy", "근거 정확도", "ratio"),
    ("answer_accuracy", "답변 정확도", "ratio"),
    ("completeness_rate", "충실도", "ratio"),
    ("completeness_count", "충실도 잰 문항", "num"),
    ("refusal_accuracy", "거절 정확도", "ratio"),
    ("latency_p50", "지연 p50", "ms"),
    ("latency_p95", "지연 p95", "ms"),
    ("prompt_tokens_avg", "프롬프트 토큰(평균)", "num"),
    ("cache_hit_ratio", "캐시 hit ratio", "ratio"),
]


def _format(value, unit):
    if value is None:
        return "—"          # 잰 적이 없다. 0과 구별한다.
    if unit == "ratio":
        return f"{value * 100:.1f}%"
    if unit == "ms":
        return f"{value:,}ms"
    return f"{value:,.0f}"


class Command(BaseCommand):
    help = "문항 세트로 답변 품질을 재고 결과를 JSON으로 남긴다"

    def add_arguments(self, parser):
        parser.add_argument("--set", required=True, help="문항 세트 JSON 경로")
        parser.add_argument("--class-id", type=int, required=True, dest="class_id")
        parser.add_argument("--owner", required=True, help="자료를 올린 사용자의 학번")
        parser.add_argument("--out", help="결과 JSON 경로 (없으면 eval-results/ 아래 자동)")
        parser.add_argument("--label", default="", help="무엇을 잰 것인지 (예: baseline)")
        parser.add_argument("--kind", action="append",
                            help="이 유형만 돌린다. 여러 번 줄 수 있다 (예: --kind visual)")
        parser.add_argument("--model", help="모델을 갈아끼워 잰다 (계획 D)")
        parser.add_argument("--fast-model", dest="fast_model",
                            help="이 모델로 먼저 답하고, 근거가 성립하지 않을 때만 "
                                 "--model로 되묻는다 (캐스케이드)")
        parser.add_argument("--with-pdf", action="store_true", dest="with_pdf",
                            help="자료 원본 PDF를 함께 보낸다 (계획 C — 멀티모달)")
        parser.add_argument("--cite", choices=["quote", "lines"], default="quote",
                            help="근거를 받는 방식. quote=글자 복사(지금까지), "
                                 "lines=줄 번호 고르기(select-then-generate)")
        parser.add_argument("--judge", action="store_true",
                            help="LLM 심판으로 충실도를 함께 잰다. 문항당 호출이 "
                                 "하나 늘어 무료 티어 할당량에 두 배로 빨리 걸린다. "
                                 "심판 모델은 QNA_JUDGE_MODEL로 바꾼다")
        parser.add_argument("--retries", type=int, default=4,
                            help="할당량 초과 시 재시도 횟수 (무료 티어는 분당 15회)")

    def handle(self, *args, **options):
        suite = load_suite(options["set"])
        cases = suite["cases"]
        if options.get("kind"):
            wanted = set(options["kind"])
            cases = [case for case in cases if case["kind"] in wanted]
        if not cases:
            raise CommandError("돌릴 문항이 없습니다.")

        cite = options.get("cite") or "quote"
        if cite == "lines" and options.get("with_pdf"):
            # 번호는 텍스트 줄에 붙는다. 이미지를 함께 보내면 모델이 이미지에서 읽고
            # 아무 번호나 댈 수 있고, 그러면 무엇을 근거로 골랐는지 알 수 없게 된다.
            raise CommandError("줄 고르기 인용(--cite lines)은 --with-pdf와 "
                               "함께 쓸 수 없습니다.")
        if cite == "lines" and options.get("fast_model"):
            # 캐스케이드의 되묻기 조건이 '인용을 원문에서 못 찾음'인데, 이 방식에서는
            # 그 일이 거의 일어나지 않는다. 조용히 무시하면 결과 파일에 두 모델이
            # 적히고 실제로는 하나만 부른 꼴이 된다 — 기록이 거짓이 되면 안 된다.
            raise CommandError("줄 고르기 인용(--cite lines)은 캐스케이드"
                               "(--fast-model)와 함께 쓸 수 없습니다.")

        try:
            offering = ClassOffering.objects.get(id=options["class_id"])
        except ClassOffering.DoesNotExist:
            raise CommandError(f"개설강좌 {options['class_id']}를 찾을 수 없습니다.")
        try:
            owner = get_user_model().objects.get(username=options["owner"])
        except get_user_model().DoesNotExist:
            raise CommandError(f"사용자 {options['owner']}를 찾을 수 없습니다.")

        # 자료는 먼저 전부 확인한다. 반쯤 돌다 멈추면 API 비용만 쓰고 결과는 못 쓴다.
        # materials는 채점(근거 성립) 기준, prompt_pages는 모델에게 보내는 판.
        # 서비스와 같은 갈래여야 평가가 실제 동작을 재는 것이 된다.
        materials, prompt_pages, pdfs = {}, {}, {}
        for week in sorted({case["week"] for case in cases}):
            material = ClassMaterial.material_for(owner, offering, week)
            if not material:
                raise CommandError(
                    f"{owner.username}이(가) 올린 {week}주차 자료가 없습니다. "
                    f"먼저 업로드하세요.")
            materials[week] = material.page_map()
            prompt_pages[week] = material.layout_map()
            if options.get("with_pdf"):
                if not material.original_pdf:
                    raise CommandError(f"{week}주차 자료에 PDF 원본이 없습니다.")
                pdfs[week] = bytes(material.original_pdf)

        model = options.get("model") or answer_service.DEFAULT_MODEL
        chain = [options["fast_model"], model] if options.get("fast_model") else [model]
        # 자료 확인과 같은 원칙 — 반쯤 돌다 멈추면 시간과 할당량만 쓰고 결과는 못 쓴다.
        for candidate in chain:
            try:
                answer_service.check_credentials(candidate)
            except RuntimeError as exc:
                raise CommandError(str(exc))

        mode = "자료 원본 동봉" if options.get("with_pdf") else "텍스트만"
        how = "줄 고르기" if cite == "lines" else "글자 복사"
        judged = " · 심판 켬" if options.get("judge") else ""
        self.stdout.write(f"{suite['name']} · {len(cases)}문항 · {' → '.join(chain)} "
                          f"· {mode} · 인용 {how}{judged}\n")

        def ask(week, question, history):
            contents = answer_service.build_contents(
                offering, question, week, prompt_pages[week], history, pdf=pdfs.get(week))
            spent = {"latency_ms": 0, "prompt_tokens": 0,
                     "cached_tokens": 0, "output_tokens": 0}

            def attempt(candidate):
                started = time.perf_counter()
                raw, usage = answer_service.call_contents_raw(contents, model=candidate)
                # 되묻기까지 포함한 값이라야 사용자가 실제로 겪는 지연·비용이 된다.
                spent["latency_ms"] += int((time.perf_counter() - started) * 1000)
                for key, value in usage.items():
                    spent[key] += value
                data = json.loads(raw)
                return {"content": str(data.get("answer") or ""),
                        "evidence_page": data.get("evidence_page") or 0,
                        "evidence_quote": str(data.get("evidence_quote") or "")}

            draft, used = answer_service.cascade(chain, attempt, materials[week])
            draft = draft or {"content": "", "evidence_page": 0, "evidence_quote": ""}
            return {"answer": draft["content"],
                    "evidence_page": draft["evidence_page"],
                    "evidence_quote": draft["evidence_quote"],
                    "models_used": used, **spent}

        def ask_lines(week, question, history):
            """줄 번호로 근거를 고르게 하고, 고른 구간을 우리가 잘라낸다.

            **번호는 화면에 칠할 판(plain)에 붙인다.** 표 구조를 살린 판(layout)에
            붙이면 잘라낸 구간이 칠할 판에 없어서 하이라이트를 못 한다 — 두 벌 중
            하나를 골라야 하고, 이 방식은 칠할 판을 고른다. 표를 잃는 대가가
            답변 정확도로 드러날 것이고, 그것이 이 실험에서 재려는 값이다.
            """
            prompt = lineref.build_prompt(offering, question, week,
                                          materials[week], history)
            started = time.perf_counter()
            raw, usage = lineref.call(prompt, model=model)
            latency = int((time.perf_counter() - started) * 1000)
            outcome = lineref.interpret(raw, materials[week])
            return {**outcome, "latency_ms": latency, "models_used": [model], **usage}

        # 심판은 answer 스키마가 아니라 자기 스키마로 답해야 한다. 자료 확인·자격
        # 확인과 같은 원칙으로 시작 전에 키를 본다 — 30문항을 다 태우고 나서
        # "키가 없습니다"를 보는 건 낭비다.
        judge = None
        if options.get("judge"):
            judge_model = os.environ.get("QNA_JUDGE_MODEL") or answer_service.DEFAULT_MODEL
            try:
                answer_service.check_credentials(judge_model)
            except RuntimeError as exc:
                raise CommandError(f"심판 모델({judge_model})을 부를 수 없습니다: {exc}")

            def judge(prompt):
                raw, _usage = answer_service.call_model_raw(
                    prompt, model=judge_model, schema=JUDGE_SCHEMA)
                return raw

            # ask와 같은 이유로 감싼다 — 오히려 심판이 문항당 호출을 하나씩 더
            # 보태 할당량에 먼저 걸리는 쪽인데, 감싸지 않으면 유일하게 429를
            # 기다리지 않는 호출자가 되어 충실도가 조용히 일부 문항으로만 계산된다.
            judge = with_retry(judge, retries=options["retries"])

        chosen = ask_lines if cite == "lines" else ask
        scores = run_suite(cases, materials,
                           with_retry(chosen, retries=options["retries"]),
                           judge=judge)
        summary = aggregate(scores)

        result = {
            "suite": suite["name"],
            "label": options.get("label") or "",
            "model": model,
            "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "class_offering": f"{offering.year}-{offering.semester} {offering.name}",
            "summary": summary,
            "scores": scores,
        }

        out = Path(options["out"]) if options.get("out") else Path("eval-results") / (
            f"{suite['name']}-{options.get('label') or 'run'}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

        self._report(summary, scores)
        self.stdout.write(self.style.SUCCESS(f"\n결과: {out}"))

    def _report(self, summary, scores):
        kinds = list(summary["by_kind"])
        head = f"\n{'지표':<20}{'전체':>10}" + "".join(f"{k:>10}" for k in kinds)
        self.stdout.write(head)
        self.stdout.write("-" * (30 + 10 * len(kinds)))

        for key, title, unit in METRICS:
            row = f"{title:<20}{_format(summary[key], unit):>10}"
            row += "".join(f"{_format(summary['by_kind'][k][key], unit):>10}" for k in kinds)
            self.stdout.write(row)
        counts = f"{'문항 수':<20}{summary['count']:>10}"
        counts += "".join(f"{summary['by_kind'][k]['count']:>10}" for k in kinds)
        self.stdout.write(counts)

        # 실패 사례를 안 보이면 숫자만 남고 왜 틀렸는지는 영영 모른다.
        failures = [s for s in scores
                    if s.get("error") or s["grounded"] is False
                    or s["page_correct"] is False or s["refused_correctly"] is False
                    or s.get("answer_correct") is False
                    or (s.get("completeness") is not None and s["completeness"] < 0.5)]
        if failures:
            self.stdout.write(self.style.WARNING(f"\n실패 {len(failures)}건"))
            for score in failures:
                why = (f"오류 {str(score['error'])[:80]}" if score.get("error") else
                       " · ".join(filter(None, [
                           "근거 성립 실패" if score["grounded"] is False else "",
                           f"페이지 오답(p.{score['evidence_page']})"
                           if score["page_correct"] is False else "",
                           "답변 오답" if score.get("answer_correct") is False else "",
                           "거절 실패" if score["refused_correctly"] is False else "",
                           f"충실도 {score['completeness'] * 100:.0f}%"
                           if (score.get("completeness") is not None
                               and score["completeness"] < 0.5) else "",
                       ])))
                self.stdout.write(f"  [{score['id']}] {why}")
                if (score.get("answer_correct") is False
                        or (score.get("completeness") is not None
                            and score["completeness"] < 0.5)):
                    self.stdout.write(f"      답: {score['answer'][:90]}")
                elif score.get("evidence_quote"):
                    self.stdout.write(f"      인용: {score['evidence_quote'][:70]}")
