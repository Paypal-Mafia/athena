import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import ConversationPanel from "./ConversationPanel";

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

describe("ConversationPanel", () => {
  it("문답을 시간순으로 보여준다", () => {
    render(<ConversationPanel conversation={ONGOING} />);

    const asked = screen.getAllByText(/정렬/).map((node) => node.textContent);
    expect(asked[0]).toContain("선택 정렬이 왜");
    expect(screen.getByText("removeMin 때문입니다.")).toBeInTheDocument();
    expect(screen.getByText("그쪽은 삽입이 O(n)입니다.")).toBeInTheDocument();
  });

  it("문답을 누르면 onSelect로 넘긴다", () => {
    // 지난 턴의 근거를 자료 위에 다시 띄우기 위한 통로다
    const onSelect = vi.fn();
    render(<ConversationPanel conversation={ONGOING} onSelect={onSelect} />);

    fireEvent.click(screen.getByRole("button", { name: /그럼 삽입 정렬은요/ }));

    expect(onSelect).toHaveBeenCalledWith(ONGOING.questions[1]);
  });

  it("아직 아무것도 묻지 않았으면 안내를 보여준다", () => {
    render(<ConversationPanel conversation={{ ...ONGOING, questions: [] }} />);

    expect(screen.getByText(/막히는 곳을/)).toBeInTheDocument();
  });

  it("대화가 아직 없어도 안내를 보여준다", () => {
    render(<ConversationPanel conversation={null} />);

    expect(screen.getByText(/막히는 곳을/)).toBeInTheDocument();
  });

  it("수업이 끝나고 요약이 나오면 보여준다", () => {
    render(<ConversationPanel conversation={{
      ...ONGOING, is_over: true, summary: "오늘은 정렬 복잡도를 다뤘습니다.",
    }} />);

    expect(screen.getByText("오늘은 정렬 복잡도를 다뤘습니다.")).toBeInTheDocument();
  });

  it("수업이 끝났는데 요약이 아직이면 만드는 중이라고 알린다", () => {
    render(<ConversationPanel conversation={{ ...ONGOING, is_over: true, summary: "" }} />);

    expect(screen.getByText(/정리하고 있어요/)).toBeInTheDocument();
  });

  it("수업 중에는 요약 자리를 만들지 않는다", () => {
    render(<ConversationPanel conversation={ONGOING} />);

    expect(screen.queryByText(/정리하고 있어요/)).not.toBeInTheDocument();
    expect(screen.queryByText(/오늘의 정리/)).not.toBeInTheDocument();
  });
});
