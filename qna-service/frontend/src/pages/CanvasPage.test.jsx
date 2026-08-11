/** 복습 화면 전체 — 읽기 전용, 전 페이지 스트림.
 *
 * jsdom에는 레이아웃이 없어 **카드가 화면에서 슬라이드 옆에 놓이는지는 이
 * 층에서 증명할 수 없다.** 여기서 재는 것은 배선이다 — 전 페이지가 서는가,
 * 질문이 제 쪽에 붙는가, 쓰기 조작이 정말로 없는가.
 *
 * user-event를 쓰지 않는다. 이 프로젝트에 그 패키지가 없고(다른 테스트 전부
 * fireEvent를 쓴다), 새 의존성을 금지한 전역 제약의 취지를 devDependency까지
 * 지키는 쪽을 택했다.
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

/** 무대 크기를 잰 척한다. jsdom에는 레이아웃이 없어 clientWidth가 언제나 0이고,
 *  그것이 곧 "아직 못 쟀다" 분기라 채우지 않으면 맞추기 계산이 한 번도 안 돈다. */
function stubStageSize(width, height) {
  const pick = (value) => function get() {
    return this.classList?.contains("canvas-stage") ? value : 0;
  };
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(pick(width));
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockImplementation(pick(height));
}

const renderPage = () => render(
  <MemoryRouter initialEntries={["/class/9/canvas"]}>
    <Routes><Route path="/class/:id/canvas" element={<CanvasPage />} /></Routes>
  </MemoryRouter>,
);

afterEach(() => vi.restoreAllMocks());

describe("복습 화면", () => {
  it("한 주차 전 페이지를 한꺼번에 늘어놓는다", async () => {
    // 한 장씩 넘겨서는 "어디에서 질문이 몰렸나"를 볼 수 없다 — 그게 이 화면이다.
    mockBackend();
    renderPage();

    await waitFor(() => expect(screen.getByTestId("slide-1")).toBeInTheDocument());
    // 쪽 번호가 1~4까지 선다. 자리는 처음부터 다 잡혀 있다.
    for (const number of [1, 2, 3, 4]) {
      expect(screen.getByText(String(number))).toBeInTheDocument();
    }
  });

  it("주차를 좁혀서 질문을 불러온다", async () => {
    // 좁히지 않으면 페이지네이션 20건에 옛 질문이 묻혀 절반만 그려진다
    mockBackend();
    renderPage();

    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("GET", "/classes/9/questions?week=5"));
  });

  // ── 쓰기 조작이 없다 ───────────────────────────────────────

  it("슬라이드를 눌러도 메모가 생기지 않는다", async () => {
    // 이 화면은 읽는 화면이다. 질문은 수업 모드에서만 한다.
    mockBackend();
    renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    fireEvent.click(screen.getByTestId("slide-1"));

    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("자료를 올리는 문을 두지 않는다", async () => {
    // 읽기 전용인데 쓰기 조작이 하나만 남아 있으면 여기서 무언가 만들 수 있다는
    // 오해를 만든다. 자료는 수업 모드에서 올린다.
    mockBackend();
    renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    expect(screen.queryByText(/올리기/)).toBeNull();
  });

  it("수업 모드로 가는 문을 머리띠에 둔다", async () => {
    mockBackend();
    renderPage();

    await waitFor(() => expect(screen.getByRole("link", { name: /수업 모드/ }))
      .toHaveAttribute("href", "/class/9"));
  });

  // ── 질문이 제 쪽에 붙는다 ──────────────────────────────────

  it("질문을 근거 쪽 옆에 세우고 몇 건인지 알린다", async () => {
    mockBackend({ mine: [MY_QUESTION], seniors: [SENIOR_QUESTION] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("피벗을 왜 중간값으로 잡아요?")).toBeInTheDocument());
    expect(screen.getByText("랜덤 피벗이면 최악이 사라지나요?")).toBeInTheDocument();
    expect(screen.getByText("2건")).toBeInTheDocument();
  });

  it("선배 질문에는 어느 학기인지 적는다", async () => {
    // 표면과 글자 둘 다로 "내 것이 아니다"를 말해야 훑어보는 눈이 가른다
    mockBackend({ seniors: [SENIOR_QUESTION] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/선배 · 2025-2학기/)).toBeInTheDocument());
  });

  it("답은 접혀 있고 누르면 펼쳐진다", async () => {
    // 답까지 늘 펼쳐 두면 한 쪽이 카드로 뒤덮여 무엇이 몰렸는지 안 보인다
    mockBackend({ mine: [MY_QUESTION] });
    renderPage();
    await waitFor(() => screen.getByText("피벗을 왜 중간값으로 잡아요?"));

    expect(screen.queryByText("치우침이 줄어요.")).toBeNull();
    fireEvent.click(screen.getByText("피벗을 왜 중간값으로 잡아요?"));

    expect(screen.getByText("치우침이 줄어요.")).toBeInTheDocument();
  });

  it("자리를 못 찾은 내 질문을 버리지 않는다", async () => {
    // 버리면 물어본 적 있는 질문이 사라져, 자기가 안 물어봤다고 믿는다
    mockBackend({ mine: [{ ...MY_QUESTION, id: 22, content: "근거 없는 질문",
                           evidence: null }] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/자리를 못 찾은 질문 1건/)).toBeInTheDocument());
    expect(screen.getByText("근거 없는 질문")).toBeInTheDocument();
  });

  it("자리를 못 찾은 선배 질문은 세우지 않는다", async () => {
    // 쪽 번호로 물러나면 다른 PDF의 번호를 내 슬라이드에 붙이게 된다
    mockBackend({ seniors: [{ ...SENIOR_QUESTION, evidence: null }] });
    renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    expect(screen.queryByText("랜덤 피벗이면 최악이 사라지나요?")).toBeNull();
    expect(screen.queryByText(/자리를 못 찾은/)).toBeNull();
  });

  // ── 카메라 ────────────────────────────────────────────────

  it("화면 맞추기로 돌아올 자리를 남긴다", async () => {
    // 한 번 굴리면 슬라이드가 무대보다 커져 길을 잃는다. 데모 중에 복구가 안 되면 끝이다.
    stubStageSize(1440, 747);
    mockBackend();
    const { container } = renderPage();
    await waitFor(() => screen.getByTestId("slide-1"));

    const world = container.querySelector(".canvas-world");
    let last = null;
    const fitted = await waitFor(() => {
      const now = world.style.transform;
      const prev = last;
      last = now;
      expect(now).toContain("scale(1)");
      expect(now).toBe(prev);
      return now;
    });

    fireEvent.wheel(container.querySelector(".canvas-stage"), { deltaY: -300 });
    expect(world.style.transform).not.toBe(fitted);
    fireEvent.click(screen.getByRole("button", { name: /화면 맞추기/ }));

    expect(world.style.transform).toBe(fitted);
  });

  // ── 빈 상태 ───────────────────────────────────────────────

  it("자료가 없으면 어디서 올리는지 가르쳐준다", async () => {
    mockBackend({ material: null });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/강의자료가 아직 없어요/)).toBeInTheDocument());
    expect(screen.getByRole("link", { name: /수업 모드로 가기/ }))
      .toHaveAttribute("href", "/class/9");
  });
});
