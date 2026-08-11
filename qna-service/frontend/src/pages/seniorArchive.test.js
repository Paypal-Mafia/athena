import { describe, expect, it, vi } from "vitest";

import { fetchSeniorQuestions } from "./seniorArchive";

const OFFERINGS = [
  { id: 91, year: 2025, semester: "2학기" },
  { id: 92, year: 2025, semester: "1학기" },
];

describe("fetchSeniorQuestions", () => {
  it("계보의 학기마다 그 주차 질문을 모아 온다", () => {
    const api = vi.fn((method, path) => {
      if (path.includes("related-offerings")) return Promise.resolve(OFFERINGS);
      if (path.startsWith("/classes/91/")) return Promise.resolve({ results: [{ id: 1 }] });
      return Promise.resolve({ results: [{ id: 2 }] });
    });

    return fetchSeniorQuestions(api, 7, 5).then((rows) => {
      expect(rows.map((r) => r.id).sort()).toEqual([1, 2]);
      expect(api).toHaveBeenCalledWith("GET", "/classes/91/related-questions?week=5");
      expect(api).toHaveBeenCalledWith("GET", "/classes/92/related-questions?week=5");
    });
  });

  it("어느 학기 선배인지 카드에 적을 수 있게 붙여 준다", () => {
    const api = vi.fn((method, path) =>
      Promise.resolve(path.includes("related-offerings")
        ? [OFFERINGS[0]]
        : { results: [{ id: 1 }] }));

    return fetchSeniorQuestions(api, 7, 5).then((rows) => {
      expect(rows[0].semester).toBe("2025-2학기");
    });
  });

  it("한 학기가 실패해도 나머지는 보여준다", () => {
    // 전부 사라지면 학생은 선배가 아무 질문도 안 했다고 읽는다
    const api = vi.fn((method, path) => {
      if (path.includes("related-offerings")) return Promise.resolve(OFFERINGS);
      if (path.startsWith("/classes/91/")) return Promise.reject(new Error("500"));
      return Promise.resolve({ results: [{ id: 2 }] });
    });

    return fetchSeniorQuestions(api, 7, 5).then((rows) => {
      expect(rows.map((r) => r.id)).toEqual([2]);
    });
  });

  it("지난 학기가 없으면 묻지 않는다", () => {
    const api = vi.fn(() => Promise.resolve([]));

    return fetchSeniorQuestions(api, 7, 5).then((rows) => {
      expect(rows).toEqual([]);
      expect(api).toHaveBeenCalledTimes(1);
    });
  });

  it("계보 조회가 실패하면 조용히 빈 목록이다", () => {
    // 선배 기록은 곁들임이다 — 이것 때문에 복습 화면 전체가 서지 못하면 안 된다
    const api = vi.fn(() => Promise.reject(new Error("boom")));

    return fetchSeniorQuestions(api, 7, 5).then((rows) => expect(rows).toEqual([]));
  });
});
