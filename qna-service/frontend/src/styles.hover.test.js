/** 호버 표면이 배경과 같은 색이 되지 않게 지킨다.
 *
 * 사용자 피드백 원문: "호버 했을 때 백그라운드 색이랑 같으면 안됨".
 * 실제로 그랬다 — `.list-item:hover`와 `.past-toggle > summary:hover`가 둘 다
 * `var(--bg)`(#FAFAFA)를 칠했는데, 그 값은 `body`의 배경 그 자체다. 카드
 * 위에서는 흰색 대비 명도차가 1.04:1이라 사실상 안 보이고, `.past-mini .card`는
 * 테두리까지 지워져 있어(styles.css의 `border: none`) 호버한 줄이 페이지
 * 배경과 **완전히 같은 색**이 됐다.
 *
 * 이건 눈으로만 잡히는 종류의 회귀라 CSS를 직접 읽어서 못 박는다. 브라우저가
 * 필요 없고 결정적이다 — 근거 성립률을 문자열 매칭으로 재는 것과 같은 방침이다.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const CSS = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "styles.css"), "utf8");

/** [{selector, body}] — 주석을 걷어내고 최상위 규칙만 훑는다. */
function rules(css) {
  const stripped = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const out = [];
  const pattern = /([^{}]+)\{([^{}]*)\}/g;
  let match;
  while ((match = pattern.exec(stripped)) !== null) {
    out.push({ selector: match[1].trim(), body: match[2] });
  }
  return out;
}

/** :root에 선언된 커스텀 프로퍼티. */
function tokens(css) {
  const root = rules(css).find((rule) => rule.selector === ":root");
  const found = {};
  for (const [, name, value] of root.body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
    found[name] = value.trim();
  }
  return found;
}

const backgroundOf = (body) => {
  const match = body.match(/(?:^|[;\s])background(?:-color)?\s*:\s*([^;]+)/);
  return match ? match[1].trim() : null;
};

describe("호버 표면", () => {
  const hoverRules = rules(CSS)
    .filter((rule) => rule.selector.includes(":hover"))
    .map((rule) => ({ ...rule, background: backgroundOf(rule.body) }))
    .filter((rule) => rule.background);

  it("배경을 칠하는 호버 규칙이 실제로 있다", () => {
    // 이 테스트가 0건 위에서 통과하면 아래 단언들이 아무것도 안 지킨다.
    expect(hoverRules.length).toBeGreaterThan(0);
  });

  it("페이지 배경(--bg)을 호버 표면으로 쓰지 않는다", () => {
    const offenders = hoverRules
      .filter((rule) => /var\(\s*--bg\s*\)/.test(rule.background))
      .map((rule) => rule.selector);

    expect(offenders).toEqual([]);
  });

  it("카드 표면(--surface)도 호버 표면으로 쓰지 않는다", () => {
    // 카드 위의 행이 호버에서 카드와 같은 색이 되는 것도 같은 실패다.
    const offenders = hoverRules
      .filter((rule) => /var\(\s*--surface\s*\)/.test(rule.background))
      .map((rule) => rule.selector);

    expect(offenders).toEqual([]);
  });
});

/* ── 대비 계산 ──────────────────────────────────────────────
   색을 고치는 것보다 잣대를 남기는 것이 중요하다. 색은 다음에 또 바뀌고,
   잣대는 남아서 "호버가 안 보인다"가 다시 들어오는 것을 막는다.
   WCAG 상대휘도(2.1 §Relative luminance) 정의 그대로 쓴다. */

/** "#RRGGBB" 또는 "rgba(r, g, b, a)" → {r, g, b, a}. 0~255 · 0~1. */
function parseColor(text) {
  const hex = text.trim().match(/^#([0-9a-f]{6})$/i);
  if (hex) {
    const n = parseInt(hex[1], 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255, a: 1 };
  }
  const rgba = text.trim().match(/^rgba?\(([^)]+)\)$/i);
  if (!rgba) throw new Error(`색을 읽을 수 없다: ${text}`);
  const parts = rgba[1].split(",").map((piece) => Number(piece.trim()));
  return { r: parts[0], g: parts[1], b: parts[2], a: parts[3] ?? 1 };
}

/** 반투명 색을 불투명 배경 위에 얹었을 때 실제로 보이는 색. */
function over(top, bottom) {
  const mix = (x, y) => x * top.a + y * (1 - top.a);
  return { r: mix(top.r, bottom.r), g: mix(top.g, bottom.g), b: mix(top.b, bottom.b), a: 1 };
}

function luminance({ r, g, b }) {
  const channel = (value) => {
    const v = value / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrast(one, two) {
  const [light, dark] = [luminance(one), luminance(two)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

describe("호버 토큰", () => {
  const declared = tokens(CSS);

  it("호버 전용 토큰이 있다", () => {
    expect(declared["--hover"]).toBeTruthy();
  });

  it("호버 토큰이 배경·표면과 다른 값이다", () => {
    expect(declared["--hover"]).not.toBe(declared["--bg"]);
    expect(declared["--hover"]).not.toBe(declared["--surface"]);
  });

  // 호버는 "상태가 바뀌었다"만 알리면 되는 표면이라 본문 대비(4.5:1)를 요구하지
  // 않는다. 다만 1.04:1(고치기 전 값)은 사실상 보이지 않았다. 1.10:1을 하한으로
  // 두면 눈에 띄면서도 화면이 시끄러워지지 않는다.
  const FLOOR = 1.1;

  it.each([
    ["카드 표면(--surface) 위에서", "--surface"],
    ["페이지 배경(--bg) 위에서", "--bg"],
  ])("%s 호버가 구별된다", (_label, tokenName) => {
    const base = parseColor(declared[tokenName]);
    const hovered = over(parseColor(declared["--hover"]), base);

    expect(contrast(base, hovered)).toBeGreaterThanOrEqual(FLOOR);
  });

  it("본문·보조 글자색은 두 표면 위에서 WCAG AA(4.5:1)를 넘는다", () => {
    // 근거 표시("근거: 왼쪽 자료 N쪽")가 .caption이고 .caption이 --ink-2를 쓴다.
    // 여기가 무너지면 학생이 근거의 유일한 표식을 못 읽는다.
    // --muted는 아직 2.75:1이다(.overline 전용). 알고 남겨둔 구멍이라 여기서 재지
    // 않는다 — 고치려면 중성색 램프를 다시 짜야 하고 그건 사용자 결정이다.
    for (const surface of ["--surface", "--bg"]) {
      for (const ink of ["--ink", "--ink-2"]) {
        expect(contrast(parseColor(declared[surface]), parseColor(declared[ink])))
          .toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  /* ── 근거 상자 선 색 ────────────────────────────────────────
     PDF 위에 긋는 상자는 우리가 칠한 표면이 아니라 **교수님 슬라이드** 위에
     얹힌다. 그 바닥이 흰지 검은지 컬러 도해인지 모르므로, 한쪽 극단에서만
     보이는 색은 쓸 수 없다. 흰 배경에서 예쁜 호박색을 고르면 어두운
     슬라이드에서 사라지고, 그 반대도 마찬가지다. 양쪽 극단을 동시에 잰다. */
  it("근거 상자 선이 흰 슬라이드·검은 슬라이드 양쪽에서 보인다", () => {
    const line = parseColor(declared["--evidence-line"]);
    const WHITE = { r: 255, g: 255, b: 255, a: 1 };
    const BLACK = { r: 0, g: 0, b: 0, a: 1 };

    // 비텍스트 경계(WCAG 2.1 §1.4.11)의 기준은 3:1이다.
    expect(contrast(line, WHITE)).toBeGreaterThanOrEqual(3);
    expect(contrast(line, BLACK)).toBeGreaterThanOrEqual(3);
  });

  it("한 단계 밝은 호박색이라면 이 잣대에 걸린다", () => {
    // 잣대가 실제로 무언가를 걸러내는지 확인한다. #CA8A04는 고치기 전 테두리
    // 색(rgba(202,138,4,.5))의 불투명 값인데 흰 배경에서 2.94:1로 미달이다.
    expect(contrast(parseColor("#CA8A04"), { r: 255, g: 255, b: 255, a: 1 })).toBeLessThan(3);
  });

  it("고치기 전 값(--bg를 그대로 얹기)이라면 이 잣대에 걸린다", () => {
    // 잣대가 실제로 무언가를 걸러내는지 확인한다. 이게 없으면 위 단언이
    // 언제나 통과하는 장식일 수 있다.
    const surface = parseColor(declared["--surface"]);
    const before = parseColor(declared["--bg"]);

    expect(contrast(surface, before)).toBeLessThan(FLOOR);
  });
});
