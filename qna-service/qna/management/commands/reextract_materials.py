"""보관된 PDF 원본에서 페이지 텍스트를 다시 뽑는다.

추출기를 고치면(Symbol 폰트 복구, layout 모드) 이미 올라온 자료는 옛 텍스트를
그대로 들고 있다. 사용자에게 다시 올리라고 할 수는 없으므로 원본에서 다시 뽑는다.
`ClassMaterial.original_pdf`에 원본을 남겨둔 판단이 여기서 값을 한다.

원본이 없는 옛 행은 건너뛴다 — 텍스트만 있는 행을 지우면 그 자료로 만든 문답의
근거 하이라이트가 통째로 죽는다.
"""
import io

from django.core.management.base import BaseCommand
from django.db import transaction

from qna.models import ClassMaterial
from qna.services.material import MaterialError, extract_pages


class Command(BaseCommand):
    help = "보관된 PDF 원본에서 페이지 텍스트를 다시 추출한다"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="바뀌는 양만 보고 저장하지 않는다")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        changed = skipped = failed = 0

        for material in ClassMaterial.objects.select_related("owner", "class_offering"):
            label = (f"[{material.week}주차] {material.filename} "
                     f"({material.owner.username})")
            if not material.original_pdf:
                self.stdout.write(f"  건너뜀 — 원본 없음: {label}")
                skipped += 1
                continue

            try:
                raw = bytes(material.original_pdf)
                pages = extract_pages(io.BytesIO(raw))
                layout_pages = extract_pages(io.BytesIO(raw), mode="layout")
            except MaterialError as exc:
                self.stdout.write(self.style.ERROR(f"  실패: {label} — {exc}"))
                failed += 1
                continue

            before = sum(len(text) for text in material.pages.values())
            after = sum(len(text) for text in pages.values())
            layout_size = sum(len(text) for text in layout_pages.values())
            self.stdout.write(
                f"  {label}: 기준 {before:,}자 → {after:,}자 · 열배치 {layout_size:,}자")

            if not dry_run:
                with transaction.atomic():
                    material.pages = {str(n): t for n, t in pages.items()}
                    material.layout_pages = {str(n): t for n, t in layout_pages.items()}
                    material.save(update_fields=["pages", "layout_pages"])
            changed += 1

        verb = "바뀔 예정" if dry_run else "갱신"
        self.stdout.write(self.style.SUCCESS(
            f"\n{changed}건 {verb} · 건너뜀 {skipped} · 실패 {failed}"))
        if not dry_run and changed:
            self.stdout.write(
                "주의: 이미 저장된 답변의 근거 인용문은 옛 텍스트 기준이라 "
                "하이라이트가 어긋날 수 있습니다.")
