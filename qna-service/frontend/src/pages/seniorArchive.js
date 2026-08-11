/** 같은 과목 지난 학기 문답을 가져온다.
 *
 * 두 번 부르는 이유: 계보는 학수번호+학과로 이어지고 지난 학기는 **다른
 * ClassOffering**이라, 먼저 related-offerings로 어느 개설분이 있는지 알아낸 뒤
 * 그 각각에 related-questions를 물어야 한다.
 *
 * 답변에 실려 오는 evidence는 **내 자료 기준으로 되찾은** 쪽·구간이다(서버의
 * ArchivedQuestionSerializer). 못 찾았으면 null이고, 그런 질문은 화면에서
 * 자리를 갖지 못한다 — 여기서 걸러내지 않고 그대로 넘긴다. 무엇을 버릴지는
 * 묶는 쪽(reviewCards)이 한곳에서 정한다.
 *
 * 한 학기가 실패해도 나머지는 보여준다. 5년 치 중 한 학기가 500을 냈다고
 * 선배 기록 전체가 사라지면, 학생은 선배가 아무 질문도 안 했다고 읽는다.
 */
export async function fetchSeniorQuestions(api, classId, week) {
  const offerings = await api("GET", `/classes/${classId}/related-offerings`)
    .catch(() => []);
  if (!offerings?.length) return [];

  const perOffering = await Promise.all(offerings.map((offering) =>
    api("GET", `/classes/${offering.id}/related-questions?week=${week}`)
      .then((page) => (page?.results ?? []).map((question) => ({
        ...question,
        // 어느 학기 선배인지가 카드에 적혀야 "내 것이 아니다"가 읽힌다.
        semester: `${offering.year}-${offering.semester}`,
      })))
      .catch(() => [])));

  return perOffering.flat();
}
