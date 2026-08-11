import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  api: vi.fn(),
  ApiError: class ApiError extends Error {
    constructor(status, data) { super(); this.status = status; this.data = data; }
  },
  flattenErrors: (d) => (d && d.detail) || "요청이 실패했어요.",
}));
// Nav가 useAuth를 부른다 — Provider 없이도 돌게 모킹
vi.mock("../auth", () => ({
  useAuth: () => ({ me: { student_id: "20211234", name: "서현정" }, logout: vi.fn() }),
}));

import { api } from "../api";
import TimetableScanPage from "./TimetableScanPage";

const offering = (over = {}) => ({
  id: 1, name: "시계열분석", professor: "이윤영", schedule: "화 목 12:00~13:30",
  room: "센B110", dept: "인공지능데이터사이언스학과", course_code: "011505",
  section: "001", ...over,
});

// 실제 캡처 1장을 카탈로그에 통과시켰을 때 나온 세 가지 경우를 그대로 옮겼다.
const VERIFIED = {
  read: { name: "시계열분석", professor: "", room: "센B110",
          slots: [{ day: "화", start: "12:00", end: "13:30" }] },
  auto: true, enrolled: false, schedule_checked: true,
  matched_by: ["과목명", "시간표"], candidates: [offering({ id: 11 })],
};
const ROOM_ONLY = {
  read: { name: "Capstone디자인(산학협력프로젝트)", professor: "", room: "센B204",
          slots: [{ day: "금", start: "13:30", end: "19:30" }] },
  auto: true, enrolled: false, schedule_checked: true,
  matched_by: ["과목명", "강의실"],
  candidates: [offering({ id: 22, name: "Capstone디자인(산학협력프로젝트)",
                          professor: "김성한", schedule: "금 13:30~19:30", room: "센B204" })],
};
const AMBIGUOUS = {
  read: { name: "대학영어", professor: "", room: "", slots: [] },
  auto: false, enrolled: false, schedule_checked: null, matched_by: ["과목명"],
  candidates: [offering({ id: 31, name: "대학영어", professor: "김교수" }),
               offering({ id: 32, name: "대학영어", professor: "박교수" })],
};

const renderPage = () => render(<MemoryRouter><TimetableScanPage /></MemoryRouter>);

const upload = async (courses) => {
  api.mockResolvedValue({ applied: false, courses });
  const file = new File(["fake"], "timetable.png", { type: "image/png" });
  fireEvent.change(screen.getByLabelText("시간표 캡처"), { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "읽어 보기" }));
  await waitFor(() => screen.getByText("이렇게 읽었어요. 맞나요?"));
};

describe("TimetableScanPage", () => {
  beforeEach(() => {
    api.mockReset();
  });

  it("읽기만 하고 등록하지는 않는다 — apply를 보내지 않는다", async () => {
    renderPage();

    await upload([VERIFIED]);

    const [method, path, body] = api.mock.calls[0];
    expect([method, path]).toEqual(["POST", "/classes/timetable-scan"]);
    expect(body).toBeInstanceOf(FormData);
    expect(body.get("apply")).toBeNull();     // 바로 등록하는 경로가 아니다
    expect(body.get("image")).toBeInstanceOf(File);
    // 이 시점까지 enroll은 한 번도 불리지 않았다
    expect(api.mock.calls.filter(([, p]) => p.includes("enroll"))).toHaveLength(0);
  });

  it("읽은 내용과 붙일 강좌를 함께 보여준다", async () => {
    renderPage();

    await upload([VERIFIED]);

    expect(screen.getByText("시계열분석")).toBeInTheDocument();
    expect(screen.getByText(/화 12:00~13:30 · 센B110/)).toBeInTheDocument();
    expect(screen.getByText(/이윤영/)).toBeInTheDocument();
  });

  it("시간표까지 맞은 것은 미리 체크돼 있다", async () => {
    renderPage();

    await upload([VERIFIED]);

    expect(screen.getByRole("checkbox")).toBeChecked();
  });

  it("강의실로만 좁혀진 것은 체크가 꺼진 채로 이유를 말한다", async () => {
    renderPage();

    await upload([ROOM_ONLY]);

    expect(screen.getByRole("checkbox")).not.toBeChecked();
    expect(screen.getByText(/강의실이 맞는지 봐 주세요/)).toBeInTheDocument();
  });

  it("체크된 것만 등록한다", async () => {
    renderPage();
    await upload([VERIFIED, ROOM_ONLY]);   // 하나는 켜져 있고 하나는 꺼져 있다

    api.mockResolvedValue({});
    fireEvent.click(screen.getByRole("button", { name: "1개 등록하기" }));

    await waitFor(() => expect(api).toHaveBeenCalledWith("POST", "/classes/11/enroll"));
    expect(api).not.toHaveBeenCalledWith("POST", "/classes/22/enroll");
  });

  it("꺼진 것을 사람이 켜면 그것도 등록된다", async () => {
    renderPage();
    await upload([ROOM_ONLY]);

    fireEvent.click(screen.getByRole("checkbox"));
    api.mockResolvedValue({});
    fireEvent.click(screen.getByRole("button", { name: "1개 등록하기" }));

    await waitFor(() => expect(api).toHaveBeenCalledWith("POST", "/classes/22/enroll"));
  });

  it("후보가 여럿이면 고르게 하고, 고르면 그 강좌로 등록한다", async () => {
    renderPage();
    await upload([AMBIGUOUS]);

    expect(screen.getByText(/같은 이름이 2개예요/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox")).not.toBeChecked();

    fireEvent.click(screen.getAllByRole("radio")[1]);   // 박교수 쪽을 고른다

    expect(screen.getByRole("checkbox")).toBeChecked(); // 고르면 켜진다
    api.mockResolvedValue({});
    fireEvent.click(screen.getByRole("button", { name: "1개 등록하기" }));

    await waitFor(() => expect(api).toHaveBeenCalledWith("POST", "/classes/32/enroll"));
  });

  it("아무것도 안 켜져 있으면 등록 버튼을 누를 수 없다", async () => {
    renderPage();

    await upload([ROOM_ONLY]);

    expect(screen.getByRole("button", { name: "등록할 수업을 골라 주세요" })).toBeDisabled();
  });

  it("시간표를 못 읽으면 다시 찍어 달라고 말한다", async () => {
    renderPage();
    api.mockResolvedValue({ applied: false, courses: [] });
    const file = new File(["fake"], "cat.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText("시간표 캡처"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "읽어 보기" }));

    await waitFor(() =>
      expect(screen.getByText(/시간표 화면 전체가 나오게 다시 캡처/)).toBeInTheDocument());
  });
});
