import { beforeEach, describe, expect, it } from "vitest";

import {
  isEvidenceFirst, noteRevealed, noteShown, revealStats, setEvidenceFirst,
} from "./evidenceFirst";

describe("근거 우선 모드 설정", () => {
  beforeEach(() => localStorage.clear());

  it("기본값은 꺼짐이다", () => {
    // 켜지 않으면 화면이 조금도 안 바뀌어야 한다. 서버의 QNA_FAST_MODEL과 같은 규율이다.
    expect(isEvidenceFirst()).toBe(false);
  });

  it("켜면 다음에 읽을 때도 켜져 있다", () => {
    setEvidenceFirst(true);

    expect(isEvidenceFirst()).toBe(true);
  });

  it("다시 끄면 꺼진다", () => {
    setEvidenceFirst(true);
    setEvidenceFirst(false);

    expect(isEvidenceFirst()).toBe(false);
  });

  it("저장된 값이 깨져 있으면 꺼진 것으로 본다", () => {
    localStorage.setItem("qna.evidenceFirst", "{{깨진 값");

    expect(isEvidenceFirst()).toBe(false);
  });
});

describe("펼쳐보기 비율", () => {
  beforeEach(() => localStorage.clear());

  it("근거만 보고 넘어간 비율을 낸다", () => {
    // 근거 우선으로 보여준 3건 중 1건만 답을 펼쳤다 → 펼침 비율 1/3.
    noteShown(1);
    noteShown(2);
    noteShown(3);
    noteRevealed(2);

    expect(revealStats()).toEqual({ shown: 3, revealed: 1, rate: 1 / 3 });
  });

  it("같은 문답을 두 번 펼쳐도 한 번으로 센다", () => {
    noteShown(7);
    noteRevealed(7);
    noteRevealed(7);

    expect(revealStats()).toEqual({ shown: 1, revealed: 1, rate: 1 });
  });

  it("같은 문답이 다시 그려져도 분모가 늘지 않는다", () => {
    // React는 같은 턴을 여러 번 그린다. 그때마다 세면 비율이 거짓말을 한다.
    noteShown(7);
    noteShown(7);

    expect(revealStats().shown).toBe(1);
  });

  it("아직 아무것도 안 보여줬으면 비율은 null이다", () => {
    // 0.0은 "아무도 안 펼쳤다"로 읽히는데, 잰 적이 없는 것과는 다르다 (D-03과 같은 선).
    expect(revealStats()).toEqual({ shown: 0, revealed: 0, rate: null });
  });
});
