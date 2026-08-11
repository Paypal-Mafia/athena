import "@testing-library/jest-dom";

// jsdom에는 스크롤 API가 없다. 브라우저에는 늘 있으므로 코드에 방어를 넣는 대신
// 여기서 채운다 — 근거를 시야로 끌어오는 동작(MaterialViewer.scrollToFirstMark,
// ClassQnaPage.showEvidence)이 테스트에서 TypeError로 터지지 않게 한다.
if (!Element.prototype.scrollTo) Element.prototype.scrollTo = () => {};
if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => {};

// jsdom에는 PointerEvent 생성자가 없다. fireEvent.pointerDown 등이 window.PointerEvent를
// 못 찾으면 평범한 Event로 떨어지는데, 그 Event는 clientX·button·isPrimary를 옮겨 싣지
// 않는다 — CanvasStage의 "배경 위에서 시작했는가"(event.isPrimary) 판정이 항상 걸려
// 팬이 시작조차 못 했다(CanvasStage.test.jsx). MouseEvent는 clientX/clientY/button을
// 이미 옮겨 싣으므로 그걸 감싸 PointerEvent 고유 속성만 얹는다.
if (typeof PointerEvent === "undefined") {
  global.PointerEvent = class PointerEvent extends MouseEvent {
    constructor(type, params = {}) {
      super(type, params);
      this.pointerId = params.pointerId ?? 1;
      // 기본값은 PointerEventInit 스펙 그대로 false다. true로 채워주면 편하지만,
      // isPrimary를 생략한 테스트가 생겼을 때 CanvasStage의 !isPrimary 관문이
      // 걸러내야 할 케이스를 조용히 통과시킨다 — 게이트를 재려고 만든 폴리필이
      // 게이트를 무력화한다. 실제 브라우저의 마우스 이벤트는 true지만, 여기서
      // 만드는 것은 브라우저 입력이 아니라 생성자 호출이므로 생성자 기본값을 따른다.
      this.isPrimary = params.isPrimary ?? false;
      this.pointerType = params.pointerType ?? "mouse";
    }
  };
}
