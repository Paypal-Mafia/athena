/** 근거를 상자 레이어로 다시 그리는 경로.
 *
 * 사용자 요청: "텍스트 하이라이팅을 박스 레이어 해보자".
 *
 * 이 테스트가 지키는 것은 **그 상자가 예전 하이라이트를 대체하지 않는다**는
 * 것이다. 무엇을 칠할지는 여전히 materialEvidence.js가 정하고 <mark>로 남으며,
 * 상자는 그것을 다시 그리기만 한다. 그래서 사각형을 얻을 수 없는 환경에서는
 * 조용히 예전 모양으로 되돌아가야 하고, 근거가 화면에서 사라지면 안 된다.
 *
 * jsdom에는 레이아웃이 없어 getClientRects()가 늘 비어 있다. 그래서 브라우저가
 * 주는 사각형을 흉내내어 상자를 만드는 경로 자체를 검증한다 — 상자가 화면에서
 * 글자를 정확히 덮는지는 이 층에서 증명할 수 없고, 사람 눈으로 확인할 몫이다.
 */
import { render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import MaterialViewer from "./MaterialViewer";

const { fakePdfjsLib } = vi.hoisted(() => {
  class FakeTextLayer {
    constructor({ textContentSource, container }) {
      this.textContentSource = textContentSource;
      this.container = container;
    }

    async render() {
      const items = this.textContentSource.items.filter((item) => item.str !== undefined);
      this.textDivs = items.map((item) => {
        const div = document.createElement("span");
        div.textContent = item.str;
        this.container.appendChild(div);
        return div;
      });
    }
  }

  return {
    fakePdfjsLib: {
      getDocument: vi.fn(),
      GlobalWorkerOptions: {},
      TextLayer: FakeTextLayer,
    },
  };
});

vi.mock("./pdfWorker", () => ({
  default: vi.fn(() => Promise.resolve(fakePdfjsLib)),
}));

const PAGE_TEXT = "우선순위 큐를 무순리스트로 구현\n실행시간은 O(n)이다";

const MATERIAL = {
  week: 5,
  filename: "5주차.pdf",
  page_count: 3,
  has_file: true,
  file_url: "/api/classes/9/materials/5/file",
  pages: { 1: "우선순위 큐 ADT", 2: PAGE_TEXT, 3: "성능 요약" },
};

function fakePdfDocument(pageText) {
  const page = {
    getViewport: ({ scale }) => ({ width: 100 * scale, height: 140 * scale, scale }),
    render: () => ({ promise: Promise.resolve() }),
    getTextContent: () => Promise.resolve({ items: [{ str: pageText }] }),
  };
  return { getPage: () => Promise.resolve(page) };
}

/** <mark>에만 사각형을 주는 가짜 레이아웃. 원래 구현으로 되돌리는 함수를 준다. */
function stubMarkRects(rects) {
  const original = Element.prototype.getClientRects;
  Element.prototype.getClientRects = function getClientRects() {
    return this.tagName === "MARK" ? rects : [];
  };
  return () => { Element.prototype.getClientRects = original; };
}

const renderViewer = () =>
  render(
    <MaterialViewer material={MATERIAL} page={2} onPageChange={vi.fn()} spans={[[0, 17]]} />,
  );

describe("근거 상자 레이어", () => {
  let restore = () => {};

  beforeEach(() => {
    fakePdfjsLib.getDocument.mockReset();
    fakePdfjsLib.getDocument.mockReturnValue({
      promise: Promise.resolve(fakePdfDocument("우선순위 큐를 무순리스트로 구현")),
    });
  });

  afterEach(() => restore());

  it("사각형을 얻으면 상자를 그리고 예전 형광펜을 끈다", async () => {
    restore = stubMarkRects([{ left: 10, top: 20, width: 40, height: 12 }]);

    const { container } = renderViewer();

    await waitFor(() => expect(container.querySelectorAll(".pdf-highlight-box")).toHaveLength(1));
    expect(container.querySelector(".pdf-text-layer")).toHaveClass("boxed");
    // 근거 자체는 그대로 있어야 한다 — 상자는 표현이지 근거가 아니다.
    expect(container.querySelectorAll("mark")).toHaveLength(1);
  });

  it("같은 줄에서 이어지는 조각은 상자 하나로 합친다", async () => {
    // pdf.js는 띄어쓰기에서도 아이템을 나눈다. 합치지 않으면 단어마다 상자가 뜬다.
    restore = stubMarkRects([
      { left: 10, top: 20, width: 40, height: 12 },
      { left: 52, top: 20, width: 30, height: 12 },
    ]);

    const { container } = renderViewer();

    await waitFor(() => expect(container.querySelector(".pdf-highlight-box")).toBeInTheDocument());
    expect(container.querySelectorAll(".pdf-highlight-box")).toHaveLength(1);
  });

  it("사각형을 못 얻으면 상자를 그리지 않고 예전 형광펜을 그대로 둔다", async () => {
    // 이게 이 변경의 안전장치다. 기하를 못 얻는다고 근거가 사라지면 안 된다.
    const { container } = renderViewer();

    await waitFor(() => expect(container.querySelectorAll("mark")).toHaveLength(1));
    expect(container.querySelectorAll(".pdf-highlight-box")).toHaveLength(0);
    expect(container.querySelector(".pdf-text-layer")).not.toHaveClass("boxed");
  });
});
