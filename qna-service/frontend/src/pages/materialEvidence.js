/** PDF 텍스트 레이어(아이템 문자열 배열) 위에서 근거 인용문의 위치를 찾는다.
 *
 * 서버의 locate_evidence(qna-service/qna/services/material.py)와 같은 문제를
 * 겪는다: pdf.js가 뽑는 텍스트는 서버가 pypdf로 뽑은 material.pages[page]와
 * 추출기가 달라 띄어쓰기와 조각(아이템) 경계가 다르게 깨진다("PQ-Sort의일종"
 * 처럼). 그래서 서버와 같은 전략을 아이템 배열 위에서 반복한다:
 * - 공백을 지우고 찾는다.
 * - 통째로 못 찾으면(모델이 떨어진 두 곳을 이어붙여 인용했을 때) 인용문을
 *   조각으로 쪼개 각각 찾는다.
 *
 * 서버판과 다른 점 하나: 여기서는 "문자열 하나"가 아니라 "아이템 여러 개에
 * 걸친 범위"를 다뤄야 한다. 그래서 찾은 (start, end)를 좌표(itemIndex,
 * charIndex)로 표현하고, 그 범위를 걸치는 아이템별 부분 구간 목록으로 펼친다.
 */

// 이보다 짧은 조각은 페이지 아무 데나 걸려서 하이라이트로 의미가 없다.
// (서버 material.py의 MIN_FRAGMENT와 값을 맞춘다.)
export const MIN_FRAGMENT = 8;

// 모델이 항목을 병합했을 때 되쪼개는 기준 — 개행, 쉼표, 가운뎃점, 슬래시, 넓은 공백.
const FRAGMENT_SPLIT = /[\n,·/]|\s{2,}/;

// 글머리 기호는 공백처럼 없는 셈 친다. 모델은 화면에 보이는 대로 불릿을 건너뛰고
// 이어 읽는데, 추출된 텍스트에는 남아 있어 매칭을 깬다.
// (서버 material.py의 _BULLETS와 값을 맞춘다.)
const BULLETS = "◼◆•▪‣▶※□○◦";

// PowerPoint가 수식 기호를 Symbol 폰트로 넣으면 PDF에는 사설영역(U+F0xx)
// 코드포인트로 남는다. 서버는 pages를 만들 때 이걸 ← ≥ 같은 기호로 되돌리지만,
// pdf.js 텍스트 레이어는 원본 코드포인트를 그대로 준다. 인용문(기호)과
// 아이템(사설영역)이 어긋나므로 여기서도 같은 표로 맞춘다.
// (서버 qna/services/material.py의 SYMBOL_PUA와 짝 — 고칠 때 함께 고친다.)
const SYMBOL_PUA = {
  0x2d: "−", 0x2f: "/", 0x31: "1", 0x32: "2", 0x3c: "<", 0x3d: "=", 0x3e: ">",
  0x40: "≅", 0x44: "Δ", 0x47: "Γ", 0x4c: "Λ", 0x51: "Θ", 0x53: "Σ", 0x57: "Ω",
  0x61: "α", 0x62: "β", 0x64: "δ", 0x65: "ε", 0x6c: "λ", 0x6d: "μ",
  0x70: "π", 0x72: "ρ", 0x73: "σ", 0x74: "τ", 0x77: "◦",
  0xa3: "≤", 0xa5: "∞", 0xab: "↔", 0xac: "←", 0xad: "↑", 0xae: "→", 0xaf: "↓",
  0xb0: "°", 0xb1: "±", 0xb3: "≥", 0xb4: "×", 0xb7: "·", 0xb8: "÷", 0xb9: "≠",
  0xba: "≡", 0xbb: "≈", 0xbc: "…",
  0xc5: "⊕", 0xc6: "∅", 0xc7: "∩", 0xc8: "∪", 0xcc: "⊂", 0xcd: "⊆",
  0xce: "∈", 0xcf: "∉", 0xd6: "√", 0xd7: "·", 0xd8: "¬", 0xd9: "∧", 0xda: "∨",
  0xdb: "⇔", 0xdc: "⇐", 0xde: "⇒", 0xe5: "∑", 0xeb: "⌊", 0xf2: "∫", 0xfb: "⌋",
};

/** 한 글자를 비교용으로 고친다. 없는 셈 칠 글자는 빈 문자열. */
function normalize(ch) {
  const code = ch.charCodeAt(0);
  // 사설영역: 표에 있으면 기호로, 없으면 서버와 같이 지운다.
  if (code >= 0xf000 && code <= 0xf0ff) return SYMBOL_PUA[code - 0xf000] ?? "";
  if (/\s/.test(ch) || BULLETS.includes(ch)) return "";
  return ch;
}

// 전체 아이템을 이어붙인 "비교용" 문자열과, 그 문자열의 각 글자가 원래 어느
// 아이템의 몇 번째 글자였는지 되짚을 수 있는 색인을 만든다.
function buildKeptIndex(items) {
  const kept = [];
  items.forEach((str, itemIndex) => {
    for (let charIndex = 0; charIndex < str.length; charIndex++) {
      const ch = normalize(str[charIndex]);
      if (ch) kept.push({ itemIndex, charIndex, ch });
    }
  });
  return kept;
}

function findIgnoringWhitespace(kept, strippedFull, needle) {
  const target = Array.from(needle).map(normalize).join("");
  if (target.length < MIN_FRAGMENT) return null;
  const at = strippedFull.indexOf(target);
  if (at < 0) return null;
  return { start: kept[at], end: kept[at + target.length - 1] };
}

// {start:{itemIndex,charIndex}, end:{itemIndex,charIndex}}(양끝 포함) 범위를
// 아이템별 [start,end) 부분 구간 목록으로 펼친다.
function rangeToItemSpans(range, items) {
  const spans = [];
  for (let i = range.start.itemIndex; i <= range.end.itemIndex; i++) {
    const from = i === range.start.itemIndex ? range.start.charIndex : 0;
    const to = i === range.end.itemIndex ? range.end.charIndex + 1 : items[i].length;
    if (to > from) spans.push({ itemIndex: i, start: from, end: to });
  }
  return spans;
}

/**
 * items: 텍스트 레이어 아이템의 문자열 배열(페이지에 나온 순서 그대로).
 * quote: 강조해야 할 인용문(정상적인 띄어쓰기).
 *
 * 반환: [{itemIndex, start, end}] — 인용문이 걸치는 각 아이템의 부분 구간.
 * 근거를 하나도 못 찾으면 빈 배열(= "모델이 자료에 없는 것을 인용했다"와
 * 같은 신호).
 */
export function locateEvidenceInItems(items, quote) {
  if (!quote || items.length === 0) return [];

  const kept = buildKeptIndex(items);
  if (kept.length === 0) return [];
  const strippedFull = kept.map(({ ch }) => ch).join("");

  const whole = findIgnoringWhitespace(kept, strippedFull, quote);
  if (whole) return rangeToItemSpans(whole, items);

  const spans = [];
  for (const fragment of quote.split(FRAGMENT_SPLIT)) {
    const range = findIgnoringWhitespace(kept, strippedFull, fragment);
    if (range) spans.push(...rangeToItemSpans(range, items));
  }
  return spans;
}

/**
 * 여러 인용문(quotes)에 대한 결과를 한 번에 계산해 아이템 인덱스별로 모은다.
 * 반환: Map<itemIndex, Array<[start, end]>> (각 배열은 start 기준 정렬됨).
 */
export function groupEvidenceByItem(items, quotes) {
  const byItem = new Map();
  for (const quote of quotes) {
    for (const { itemIndex, start, end } of locateEvidenceInItems(items, quote)) {
      if (!byItem.has(itemIndex)) byItem.set(itemIndex, []);
      byItem.get(itemIndex).push([start, end]);
    }
  }
  for (const ranges of byItem.values()) ranges.sort((a, b) => a[0] - b[0]);
  return byItem;
}
