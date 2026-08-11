/** 복습 화면 — 읽기 전용, 쪽이 격자로 펼쳐진다.
 *
 * jsdom에는 레이아웃이 없다. 그래서 **격자가 화면에서 실제로 몇 열로 접히는지는
 * 이 층에서 증명할 수 없고**, 여기서 재는 것은 배선이다 — 전 쪽이 서는가, 쪽을
 * 누르면 그 쪽 질문이 펼쳐지는가, 끌면 굴러가는가, 쓰기 조작이 정말로 없는가.
 *
 * 레이아웃이 없다는 것이 여기서는 한 걸음 더 걸린다: 칸 폭을 격자 폭에서 나눠
 * 계산하는데 clientWidth가 언제나 0이라, 재는 척하지 않으면 슬라이드가 한 장도
 * 안 그려진다. stubGridWidth가 그 일을 한다.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import CanvasPage from "./CanvasPage";
import { api } from "../api";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal()),
  api: vi.fn(),
}));
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

vi.mock("./SlideBoard", () => ({
  default: ({ page, onReady }) => {
    setTimeout(() => onReady({
      items: [],
      // 900×506 = 16:9. 4:3(675)이 아닌 값이어야 "실제 비율을 쓰는가"를 잴 수 있다.
      viewport: { transform: [1, 0, 0, 1, 0, 0], scale: 1, width: 900, height: 506 },
    }), 0);
    return <div data-testid={`slide-${page}`} />;
  },
}));

const MATERIAL = {
  week: 5, filename: "5주차.pdf", page_count: 4, has_file: true,
  file_url: "/api/f5", pages: { 1: "a", 2: "b", 3: "c", 4: "d" },
};

const MY_QUESTION = {
  id: 21, week: 5, content: "피벗을 왜 중간값으로 잡아요?", answer: "치우침이 줄어요.",
  anchor: null, evidence: { week: 5, page: 2, quote: "피벗", spans: [[0, 2]] },
  source: "material", sources: [],
};

const SENIOR_QUESTION = {
  id: 91, week: 5, content: "랜덤 피벗이면 최악이 사라지나요?",
  answer: "사라지진 않아요.", evidence: { week: 5, page: 2, quote: "랜덤", spans: [[0, 2]] },
  source: "material", sources: [],
};

const OFFERING = {
  id: 9, year: 2026, semester: "2학기", section: "001", dept: "컴퓨터공학과",
  name: "알고리즘및실습", professor: "신동규", schedule: "화 13:00~15:00",
};

function mockBackend({ material = MATERIAL, mine = [], seniors = [] } = {}) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/mine") return Promise.resolve([OFFERING]);
    if (path === "/semester/current")
      return Promise.resolve({ year: 2026, semester: "2학기", week: 5 });
    if (path === "/classes/9/materials") return Promise.resolve([{ week: 5 }]);
    if (path.startsWith("/classes/9/materials/"))
      return material ? Promise.resolve(material) : Promise.reject(new Error("404"));
    if (path.startsWith("/classes/9/questions"))
      return Promise.resolve({ count: mine.length, results: mine });
    if (path === "/classes/9/related-offerings")
      return Promise.resolve(seniors.length ? [{ id: 90, year: 2025, semester: "2학기" }] : []);
    if (path.startsWith("/classes/90/related-questions"))
      return Promise.resolve({ count: seniors.length, results: seniors });
    return Promise.resolve(null);
  });
}

/** 격자 폭을 잰 척한다. 이걸 안 하면 칸 폭이 0이라 슬라이드가 한 장도 안 그려진다. */
function stubGridWidth(width) {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(function get() {
    return this.classList?.contains("review-grid") ? width : 0;
  });
}

const renderPage = (entry = "/class/9/canvas") => render(
  <MemoryRouter initialEntries={[entry]}>
    <Routes><Route path="/class/:id/canvas" element={<CanvasPage />} /></Routes>
  </MemoryRouter>,
);

afterEach(() => vi.restoreAllMocks());

describe("복습 화면", () => {
  it("한 주차 전 쪽을 격자로 펼친다", async () => {
    // 한 장씩 넘겨서는 "어디에서 질문이 몰렸나"를 볼 수 없다 — 그게 이 화면이다.
    stubGridWidth(1000);
    mockBackend();
    renderPage();

    await waitFor(() => expect(screen.getByTestId("slide-1")).toBeInTheDocument());
    for (const number of [1, 2, 3, 4]) {
      expect(screen.getByRole("button", { name: new RegExp(`^${number}쪽`) }))
        .toBeInTheDocument();
    }
  });

  it("주차를 좁혀서 질문을 불러온다", async () => {
    // 좁히지 않으면 페이지네이션 20건에 옛 질문이 묻혀 절반만 그려진다
    stubGridWidth(1000);
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/9/questions?week=5"));
  });

  it("주소가 주차를 들고 있으면 그 주차를 연다", async () => {
    // 수업 모드에서 5주차를 보다 건너오면 여기도 5주차여야 한다
    stubGridWidth(1000);
    mockBackend();
    renderPage("/class/9/canvas?week=9");

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/9/materials/9"));
    // 주소에 값이 있으면 학기 API의 짐작을 쓰지 않는다
    expect(api).not.toHaveBeenCalledWith("GET", "/semester/current");
  });

  it("보던 주차를 들고 수업 모드로 건너간다", async () => {
    stubGridWidth(1000);
    mockBackend();
    renderPage("/class/9/canvas?week=9");

    await waitFor(() => expect(screen.getByRole("link", { name: /수업 모드/ }))
      .toHaveAttribute("href", "/class/9?week=9"));
  });

  // ── 쓰기 조작이 없다 ───────────────────────────────────────

  it("자료를 올리는 문을 두지 않는다", async () => {
    // 읽기 전용인데 쓰기 조작이 하나만 남아 있으면 여기서 무언가 만들 수 있다는
    // 오해를 만든다. 자료는 수업 모드에서 올린다.
    stubGridWidth(1000);
    mockBackend();
    renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    expect(screen.queryByText(/올리기/)).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  // ── 쪽을 누르면 그 쪽 질문 ─────────────────────────────────

  it("쪽마다 질문이 몇 건인지 알린다", async () => {
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION], seniors: [SENIOR_QUESTION] });
    renderPage();

    await waitFor(() => expect(screen.getByText("2건")).toBeInTheDocument());
    // 아직 아무것도 펼치지 않았다 — 격자가 질문 글자로 뒤덮이면 밀도가 안 보인다
    expect(screen.queryByText("피벗을 왜 중간값으로 잡아요?")).toBeNull();
  });

  it("쪽을 누르면 그 쪽 질문이 펼쳐진다", async () => {
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION], seniors: [SENIOR_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("2건"));

    fireEvent.click(screen.getByRole("button", { name: /^2쪽/ }));

    expect(screen.getByText("피벗을 왜 중간값으로 잡아요?")).toBeInTheDocument();
    expect(screen.getByText("치우침이 줄어요.")).toBeInTheDocument();
    expect(screen.getByText("랜덤 피벗이면 최악이 사라지나요?")).toBeInTheDocument();
  });

  it("선배 질문에는 어느 학기인지 적는다", async () => {
    // 표면과 글자 둘 다로 "내 것이 아니다"를 말해야 훑어보는 눈이 가른다
    stubGridWidth(1000);
    mockBackend({ seniors: [SENIOR_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("1건"));

    fireEvent.click(screen.getByRole("button", { name: /^2쪽/ }));

    expect(screen.getByText(/선배 · 2025-2학기/)).toBeInTheDocument();
  });

  it("같은 쪽을 다시 누르면 접힌다", async () => {
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("1건"));
    fireEvent.click(screen.getByRole("button", { name: /^2쪽/ }));

    fireEvent.click(screen.getByRole("button", { name: /^2쪽/ }));

    expect(screen.queryByText("피벗을 왜 중간값으로 잡아요?")).toBeNull();
  });

  it("질문이 없는 쪽을 눌러도 그렇다고 말해준다", async () => {
    // 아무 일도 안 일어나면 눌러본 사람은 화면이 고장난 줄 안다
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    fireEvent.click(screen.getByRole("button", { name: /^3쪽/ }));

    expect(screen.getByText(/아직 질문이 없어요/)).toBeInTheDocument();
  });

  it("자리를 못 찾은 내 질문을 버리지 않는다", async () => {
    // 버리면 물어본 적 있는 질문이 사라져, 자기가 안 물어봤다고 믿는다
    stubGridWidth(1000);
    mockBackend({ mine: [{ ...MY_QUESTION, id: 22, content: "근거 없는 질문",
                           evidence: null }] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/자리를 못 찾은 질문 1건/)).toBeInTheDocument());
    expect(screen.getByText("근거 없는 질문")).toBeInTheDocument();
  });

  it("자리를 못 찾은 선배 질문은 어느 쪽에도 붙이지 않는다", async () => {
    // 쪽 번호로 물러나면 다른 PDF의 번호를 내 슬라이드에 붙이게 된다
    stubGridWidth(1000);
    mockBackend({ seniors: [{ ...SENIOR_QUESTION, evidence: null }] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/어느 쪽인지 못 찾았어요/)).toBeInTheDocument());
    // 어느 칸에도 건수 배지가 붙지 않는다
    expect(screen.queryByText("1건")).toBeNull();
  });

  it("자리를 못 찾았어도 선배 질문을 버리지는 않는다", async () => {
    // 막아야 하는 것은 "다른 PDF의 쪽 번호를 내 슬라이드에 붙이는 일"이고,
    // 쪽 없이 목록으로 두는 것은 그 실패가 아니다 — 아무 쪽도 주장하지 않는다.
    stubGridWidth(1000);
    mockBackend({ seniors: [{ ...SENIOR_QUESTION, evidence: null }] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("랜덤 피벗이면 최악이 사라지나요?")).toBeInTheDocument());
    // 모른다는 사실이 적혀 있어야 한다 — 안 적으면 "이 자료 어딘가"로 읽는다
    expect(screen.getByText(/쪽을 짐작해 붙이지 않고/)).toBeInTheDocument();
  });

  it("자료가 없어도 선배 질문은 보여준다", async () => {
    // 자료를 아직 안 올린 상태가 정확히 이 경우다. 격자가 없다고 선배 기록까지
    // 사라지면, 학생은 선배가 아무 질문도 안 했다고 읽는다.
    mockBackend({ material: null, seniors: [{ ...SENIOR_QUESTION, evidence: null }] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("랜덤 피벗이면 최악이 사라지나요?")).toBeInTheDocument());
    expect(screen.getByText(/강의자료가 아직 없어요/)).toBeInTheDocument();
  });

  // ── 끌어서 굴리기 ─────────────────────────────────────────

  it("쪽 위에서 끌어도 화면이 굴러간다", async () => {
    // 예전 무대는 배경에서만 끌 수 있었고, 내용이 덮은 자리에서는 그마저 안 먹었다.
    // 읽기 전용이라 슬라이드 위에서 따로 할 일이 없으니 거기서도 끌려야 한다.
    stubGridWidth(1000);
    mockBackend();
    const { container } = renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));
    const box = container.querySelector(".review-scroll");
    box.scrollTop = 100;

    const cell = screen.getByRole("button", { name: /^1쪽/ });
    fireEvent.pointerDown(cell, { isPrimary: true, button: 0, clientX: 50, clientY: 200,
                                  pointerId: 1 });
    fireEvent.pointerMove(cell, { clientX: 50, clientY: 120, pointerId: 1 });

    expect(box.scrollTop).toBe(180);   // 위로 80px 끌면 80px 더 내려간다
  });

  it("끌고 나서 손을 떼면 쪽이 펼쳐지지 않는다", async () => {
    // 끌기와 클릭이 같은 손짓이라, 삼키지 않으면 굴릴 때마다 뭔가 열린다
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("1건"));

    const cell = screen.getByRole("button", { name: /^2쪽/ });
    fireEvent.pointerDown(cell, { isPrimary: true, button: 0, clientX: 50, clientY: 200,
                                  pointerId: 1 });
    fireEvent.pointerMove(cell, { clientX: 50, clientY: 120, pointerId: 1 });
    fireEvent.pointerUp(cell, { clientX: 50, clientY: 120, pointerId: 1 });
    fireEvent.click(cell);

    expect(screen.queryByText("피벗을 왜 중간값으로 잡아요?")).toBeNull();
  });

  it("조금 움직인 것은 끌기가 아니라 누른 것이다", async () => {
    // 손은 완벽하게 가만히 있지 못한다. 1~2px에 클릭이 죽으면 못 누르는 화면이 된다.
    stubGridWidth(1000);
    mockBackend({ mine: [MY_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("1건"));

    const cell = screen.getByRole("button", { name: /^2쪽/ });
    fireEvent.pointerDown(cell, { isPrimary: true, button: 0, clientX: 50, clientY: 200,
                                  pointerId: 1 });
    fireEvent.pointerMove(cell, { clientX: 52, clientY: 198, pointerId: 1 });
    fireEvent.pointerUp(cell, { clientX: 52, clientY: 198, pointerId: 1 });
    fireEvent.click(cell);

    expect(screen.getByText("피벗을 왜 중간값으로 잡아요?")).toBeInTheDocument();
  });

  // ── 쪽 크기 ───────────────────────────────────────────────

  it("쪽 크기를 고르면 한 줄에 놓는 수가 바뀐다", async () => {
    stubGridWidth(1000);
    mockBackend();
    const { container } = renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    fireEvent.click(screen.getByRole("button", { name: "크게" }));

    expect(container.querySelector(".review-grid").style.gridTemplateColumns)
      .toBe("repeat(2, minmax(0, 1fr))");
  });

  // ── 빈 상태 ───────────────────────────────────────────────

  it("자료가 없으면 어디서 올리는지 가르쳐준다", async () => {
    mockBackend({ material: null });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/강의자료가 아직 없어요/)).toBeInTheDocument());
    expect(screen.getByRole("link", { name: /수업 모드로 가기/ }))
      .toHaveAttribute("href", "/class/9?week=5");
  });
});
