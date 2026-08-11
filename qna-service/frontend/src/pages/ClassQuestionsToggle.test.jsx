/** 하단 "이 수업의 질문"을 접어 작업 공간에 자리를 돌려준다.
 *
 * 사용자 요청: "저번에 말한 history 토글화를 고려해줘".
 *
 * 선배 기록은 이미 접혀 있다(D-35, PastQuestionsToggle.test.jsx). 남아 있던 것이
 * 작업 공간 아래 이 목록인데, 늘 펼쳐져 있어서 스크롤을 내리면 화면이 통째로 지난
 * 문답에 잡아먹혔다. 같은 `<details>` 패턴을 그대로 쓴다.
 *
 * 접힌 채로도 건수를 보여주는 이유는 D-35와 같다 — 펼칠 이유를 모르면 아무도
 * 펼치지 않는다.
 */
import { render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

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

import { api } from "../api";
import ClassQnaPage from "./ClassQnaPage";

const QUESTION = (id, content) => ({
  id, week: 3, content, author_name: "서현정",
  created_at: "2026-09-10T10:00:00+09:00", answer: null, evidence: null,
});

function mockBackend({ count, results, next = null }) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/mine") return Promise.resolve([]);
    if (path === "/semester/current") return Promise.resolve({ year: 2026, semester: "2학기", week: 3 });
    if (path.startsWith("/classes/7/conversations")) return Promise.resolve([]);
    if (path.startsWith("/classes/7/materials")) return Promise.reject(new Error("자료 없음"));
    if (path.startsWith("/classes/7/questions")) return Promise.resolve({ count, next, results });
    return Promise.resolve(null);
  });
}

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={["/classes/7"]}>
      <Routes><Route path="/classes/:id" element={<ClassQnaPage />} /></Routes>
    </MemoryRouter>,
  );

describe("이 수업의 질문 토글", () => {
  // 중괄호를 빼면 mockReset()이 돌려주는 목 함수가 beforeEach의 반환값이 되고,
  // vitest는 그걸 teardown 콜백으로 알고 인자 없이 다시 부른다.
  beforeEach(() => { api.mockReset(); });

  it("기본은 접혀 있다", async () => {
    mockBackend({ count: 2, results: [QUESTION(1, "첫 질문"), QUESTION(2, "둘째 질문")] });

    const { container } = renderPage();

    await waitFor(() => expect(container.querySelector(".class-questions")).toBeInTheDocument());
    expect(container.querySelector(".class-questions")).not.toHaveAttribute("open");
  });

  it("접힌 채로도 몇 건인지 알려준다", async () => {
    mockBackend({ count: 7, results: [QUESTION(1, "첫 질문")] });

    const { container } = renderPage();

    await waitFor(() => expect(container.querySelector(".class-questions")).toBeInTheDocument());
    const summary = container.querySelector(".class-questions > summary");
    expect(within(summary).getByText("7건")).toBeInTheDocument();
    expect(within(summary).getByText("이 수업의 질문")).toBeInTheDocument();
  });

  it("펼치면 질문 목록이 보인다", async () => {
    mockBackend({ count: 1, results: [QUESTION(1, "첫 질문")] });

    const { container } = renderPage();

    await waitFor(() => expect(container.querySelector(".class-questions")).toBeInTheDocument());
    const details = container.querySelector(".class-questions");
    details.open = true;

    expect(within(details).getByText("첫 질문")).toBeInTheDocument();
  });

  it("질문이 하나도 없으면 토글을 그리지 않는다", async () => {
    // 영영 빈 토글은 자리만 먹고 아무것도 주지 않는다.
    mockBackend({ count: 0, results: [] });

    const { container } = renderPage();

    await waitFor(() =>
      expect(screen.getByText("아직 질문이 없어요. 첫 질문을 남겨보세요.")).toBeInTheDocument());
    expect(container.querySelector(".class-questions")).not.toBeInTheDocument();
  });
});
