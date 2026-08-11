/** 캔버스 화면 전체.
 *
 * jsdom에는 레이아웃이 없어 **핀이 화면에서 글자 위에 놓이는지는 이 층에서
 * 증명할 수 없다.** 여기서 재는 것은 배선이다 — 클릭이 메모를 만드는가,
 * 전송이 앵커를 싣는가, 답이 화면에 오는가.
 *
 * 브리프는 @testing-library/user-event를 썼지만 이 프로젝트에 그 패키지가
 * 없다(devDependencies에도, 다른 25개 테스트 파일 어디에도 없음 — 전부
 * fireEvent를 쓴다). 새 런타임 의존성을 금지한 전역 제약의 취지를 devDependency까지
 * 넓게 지키는 쪽을 택해 fireEvent로 옮겼다. 단언은 그대로다.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import CanvasPage from "./CanvasPage";
import { api } from "../api";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal()),
  api: vi.fn(),
}));
// CanvasPage가 렌더하는 Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹한다.
// ClassQnaPage.test.jsx와 같은 이유, 같은 모양이다.
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

vi.mock("./SlideBoard", () => ({
  default: ({ onReady }) => {
    // 실제 pdf.js 대신 앵커 추출이 쓸 데이터만 흘려준다
    const items = [{ str: "우선순위 큐 ADT", transform: [12, 0, 0, 12, 40, 112], width: 120 }];
    setTimeout(() => onReady({
      items,
      viewport: { transform: [1, 0, 0, 1, 0, 0], scale: 1, width: 800, height: 600 },
    }), 0);
    return <div data-testid="slide" style={{ width: 800, height: 600 }} />;
  },
}));

const MATERIAL = { week: 5, filename: "5주차.pdf", page_count: 3, has_file: true,
                   file_url: "/api/f", pages: { 1: "a", 2: "b", 3: "c" } };

const CREATED = {
  id: 7, week: 5, content: "이거 왜 이래?", answer: "ADT입니다.",
  evidence: { week: 5, page: 3, quote: "우선순위 큐는", spans: [] },
  source: "material", sources: [],
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/class/9/canvas"]}>
      <Routes><Route path="/class/:id/canvas" element={<CanvasPage />} /></Routes>
    </MemoryRouter>,
  );
}

describe("CanvasPage", () => {
  beforeEach(() => {
    api.mockReset();
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (path.includes("/semester/")) return Promise.resolve({ week: 5 });
      if (path.includes("/mine")) return Promise.resolve([{ id: 9, name: "자료구조" }]);
      if (path.includes("/questions")) return Promise.resolve(CREATED);
      return Promise.resolve(null);
    });
  });

  it("슬라이드를 클릭하면 메모가 생긴다", async () => {
    renderPage();
    await screen.findByTestId("slide");

    fireEvent.click(screen.getByTestId("slide"));

    expect(await screen.findByRole("textbox")).toBeInTheDocument();
  });

  it("아무것도 안 쓰고 나가면 메모가 안 남는다", async () => {
    // 클릭이 곧 생성이라 실수로 꽂히는 일이 잦다. 쓰레기가 쌓이면 안 된다
    renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    const box = await screen.findByRole("textbox");

    fireEvent.keyDown(box, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("textbox")).not.toBeInTheDocument());
  });

  it("보내면 가리킨 자리를 함께 싣는다", async () => {
    // 이게 이 화면의 존재 이유다. 앵커가 안 실리면 그냥 리스킨이다
    renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));

    const box = await screen.findByRole("textbox");
    fireEvent.change(box, { target: { value: "이거 왜 이래?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    await waitFor(() => {
      const post = api.mock.calls.find(([method]) => method === "POST");
      expect(post[2].anchor).toMatchObject({ week: 5, page: 1 });
      expect(post[2].anchor.text).toContain("우선순위 큐");
      expect(post[2].anchor.u).toBeGreaterThanOrEqual(0);
      expect(post[2].anchor.u).toBeLessThanOrEqual(1);
    });
  });

  it("답이 오면 메모에 붙는다", async () => {
    renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    const box = await screen.findByRole("textbox");
    fireEvent.change(box, { target: { value: "이거 왜 이래?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByText("ADT입니다.")).toBeInTheDocument();
  });

  it("보내는 동안 무슨 일인지 말한다", async () => {
    let settle;
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (method === "POST") return new Promise((resolve) => { settle = resolve; });
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    const box = await screen.findByRole("textbox");
    fireEvent.change(box, { target: { value: "왜?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByText(/자료를 찾는 중/)).toBeInTheDocument();
    settle(CREATED);
  });

  it("실패하면 다시 물을 수 있다", async () => {
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(MATERIAL);
      if (method === "POST") return Promise.reject(new Error("down"));
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    const box = await screen.findByRole("textbox");
    fireEvent.change(box, { target: { value: "왜?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(await screen.findByRole("button", { name: "다시 묻기" })).toBeInTheDocument();
  });

  it("자료가 없으면 무엇을 하면 되는지 가르쳐준다", async () => {
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.reject(new Error("none"));
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();

    expect(await screen.findByText(/강의자료를 올리면/)).toBeInTheDocument();
  });
});
