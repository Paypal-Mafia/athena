import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {},
  flattenErrors: () => "",
}));

import { api } from "../api";
import PastQuestions from "./PastQuestions";

const LAST_YEAR = {
  id: 41, year: 2025, semester: "2학기", course_code: "009954",
  section: "003", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "지난학기교수", schedule: "", room: "",
};
const PAST_Q = {
  id: 100, week: 3, content: "작년 3주차 질문",
  author_name: "졸업생", created_at: "2025-09-20T10:00:00+09:00", answer: "작년 답변",
};

describe("PastQuestions", () => {
  it("계보에 다른 학기가 없으면 '이전 학기 기록이 없어요'", async () => {
    api.mockResolvedValue([]);
    render(<PastQuestions classId="7" />);

    await waitFor(() =>
      expect(screen.getByText("이전 학기 기록이 없어요.")).toBeInTheDocument());
  });

  it("학기를 고르면 그 학기 질문을 불러온다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/7/related-offerings") return Promise.resolve([LAST_YEAR]);
      if (path === "/classes/41/related-questions")
        return Promise.resolve({ count: 1, next: null, previous: null, results: [PAST_Q] });
      return Promise.resolve(null);
    });
    render(<PastQuestions classId="7" />);
    await waitFor(() => screen.getByRole("combobox", { name: /학기/ }));

    fireEvent.change(screen.getByRole("combobox", { name: /학기/ }),
      { target: { value: "41" } });

    await waitFor(() =>
      expect(screen.getByText("작년 3주차 질문")).toBeInTheDocument());
    expect(screen.getByText("작년 답변")).toBeInTheDocument();
  });

  it("주차를 고르면 week 쿼리로 다시 불러온다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/7/related-offerings") return Promise.resolve([LAST_YEAR]);
      if (path.startsWith("/classes/41/related-questions"))
        return Promise.resolve({ count: 0, next: null, previous: null, results: [] });
      return Promise.resolve(null);
    });
    render(<PastQuestions classId="7" />);
    await waitFor(() => screen.getByRole("combobox", { name: /학기/ }));
    fireEvent.change(screen.getByRole("combobox", { name: /학기/ }),
      { target: { value: "41" } });
    await waitFor(() => screen.getByRole("combobox", { name: /주차/ }));

    fireEvent.change(screen.getByRole("combobox", { name: /주차/ }),
      { target: { value: "3" } });

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/41/related-questions?week=3"));
  });

  it("계보를 불러오지 못하면 에러 메시지를 보여준다", async () => {
    api.mockRejectedValue(new Error("network"));
    render(<PastQuestions classId="7" />);

    await waitFor(() =>
      expect(screen.getByText("지난 학기 기록을 불러오지 못했어요.")).toBeInTheDocument());
  });
});
