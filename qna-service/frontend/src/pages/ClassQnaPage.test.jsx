import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  author_name: "서현정", created_at: "2026-09-10T10:00:00+09:00",
  answer: null, evidence: null,
};
const ANSWERED = {
  id: 2, week: 3, content: "퀵정렬 최악 시간복잡도가 왜 n^2인가요?",
  author_name: "최성재", created_at: "2026-09-17T10:00:00+09:00",
  answer: "피벗이 항상 최솟값/최댓값으로 뽑히면 분할이 1:n-1로 치우치기 때문입니다.",
  evidence: null,
};
const MATERIAL = {
  week: 3, filename: "3주차.pdf", page_count: 3,
  pages: {
    1: "우선순위 큐 ADT",
    2: "우선순위 큐를 무순리스트로 구현\n실행시간",
    3: "성능 요약",
  },
};

const CONVERSATION = {
  id: 11, week: 3, started_at: "2026-09-15T13:30:00+09:00",
  ends_at: "2026-09-15T15:00:00+09:00", is_over: false, summary: "",
  questions: [
    { ...UNANSWERED, id: 21, week: 3, content: "선택 정렬이 왜 O(n^2)인가요?",
      answer: "removeMin 때문입니다." },
  ],
};

function mockBackend({
  questions = [UNANSWERED, ANSWERED], week = 3, material = null, conversations = [],
} = {}) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/mine") return Promise.resolve([OFFERING]);
    if (path.startsWith("/classes/7/conversations")) return Promise.resolve(conversations);
    if (path === "/semester/current")
      return Promise.resolve({ year: 2026, semester: "2학기", week });
    if (path === "/classes/7/questions" && method === "GET")
      return Promise.resolve({
        count: questions.length, next: null, previous: null, results: questions,
      });
    if (path === "/classes/7/materials" && method === "GET")
      return Promise.resolve(material ? [{ week: material.week, filename: material.filename,
                                           page_count: material.page_count }] : []);
    if (path.startsWith("/classes/7/materials/") && method === "GET") {
      const asked = Number(path.split("/").pop());
      if (material && material.week === asked) return Promise.resolve(material);
      return Promise.reject(new ApiError(404, { detail: "올린 자료가 없습니다." }));
    }
    if (path === "/classes/7/related-offerings") return Promise.resolve([]);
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
    const { container } = renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    const created = { ...UNANSWERED, id: 9, content: "새 질문입니다" };
    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve(created)
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "새 질문입니다" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    // textarea나 대화 패널의 텍스트로 통과해버리는 함정을 피하려고, 이 수업의
    // 질문 목록 안을 명시적으로 겨냥하고 빈 상태 문구가 사라졌는지도 확인한다.
    await waitFor(() => expect(
      within(container.querySelector(".class-questions")).getByText("새 질문입니다"),
    ).toBeInTheDocument());
    expect(screen.queryByText(/아직 질문이 없어요/)).toBeNull();
  });

  it("질문 목록을 불러오지 못하면 에러 메시지를 보여준다", async () => {
    api.mockImplementation((method, path) => {
      if (path === "/classes/mine") return Promise.resolve([OFFERING]);
      if (path === "/semester/current")
        return Promise.resolve({ year: 2026, semester: "2학기", week: 3 });
      if (path === "/classes/7/materials") return Promise.resolve([]);
      return Promise.reject(new ApiError(500, { detail: "질문을 불러오지 못했어요." }));
    });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/질문을 불러오지 못했어요/)).toBeInTheDocument());
  });

  // ── 강의자료 ──────────────────────────────────────────────

  it("이 주차 자료가 없으면 업로드를 안내한다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/강의자료를 올리면/)).toBeInTheDocument());
  });

  it("원본은 본인만 본다는 것을 화면에 밝힌다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/본인만/)).toBeInTheDocument());
  });

  it("이 주차 자료가 있으면 뷰어에 첫 페이지를 보여준다", async () => {
    mockBackend({ material: MATERIAL });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("우선순위 큐 ADT")).toBeInTheDocument());
    expect(screen.getByText("1 / 3")).toBeInTheDocument();
  });

  it("답변에 근거가 있으면 근거 페이지로 옮기고 그 구간을 강조한다", async () => {
    mockBackend({ questions: [], material: MATERIAL });
    const { container } = renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    const created = {
      id: 9, week: 3, content: "어떻게 구현하나요?", author_name: "서현정",
      created_at: "2026-09-17T10:00:00+09:00",
      answer: "무순리스트로 구현합니다.",
      evidence: { page: 2, quote: "우선순위 큐를 무순리스트로 구현", spans: [[0, 17]] },
    };
    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve(created)
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "어떻게 구현하나요?" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    await waitFor(() => expect(screen.getByText("2 / 3")).toBeInTheDocument());
    const marks = container.querySelectorAll("mark");
    expect(marks).toHaveLength(1);
    expect(marks[0]).toHaveTextContent("우선순위 큐를 무순리스트로 구현");
  });

  it("근거 없는 답변은 보던 페이지를 그대로 둔다", async () => {
    mockBackend({ questions: [], material: MATERIAL });
    const { container } = renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({ ...UNANSWERED, id: 9, week: 3,
                            answer: "자료에 없습니다.", evidence: null })
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "퀵 정렬은요?" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    // 답변은 대화와 목록 양쪽에 나오므로 대화로 좁혀 확인한다
    await waitFor(() =>
      expect(within(container.querySelector(".conversation")).getByText(/자료에 없습니다/))
        .toBeInTheDocument());
    expect(screen.getByText("1 / 3")).toBeInTheDocument();
    expect(container.querySelectorAll("mark")).toHaveLength(0);
  });

  it("근거 없는 답변이 오면 앞선 답변의 강조를 지운다", async () => {
    // 강조가 남아 있으면 "자료에 없습니다"라고 답해놓고 왼쪽에 근거가 켜져 있는
    // 꼴이 된다 — 보는 사람은 그 강조를 새 답변의 근거로 읽는다.
    mockBackend({ questions: [], material: MATERIAL });
    const { container } = renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({
            id: 9, week: 3, content: "어떻게 구현하나요?", author_name: "서현정",
            created_at: "2026-09-17T10:00:00+09:00", answer: "무순리스트로 구현합니다.",
            evidence: { page: 2, quote: "우선순위 큐를 무순리스트로 구현", spans: [[0, 17]] },
          })
        : Promise.resolve(null));
    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "어떻게 구현하나요?" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));
    await waitFor(() => expect(container.querySelectorAll("mark")).toHaveLength(1));

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({
            id: 10, week: 3, content: "퀵 정렬은요?", author_name: "서현정",
            created_at: "2026-09-17T10:01:00+09:00",
            answer: "자료에 없습니다.", evidence: null,
          })
        : Promise.resolve(null));
    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "퀵 정렬은요?" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    await waitFor(() => expect(container.querySelectorAll("mark")).toHaveLength(0));
    expect(screen.getByText("2 / 3")).toBeInTheDocument();   // 페이지는 그대로 둔다
  });

  // ── 이어지는 대화 ─────────────────────────────────────────

  it("이 주차의 대화를 불러와 문답을 보여준다", async () => {
    mockBackend({ conversations: [CONVERSATION] });
    const { container } = renderPage();

    await waitFor(() => expect(api).toHaveBeenCalledWith(
      "GET", "/classes/7/conversations?week=3"));
    await waitFor(() =>
      expect(within(container.querySelector(".conversation"))
        .getByText(/선택 정렬이 왜/)).toBeInTheDocument());
  });

  it("질문을 하면 대화에 이어 붙는다", async () => {
    mockBackend({ questions: [], conversations: [CONVERSATION] });
    const { container } = renderPage();
    await waitFor(() => screen.getByRole("button", { name: "질문하기" }));

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({ ...UNANSWERED, id: 99, week: 3,
                            content: "그럼 삽입 정렬은요?", answer: "그쪽은 O(n)입니다." })
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "그럼 삽입 정렬은요?" } });
    fireEvent.click(screen.getByRole("button", { name: "질문하기" }));

    const panel = () => within(container.querySelector(".conversation"));
    await waitFor(() => expect(panel().getByText("그럼 삽입 정렬은요?")).toBeInTheDocument());
    // 앞선 문답도 그대로 남아 있어야 대화로 읽힌다
    expect(panel().getByText(/선택 정렬이 왜/)).toBeInTheDocument();
  });

  it("수업이 끝나 요약이 오면 보여준다", async () => {
    mockBackend({
      conversations: [{ ...CONVERSATION, is_over: true, summary: "오늘은 정렬을 다뤘습니다." }],
    });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("오늘은 정렬을 다뤘습니다.")).toBeInTheDocument());
  });

  it("주차를 바꾸면 그 주차 대화를 불러온다", async () => {
    mockBackend({ conversations: [CONVERSATION] });
    renderPage();
    await waitFor(() => screen.getByLabelText(/주차/));

    fireEvent.change(screen.getByLabelText(/주차/), { target: { value: "9" } });

    await waitFor(() => expect(api).toHaveBeenCalledWith(
      "GET", "/classes/7/conversations?week=9"));
  });

  it("대화의 문답을 누르면 그 근거를 자료 위에 다시 띄운다", async () => {
    const withEvidence = {
      ...CONVERSATION,
      questions: [{ ...CONVERSATION.questions[0],
                    evidence: { page: 2, quote: "우선순위 큐를 무순리스트로 구현",
                                spans: [[0, 17]] } }],
    };
    mockBackend({ material: MATERIAL, conversations: [withEvidence] });
    const { container } = renderPage();
    await waitFor(() => screen.getByText("1 / 3"));

    fireEvent.click(within(container.querySelector(".conversation"))
      .getByRole("button", { name: /선택 정렬이 왜/ }));

    await waitFor(() => expect(screen.getByText("2 / 3")).toBeInTheDocument());
    expect(container.querySelectorAll("mark")).toHaveLength(1);
  });

  it("주차를 바꾸면 그 주차 자료를 불러온다", async () => {
    mockBackend({ material: MATERIAL });
    renderPage();
    await waitFor(() => screen.getByText("우선순위 큐 ADT"));

    fireEvent.change(screen.getByLabelText(/주차/), { target: { value: "9" } });

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/7/materials/9"));
  });

  it("PDF를 고르면 업로드하고 뷰어가 뜬다", async () => {
    mockBackend();
    renderPage();
    await waitFor(() => screen.getByText(/강의자료를 올리면/));

    const uploaded = [];
    api.mockImplementation((method, path, body) => {
      if (method === "POST" && path === "/classes/7/materials") {
        uploaded.push(body);
        return Promise.resolve({ week: 3, filename: "3주차.pdf", page_count: 3 });
      }
      if (path === "/classes/7/materials/3") return Promise.resolve(MATERIAL);
      return Promise.resolve(null);
    });

    const file = new File(["%PDF-1.4"], "3주차.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText(/강의자료 PDF/), { target: { files: [file] } });

    await waitFor(() => expect(uploaded).toHaveLength(1));
    expect(uploaded[0].get("week")).toBe("3");
    await waitFor(() =>
      expect(screen.getByText("우선순위 큐 ADT")).toBeInTheDocument());
  });
});
