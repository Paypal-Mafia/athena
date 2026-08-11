/** 근거 우선 모드 — 답을 먼저 주지 않고, 자료의 그 자리를 먼저 가리킨다.
 *
 * 왜 이런 모드가 있나: LLM 튜터 연구는 답을 바로 주는 것(answer leakage)을 감점으로
 * 잰다. 답을 받아 적으면 배우지 못하기 때문이다. 보통은 그래서 "답을 감추고 힌트를
 * 생성하라"고 하는데, 우리는 힌트를 **지어낼 필요가 없다** — 근거 페이지와 인용문이
 * 이미 있고, 그것이 원문에 실제로 있다는 것까지 검증돼 있다.
 *
 * 기본값은 꺼짐이다. 이 서비스의 전제가 "수업 중 몇 초 안에 답 받고 복귀"이므로
 * 즉답이 기본이어야 한다. 켜지 않으면 화면이 조금도 안 바뀐다.
 *
 * 펼침 비율을 세는 이유: 이 모드가 학습에 좋다는 주장을 하려면 잴 것이 있어야 한다.
 * "근거만 보고 넘어간 비율"이 우리가 실사용에서 잴 수 있는 유일한 신호다.
 */

const MODE_KEY = "qna.evidenceFirst";
const SHOWN_KEY = "qna.evidenceFirst.shown";
const REVEALED_KEY = "qna.evidenceFirst.revealed";

function readIds(key) {
  // 저장소에는 사람이 손댄 값도, 옛 형식도 들어 있을 수 있다. 못 읽으면 빈 것으로 본다 —
  // 설정 하나 때문에 화면이 통째로 죽는 것이 더 나쁘다.
  try {
    const parsed = JSON.parse(localStorage.getItem(key));
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function addId(key, id) {
  const ids = readIds(key);
  if (ids.includes(id)) return;
  localStorage.setItem(key, JSON.stringify([...ids, id]));
}

export function isEvidenceFirst() {
  return localStorage.getItem(MODE_KEY) === "true";
}

export function setEvidenceFirst(on) {
  localStorage.setItem(MODE_KEY, on ? "true" : "false");
}

/** 이 문답을 근거만으로 보여줬다. 같은 턴이 다시 그려져도 한 번만 센다. */
export function noteShown(id) {
  addId(SHOWN_KEY, id);
}

/** 이 문답의 답을 학생이 펼쳤다. */
export function noteRevealed(id) {
  addId(REVEALED_KEY, id);
}

/** {shown, revealed, rate}. 보여준 적이 없으면 rate는 null이다.
 *
 * 0.0이 아니라 null인 이유: 0.0은 "아무도 안 펼쳤다"로 읽히는데, 그건 잰 적이
 * 없는 것과 다르다. 평가 지표에서 분모가 0일 때 null을 내는 규율과 같은 선이다.
 */
export function revealStats() {
  const shown = readIds(SHOWN_KEY).length;
  const revealed = readIds(REVEALED_KEY).length;
  return { shown, revealed, rate: shown ? revealed / shown : null };
}
