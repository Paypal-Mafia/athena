import { describe, expect, it } from "vitest";

import { pathWithWeek, weekFromSearch } from "./weekParam";

describe("weekFromSearch", () => {
  it("주소에 담긴 주차를 읽는다", () => {
    expect(weekFromSearch("?week=5")).toBe(5);
  });

  it("없으면 null — 부르는 쪽이 기본값을 정한다", () => {
    expect(weekFromSearch("")).toBeNull();
    expect(weekFromSearch("?other=1")).toBeNull();
  });

  it.each(["0", "17", "다섯", "5.5", ""])("말이 안 되는 값(%s)은 null", (bad) => {
    // 조용히 통과시키면 화면이 없는 주차를 열고 자료가 없다고 말한다
    expect(weekFromSearch(`?week=${bad}`)).toBeNull();
  });
});

describe("pathWithWeek", () => {
  it("보던 주차를 들고 건너간다", () => {
    expect(pathWithWeek("/class/7/canvas", 5)).toBe("/class/7/canvas?week=5");
  });

  it("주차를 모르면 그냥 간다", () => {
    expect(pathWithWeek("/class/7", null)).toBe("/class/7");
  });
});
