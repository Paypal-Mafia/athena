import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ConversationPanel from "./ConversationPanel";
import { revealStats, setEvidenceFirst } from "./evidenceFirst";

const TURN = (id, content, answer, evidence = null) => ({
  id, week: 5, content, answer, evidence,
  author_name: "서현정", created_at: `2026-09-15T13:0${id}:00+09:00`,
});

const ONGOING = {
  id: 1, week: 5, started_at: "2026-09-15T13:30:00+09:00",
  ends_at: "2026-09-15T15:00:00+09:00", is_over: false, summary: "",
  questions: [
    TURN(1, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다."),
    TURN(2, "그럼 삽입 정렬은요?", "그쪽은 삽입이 O(n)입니다."),
  ],
};

/** 이 패널은 라우터 위에 산다 — 머리말의 「지난 회차는 복습에서」가 링크다. */
const show = (props) => render(
  <MemoryRouter><ConversationPanel classId="1618" {...props} /></MemoryRouter>,
);

describe("ConversationPanel", () => {
  it("문답을 시간순으로 보여준다", () => {
    show({ conversation: ONGOING });

    const asked = screen.getAllByText(/정렬/).map((node) => node.textContent);
    expect(asked[0]).toContain("선택 정렬이 왜");
    expect(screen.getByText("removeMin 때문입니다.")).toBeInTheDocument();
    expect(screen.getByText("그쪽은 삽입이 O(n)입니다.")).toBeInTheDocument();
  });

  it("아직 아무것도 묻지 않았으면 안내를 보여준다", () => {
    show({ conversation: { ...ONGOING, questions: [] } });

    expect(screen.getByText(/막히는 곳을/)).toBeInTheDocument();
  });

  it("대화가 아직 없어도 안내를 보여준다", () => {
    show({ conversation: null });

    expect(screen.getByText(/막히는 곳을/)).toBeInTheDocument();
  });

  it("지난 회차를 어디서 보는지 알려준다", () => {
    // 위로 굴리면 과거가 나올 것 같은 화면이라, 과거가 어디 있는지 말해야 한다.
    show({ conversation: ONGOING });

    expect(screen.getByRole("link", { name: /지난 회차는 복습에서/ }))
      .toHaveAttribute("href", "/class/1618/canvas");
  });

  it("수업이 끝나고 요약이 나오면 보여준다", () => {
    show({ conversation: {
      ...ONGOING, is_over: true, summary: "오늘은 정렬 복잡도를 다뤘습니다.",
    } });

    expect(screen.getByText("오늘은 정렬 복잡도를 다뤘습니다.")).toBeInTheDocument();
  });

  it("수업이 끝났는데 요약이 아직이면 만드는 중이라고 알린다", () => {
    show({ conversation: { ...ONGOING, is_over: true, summary: "" } });

    expect(screen.getByText(/정리하고 있어요/)).toBeInTheDocument();
  });

  it("수업 중에는 요약 자리를 만들지 않는다", () => {
    show({ conversation: ONGOING });

    expect(screen.queryByText(/정리하고 있어요/)).not.toBeInTheDocument();
    expect(screen.queryByText(/오늘의 정리/)).not.toBeInTheDocument();
  });

  // ── 근거로 돌아가기 ────────────────────────────────────────
  //
  // 예전에는 턴 전체가 클릭 버튼이라 질문을 눌러도 근거가 떴다. 근거는 답변의
  // 속성이지 질문의 속성이 아니다 — 이제 답변 안의 칩만 그 일을 한다.

  const GROUNDED_TURN = TURN(
    7, "advanceLast 수행시간이요?", "연결은 O(log n), 순차는 O(1)입니다.",
    { page: 16, quote: "순차 표현에서 advanceLast는 O(1)", spans: [[3, 9]] },
  );

  it("근거 칩을 누르면 그 턴을 onSelect로 넘긴다", () => {
    const onSelect = vi.fn();
    show({ conversation: { ...ONGOING, questions: [GROUNDED_TURN] }, onSelect });

    fireEvent.click(screen.getByRole("button", { name: "근거 16쪽 보기" }));

    expect(onSelect).toHaveBeenCalledWith(GROUNDED_TURN);
  });

  it("근거가 없는 턴에는 근거 칩을 달지 않는다", () => {
    // 없는 자리를 가리키는 버튼을 두면 눌러본 학생이 아무 일도 안 일어난 것을 본다
    show({ conversation: ONGOING, onSelect: vi.fn() });

    expect(screen.queryByRole("button", { name: /근거 .*쪽 보기/ })).toBeNull();
  });

  it("질문 말풍선은 눌리는 물건이 아니다", () => {
    // 질문을 눌러 근거가 뜨던 시절의 어긋남을 되살리지 않는다
    show({ conversation: { ...ONGOING, questions: [GROUNDED_TURN] }, onSelect: vi.fn() });

    expect(screen.getByText("advanceLast 수행시간이요?").closest("button")).toBeNull();
  });

  // ── 기다리는 자리 ──────────────────────────────────────────

  it("보내는 중에는 답이 올 자리를 미리 세운다", () => {
    // 세우지 않으면 보낸 뒤 화면에 아무 일도 안 일어나 보내진 줄 모른다
    show({ conversation: ONGOING, sending: true });

    expect(screen.getByText("답변을 기다리는 중")).toBeInTheDocument();
  });

  it("보내는 중이 아니면 기다리는 자리를 두지 않는다", () => {
    show({ conversation: ONGOING });

    expect(screen.queryByText("답변을 기다리는 중")).toBeNull();
  });

  it("대화가 비어 있어도 보내는 중이면 기다리는 자리를 세운다", () => {
    // 첫 질문이 정확히 이 경우다 — 여기서 안내문만 보이면 보낸 것이 사라진 듯하다
    show({ conversation: { ...ONGOING, questions: [] }, sending: true });

    expect(screen.getByText("답변을 기다리는 중")).toBeInTheDocument();
  });

  // ── 인터넷 검색으로 답한 턴 ────────────────────────────────

  const WEB_TURN = {
    ...TURN(3, "레드블랙 트리가 뭔가요?", "균형 이진 탐색 트리입니다."),
    source: "web",
    sources: [{ title: "wikipedia.org", uri: "https://example.test/rbtree" }],
  };

  it("인터넷 검색으로 답한 턴은 그렇다고 밝히고 출처를 건다", () => {
    show({ conversation: { ...ONGOING, questions: [WEB_TURN] } });

    expect(screen.getByText("인터넷 검색")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "wikipedia.org" })).toBeInTheDocument();
  });

  it("출처 링크를 문답 버튼 안에 넣지 않는다", () => {
    // 버튼 안의 링크는 클릭이 둘 다 걸리고, 자료 페이지가 엉뚱하게 바뀐다
    show({ conversation: { ...ONGOING, questions: [WEB_TURN] }, onSelect: vi.fn() });

    const link = screen.getByRole("link", { name: "wikipedia.org" });
    expect(link.closest("button")).toBeNull();
  });

  it("자료 근거로 답한 턴에는 출처를 붙이지 않는다", () => {
    show({ conversation: ONGOING });

    expect(screen.queryByText("인터넷 검색")).not.toBeInTheDocument();
  });
});

// ── 근거 우선 모드 ──────────────────────────────────────────
//
// 답을 감추는 대신 자료의 그 자리를 먼저 가리킨다. 튜터 연구가 답 누출을 감점으로
// 재는데, 우리는 힌트를 지어내지 않고 검증된 근거를 그대로 힌트로 쓸 수 있다.

describe("근거 우선 모드", () => {
  beforeEach(() => localStorage.clear());

  const GROUNDED = TURN(
    1, "advanceLast 수행시간이요?", "연결은 O(log n), 순차는 O(1)입니다.",
    { page: 16, quote: "순차 표현에서 advanceLast는 O(1)", spans: [] },
  );
  const WITH_EVIDENCE = { ...ONGOING, questions: [GROUNDED] };

  it("꺼져 있으면 답을 그대로 보여준다", () => {
    // 켜지 않으면 화면이 조금도 안 바뀐다 — 서버의 QNA_FAST_MODEL과 같은 규율이다
    show({ conversation: WITH_EVIDENCE });

    expect(screen.getByText("연결은 O(log n), 순차는 O(1)입니다.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "답 보기" })).not.toBeInTheDocument();
  });

  it("켜면 답을 감추고 근거를 먼저 보여준다", () => {
    setEvidenceFirst(true);
    show({ conversation: WITH_EVIDENCE });

    expect(screen.queryByText("연결은 O(log n), 순차는 O(1)입니다.")).not.toBeInTheDocument();
    expect(screen.getByText(/advanceLast는 O\(1\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "답 보기" })).toBeInTheDocument();
  });

  it("답 보기를 누르면 답이 나온다", () => {
    setEvidenceFirst(true);
    show({ conversation: WITH_EVIDENCE });

    fireEvent.click(screen.getByRole("button", { name: "답 보기" }));

    expect(screen.getByText("연결은 O(log n), 순차는 O(1)입니다.")).toBeInTheDocument();
  });

  it("근거가 없는 답변은 감추지 않는다", () => {
    // 가리킬 자리가 없는데 답까지 감추면 화면에 아무것도 남지 않는다.
    // "자료에 없습니다"와 검색으로 답한 턴이 여기 해당한다.
    setEvidenceFirst(true);
    show({ conversation: ONGOING });

    expect(screen.getByText("removeMin 때문입니다.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "답 보기" })).not.toBeInTheDocument();
  });

  it("펼친 비율을 남긴다", () => {
    // 이 모드가 값을 하는지 재려면 "근거만 보고 넘어간 비율"이 있어야 한다
    setEvidenceFirst(true);
    show({ conversation: WITH_EVIDENCE });

    fireEvent.click(screen.getByRole("button", { name: "답 보기" }));

    expect(revealStats()).toEqual({ shown: 1, revealed: 1, rate: 1 });
  });

  it("토글로 켜고 끌 수 있다", () => {
    show({ conversation: WITH_EVIDENCE });

    fireEvent.click(screen.getByLabelText("근거 먼저 보기"));

    expect(screen.getByRole("button", { name: "답 보기" })).toBeInTheDocument();
  });
});
