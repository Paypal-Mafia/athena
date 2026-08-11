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
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
      // 900×506 = 16:9다. 4:3(675)이 아닌 값이어야 "슬라이드 실제 높이를 쓰는가"를
      // 잴 수 있다 — 요즘 강의 PPT는 대부분 16:9다.
      viewport: { transform: [1, 0, 0, 1, 0, 0], scale: 1, width: 900, height: 506 },
    }), 0);
    return <div data-testid="slide" style={{ width: 900, height: 506 }} />;
  },
}));

// 주차마다 쪽수가 다르다. 같으면 "3주차 12쪽으로 갔는가"를 쪽수로 구별할 수 없다.
const MATERIALS = {
  3: { week: 3, filename: "3주차.pdf", page_count: 14, has_file: true,
       file_url: "/api/f3", pages: { 12: "상향식 힙생성" } },
  5: { week: 5, filename: "5주차.pdf", page_count: 3, has_file: true,
       file_url: "/api/f5", pages: { 1: "a", 2: "b", 3: "c" } },
};
const MATERIAL = MATERIALS[5];
const materialFor = (path) => MATERIALS[Number(path.split("/").pop())] ?? null;

const CREATED = {
  id: 7, week: 5, content: "이거 왜 이래?", answer: "ADT입니다.",
  evidence: { week: 5, page: 3, quote: "우선순위 큐는", spans: [] },
  source: "material", sources: [],
};

// 근거가 **다른 주차**에 있는 응답. 크로스위크 사슬의 끝이 이 화면이다.
const CREATED_CROSS = {
  ...CREATED, answer: "상향식이라 O(n)입니다.",
  evidence: { week: 3, page: 12, quote: "상향식 힙생성", spans: [] },
};

/** 메모를 하나 꽂고 질문을 보낸다. 여러 테스트가 같은 다섯 걸음을 밟는다. */
async function askOnSlide(text = "이거 왜 이래?") {
  fireEvent.click(screen.getByTestId("slide"));
  const box = await screen.findByRole("textbox");
  fireEvent.change(box, { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "묻기" }));
}

/** 무대 크기를 잰 척한다.
 *
 * jsdom에는 레이아웃이 없어 clientWidth가 언제나 0이다 — 그것이 곧 "아직 못 쟀다"
 * 분기라서, 이걸 채우지 않으면 무대에 맞추는 계산이 한 번도 안 돌아간다.
 * 클래스로 갈라 무대만 크기를 갖게 한다: 전부에 값을 주면 슬라이드·카드까지
 * 1440으로 보고되어 무엇이 무엇을 잰 건지 알 수 없다.
 */
function stubStageSize(width, height) {
  const pick = (value) => function get() {
    return this.classList?.contains("canvas-stage") ? value : 0;
  };
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(pick(width));
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockImplementation(pick(height));
}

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
      if (path.includes("/materials/")) return Promise.resolve(materialFor(path));
      if (path.includes("/materials")) return Promise.resolve([{ week: 3 }, { week: 5 }]);
      if (path.includes("/semester/")) return Promise.resolve({ week: 5 });
      if (path.includes("/mine")) return Promise.resolve([{ id: 9, name: "자료구조" }]);
      if (path.includes("/questions")) return Promise.resolve(CREATED);
      return Promise.resolve(null);
    });
  });

  // stubStageSize가 프로토타입에 심은 getter를 되돌린다. 남겨두면 다음 테스트가
  // "무대를 못 쟀다" 분기를 못 타고 조용히 다른 경로를 재게 된다.
  afterEach(() => vi.restoreAllMocks());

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

  it("다른 주차 근거를 누르면 그 주차의 그 쪽이 열린다", async () => {
    // 백엔드 크로스위크 사슬(검색→프롬프트→판정→저장→직렬화)의 마지막 칸이다.
    // 주차만 바뀌고 쪽이 1로 되돌아가면 그 사슬 전체가 화면에서 무효가 된다 —
    // setWeek가 자료 로딩 effect를 다시 돌리고 그 effect가 setPage(1)을 하므로,
    // 열 쪽을 ref로 넘기지 않으면 여기서 덮인다.
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.resolve(materialFor(path));
      if (path.includes("/materials")) return Promise.resolve([{ week: 3 }, { week: 5 }]);
      if (path.includes("/semester/")) return Promise.resolve({ week: 5 });
      if (path.includes("/mine")) return Promise.resolve([{ id: 9, name: "자료구조" }]);
      return Promise.resolve(CREATED_CROSS);
    });
    renderPage();
    await screen.findByTestId("slide");
    expect(await screen.findByText("1 / 3")).toBeInTheDocument();
    await askOnSlide("힙생성이 왜 O(n)이야?");

    fireEvent.click(await screen.findByRole("button", { name: /3주차 12쪽/ }));

    // 3주차 자료는 14쪽짜리다. "1 / 14"면 쪽이 덮인 것이고 "12 / 3"이면 주차가
    // 안 바뀐 것이라, 이 한 줄이 둘을 동시에 잡는다.
    expect(await screen.findByText("12 / 14")).toBeInTheDocument();
  });

  it("보고 있는 쪽에 꽂힌 메모만 그린다", async () => {
    // 5주차 1쪽에 꽂은 메모가 다른 슬라이드 위에 떠 있으면 "메모는 꽂힌 자리에
    // 있다"는 이 화면의 전제가 그 자리에서 무너진다.
    renderPage();
    await screen.findByTestId("slide");
    await askOnSlide();
    await screen.findByText("ADT입니다.");

    fireEvent.click(screen.getByRole("button", { name: "다음 쪽" }));

    await waitFor(() =>
      expect(screen.queryByText("ADT입니다.")).not.toBeInTheDocument());
  });

  it("찍은 자리에 핀을 꽂고 메모까지 선을 잇는다", async () => {
    // 핀이 없으면 학생은 자기가 어디를 찍었는지 볼 수 없다 — 가리켜서 묻는다는
    // 이 화면의 논지가 화면에 나타나지 않는다.
    const { container } = renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    await screen.findByRole("textbox");

    expect(container.querySelector(".canvas-pin")).not.toBeNull();
    expect(container.querySelector(".canvas-leaders line")).not.toBeNull();
    // 카드는 슬라이드 폭(900px) 바깥에 선다. 안에 두면 카드 폭 260px이 가리킨
    // 줄의 오른쪽을 통째로 덮는다 — 앵커는 점이 아니라 줄 전체다.
    const card = container.querySelector(".canvas-memo");
    expect(parseFloat(card.style.left)).toBeGreaterThanOrEqual(900);
  });

  it("메모를 슬라이드 실제 높이에 맞춰 놓는다", async () => {
    // SlideBoard 목의 viewport.height는 506(16:9)이다. 4:3으로 하드코딩하면
    // 675 좌표계로 배치되어 v=0.5인 카드가 253이 아니라 337px에 놓인다 —
    // v가 1에 가까우면 카드가 슬라이드 아래로 170px쯤 벗어난다.
    const { container } = renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    await screen.findByRole("textbox");

    await waitFor(() => {
      const card = container.querySelector(".canvas-memo");
      expect(parseFloat(card.style.top)).toBeCloseTo(253, 0);
    });
  });

  it("쪽을 넘긴 직후에 클릭하면 옛 쪽 문장을 앵커로 쓰지 않는다", async () => {
    // 새 쪽이 다 그려져 onReady가 오기 전까지 slideRef는 이전 쪽 items를 들고
    // 있다. 그 사이의 클릭은 anchor.page만 새 쪽이고 anchor.text는 옛 쪽 문장이라,
    // 서버가 엉뚱한 맥락을 받는다. 빈 문자열이 정답이다(글자 없는 자리와 같다).
    renderPage();
    await screen.findByTestId("slide");

    fireEvent.click(screen.getByRole("button", { name: "다음 쪽" }));
    fireEvent.click(screen.getByTestId("slide"));
    const box = await screen.findByRole("textbox");
    fireEvent.change(box, { target: { value: "여긴 뭐야?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    await waitFor(() => {
      const post = api.mock.calls.find(([method]) => method === "POST");
      expect(post[2].anchor).toMatchObject({ page: 2, text: "" });
    });
  });

  it("슬라이드를 무대 폭에 맞춰 키운다", async () => {
    // 이 화면의 요구다: 열면 PDF가 화면에 꽉 찬다. 예전에는 900으로 못 박고
    // zoom 0.8로 열어 실제로는 720px로 떴다 — 무대의 절반이 빈 회색이었다.
    // 1440 − 레인 300 − 여백 48 = 1092.
    stubStageSize(1440, 747);
    const { container } = renderPage();
    await screen.findByTestId("slide");

    await waitFor(() =>
      expect(container.querySelector(".canvas-slide").style.width).toBe("1092px"));
  });

  it("넓힌 슬라이드 밖에 카드를 세운다", async () => {
    // 폭을 키우면서 카드 자리를 함께 옮기지 않으면, 900 기준으로 계산된 카드가
    // 1092px 슬라이드 **안쪽**에 떨어져 가리킨 줄을 덮는다
    stubStageSize(1440, 747);
    const { container } = renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    await screen.findByRole("textbox");

    await waitFor(() => {
      const card = container.querySelector(".canvas-memo");
      expect(parseFloat(card.style.left)).toBeGreaterThanOrEqual(1092);
    });
  });

  it("레인을 낼 수 없는 화면에서는 카드를 슬라이드 위에 얹는다", async () => {
    // 1024 빔 프로젝터: 레인을 지키면 슬라이드가 676px로 쪼그라들어 자료가 안
    // 읽힌다. 그때는 자료가 이기고 카드가 위로 올라간다
    stubStageSize(1024, 706);
    const { container } = renderPage();
    await screen.findByTestId("slide");
    fireEvent.click(screen.getByTestId("slide"));
    await screen.findByRole("textbox");

    await waitFor(() => {
      const slide = parseFloat(container.querySelector(".canvas-slide").style.width);
      const card = parseFloat(container.querySelector(".canvas-memo").style.left);
      expect(slide).toBe(976);
      expect(card).toBeLessThan(slide);
    });
  });

  it("화면 맞추기를 누르면 팬·줌을 되돌린다", async () => {
    // fit이 기본이 되면서 처음 생긴 문제다 — 한 번 굴리면 슬라이드가 무대보다
    // 커져 길을 잃는다. 돌아올 자리가 없으면 데모 중에 복구가 안 된다
    stubStageSize(1440, 747);
    const { container } = renderPage();
    await screen.findByTestId("slide");
    const world = container.querySelector(".canvas-world");
    // fit은 슬라이드의 **실제 높이**가 onReady로 온 뒤에야 최종값이 된다.
    // scale(1)만 보고 붙잡으면 중간값(y=24px)을 정답으로 삼는데, 그 뒤 높이가
    // 도착하며 값이 y=66.5px로 정착한다 — 되돌리기가 멀쩡한데도 어긋나 보인다.
    // 값이 한 번 더 같을 때까지 기다려 정착을 확인한다.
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

  it("자료가 없으면 무엇을 하면 되는지 가르쳐준다", async () => {
    api.mockImplementation((method, path) => {
      if (path.includes("/materials/")) return Promise.reject(new Error("none"));
      return Promise.resolve(path.includes("/mine") ? [] : { week: 5 });
    });
    renderPage();

    expect(await screen.findByText(/강의자료를 올리면/)).toBeInTheDocument();
  });
});
