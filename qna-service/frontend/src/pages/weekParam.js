/** 주차를 주소에 담는다.
 *
 * 수업 모드와 복습 모드는 같은 수업의 같은 주차를 보다가 서로 건너간다. 주차를
 * 각 화면의 state로만 들고 있으면 건너갈 때마다 1주차로 떨어지고, 학생은 5주차를
 * 보다 넘어와 다시 5주차를 고른다.
 *
 * state가 아니라 **주소**에 담는 이유: 새로고침해도 남고, 링크를 눌러 온 사람도
 * 같은 자리를 보고, 뒤로 가기가 주차 이동으로도 동작한다. react-router의
 * location.state는 새로고침에서 사라져 이 셋 중 어느 것도 못 준다.
 */
export const MIN_WEEK = 1;
export const MAX_WEEK = 16;

/** 주소의 ?week=N을 읽는다. 없거나 말이 안 되면 null — 부르는 쪽이 기본값을 정한다.
 *
 * 학기 API가 주는 "지금 주차"를 기본값으로 쓰는데, 주소에 값이 있으면 그것이
 * 이긴다. 사람이 고른 것이 서버가 짐작한 것보다 우선이다.
 */
export function weekFromSearch(search) {
  const raw = new URLSearchParams(search).get("week");
  if (!raw) return null;
  const week = Number(raw);
  if (!Number.isInteger(week) || week < MIN_WEEK || week > MAX_WEEK) return null;
  return week;
}

/** 이 주차를 들고 저 화면으로 건너가는 주소. */
export function pathWithWeek(path, week) {
  return week ? `${path}?week=${week}` : path;
}
