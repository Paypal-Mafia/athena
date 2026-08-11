import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import QuestionList from "./QuestionList";

const ANSWERED = {
  id: 2, week: 3, content: "퀵정렬 최악 시간복잡도가 왜 n^2인가요?",
  author_name: "최성재", created_at: "2026-09-17T10:00:00+09:00",
  answer: "피벗이 치우치기 때문입니다.",
  evidence: { page: 2, quote: "무순리스트로 구현", spans: [[0, 8]] },
};
const UNANSWERED = {
  id: 1, week: 2, content: "중간고사 범위가 어디까지인가요?",
  author_name: "서현정", created_at: "2026-09-10T10:00:00+09:00",
  answer: null, evidence: null,
};

describe("QuestionList", () => {
  it("답변 유무를 칩으로 구분해 보여준다", () => {
    render(<QuestionList questions={[UNANSWERED, ANSWERED]} />);

    expect(screen.getByText("답변 준비 중")).toBeInTheDocument();
    expect(screen.getByText("답변 완료")).toBeInTheDocument();
  });

  it("문답을 고르면 onSelect로 넘긴다", () => {
    // 지난 문답을 눌러 그 근거를 자료 위에 다시 띄우기 위한 통로다
    const onSelect = vi.fn();
    render(<QuestionList questions={[ANSWERED]} onSelect={onSelect} />);

    fireEvent.click(screen.getByRole("button", { name: /퀵정렬 최악/ }));

    expect(onSelect).toHaveBeenCalledWith(ANSWERED);
  });

  it("onSelect가 없으면 누를 수 있는 요소로 만들지 않는다", () => {
    render(<QuestionList questions={[ANSWERED]} />);

    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("근거가 있는 답변은 몇 쪽이 근거인지 알려준다", () => {
    render(<QuestionList questions={[ANSWERED]} />);

    expect(screen.getByText(/2쪽/)).toBeInTheDocument();
  });

  it("compact 모드는 질문만 보여준다", () => {
    // 작업 공간의 선배 질문 칸은 좁다. 칩·작성자·답변까지 다 그리면 질문 입력이
    // 첫 화면 밖으로 밀려난다 — 실제로 브라우저에서 확인하고 잡은 문제다.
    render(<QuestionList questions={[ANSWERED]} compact />);

    expect(screen.getByText(/퀵정렬 최악/)).toBeInTheDocument();
    expect(screen.queryByText("답변 완료")).not.toBeInTheDocument();
    expect(screen.queryByText(/최성재/)).not.toBeInTheDocument();
    expect(screen.queryByText(/피벗이 치우치기/)).not.toBeInTheDocument();
  });

  it("compact 모드에서도 고를 수 있다", () => {
    const onSelect = vi.fn();
    render(<QuestionList questions={[ANSWERED]} compact onSelect={onSelect} />);

    fireEvent.click(screen.getByRole("button", { name: /퀵정렬 최악/ }));

    expect(onSelect).toHaveBeenCalledWith(ANSWERED);
  });

  const FROM_WEB = {
    id: 3, week: 4, content: "레드블랙 트리가 뭔가요?",
    author_name: "서현정", created_at: "2026-09-18T10:00:00+09:00",
    answer: "균형 이진 탐색 트리입니다.", evidence: null,
    source: "web",
    sources: [{ title: "wikipedia.org", uri: "https://example.test/rbtree" }],
  };

  it("인터넷 검색으로 답한 질문은 그렇다고 밝히고 출처를 건다", () => {
    render(<QuestionList questions={[FROM_WEB]} />);

    expect(screen.getByText("인터넷 검색")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "wikipedia.org" })).toBeInTheDocument();
  });

  it("출처 링크를 문답 버튼 안에 넣지 않는다", () => {
    render(<QuestionList questions={[FROM_WEB]} onSelect={vi.fn()} />);

    expect(screen.getByRole("link", { name: "wikipedia.org" }).closest("button")).toBeNull();
  });

  it("compact 모드에서는 출처를 그리지 않는다", () => {
    // 좁은 칸이다. 질문만 그리는 곳에 출처 목록을 넣으면 자리를 다 먹는다.
    render(<QuestionList questions={[FROM_WEB]} compact />);

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});
