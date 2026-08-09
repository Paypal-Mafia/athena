import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => JSON.stringify(d),
}));
// ClassQnaPage가 렌더하는 Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api, ApiError } from "../api";
import ClassQnaPage from "./ClassQnaPage";

const OFFERING = {
  id: 7, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "신동규", schedule: "화 13:00~15:00", room: "센B202",
};
const UNANSWERED = {
  id: 1, week: 2, content: "중간고사 범위가 어디까지인가요?",
  author_name: "서현정", created_at: "2026-09-10T10:00:00+09:00", answer: null,
};
const ANSWERED = {
  id: 2, week: 3, content: "퀵정렬 최악 시간복잡도가 왜 n^2인가요?",
  author_name: "최성재", created_at: "2026-09-17T10:00:00+09:00",
  answer: "피벗이 항상 최솟값/최댓값으로 뽑히면 분할이 1:n-1로 치우치기 때문입니다.",
};

function mockBackend({ questions = [UNANSWERED, ANSWERED], week = 3 } = {}) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/mine") return Promise.resolve([OFFERING]);
    if (path === "/semester/current")
      return Promise.resolve({ year: 2026, semester: "2학기", week });
    if (path === "/classes/7/questions" && method === "GET")
      return Promise.resolve({
        count: questions.length, next: null, previous: null, results: questions,
      });
    return Promise.resolve(null);
  });
}

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={["/class/7"]}>
      <Routes>
        <Route path="/class/:id" element={<ClassQnaPage />} />
      </Routes>
    </MemoryRouter>,
  );

describe("ClassQnaPage", () => {
  it("답변 없는 질문은 '답변 준비 중', 있는 질문은 답변 본문을 보여준다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("답변 준비 중")).toBeInTheDocument());
    expect(screen.getByText(/피벗이 항상/)).toBeInTheDocument();
  });

  it("주차 기본값을 학기 API에서 가져온다", async () => {
    mockBackend({ week: 5 });
    renderPage();

    await waitFor(() =>
      expect(screen.getByLabelText(/주차/)).toHaveValue("5"));
  });

  it("질문이 없으면 '첫 질문을 남겨보세요'를 보여준다", async () => {
    mockBackend({ questions: [] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/첫 질문을 남겨보세요/)).toBeInTheDocument());
  });

  it("질문을 제출하면 목록 맨 위에 새 질문이 붙는다", async () => {
    mockBackend({ questions: [] });
    renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    const created = { ...UNANSWERED, id: 9, content: "새 질문입니다" };
    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve(created)
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "새 질문입니다" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    await waitFor(() =>
      expect(screen.getByText("새 질문입니다")).toBeInTheDocument());
  });

  it("질문 목록을 불러오지 못하면 에러 메시지를 보여준다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/mine") return Promise.resolve([OFFERING]);
      if (path === "/semester/current")
        return Promise.resolve({ year: 2026, semester: "2학기", week: 3 });
      return Promise.reject(new ApiError(500, { detail: "질문을 불러오지 못했어요." }));
    });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/질문을 불러오지 못했어요/)).toBeInTheDocument());
  });
});
