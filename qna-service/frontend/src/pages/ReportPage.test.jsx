import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
}));
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "P0001", name: "김효숙" }, logout: vi.fn() }),
}));

import { api, ApiError } from "../api";
import ReportPage from "./ReportPage";

const WEEKS = [
  { week: 3, question_count: 19, has_report: true },
  { week: 5, question_count: 6, has_report: false },
];

const WEEK3 = {
  week: 3,
  summary: "이번 주차 질문은 19건이었고 절반 이상이 힙 순서 속성에 몰렸습니다.",
  built_at: "2026-08-11T09:00:00Z",
  question_count: 19,
  concepts: [
    {
      name: "힙 순서 속성", student_count: 12, question_count: 14,
      questions: ["부모가 자식보다 작아도 되나요?", "형제끼리는 왜 비교 안 하나요?"],
    },
    { name: "upHeap 연산", student_count: 7, question_count: 7, questions: ["왜 위로 올리나요?"] },
  ],
  untagged: ["시험 범위가 어디까지예요?"],
};

/** 경로별로 다르게 답하는 목. 화면이 두 엔드포인트를 순서대로 부른다. */
function respond(map) {
  api.mockImplementation((method, path) => {
    for (const [suffix, value] of Object.entries(map)) {
      if (path.endsWith(suffix)) {
        return value instanceof Error ? Promise.reject(value) : Promise.resolve(value);
      }
    }
    return Promise.reject(new ApiError(404, { detail: "없음" }));
  });
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/class/7/report"]}>
      <Routes><Route path="/class/:id/report" element={<ReportPage />} /></Routes>
    </MemoryRouter>,
  );
}

describe("ReportPage", () => {
  // mockReset()은 목 자신을 돌려준다. 화살표 함수로 그대로 반환하면 vitest가
  // 그것을 정리 훅으로 보고 인자 없이 호출한다 - 목이 실제 요청처럼 불린다.
  beforeEach(() => { api.mockReset(); });

  it("가장 많이 막힌 개념을 인원수와 함께 먼저 보여준다", async () => {
    respond({ "/week-reports": WEEKS, "/week-reports/3": WEEK3 });
    renderPage();

    await waitFor(() => expect(screen.getByText("힙 순서 속성")).toBeInTheDocument());
    expect(screen.getByText(/12명/)).toBeInTheDocument();
    // 순서가 곧 리포트의 요점이다. 이름 순으로 그리면 "어디서 막혔나"가 사라진다.
    const names = screen.getAllByTestId("concept-name").map((el) => el.textContent);
    expect(names).toEqual(["힙 순서 속성", "upHeap 연산"]);
  });

  it("개념 아래에 학생이 실제로 물은 질문을 보여준다", async () => {
    // 개념 이름만으로는 무엇을 어떻게 오해했는지 안 보인다.
    respond({ "/week-reports": WEEKS, "/week-reports/3": WEEK3 });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("부모가 자식보다 작아도 되나요?")).toBeInTheDocument());
  });

  it("요약문 한 문단을 집계 위에 얹는다", async () => {
    respond({ "/week-reports": WEEKS, "/week-reports/3": WEEK3 });
    renderPage();

    await waitFor(() => expect(screen.getByText(WEEK3.summary)).toBeInTheDocument());
  });

  it("요약문이 비어도 집계는 그대로 그린다", async () => {
    // 요약은 집계 위에 얹는 한 문단이다. 그것 때문에 화면이 비면 안 된다.
    respond({ "/week-reports": WEEKS, "/week-reports/3": { ...WEEK3, summary: "" } });
    renderPage();

    await waitFor(() => expect(screen.getByText("힙 순서 속성")).toBeInTheDocument());
  });

  it("개념으로 묶이지 않은 질문도 감추지 않는다", async () => {
    respond({ "/week-reports": WEEKS, "/week-reports/3": WEEK3 });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("시험 범위가 어디까지예요?")).toBeInTheDocument());
  });

  it("주차를 고르면 그 주차 리포트를 불러온다", async () => {
    respond({
      "/week-reports": WEEKS,
      "/week-reports/3": WEEK3,
      "/week-reports/5": { ...WEEK3, week: 5, summary: "5주차 요약입니다.", concepts: [] },
    });
    renderPage();
    await waitFor(() => expect(screen.getByText(WEEK3.summary)).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /5주차/ }));

    await waitFor(() => expect(screen.getByText("5주차 요약입니다.")).toBeInTheDocument());
  });

  it("아직 안 구워진 주차는 만드는 중이라고 알려준다", async () => {
    // 그 자리에서 모델을 부르므로 몇 초가 걸린다. 빈 화면을 보여주면 고장으로 읽힌다.
    let release;
    respond({
      "/week-reports": [{ week: 5, question_count: 6, has_report: false }],
      "/week-reports/5": new Promise((resolve) => { release = resolve; }),
    });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/리포트를 만들고 있어요/)).toBeInTheDocument());
    release({ ...WEEK3, week: 5, concepts: [], untagged: [], summary: "다 됐습니다." });
    await waitFor(() => expect(screen.getByText("다 됐습니다.")).toBeInTheDocument());
  });

  it("교수가 아니면 왜 막혔는지 말해준다", async () => {
    respond({ "/week-reports": new ApiError(403, { detail: "이 수업의 교수만 볼 수 있습니다." }) });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText("이 수업의 교수만 볼 수 있습니다.")).toBeInTheDocument());
  });

  it("질문이 하나도 없으면 빈 리포트를 꾸며내지 않는다", async () => {
    respond({ "/week-reports": [] });
    renderPage();

    await waitFor(() =>
      expect(screen.getByText(/아직 질문이 없어요/)).toBeInTheDocument());
  });
});
