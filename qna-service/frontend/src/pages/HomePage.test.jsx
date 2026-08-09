import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
}));
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api, ApiError } from "../api";
import HomePage from "./HomePage";

const OFFERING = {
  id: 1618, year: 2026, semester: "2학기", course_code: "009954",
  section: "001", dept: "정보보호학과", name: "알고리즘및실습",
  professor: "Lewis Nkenyereye", schedule: "금 12:00~16:00", room: "센B208",
};

describe("HomePage", () => {
  it("등록한 수업이 없으면 안내와 등록 링크를 보여준다", async () => {
    api.mockResolvedValue([]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText(/등록한 수업이 없어요/)).toBeInTheDocument());
  });

  it("수업 목록을 /class/{id} 링크로 보여준다", async () => {
    api.mockResolvedValue([OFFERING]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("알고리즘및실습")).toBeInTheDocument());
    expect(screen.getByRole("link", { name: /알고리즘및실습/ }))
      .toHaveAttribute("href", "/class/1618");
  });

  it("목록 불러오기가 실패하면 에러 메시지를 보여주고 빈 상태로 착각하게 하지 않는다", async () => {
    api.mockRejectedValue(new ApiError(500, { detail: "서버 오류가 났어요." }));
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("서버 오류가 났어요.")).toBeInTheDocument());
    expect(screen.queryByText(/등록한 수업이 없어요/)).toBeNull();
  });
});
