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

const fillSignup = () => {
  fireEvent.click(screen.getByRole("button", { name: "가입하기" }));
  fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20219999" } });
  fireEvent.change(screen.getByLabelText("세종대 포털 비밀번호"), { target: { value: "포털pw" } });
  fireEvent.change(screen.getByLabelText("이름"), { target: { value: "최성재" } });
  fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
};

describe("LoginPage", () => {
  it("학번·비밀번호로 login을 호출한다", async () => {
    loginMock.mockResolvedValue({});
    renderPage();

    fireEvent.change(screen.getByLabelText("학번"), { target: { value: "20211234" } });
    fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "pw1234" } });
    fireEvent.click(screen.getByRole("button", { name: "로그인" }));

    await waitFor(() => expect(loginMock).toHaveBeenCalledWith("20211234", "pw1234"));
  });

  it("가입 모드로 바꾸면 이름·포털 비밀번호 칸이 생기고 signup을 호출한다", async () => {
    signupMock.mockResolvedValue({});
    renderPage();

    fillSignup();
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(signupMock).toHaveBeenCalledWith("20219999", "pw1234", "최성재", "포털pw"));
  });

  it("로그인 모드에는 포털 비밀번호 칸이 없다", () => {
    renderPage();

    expect(screen.queryByLabelText("세종대 포털 비밀번호")).toBeNull();
  });

  it("두 비밀번호 칸이 서로 다른 칸임을 화면이 말해 준다", () => {
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "가입하기" }));

    // 같은 화면에 비밀번호 칸이 둘이라 어느 쪽인지 설명이 없으면 반드시 헷갈린다
    expect(screen.getByText(/저장하지 않아요/)).toBeInTheDocument();
    expect(screen.getByText(/포털 비밀번호와 달라도 됩니다/)).toBeInTheDocument();
  });

  it("백엔드 에러 본문을 화면에 편다", async () => {
    signupMock.mockRejectedValue(
      new ApiError(400, { student_id: ["이미 가입된 학번입니다."] }));
    renderPage();

    fillSignup();
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(screen.getByText(/이미 가입된 학번입니다/)).toBeInTheDocument());
  });

  it("세종대 확인 불가(503)는 비밀번호 탓으로 보이지 않는 문장으로 뜬다", async () => {
    signupMock.mockRejectedValue(new ApiError(503, {
      detail: "세종대 확인 서버에 지금 연결할 수 없어요. 잠시 후 다시 시도해 주세요.",
    }));
    renderPage();

    fillSignup();
    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(screen.getByText(/잠시 후 다시 시도해 주세요/)).toBeInTheDocument());
  });
});
