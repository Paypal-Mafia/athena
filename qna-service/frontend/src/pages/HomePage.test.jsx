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

  it("수업마다 들어가는 문을 둘 준다 — 수업용과 복습용", async () => {
    // 화면이 하는 일이 달라서 문도 다르다. 한 링크로 뭉뚱그리면 학생은 복습
    // 화면이 있다는 것을 영영 모른다.
    api.mockResolvedValue([OFFERING]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("알고리즘및실습")).toBeInTheDocument());
    expect(screen.getByRole("link", { name: "질문하기" }))
      .toHaveAttribute("href", "/class/1618");
    expect(screen.getByRole("link", { name: "복습하기" }))
      .toHaveAttribute("href", "/class/1618/canvas");
  });

  it("지금 수업 중이면 그렇다고 알려준다", async () => {
    api.mockResolvedValue([{ ...OFFERING, in_session: true }]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("지금 수업 중")).toBeInTheDocument());
  });

  it("수업 시간이 아니면 배지를 달지 않는다", async () => {
    // 자동으로 화면을 옮기지 않으므로 이 배지가 판단의 유일한 재료다.
    // 늘 켜져 있으면 아무것도 말하지 않는 것과 같다.
    api.mockResolvedValue([{ ...OFFERING, in_session: false }]);
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("알고리즘및실습")).toBeInTheDocument());
    expect(screen.queryByText("지금 수업 중")).toBeNull();
  });

  it("목록 불러오기가 실패하면 에러 메시지를 보여주고 빈 상태로 착각하게 하지 않는다", async () => {
    api.mockRejectedValue(new ApiError(500, { detail: "서버 오류가 났어요." }));
    render(<MemoryRouter><HomePage /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByText("서버 오류가 났어요.")).toBeInTheDocument());
    expect(screen.queryByText(/등록한 수업이 없어요/)).toBeNull();
  });
});
