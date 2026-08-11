"""로컬의 지난 학기 문답을 Railway로 옮긴다 — 계보(course_code+dept)를 맞춘다.

로컬 데모는 SMOKE 코드 강좌에 붙어 있어서 실제 시간표의 009954/컴퓨터공학과와
계보가 안 맞는다. 같은 계보의 2025-2학기 강좌를 만들고 그 아래에 문답을 넣는다.

⚠️ 사용자 생성만 원시 SQL로 한다. 다른 세션이 accounts/models.py에 미커밋으로
`major` 등을 추가해 뒀는데 배포 DB에는 그 컬럼이 없다. ORM으로 User를 만지면
없는 컬럼을 조회해서 죽는다. Question은 author_id로 걸어 User 조회를 피한다.

DATABASE_URL 환경변수로 대상을 정한다. 여러 번 돌려도 안전하다.
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import connection, transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from classes.models import ClassOffering  # noqa: E402
from qna.models import Answer, Question  # noqa: E402

COURSE_CODE = "009954"
DEPT = "컴퓨터공학과"
SENIOR_ID = "20250001"
SENIOR_NAME = "지난학기 수강생"
WEEK = 5

# 로컬 offering 2531에서 읽어온 실제 문답 (5주차, 우선순위 큐 자료)
QA = [
    ("선택 정렬이 왜 O(n^2)인가요?",
     "removeMin을 n회 하면서 매번 최소 키를 찾느라 n+(n-1)+...+1에 비례하는 시간이 들기 때문입니다."),
    ("무순리스트랑 순서리스트 중 뭘 써야 하나요?",
     "삽입이 잦으면 무순리스트(insertItem O(1)), 최소 키를 자주 꺼내면 순서리스트(removeMin O(1))가 유리합니다."),
    ("제자리 정렬이 무슨 뜻인가요?",
     "정렬 대상 말고 추가로 상수 메모리만 쓰는 경우를 제자리에서 수행한다고 합니다."),
    ("삽입 정렬은 언제 유리한가요?",
     "초기 리스트가 거의 정렬돼 있으면 내부 반복문이 O(1)이라 전체가 O(n)에 가까워집니다."),
    ("시험에 의사코드를 직접 쓰라고 나오나요?",
     "강의자료의 inPlaceSelectionSort/inPlaceInsertionSort 흐름을 이해하면 대비가 됩니다."),
    ("swapElements가 비싸면 어느 쪽이 낫나요?",
     "선택 정렬이 낫습니다. 패스마다 교환이 O(1)인 반면 삽입 정렬은 최악에 O(n)입니다."),
]


def senior_user_id():
    """학번으로 찾고 없으면 만든다. 원시 SQL — 이유는 모듈 도크스트링 참고."""
    with connection.cursor() as c:
        c.execute("select id from accounts_user where username = %s", [SENIOR_ID])
        row = c.fetchone()
        if row:
            print(f"이미 있음: 선배 계정 {SENIOR_ID} (id={row[0]})")
            return row[0]
        c.execute(
            """insert into accounts_user
               (password, last_login, is_superuser, username, first_name, last_name,
                email, is_staff, is_active, date_joined, name)
               values (%s, null, false, %s, '', '', '', false, true, %s, %s)
               returning id""",
            ["!unusable", SENIOR_ID, timezone.now(), SENIOR_NAME],
        )
        new_id = c.fetchone()[0]
        print(f"생성: 선배 계정 {SENIOR_ID} ({SENIOR_NAME}) id={new_id} — 로그인 불가 비밀번호")
        return new_id


def main():
    current = ClassOffering.objects.filter(
        year=2026, semester="2학기", course_code=COURSE_CODE, dept=DEPT, section="001"
    ).first()
    if current is None:
        raise SystemExit(f"현재 학기 강좌를 못 찾았다: {COURSE_CODE}/{DEPT}/001")
    print(f"기준 강좌 [{current.id}] {current.year}-{current.semester} {current.name} "
          f"/ {current.professor} / {current.dept} / {current.course_code}-{current.section}")

    with transaction.atomic():
        past, made = ClassOffering.objects.get_or_create(
            year=2025, semester="2학기", course_code=COURSE_CODE,
            section=current.section, dept=DEPT,
            defaults={
                "name": current.name,
                "professor": current.professor,
                "schedule": current.schedule,
                "room": current.room,
            },
        )
        print(f"{'생성' if made else '이미 있음'}: 지난 학기 강좌 [{past.id}] "
              f"{past.year}-{past.semester} {past.name} / {past.professor}")

        author_id = senior_user_id()

        created_q = 0
        for content, answer_text in QA:
            q, made = Question.objects.get_or_create(
                class_offering=past, author_id=author_id, week=WEEK, content=content,
                defaults={"archived": True, "conversation": None},
            )
            if made:
                created_q += 1
            Answer.objects.get_or_create(
                question=q,
                defaults={"content": answer_text, "source": Answer.Source.MATERIAL},
            )

        # auto_now_add라 나중에 갱신해야 지난 학기 시각이 된다
        when = timezone.datetime(2025, 10, 7, 13, 30, tzinfo=timezone.get_current_timezone())
        Question.objects.filter(class_offering=past).update(created_at=when)

    total = Question.objects.filter(class_offering=past).count()
    arch = Question.objects.filter(class_offering=past, archived=True).count()
    with_ans = Answer.objects.filter(question__class_offering=past).count()
    print(f"\n결과: 질문 {total}건 (신규 {created_q}) / archived {arch} / 답변 있는 것 {with_ans}")
    print(f"계보 키: course_code={COURSE_CODE} dept={DEPT}")
    print(f"-> [{current.id}] 수강생이 {WEEK}주차를 열면 이 문답이 뜬다")


if __name__ == "__main__":
    main()
