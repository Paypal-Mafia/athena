/** 자료 뷰어의 기하 계산. 순수 함수만 둔다 — effect 안에 박혀 있으면 잴 수 없다.
 *
 * 두 가지를 여기서 정한다.
 *
 * 1. 한 페이지를 통에 맞추는 배율(fitScale). 예전에는 `통 너비 / 페이지 너비`로
 *    **가로만** 맞췄다. 그래서 4:3 슬라이드나 A4 세로 문서는 아래가 잘려 통 안에서
 *    세로 스크롤이 생겼다. 사용자 피드백이 "pdf 비율 크기 맞추자 지금 스크롤링
 *    없어야 함"이다 — 한 장이 통째로 보여야 한다.
 *
 *    페이지 넘김은 원래부터 스크롤이 아니라 페이저 버튼이므로(‹ ›), 페이지 *안*
 *    스크롤을 없애는 것은 조작 모델과 모순되지 않는다. 오히려 지금이 모순이다 —
 *    한 장은 굴려서 보고 다음 장은 눌러서 넘긴다.
 *
 * 2. 근거 강조 사각형 합치기(mergeRects). pdf.js 텍스트 레이어는 한 문장을 여러
 *    아이템으로 쪼개 각각 절대배치한다. 아이템마다 따로 칠하면 한 문장이 "끊긴
 *    노란 덩어리 + 빈 틈"으로 보인다. 같은 줄에서 가까운 사각형을 하나로 이어
 *    사람이 형광펜을 그은 모양으로 만든다.
 */

/** 페이지 한 장이 통에 통째로 들어가는 배율.
 *
 * 두 축 중 더 빡빡한 쪽을 따른다(= CSS의 `object-fit: contain`). 높이를 모르면
 * (레이아웃 전이거나 통이 높이를 안 정했으면) 예전처럼 너비만 맞춘다 — 아는 것
 * 하나로 맞추는 편이 0으로 나누거나 페이지를 사라지게 하는 것보다 낫다.
 */
export function fitScale({ containerWidth, containerHeight, pageWidth, pageHeight }) {
  if (!(pageWidth > 0)) return 1;
  const byWidth = containerWidth > 0 ? containerWidth / pageWidth : 1;
  if (!(containerHeight > 0) || !(pageHeight > 0)) return byWidth;
  return Math.min(byWidth, containerHeight / pageHeight);
}

/** 같은 줄에서 이어지는 사각형을 합친다. [{left, top, width, height}] → 같은 모양.
 *
 * `gap`은 아이템 사이에 허용할 빈 틈(px). pdf.js는 띄어쓰기에서도 아이템을 나누므로
 * 0으로 두면 단어마다 상자가 따로 그려진다. 반대로 너무 키우면 문장 사이의 진짜
 * 공백까지 이어 붙여 근거가 아닌 곳을 칠한다.
 */
export function mergeRects(rects, gap = 6) {
  const usable = rects.filter((rect) => rect.width > 0 && rect.height > 0);
  if (usable.length === 0) return [];

  // 줄 나누기: 세로로 절반 이상 겹치면 같은 줄로 본다. 위첨자·아래첨자가 섞여
  // 있어서 top이 정확히 같지 않기 때문에 반올림 대신 겹침으로 판정한다.
  const lines = [];
  for (const rect of [...usable].sort((a, b) => a.top - b.top || a.left - b.left)) {
    const line = lines.find((candidate) => {
      const overlap = Math.min(candidate.bottom, rect.top + rect.height) - Math.max(candidate.top, rect.top);
      return overlap > Math.min(candidate.bottom - candidate.top, rect.height) / 2;
    });
    if (line) {
      line.top = Math.min(line.top, rect.top);
      line.bottom = Math.max(line.bottom, rect.top + rect.height);
      line.rects.push(rect);
    } else {
      lines.push({ top: rect.top, bottom: rect.top + rect.height, rects: [rect] });
    }
  }

  const merged = [];
  for (const line of lines) {
    let current = null;
    for (const rect of line.rects.sort((a, b) => a.left - b.left)) {
      const right = rect.left + rect.width;
      if (current && rect.left - (current.left + current.width) <= gap) {
        current.width = Math.max(current.left + current.width, right) - current.left;
        current.top = Math.min(current.top, rect.top);
        current.height = Math.max(current.top + current.height, rect.top + rect.height) - current.top;
      } else {
        current = { left: rect.left, top: rect.top, width: rect.width, height: rect.height };
        merged.push(current);
      }
    }
  }
  return merged;
}
