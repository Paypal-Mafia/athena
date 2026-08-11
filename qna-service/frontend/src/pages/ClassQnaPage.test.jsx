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
  seniors = [],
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
    if (path === "/classes/7/related-offerings")
      return Promise.resolve(seniors.length ? [{ id: 70, year: 2025, semester: "2학기" }] : []);
    if (path.startsWith("/classes/70/related-questions"))
      return Promise.resolve({ count: seniors.length, results: seniors });
    return Promise.resolve(null);
  });
}

const SENIOR = {
  id: 81, week: 3, content: "무순리스트면 removeMin이 느리지 않나요?",
  answer: "느립니다 — O(n)입니다.",
  evidence: { week: 3, page: 2, quote: "우선순위 큐를 무순리스트로 구현", spans: [[0, 17]] },
  source: "material", sources: [],
};

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={["/class/7"]}>
      <Routes>
        <Route path="/class/:id" element={<ClassQnaPage />} />
      </Routes>
    </MemoryRouter>,
  );

/** 질문 보내기. 예전 라벨은 「질문하기」였는데, 대화형이 되면서 화살표 버튼이
 *  됐다 — 눈에 보이는 글자가 없으므로 이름은 aria-label이 짊어진다. */
const send = () => screen.getByRole("button", { name: "질문 보내기" });

describe("ClassQnaPage", () => {
  it("주차 기본값을 학기 API에서 가져온다", async () => {
    mockBackend({ week: 5 });
    renderPage();

    await waitFor(() =>
      expect(screen.getByLabelText(/주차/)).toHaveValue("5"));
  });

  it("아직 아무것도 묻지 않았으면 무엇을 하면 되는지 알려준다", async () => {
    mockBackend({ conversations: [] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/막히는 곳을/)).toBeInTheDocument());
  });

  // ── 스크롤 없는 한 화면 ───────────────────────────────────
  //
  // 수업 중에 쓰는 화면이라 무엇을 찾으러 굴릴 시간이 없다. 자리를 만들려고
  // 지난 문답 목록과 선배 기록 주차 토글을 뺐다 — 둘 다 "지금 이 회차"가
  // 아니라 "쌓인 것"을 보는 물건이고, 그건 복습 화면이 하는 일이다.

  it("쌓인 것을 보는 물건은 이 화면에 두지 않는다", async () => {
    mockBackend();
    renderPage();
    await waitFor(() => screen.getByText(/막히는 곳을/));

    expect(screen.queryByText("이 수업의 질문")).toBeNull();
    expect(screen.queryByText(/선배들이 이 주차에/)).toBeNull();
  });

  it("복습 화면으로 가는 문을 머리띠에 둔다", async () => {
    // 위 둘을 뺐으니 그것들로 가는 길은 어딘가 있어야 한다
    mockBackend();
    renderPage();

    // 보던 주차를 들고 간다 — 건너가서 다시 고르게 하지 않는다
    await waitFor(() => expect(screen.getByRole("link", { name: /복습 보기/ }))
      .toHaveAttribute("href", "/class/7/canvas?week=3"));
  });

  // ── 이 쪽에서 선배들이 막힌 곳 ────────────────────────────
  //
  // 예전 「선배들이 이 주차에 많이 한 질문」 토글은 주차 단위였고, 그래서
  // 12쪽에서 막힌 학생에게 아무 관계 없는 5건을 보여줬다. 지금 보는 쪽으로
  // 좁혀야 값을 한다.

  it("보고 있는 쪽에 선배 질문이 있으면 개수만 띄운다", async () => {
    // 질문 글자는 0이다 — 자리를 상시로 잡아두면 대부분의 쪽에서 빈 칸이 되고
    // 정작 있을 때의 신호가 묻힌다.
    mockBackend({ material: MATERIAL, seniors: [SENIOR] });
    renderPage();
    await waitFor(() => screen.getByText("1 / 3"));

    // 1쪽에는 없다 — 선배 근거는 2쪽이다
    expect(screen.queryByRole("button", { name: /선배 \d+건/ })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "선배 1건" })).toBeInTheDocument());
    expect(screen.queryByText(/removeMin이 느리지/)).toBeNull();
  });

  it("개수를 누르면 그 쪽 선배 질문이 펼쳐진다", async () => {
    mockBackend({ material: MATERIAL, seniors: [SENIOR] });
    const { container } = renderPage();
    await waitFor(() => screen.getByText("1 / 3"));
    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));
    await waitFor(() => screen.getByRole("button", { name: "선배 1건" }));

    fireEvent.click(screen.getByRole("button", { name: "선배 1건" }));

    // 인용문은 자료 본문에도 같은 글자로 있다 — 시트 안으로 좁혀 확인한다
    const sheet = within(container.querySelector(".senior-sheet"));
    expect(sheet.getByText(/removeMin이 느리지/)).toBeInTheDocument();
    // 왜 이 쪽인지를 말해야 한다 — 이 인용문이 내 자료에서 찾아진 것이 이유 전부다
    expect(sheet.getByText(/우선순위 큐를 무순리스트로 구현/)).toBeInTheDocument();
    expect(sheet.getByText(/선배 · 2025-2학기/)).toBeInTheDocument();
  });

  it("쪽을 넘기면 열린 선배 목록을 접는다", async () => {
    // 안 접으면 2쪽 질문 목록이 3쪽 위에 떠서 3쪽의 질문으로 읽힌다
    mockBackend({ material: MATERIAL, seniors: [SENIOR] });
    renderPage();
    await waitFor(() => screen.getByText("1 / 3"));
    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));
    await waitFor(() => screen.getByRole("button", { name: "선배 1건" }));
    fireEvent.click(screen.getByRole("button", { name: "선배 1건" }));

    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));

    await waitFor(() => expect(screen.queryByText(/removeMin이 느리지/)).toBeNull());
  });

  it("자리를 못 찾은 선배 질문도 버리지 않는다", async () => {
    // 실제 데이터에서 지난 학기 답변 대부분이 인용문 없이 쌓여 있었고, 그것을
    // 버리는 동안 선배 기록이 화면에서 통째로 사라졌다. 쪽 없이 두는 것은
    // "다른 PDF의 번호를 내 슬라이드에 붙이는" 실패가 아니다.
    mockBackend({ material: MATERIAL, seniors: [{ ...SENIOR, evidence: null }] });
    const { container } = renderPage();
    await waitFor(() => screen.getByText("1 / 3"));

    // 쪽과 무관하므로 1쪽에서도 이미 세어진다
    await waitFor(() => screen.getByRole("button", { name: "선배 1건" }));
    fireEvent.click(screen.getByRole("button", { name: "선배 1건" }));

    const sheet = within(container.querySelector(".senior-sheet"));
    expect(sheet.getByText(/removeMin이 느리지/)).toBeInTheDocument();
    // 모른다는 사실이 적혀 있어야 한다 — 안 적으면 "이 쪽의 질문"으로 읽힌다
    expect(sheet.getByText(/쪽을 못 찾은 질문 1건/)).toBeInTheDocument();
    expect(sheet.queryByText("이 쪽에서 선배들이 막힌 곳")).toBeNull();
  });

  it("쪽을 찾은 것과 못 찾은 것을 섞지 않는다", async () => {
    // 섞으면 못 찾은 질문이 지금 쪽의 질문으로 읽힌다 — 막으려던 오해 그대로다.
    mockBackend({
      material: MATERIAL,
      seniors: [SENIOR, { ...SENIOR, id: 92, content: "자리를 못 찾은 질문", evidence: null }],
    });
    const { container } = renderPage();
    await waitFor(() => screen.getByText("1 / 3"));
    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));
    await waitFor(() => screen.getByRole("button", { name: "선배 2건" }));
    fireEvent.click(screen.getByRole("button", { name: "선배 2건" }));

    const sheet = within(container.querySelector(".senior-sheet"));
    expect(sheet.getByText("이 쪽에서 선배들이 막힌 곳")).toBeInTheDocument();
    // 못 찾은 것은 그 제목 아래가 아니라 자기 무리 안에 있다
    const lost = within(container.querySelector(".senior-lost"));
    expect(lost.getByText("자리를 못 찾은 질문")).toBeInTheDocument();
    expect(lost.queryByText(/removeMin이 느리지/)).toBeNull();
  });

  it("수업 정보를 머리띠 한 줄에 담는다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() => expect(screen.getByText("알고리즘및실습")).toBeInTheDocument());
    expect(screen.getByText("001분반")).toBeInTheDocument();
    expect(screen.getByText("신동규")).toBeInTheDocument();
    expect(screen.getByText("화 13:00~15:00")).toBeInTheDocument();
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
    // 자료가 실제로 뜬 뒤에 mock을 갈아끼운다. 버튼만 보고 넘어가면 아직
    // 날아가는 중이던 자료 요청이 바뀐 mock을 만나 뷰어가 통째로 사라진다.
    await waitFor(() => screen.getByText("1 / 3"));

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
    fireEvent.click(send());

    // 자료가 근거 쪽으로 옮겨 간다 — 이 이동이 "찾았다"를 보여주는 장면이다
    await waitFor(() => expect(screen.getByText("2 / 3")).toBeInTheDocument());
    // 자료 위에 상자를 그리지 않는다. 교수님 슬라이드 위에 얹히는 모양이
    // 지저분했고, 근거는 답변 말풍선이 인용문으로 말한다.
    expect(container.querySelectorAll("mark")).toHaveLength(0);
    expect(within(container.querySelector(".conversation"))
      .getByText(/우선순위 큐를 무순리스트로 구현/)).toBeInTheDocument();
  });

  it("근거 없는 답변은 보던 페이지를 그대로 둔다", async () => {
    mockBackend({ questions: [], material: MATERIAL });
    const { container } = renderPage();
    // 자료가 실제로 뜬 뒤에 mock을 갈아끼운다. 버튼만 보고 넘어가면 아직
    // 날아가는 중이던 자료 요청이 바뀐 mock을 만나 뷰어가 통째로 사라진다.
    await waitFor(() => screen.getByText("1 / 3"));

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({ ...UNANSWERED, id: 9, week: 3,
                            answer: "자료에 없습니다.", evidence: null })
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "퀵 정렬은요?" } });
    fireEvent.click(send());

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
    // 자료가 실제로 뜬 뒤에 mock을 갈아끼운다. 버튼만 보고 넘어가면 아직
    // 날아가는 중이던 자료 요청이 바뀐 mock을 만나 뷰어가 통째로 사라진다.
    await waitFor(() => screen.getByText("1 / 3"));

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
    fireEvent.click(send());
    await waitFor(() => expect(screen.getByText("2 / 3")).toBeInTheDocument());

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
    fireEvent.click(send());

    // 근거 없는 답이 와도 보던 쪽을 그대로 둔다 — 화면이 움직이면 그 움직임을
    // "찾았다"로 읽는다.
    await waitFor(() => expect(within(container.querySelector(".conversation"))
      .getByText(/자료에 없습니다/)).toBeInTheDocument());
    expect(screen.getByText("2 / 3")).toBeInTheDocument();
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
    await waitFor(() => send());

    api.mockImplementation((method, path) =>
      method === "POST" && path === "/classes/7/questions"
        ? Promise.resolve({ ...UNANSWERED, id: 99, week: 3,
                            content: "그럼 삽입 정렬은요?", answer: "그쪽은 O(n)입니다." })
        : Promise.resolve(null));

    fireEvent.change(screen.getByPlaceholderText(/궁금했던 것/),
      { target: { value: "그럼 삽입 정렬은요?" } });
    fireEvent.click(send());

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

  it("답변의 근거 칩을 누르면 그 근거를 자료 위에 다시 띄운다", async () => {
    // 대화가 길어지면 앞의 근거를 되짚고 싶어진다. 다시 묻지 않고 돌아갈 수
    // 있어야 한다 — 다만 누르는 것은 질문이 아니라 답변의 근거 칩이다.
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
      .getByRole("button", { name: "근거 2쪽 보기" }));

    await waitFor(() => expect(screen.getByText("2 / 3")).toBeInTheDocument());
    expect(container.querySelectorAll("mark")).toHaveLength(0);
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
