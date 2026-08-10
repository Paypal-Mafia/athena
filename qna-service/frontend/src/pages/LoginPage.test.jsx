import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api";

const loginMock = vi.fn();
const signupMock = vi.fn();
vi.mock("../auth", () => ({
  useAuth: () => ({ login: loginMock, signup: signupMock }),
}));

import LoginPage from "./LoginPage";

const renderPage = () =>
  render(<MemoryRouter><LoginPage /></MemoryRouter>);

describe("LoginPage", () => {
  it("학번·비밀번호로 login을 호출한다", async () => {
    loginMock.mockResolvedValue({});
    renderPage();

    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20211234" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "로그인" }));

    await waitFor(() => expect(loginMock).toHaveBeenCalledWith("20211234", "pw1234"));
  });

  it("가입 모드로 바꾸면 이름 칸이 생기고 signup을 호출한다", async () => {
    signupMock.mockResolvedValue({});
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20219999" } });
    fireEvent.change(screen.getByLabelText("이름"), { target: { value: "최성재" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(signupMock).toHaveBeenCalledWith("20219999", "pw1234", "최성재"));
  });

  it("백엔드 에러 본문을 화면에 편다", async () => {
    signupMock.mockRejectedValue(
      new ApiError(400, { student_id: ["이미 가입된 학번입니다."] }));
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20211234" } });
    fireEvent.change(screen.getByLabelText("이름"), { target: { value: "서현정" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(screen.getByText(/이미 가입된 학번입니다/)).toBeInTheDocument());
  });
});
