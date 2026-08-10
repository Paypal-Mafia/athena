import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
}));
// EnrollPage가 렌더하는 Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api, ApiError } from "../api";
import EnrollPage from "./EnrollPage";

const OFFERING = {
  id: 1563, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "신동규", schedule: "화 13:00~15:00", room: "센B202",
};

const renderPage = () => render(<MemoryRouter><EnrollPage /></MemoryRouter>);

const search = async (keyword) => {
  fireEvent.change(screen.getByPlaceholderText(/과목명 또는 학수번호/),
    { target: { value: keyword } });
  fireEvent.click(screen.getByRole("button", { name: "검색" }));
};

describe("EnrollPage", () => {
  it("검색 결과가 없으면 '찾는 과목이 없어요'를 보여준다", async () => {
    api.mockResolvedValue([]);
    renderPage();

    await search("없는과목");

    await waitFor(() =>
      expect(screen.getByText("찾는 과목이 없어요.")).toBeInTheDocument());
  });

  it("검색어를 인코딩해 search API를 부르고 결과를 보여준다", async () => {
    api.mockResolvedValue([OFFERING]);
    renderPage();

    await search("알고리즘");

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET",
        `/classes/search?q=${encodeURIComponent("알고리즘")}`));
    expect(screen.getByText("알고리즘및실습")).toBeInTheDocument();
    expect(screen.getByText(/컴퓨터공학과/)).toBeInTheDocument();
  });

  it("등록 버튼이 enroll API를 부른다", async () => {
    api.mockResolvedValue([OFFERING]);
    renderPage();
    await search("알고리즘");
    await waitFor(() => screen.getByRole("button", { name: "등록" }));

    api.mockResolvedValue(OFFERING);
    fireEvent.click(screen.getByRole("button", { name: "등록" }));

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("POST", "/classes/1563/enroll"));
  });

  it("검색이 실패하면 에러 메시지를 보여준다", async () => {
    api.mockRejectedValue(new ApiError(500, { detail: "서버 오류가 났어요." }));
    renderPage();

    await search("알고리즘");

    await waitFor(() =>
      expect(screen.getByText("서버 오류가 났어요.")).toBeInTheDocument());
  });
});
