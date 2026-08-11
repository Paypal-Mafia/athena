/** 슬라이드에서 가리킨 자리의 문장을 뽑는다.
 *
 * 이 모듈이 이 제품의 새로움 전부를 떠받친다. 학생이 "이거 왜 이래?"라고 쓸 수
 * 있으려면 "이거"가 무엇인지 질문과 함께 가야 한다.
 *
 * 점 하나만 보면 단어 한 개가 걸린다("우선순위"). 그것으로는 지시 대상이 안
 * 되므로 **그 점이 속한 줄 전체**를 잡는다. 줄 판정을 세로 겹침으로 하는 이유는
 * viewerLayout.js의 mergeRects와 같다 — 위첨자·아래첨자가 섞여 있어 top이
 * 정확히 같지 않다.
 *
 * pdf.js를 import하지 않는다. 필요한 것은 아이템 배열과 뷰포트라는 데이터뿐이고,
 * 행렬 곱은 숫자 6개 계산이라 직접 하는 편이 브라우저 없이 재기 쉽다.
 */

// 이보다 짧으면 그것만으로 물을 수 없다 — 제목 한 단어짜리 줄이 여기 걸린다.
export const MIN_ANCHOR = 20;
// 이보다 길면 "가리켰다"가 아니라 "페이지를 통째로 보냈다"가 된다. 서버의
// AnchorSerializer도 같은 값으로 막는다 — 둘이 어긋나면 400이 난다.
export const MAX_ANCHOR = 400;

/** 2×3 아핀 행렬 곱 [a,b,c,d,e,f]. pdf.js Util.transform과 같은 규약이다. */
export function multiply(m1, m2) {
  return [
    m1[0] * m2[0] + m1[2] * m2[1],
    m1[1] * m2[0] + m1[3] * m2[1],
    m1[0] * m2[2] + m1[2] * m2[3],
    m1[1] * m2[2] + m1[3] * m2[3],
    m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
    m1[1] * m2[4] + m1[3] * m2[5] + m1[5],
  ];
}

/** 텍스트 아이템을 뷰포트 좌표 사각형으로. viewport는 {transform, scale}만 쓴다. */
export function itemRects(items, viewport) {
  return (items || [])
    .filter((item) => item && typeof item.str === "string")
    .map((item) => {
      const m = multiply(viewport.transform, item.transform);
      // 세로 크기가 글자 높이다. m[5]는 **베이스라인**이라 그대로 top으로 쓰면
      // 상자가 한 줄 아래로 밀린다 — pdf.js 자신의 텍스트 레이어도 같은 보정을 한다.
      const height = Math.hypot(m[2], m[3]);
      return {
        str: item.str,
        left: m[4],
        top: m[5] - height,
        width: (item.width || 0) * (viewport.scale || 1),
        height,
      };
    });
}

/** 세로로 절반 이상 겹치면 같은 줄로 본다. [{top, bottom, rects}] 위에서 아래 순. */
function toLines(rects) {
  const lines = [];
  for (const rect of [...rects].sort((a, b) => a.top - b.top || a.left - b.left)) {
    const bottom = rect.top + rect.height;
    const line = lines.find((candidate) => {
      const overlap = Math.min(candidate.bottom, bottom) - Math.max(candidate.top, rect.top);
      return overlap > Math.min(candidate.bottom - candidate.top, rect.height) / 2;
    });
    if (line) {
      line.top = Math.min(line.top, rect.top);
      line.bottom = Math.max(line.bottom, bottom);
      line.rects.push(rect);
    } else {
      lines.push({ top: rect.top, bottom, rects: [rect] });
    }
  }
  return lines;
}

const lineText = (line) =>
  [...line.rects].sort((a, b) => a.left - b.left).map((rect) => rect.str).join("").trim();

/** 점에서 세로로 가장 가까운 줄의 번호. 안에 들어 있으면 거리 0이다. */
function nearestLine(lines, y) {
  let best = 0;
  let bestGap = Infinity;
  lines.forEach((line, i) => {
    const gap = y < line.top ? line.top - y : y > line.bottom ? y - line.bottom : 0;
    if (gap < bestGap) {
      best = i;
      bestGap = gap;
    }
  });
  return best;
}

/** 가리킨 자리의 문장. rects는 itemRects의 결과, point는 뷰포트 px. */
export function anchorTextAt(rects, point) {
  const lines = toLines(rects || []);
  if (lines.length === 0) return "";

  const at = nearestLine(lines, point.y);
  const picked = [at];
  let text = lineText(lines[at]);

  // 짧으면 아래 줄을 먼저 붙인다 — 슬라이드는 제목 아래에 내용이 오므로,
  // 제목을 찍었을 때 필요한 것은 위가 아니라 아래다.
  let below = at + 1;
  let above = at - 1;
  while (text.length < MIN_ANCHOR && (below < lines.length || above >= 0)) {
    if (below < lines.length) {
      picked.push(below);
      below += 1;
    } else {
      picked.unshift(above);
      above -= 1;
    }
    text = picked.map((i) => lineText(lines[i])).filter(Boolean).join("\n").trim();
  }

  return text.length > MAX_ANCHOR ? text.slice(0, MAX_ANCHOR).trimEnd() : text;
}

/** 저장되는 좌표(0~1)를 받는 바깥 문. 화면 px을 아는 곳은 여기 하나뿐이어야 한다. */
export function anchorTextFor(items, viewport, { u, v }) {
  return anchorTextAt(itemRects(items, viewport), {
    x: u * viewport.width,
    y: v * viewport.height,
  });
}
