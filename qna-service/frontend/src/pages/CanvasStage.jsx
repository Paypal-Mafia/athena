/** 팬·줌 무대. transform 한 겹이 이 화면의 카메라 전부다.
 *
 * 라이브러리를 안 쓰는 이유: 필요한 것이 팬과 줌 둘뿐인데, 캔버스 라이브러리는
 * 선택·미니맵·스냅을 함께 들고 오고 그 안에 pdf.js 캔버스를 끼워 넣으며 싸워야
 * 한다. 여기서 하는 일은 포인터 델타를 view에 더하는 것뿐이다.
 *
 * 좌표 계산은 전부 canvasGeometry.js에 있다 — effect 안에 박힌 기하는 잴 수 없다.
 */
import { useEffect, useRef } from "react";

import { panBy, zoomAt } from "./canvasGeometry";
import "./canvas.css";

// 휠 한 칸에 이 비율만큼 확대한다. 1.0015^100 ≈ 1.16 — 한 번 굴려 16%다.
// 더 키우면 트랙패드에서 한 번에 튀고, 줄이면 휠 마우스로는 굴려도 안 움직인다.
const WHEEL_BASE = 1.0015;

export default function CanvasStage({
  view, onViewChange, onBackgroundPointerDown, onMeasure, children,
}) {
  const stageRef = useRef(null);
  // 끌기 상태를 state가 아니라 ref에 둔다. 포인터가 움직일 때마다 다시 그리면
  // 슬라이드 캔버스까지 함께 그려져 끌기가 끊긴다.
  const dragRef = useRef(null);

  /** 무대 크기를 부모에게 알린다 — 슬라이드를 여기에 맞춰 채우기 때문이다.
   *
   * 무대 element를 가진 것이 이 컴포넌트라 여기서 잰다. ref를 부모로 올리면
   * 부모가 자식의 DOM을 알아야 하고, 팬·줌이 사는 곳과 크기를 재는 곳이 갈린다.
   *
   * 마운트 때 한 번은 반드시 직접 잰다. ResizeObserver에만 맡기면 그것이 없는
   * 환경(jsdom)에서 크기를 영영 모르고, 있는 환경에서도 첫 통지까지 한 프레임을
   * 예전 폭으로 그린다.
   */
  useEffect(() => {
    const box = stageRef.current;
    if (!box || !onMeasure) return undefined;
    const report = () => onMeasure({ width: box.clientWidth, height: box.clientHeight });
    report();
    if (typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(report);
    observer.observe(box);
    return () => observer.disconnect();
    // onMeasure는 매 렌더 새 함수라 참조로 비교하면 관찰자를 매번 다시 만든다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handlePointerDown(event) {
    // 자식(슬라이드·메모) 위에서 시작한 것은 팬이 아니다. 메모를 쓰려고 누른 것이
    // 화면을 끄는 것으로 읽히면 아무것도 못 쓴다.
    if (event.target !== stageRef.current) return;
    if (!event.isPrimary || event.button !== 0) return;

    onBackgroundPointerDown?.(event);
    dragRef.current = { x: event.clientX, y: event.clientY };
    stageRef.current.setPointerCapture?.(event.pointerId);
  }

  function handlePointerMove(event) {
    const from = dragRef.current;
    if (!from) return;
    dragRef.current = { x: event.clientX, y: event.clientY };
    onViewChange(panBy(view, { dx: event.clientX - from.x, dy: event.clientY - from.y }));
  }

  function endDrag(event) {
    if (!dragRef.current) return;
    dragRef.current = null;
    stageRef.current?.releasePointerCapture?.(event.pointerId);
  }

  function handleWheel(event) {
    const box = stageRef.current?.getBoundingClientRect();
    const cursor = {
      x: event.clientX - (box?.left ?? 0),
      y: event.clientY - (box?.top ?? 0),
    };
    onViewChange(zoomAt(view, cursor, WHEEL_BASE ** -event.deltaY));
  }

  return (
    <div
      ref={stageRef}
      className="canvas-stage"
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onWheel={handleWheel}
    >
      <div
        className="canvas-world"
        style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.zoom})` }}
      >
        {children}
      </div>
    </div>
  );
}
