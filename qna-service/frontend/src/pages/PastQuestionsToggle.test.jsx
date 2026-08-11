import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {},
  flattenErrors: () => "",
}));

import { api } from "../api";
import PastQuestions from "./PastQuestions";

/** 선배 질문을 접어두고 자리를 대화에 넘긴다.
 *
 * 작업 공간 오른쪽 열은 화면 높이에 묶여 있다. 선배 질문이 늘 5건 펼쳐져 있으면
 * 그만큼을 대화가 잃는다 — 정작 학생이 오래 머무는 곳은 대화 쪽이다. 필요할 때
 * 펼치게 하고, 기본은 접는다.
 */
const LAST_YEAR = {
  id: 41, year: 2025, semester: "2학기", course_code: "009954",
  section: "003", dept: "컴퓨터공학과", name: "알고리즘및실습",
  professor: "지난학기교수", schedule: "", room: "",
};
const PAST_Q = {
  id: 100, week: 3, content: "작년 3주차 질문",
  author_name: "졸업생", created_at: "2025-09-20T10:00:00+09:00", answer: "작년 답변",
};

function wire(results) {
  api.mockImplementation((method, path) => {
    if (path === "/classes/7/related-offerings") return Promise.resolve([LAST_YEAR]);
    if (path.startsWith("/classes/41/related-questions"))
      return Promise.resolve({ count: results.length, next: null, previous: null, results });
    return Promise.resolve(null);
  });
}

describe("PastQuestions — 접는 모드", () => {
  it("기본은 접혀 있다", async () => {
    wire([PAST_Q]);
    render(<PastQuestions classId="7" week={3} collapsible />);

    const toggle = await screen.findByRole("group");
    expect(toggle).not.toHaveAttribute("open");
  });

  it("접힌 채로도 몇 건인지 보여준다", async () => {
    // 몇 건 있는지 모르면 펼칠 이유를 알 수 없다
    wire([PAST_Q, { ...PAST_Q, id: 101 }, { ...PAST_Q, id: 102 }]);
    render(<PastQuestions classId="7" week={3} collapsible />);

    expect(await screen.findByText("3건")).toBeInTheDocument();
  });

  it("펼치면 선배 질문을 그린다", async () => {
    // jsdom은 접힌 <details>의 내용도 DOM에 남기므로 "감춰졌다"를 여기서 잴 수
    // 없다 — 접힘은 위 테스트(open 속성)가 지키고, 여기서는 펼칠 내용이
    // 실제로 있는지만 본다.
    wire([PAST_Q]);
    render(<PastQuestions classId="7" week={3} collapsible />);
    const toggle = await screen.findByRole("group");

    toggle.open = true;

    expect(await screen.findByText("작년 3주차 질문")).toBeInTheDocument();
  });

  it("지난 학기 기록이 아예 없으면 자리를 차지하지 않는다", async () => {
    // 영영 빈 토글은 40px을 먹고 아무것도 주지 않는다. 그 자리는 대화가 쓴다.
    api.mockResolvedValue([]);
    const { container } = render(<PastQuestions classId="7" week={3} collapsible />);

    await waitFor(() => expect(api).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });

  it("이 주차에 쌓인 질문이 없으면 자리를 차지하지 않는다", async () => {
    wire([]);
    const { container } = render(<PastQuestions classId="7" week={3} collapsible />);

    await waitFor(() => expect(api).toHaveBeenCalledWith(
      "GET", "/classes/41/related-questions?week=3"));
    await waitFor(() => expect(container).toBeEmptyDOMElement());
  });

  it("접는 모드가 아니면 지금까지처럼 펼쳐진 채로 보여준다", async () => {
    wire([PAST_Q]);
    render(<PastQuestions classId="7" week={3} />);

    expect(await screen.findByText("작년 3주차 질문")).toBeInTheDocument();
    expect(screen.queryByRole("group")).not.toBeInTheDocument();
  });
});
