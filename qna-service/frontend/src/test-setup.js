import "@testing-library/jest-dom";

// jsdom에는 스크롤 API가 없다. 브라우저에는 늘 있으므로 코드에 방어를 넣는 대신
// 여기서 채운다 — 근거를 시야로 끌어오는 동작(MaterialViewer.scrollToFirstMark,
// ClassQnaPage.showEvidence)이 테스트에서 TypeError로 터지지 않게 한다.
if (!Element.prototype.scrollTo) Element.prototype.scrollTo = () => {};
if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => {};
