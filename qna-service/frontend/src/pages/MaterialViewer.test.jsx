import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import MaterialViewer from "./MaterialViewer";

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
