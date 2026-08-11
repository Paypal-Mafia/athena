/** 팬·줌 무대.
 *
 * jsdom에는 레이아웃이 없어 **화면에서 실제로 맞는지는 이 층에서 증명할 수
 * 없다.** MaterialViewerBoxes.test.jsx가 같은 한계를 이미 문서화하고 있다.
 * 여기서 재는 것은 "어떤 입력이 어떤 view 변화를 부르는가"라는 배선이고,
 * 그 변화가 맞는지는 canvasGeometry.test.js가 이미 지킨다.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import CanvasStage from "./CanvasStage";

const VIEW = { x: 0, y: 0, zoom: 1 };

const renderStage = (props = {}) => {
  const onViewChange = vi.fn();
  const utils = render(
    <CanvasStage view={VIEW} onViewChange={onViewChange} {...props}>
      <div data-testid="child">슬라이드</div>
    </CanvasStage>,
  );
  return { onViewChange, ...utils };
};

describe("CanvasStage", () => {
  it("자식을 world 안에 그린다", () => {
    renderStage();

    expect(screen.getByTestId("child")).toBeInTheDocument();
  });

  it("view를 transform으로 옮긴다", () => {
    const { container } = render(
      <CanvasStage view={{ x: 10, y: 20, zoom: 2 }} onViewChange={vi.fn()}>
        <div />
      </CanvasStage>,
    );

    expect(container.querySelector(".canvas-world").style.transform)
      .toBe("translate(10px, 20px) scale(2)");
  });

  it("배경을 끌면 팬한다", () => {
    const { container, onViewChange } = renderStage();
    const stage = container.querySelector(".canvas-stage");

    fireEvent.pointerDown(stage, { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerMove(stage, { clientX: 130, clientY: 90 });

    expect(onViewChange).toHaveBeenCalledWith({ x: 30, y: -10, zoom: 1 });
  });

  it("끌기를 놓으면 더 이상 안 따라간다", () => {
    const { container, onViewChange } = renderStage();
    const stage = container.querySelector(".canvas-stage");

    fireEvent.pointerDown(stage, { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerUp(stage, { clientX: 100, clientY: 100 });
    onViewChange.mockClear();
    fireEvent.pointerMove(stage, { clientX: 200, clientY: 200 });

    expect(onViewChange).not.toHaveBeenCalled();
  });

  it("휠을 굴리면 줌한다", () => {
    const { container, onViewChange } = renderStage();

    fireEvent.wheel(container.querySelector(".canvas-stage"),
                    { deltaY: -100, clientX: 0, clientY: 0 });

    expect(onViewChange).toHaveBeenCalled();
    expect(onViewChange.mock.calls[0][0].zoom).toBeGreaterThan(1);
  });

  it("자식 위에서 시작한 끌기는 팬이 아니다", () => {
    // 메모를 쓰려고 누른 것이 화면을 끄는 것으로 읽히면 아무것도 못 쓴다
    const { onViewChange } = renderStage();

    fireEvent.pointerDown(screen.getByTestId("child"),
                          { clientX: 100, clientY: 100, button: 0, isPrimary: true });
    fireEvent.pointerMove(screen.getByTestId("child"), { clientX: 200, clientY: 200 });

    expect(onViewChange).not.toHaveBeenCalled();
  });

  it("배경을 누르면 알려준다", () => {
    // 쓰다 만 메모를 닫는 신호다
    const onBackgroundPointerDown = vi.fn();
    const { container } = renderStage({ onBackgroundPointerDown });

    fireEvent.pointerDown(container.querySelector(".canvas-stage"),
                          { clientX: 5, clientY: 5, button: 0, isPrimary: true });

    expect(onBackgroundPointerDown).toHaveBeenCalled();
  });
});
