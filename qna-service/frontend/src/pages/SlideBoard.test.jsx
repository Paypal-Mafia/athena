/** 캔버스의 슬라이드. PdfPage보다 단순하다 — 투명 텍스트 레이어를 안 만든다.
 *
 * jsdom은 canvas 래스터화를 못 하므로 pdfWorker를 통째로 모킹한다. 여기 로직은
 * 실제 렌더 여부와 무관하게 끝까지 실행된다(MaterialViewer.test.jsx와 같은 방식).
 */
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import SlideBoard from "./SlideBoard";

const { fakePdfjsLib } = vi.hoisted(() => ({
  fakePdfjsLib: { getDocument: vi.fn(), GlobalWorkerOptions: {} },
}));

vi.mock("./pdfWorker", () => ({ default: vi.fn(() => Promise.resolve(fakePdfjsLib)) }));

const ITEMS = [{ str: "우선순위 큐 ADT", transform: [12, 0, 0, 12, 40, 112], width: 120 }];

function fakePdf() {
  const page = {
    getViewport: ({ scale }) => ({
      width: 800 * scale, height: 600 * scale, scale,
      transform: [scale, 0, 0, -scale, 0, 600 * scale],
    }),
    render: () => ({ promise: Promise.resolve() }),
    getTextContent: () => Promise.resolve({ items: ITEMS }),
  };
  return { getPage: () => Promise.resolve(page) };
}

describe("SlideBoard", () => {
  beforeEach(() => {
    fakePdfjsLib.getDocument.mockReset();
    fakePdfjsLib.getDocument.mockReturnValue({ promise: Promise.resolve(fakePdf()) });
  });

  it("불러오는 동안 자리를 알려준다", () => {
    // 빈 화면은 로딩 상태가 아니다. 아무 말도 없으면 고장으로 읽힌다
    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={vi.fn()} onError={vi.fn()} />);

    expect(screen.getByText(/불러오는 중/)).toBeInTheDocument();
  });

  it("텍스트 아이템과 뷰포트를 넘겨준다", async () => {
    // 앵커 추출에 필요한 것은 DOM이 아니라 이 데이터다
    const onReady = vi.fn();
    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={onReady} onError={vi.fn()} />);

    await waitFor(() => expect(onReady).toHaveBeenCalled());
    const { items, viewport } = onReady.mock.calls[0][0];
    expect(items).toHaveLength(1);
    expect(viewport.width).toBeGreaterThan(0);
    expect(viewport.transform).toHaveLength(6);
  });

  it("투명 텍스트 레이어를 만들지 않는다", async () => {
    // 이게 없어서 줌에서 좌표가 어긋나는 위험이 코드 자체로 사라진다
    const { container } = render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                                             onReady={vi.fn()} onError={vi.fn()} />);

    await waitFor(() => expect(container.querySelector("canvas")).toBeInTheDocument());
    expect(container.querySelector(".pdf-text-layer")).toBeNull();
    expect(container.querySelectorAll("mark")).toHaveLength(0);
  });

  it("불러오지 못하면 알린다", async () => {
    const onError = vi.fn();
    fakePdfjsLib.getDocument.mockReturnValue({ promise: Promise.reject(new Error("boom")) });

    render(<SlideBoard fileUrl="/f.pdf" page={1} width={800}
                       onReady={vi.fn()} onError={onError} />);

    await waitFor(() => expect(onError).toHaveBeenCalled());
  });
});
