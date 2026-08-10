import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import MaterialViewer from "./MaterialViewer";

// jsdom은 PDF를 실제로 래스터화할 수 없으니 pdfWorker(pdfjs-dist를 불러오는
// 모듈)를 통째로 얕게 모킹한다. TextLayer는 pdf.js가 실제로 하는 일 중 우리
// 코드가 의존하는 부분만 흉내낸다 — textContentSource.items를 순서대로
// container에 span으로 붙이고 textDivs로 돌려준다. 이 정도로 얕아야 하이라이트
// 매칭이 깨지면(예: 엉뚱한 아이템에 mark를 붙이면) 테스트가 실패한다.
// vi.mock 팩토리는 다른 모듈보다 먼저 끌어올려지므로, 팩토리가 참조하는 값은
// vi.hoisted로 함께 끌어올려야 한다(그냥 바깥 const를 참조하면 초기화 전
// 접근 오류가 난다).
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

function fakePdfDocument(pageText) {
  const page = {
    getViewport: ({ scale }) => ({ width: 100 * scale, height: 140 * scale, scale }),
    render: () => ({ promise: Promise.resolve() }),
    getTextContent: () => Promise.resolve({ items: [{ str: pageText }] }),
  };
  return { getPage: () => Promise.resolve(page) };
}

const MATERIAL = {
  week: 5,
  filename: "5주차.pdf",
  page_count: 3,
  pages: {
    1: "우선순위 큐 ADT",
    2: "우선순위 큐를 무순리스트로 구현\n실행시간은 O(n)이다",
    3: "성능 요약",
  },
};

const renderViewer = (props = {}) =>
  render(
    <MaterialViewer
      material={MATERIAL}
      page={1}
      onPageChange={vi.fn()}
      spans={[]}
      {...props}
    />,
  );

describe("MaterialViewer", () => {
  it("현재 페이지의 자료 본문을 보여준다", () => {
    renderViewer({ page: 3 });

    expect(screen.getByText("성능 요약")).toBeInTheDocument();
  });

  it("근거 구간을 강조 표시한다", () => {
    const { container } = renderViewer({ page: 2, spans: [[0, 17]] });

    const marks = container.querySelectorAll("mark");
    expect(marks).toHaveLength(1);
    expect(marks[0]).toHaveTextContent("우선순위 큐를 무순리스트로 구현");
  });

  it("근거가 여러 구간이면 각각 강조한다", () => {
    // 모델이 떨어진 두 곳을 인용했을 때 서버가 조각으로 쪼개 내려준다
    const { container } = renderViewer({ page: 2, spans: [[0, 8], [18, 22]] });

    expect(container.querySelectorAll("mark")).toHaveLength(2);
  });

  it("근거가 없으면 강조 없이 본문만 보여준다", () => {
    const { container } = renderViewer({ page: 2 });

    expect(container.querySelectorAll("mark")).toHaveLength(0);
    expect(screen.getByText(/무순리스트로 구현/)).toBeInTheDocument();
  });

  it("페이지를 넘기면 onPageChange를 부른다", () => {
    const onPageChange = vi.fn();
    renderViewer({ page: 2, onPageChange });

    fireEvent.click(screen.getByRole("button", { name: "다음 페이지" }));

    expect(onPageChange).toHaveBeenCalledWith(3);
  });

  it("첫 페이지에서는 이전으로 갈 수 없다", () => {
    renderViewer({ page: 1 });

    expect(screen.getByRole("button", { name: "이전 페이지" })).toBeDisabled();
  });

  it("마지막 페이지에서는 다음으로 갈 수 없다", () => {
    renderViewer({ page: 3 });

    expect(screen.getByRole("button", { name: "다음 페이지" })).toBeDisabled();
  });

  it("몇 쪽을 보고 있는지 알려준다", () => {
    renderViewer({ page: 2 });

    expect(screen.getByText("2 / 3")).toBeInTheDocument();
  });
});

describe("MaterialViewer — PDF 원본", () => {
  const PDF_URL = "/api/classes/9/materials/5/file";

  beforeEach(() => {
    fakePdfjsLib.getDocument.mockReset();
  });

  it("has_file이 false면 PDF를 시도하지 않고 텍스트로 보여준다", () => {
    const { container } = renderViewer({
      page: 2,
      material: { ...MATERIAL, has_file: false, file_url: null },
      spans: [[0, 17]],
    });

    expect(fakePdfjsLib.getDocument).not.toHaveBeenCalled();
    expect(container.querySelector("canvas")).not.toBeInTheDocument();
    expect(container.querySelectorAll("mark")).toHaveLength(1);
    expect(container.querySelectorAll("mark")[0]).toHaveTextContent("우선순위 큐를 무순리스트로 구현");
  });

  it("has_file이 true면 원본 PDF 로딩을 시도하고, 로딩 중에는 안내를 보여준다", async () => {
    let resolvePromise;
    fakePdfjsLib.getDocument.mockReturnValue({
      promise: new Promise((resolve) => { resolvePromise = resolve; }),
    });

    renderViewer({
      page: 2,
      material: { ...MATERIAL, has_file: true, file_url: PDF_URL },
      spans: [[0, 17]],
    });

    expect(screen.getByText("자료를 불러오는 중…")).toBeInTheDocument();
    // pdf.js 6은 문자열 URL을 거부한다 — { url } 객체여야 한다.
    // 문자열로 부르면 브라우저에서 "expected either `data`, `range`, or `url`
    // parameter."로 죽고 텍스트 폴백으로 떨어진다.
    await waitFor(() =>
      expect(fakePdfjsLib.getDocument).toHaveBeenCalledWith({ url: PDF_URL }));

    // 렌더가 끝나지 않은 채로 테스트가 끝나 다음 테스트로 상태가 새는 일이
    // 없도록 정리해 둔다.
    resolvePromise(fakePdfDocument("우선순위 큐를 무순리스트로 구현"));
    await waitFor(() => expect(screen.queryByText("자료를 불러오는 중…")).not.toBeInTheDocument());
  });

  it("PDF를 실제로 그리고 그 위에 근거를 강조한다", async () => {
    fakePdfjsLib.getDocument.mockReturnValue({
      promise: Promise.resolve(fakePdfDocument("우선순위 큐를 무순리스트로 구현")),
    });

    const { container } = renderViewer({
      page: 2,
      material: { ...MATERIAL, has_file: true, file_url: PDF_URL },
      spans: [[0, 17]],
    });

    await waitFor(() => expect(container.querySelectorAll("mark")).toHaveLength(1));
    expect(container.querySelectorAll("mark")[0]).toHaveTextContent("우선순위 큐를 무순리스트로 구현");
    expect(container.querySelector("canvas")).toBeInTheDocument();
  });

  it("PDF 로딩이 실패하면 텍스트 폴백으로 되돌아가고 안내를 보여준다", async () => {
    fakePdfjsLib.getDocument.mockReturnValue({ promise: Promise.reject(new Error("network")) });

    const { container } = renderViewer({
      page: 2,
      material: { ...MATERIAL, has_file: true, file_url: PDF_URL },
      spans: [[0, 17]],
    });

    await waitFor(() => expect(container.querySelectorAll("mark")).toHaveLength(1));
    expect(container.querySelectorAll("mark")[0]).toHaveTextContent("우선순위 큐를 무순리스트로 구현");
    expect(screen.getByText("원본 PDF를 불러오지 못해 텍스트로 보여드려요.")).toBeInTheDocument();
  });
});
