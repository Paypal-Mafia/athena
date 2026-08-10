/** 파일명에서 몇 주차 자료인지 읽는다.
 *
 * 업로드는 주차를 키로 갈아끼우므로(같은 주차에 다시 올리면 덮어쓴다), 잘못
 * 짚으면 남의 주차 자료를 날린다. 그래서 **표식이 있을 때만** 값을 낸다 —
 * 주차/강의/week/lecture/chapter/ch 뒤에 오는 숫자. 범위(1~16) 밖이면 버린다.
 *
 * **표식 없는 숫자는 짐작하지 않는다.** 처음엔 "1~2자리 수가 딱 하나면 그걸
 * 쓰자"고 했는데, `2026-2강의시간표.pdf`가 2주차로 읽혔다. 스친 숫자 하나는
 * 확신이 아니고, 틀렸을 때 잃는 것이 자료 한 주차다.
 *
 * 못 읽으면 null. 화면은 그때 사용자가 고른 주차를 그대로 쓴다.
 */
const MIN_WEEK = 1;
const MAX_WEEK = 16;

// 앞에 오는 표식 → 뒤의 숫자 / 뒤에 오는 표식 → 앞의 숫자
const MARKED = [
  /(\d{1,2})\s*주차/,                                // 5주차, 05 주차
  /주차\s*[-_]?\s*(\d{1,2})/,                        // 주차03
  /강의\s*[-_]?\s*(\d{1,2})/,                        // 강의05
  /(?:week|wk)\s*[-_]?\s*(\d{1,2})/i,                // week07, wk_7
  /(?:lecture|lec|chapter|ch)\s*[-_]?\s*(\d{1,2})/i, // Lecture 09, ch04
];

function inRange(value) {
  const week = Number(value);
  return week >= MIN_WEEK && week <= MAX_WEEK ? week : null;
}

export function weekFromFilename(name) {
  // 확장자를 떼지 않으면 "정리.pdf2"의 2를 주차로 읽는다.
  const base = String(name ?? "").replace(/\.[^.\s]+$/, "");
  if (!base) return null;

  for (const pattern of MARKED) {
    const found = base.match(pattern);
    if (found) {
      const week = inRange(found[1]);
      if (week) return week;
    }
  }
  return null;
}
