import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

// auth.jsx/App.jsx가 실제로 다루는 세션 계약(me의 3-상태, signup의 자동 로그인
// 체이닝, logout, RequireAuth 리다이렉트)을 검증한다. 다른 화면 테스트들은
// "../auth"를 통째로 목킹해 이 계약을 한 번도 실행하지 않으므로, 여기서만
// "./api"를 목킹하고 auth.jsx/App.jsx는 실물을 그대로 쓴다.
vi.mock("./api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
  setUnauthorizedHandler: vi.fn(),
}));

import { api, setUnauthorizedHandler } from "./api";
import App from "./App";
import { AuthProvider, useAuth } from "./auth";

// me의 3-상태(undefined=확인 중 / null=비로그인 / 객체=로그인됨)를 그대로 문자열로 드러내는 프로브.
function Probe() {
  const { me, logout } = useAuth();
  if (me === undefined) return <p>세션 확인 중</p>;
  if (me === null) return <p>비로그인</p>;
  return (
    <div>
      <p>로그인됨:{me.name}</p>
      <button onClick={logout}>로그아웃</button>
    </div>
  );
}

function SignupProbe({ sejongPassword }) {
  const { signup, me } = useAuth();
  return (
    <div>
      <button onClick={() => signup("20211234", "pw1234", "서현정", sejongPassword)}>가입</button>
      <p>{me ? `me:${me.name}` : "no-me"}</p>
    </div>
  );
}

describe("AuthProvider / useAuth", () => {
  it("세션 확인이 끝나기 전에는 me가 undefined다 (로딩 상태)", async () => {
    let resolveMe;
    api.mockReturnValue(new Promise((resolve) => { resolveMe = resolve; }));

    render(<AuthProvider><Probe /></AuthProvider>);

    expect(screen.getByText("세션 확인 중")).toBeInTheDocument();

    resolveMe({ student_id: "20211234", name: "서현정" });
    await waitFor(() =>
      expect(screen.getByText("로그인됨:서현정")).toBeInTheDocument());
  });

  it("/auth/me가 실패하면 me가 null(비로그인)이 된다", async () => {
    api.mockRejectedValue(new Error("세션 없음"));

    render(<AuthProvider><Probe /></AuthProvider>);

    await waitFor(() => expect(screen.getByText("비로그인")).toBeInTheDocument());
  });

  it("/auth/me가 성공하면 me가 로그인 사용자 객체가 된다", async () => {
    api.mockResolvedValue({ student_id: "20211234", name: "서현정" });

    render(<AuthProvider><Probe /></AuthProvider>);

    await waitFor(() =>
      expect(screen.getByText("로그인됨:서현정")).toBeInTheDocument());
  });

  it("logout은 /auth/logout을 호출하고 me를 null로 되돌린다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/auth/me") return Promise.resolve({ student_id: "20211234", name: "서현정" });
      if (path === "/auth/logout") return Promise.resolve();
      return Promise.reject(new Error(`unexpected call ${method} ${path}`));
    });

    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() =>
      expect(screen.getByText("로그인됨:서현정")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "로그아웃" }));

    await waitFor(() => expect(screen.getByText("비로그인")).toBeInTheDocument());
    expect(api).toHaveBeenCalledWith("POST", "/auth/logout");
  });

  it("signup은 가입 후 자동으로 login까지 이어서 호출한다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/auth/me") return Promise.reject(new Error("세션 없음"));
      if (path === "/auth/signup") return Promise.resolve();
      if (path === "/auth/login") return Promise.resolve({ student_id: "20211234", name: "서현정" });
      return Promise.reject(new Error(`unexpected call ${method} ${path}`));
    });

    render(<AuthProvider><SignupProbe /></AuthProvider>);
    await waitFor(() => expect(screen.getByText("no-me")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("POST", "/auth/login",
        { student_id: "20211234", password: "pw1234" }));
    await waitFor(() =>
      expect(screen.getByText("me:서현정")).toBeInTheDocument());
    expect(api).toHaveBeenCalledWith("POST", "/auth/signup",
      { student_id: "20211234", password: "pw1234", name: "서현정" });
  });

  it("세종대 포털 비밀번호는 가입 요청에만 실리고, 뒤이은 로그인에는 실리지 않는다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/auth/me") return Promise.reject(new Error("세션 없음"));
      if (path === "/auth/signup") return Promise.resolve();
      if (path === "/auth/login") return Promise.resolve({ student_id: "20211234", name: "서현정" });
      return Promise.reject(new Error(`unexpected call ${method} ${path}`));
    });

    render(<AuthProvider><SignupProbe sejongPassword="포털pw" /></AuthProvider>);
    await waitFor(() => expect(screen.getByText("no-me")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "가입" }));

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("POST", "/auth/signup", {
        student_id: "20211234", password: "pw1234", name: "서현정",
        sejong_password: "포털pw",
      }));
    // 확인은 가입 때 한 번뿐이다 - 자동 로그인이 포털 비밀번호를 다시 들고 가면 안 된다
    expect(api).toHaveBeenCalledWith("POST", "/auth/login",
      { student_id: "20211234", password: "pw1234" });
  });

  it("세션이 도중에 끊기면(api.js의 전역 401 콜백) me를 비운다", async () => {
    api.mockImplementation((method, path) =>
      path === "/auth/me"
        ? Promise.resolve({ student_id: "20211234", name: "서현정" })
        : Promise.reject(new Error(`unexpected call ${method} ${path}`)));

    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() =>
      expect(screen.getByText("로그인됨:서현정")).toBeInTheDocument());

    // api.js가 세션 만료(401)를 발견하면 등록된 핸들러를 부른다 — 여기서는 그
    // 등록이 실제로 me를 지우는 함수인지를 직접 호출해 검증한다. 403(권한
    // 거부)은 api.js가 애초에 이 핸들러를 부르지 않으므로 여기서 재현할 대상이
    // 아니다 — 그 경계는 api.test.js가 검증한다.
    expect(setUnauthorizedHandler).toHaveBeenCalledWith(expect.any(Function));
    const registeredHandler = setUnauthorizedHandler.mock.calls.at(-1)[0];
    registeredHandler();

    await waitFor(() => expect(screen.getByText("비로그인")).toBeInTheDocument());
  });
});

describe("RequireAuth (App.jsx)", () => {
  it("비로그인 상태로 보호된 경로에 들어가면 로그인 화면으로 보낸다", async () => {
    api.mockRejectedValue(new Error("세션 없음"));

    render(<MemoryRouter initialEntries={["/"]}><App /></MemoryRouter>);

    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "로그인" })).toBeInTheDocument());
  });
});
