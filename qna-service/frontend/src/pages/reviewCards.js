/** 질문을 슬라이드 쪽별로 묶는다 — 복습 화면이 각 쪽 옆에 세울 카드.
 *
 * 쪽을 정하는 규칙이 출처마다 다르고, 그 차이가 이 화면의 정확성 전부다.
 *
 *   내 질문   anchor.page가 있으면 그것 — 내가 직접 가리킨 자리라 가장 정확하다.
 *             없으면 evidence.page. 내 자료와 내 답변이라 번호를 믿어도 된다.
 *   선배 질문 evidence.page만. 서버가 **인용문을 내 자료에서 되찾아** 내 쪽
 *             번호로 바꿔 내려준 값이다(ArchivedQuestionSerializer). 못 찾으면
 *             evidence가 통째로 null로 오는데, 그런 질문을 **어느 쪽에도 붙이지
 *             않는다** — 쪽 번호로 물러나면 다른 PDF의 번호를 내 슬라이드에
 *             붙이게 된다. 붙이지 않을 뿐 버리지는 않는다(unplacedSeniors).
 */

/** 한 쪽에 세울 카드 수의 상한.
 *
 * 실측(아카이브 25건)에서 가장 몰린 쪽이 5건이었다. 다 세우면 카드 더미가
 * 슬라이드보다 길어져 다음 쪽 줄을 침범한다. 넘치는 것은 개수로만 알린다.
 */
export const MAX_CARDS_PER_PAGE = 3;

function pageOf(question) {
  if (question.anchor?.page) return question.anchor.page;
  return question.evidence?.page ?? null;
}

/** 이 주차 슬라이드 위의 질문인가.
 *
 * 크로스위크 근거(3주차를 보다 5주차 자료에서 답을 찾은 경우)가 있어서, 질문의
 * 주차가 아니라 **근거의 주차**를 봐야 한다. 근거 주차가 다르면 그 질문은 지금
 * 펼쳐 놓은 자료의 쪽이 아니라 다른 자료의 쪽을 가리킨다.
 */
function belongsToWeek(question, week) {
  const at = question.anchor?.week ?? question.evidence?.week;
  return at === undefined || at === null || at === week;
}

/** { byPage: {쪽: {cards, hidden}}, unplaced: [...], unplacedSeniors: [...] }
 *
 * unplaced는 자리를 못 찾은 **내** 질문이다. 버리면 물어본 적 있는 질문이 복습
 * 화면에서 사라져, 학생은 자기가 안 물어봤다고 믿는다.
 *
 * unplacedSeniors는 자리를 못 찾은 **선배** 질문이다. 이것도 버리지 않는다.
 * 막아야 하는 것은 "다른 PDF의 쪽 번호를 내 슬라이드에 붙이는 일"이고, 쪽 없이
 * 목록으로 두는 것은 그 실패가 아니다 — 아무 쪽도 주장하지 않기 때문이다.
 * 다만 **어느 쪽인지 모른다는 사실이 화면에 적혀야** 한다. 부르는 쪽이 그걸
 * 책임진다.
 *
 * 수업 화면도 이 목록을 쓴다. 처음에는 복습 화면만 쓰게 두었는데, 실제 데이터에서
 * 지난 학기 답변 대부분이 인용문 없이 쌓여 있어서 수업 화면의 선배 기록이 통째로
 * 비었다. 폐기한 주차 토글로 돌아가는 것은 아니다 — 그 토글은 화면의 자리를
 * 상시로 차지했고, 여기서는 개수 하나로 접혀 있으며 지금 쪽에 붙는 것이 먼저
 * 나온다(ClassQnaPage).
 */
export function groupQuestionsByPage({ mine = [], seniors = [], week }) {
  const byPage = {};
  const unplaced = [];
  const unplacedSeniors = [];

  const push = (page, card) => {
    if (!byPage[page]) byPage[page] = { cards: [], hidden: 0 };
    byPage[page].cards.push(card);
  };

  for (const question of mine) {
    if (!belongsToWeek(question, week)) continue;
    const page = pageOf(question);
    if (page) push(page, { ...question, kind: "mine" });
    else unplaced.push({ ...question, kind: "mine" });
  }

  for (const question of seniors) {
    // 선배 질문에는 anchor를 쓰지 않는다 — 있어도 그것은 선배 자료의 좌표다.
    const page = question.evidence?.page ?? null;
    if (page && belongsToWeek(question, week)) {
      push(page, { ...question, kind: "senior" });
    } else {
      unplacedSeniors.push({ ...question, kind: "senior" });
    }
  }

  // 내 질문이 먼저다. 복습하러 온 사람이 먼저 볼 것은 자기가 막혔던 자리다.
  for (const page of Object.keys(byPage)) {
    const all = byPage[page].cards;
    all.sort((a, b) => (a.kind === b.kind ? 0 : a.kind === "mine" ? -1 : 1));
    byPage[page] = {
      cards: all.slice(0, MAX_CARDS_PER_PAGE),
      hidden: Math.max(0, all.length - MAX_CARDS_PER_PAGE),
      total: all.length,
    };
  }

  return { byPage, unplaced, unplacedSeniors };
}
