import { describe, expect, it } from "vitest";
import { readAsText, review } from "./timetableReview";

// 아래 표본은 실제 에브리타임 캡처 1장을 2,531행 카탈로그에 통과시켜 나온 응답 모양이다.
// 지어낸 모양이 아니라 실측에서 나온 네 가지 경우를 그대로 옮겼다.
const offering = (over = {}) => ({
  id: 1, name: "과목", professor: "교수", schedule: "화 12:00~13:30",
  room: "센B110", dept: "학과", course_code: "011505", section: "001", ...over,
});

// 요일·시간까지 되짚어 확인된 경우 (시계열분석: 동명 2행을 시간표가 갈랐다)
const VERIFIED = {
  auto: true, schedule_checked: true,
  matched_by: ["과목명", "시간표"], candidates: [offering()],
};
// 후보가 하나로 좁혀지긴 했는데 그걸 좁힌 게 강의실뿐인 경우 (캡스톤: 6행이 시간표 동일)
const ROOM_ONLY = {
  auto: true, schedule_checked: true,
  matched_by: ["과목명", "강의실"],
  candidates: [offering({ schedule: "금 13:30~19:30", room: "센B204" })],
};
// 카탈로그에 시간이 아예 없는 강좌 (K-MOOC: 128행이 이 경우)
const NO_TIME = {
  auto: true, schedule_checked: null,
  matched_by: ["과목명"], candidates: [offering({ schedule: "", room: "" })],
};

describe("review — 무엇을 미리 체크해 둘 것인가", () => {
  it("요일·시간까지 맞은 것만 미리 체크한다", () => {
    const r = review(VERIFIED);

    expect(r.checked).toBe(true);
    expect(r.tone).toBe("ok");
    expect(r.note).toMatch(/요일·시간/);
  });

  it("강의실로만 좁혀진 것은 체크를 켜 두지 않는다", () => {
    // 시간표가 다 같은 강좌(카탈로그 518행)는 강의실 번호 한 글자만 잘못 읽어도
    // 다른 교수님 수업에 붙는다. 시간표 확인은 그걸 못 잡는다 — 어차피 다 같으니까.
    // 여기서 미리 켜 두면 사람에게 물어보는 페이지를 만든 의미가 없어진다.
    const r = review(ROOM_ONLY);

    expect(r.checked).toBe(false);
    expect(r.tone).toBe("warn");
    expect(r.note).toMatch(/강의실/);
  });

  it("시간이 없는 강의는 미리 체크한다 — 사람이 더 확인할 것이 없다", () => {
    const r = review(NO_TIME);

    expect(r.checked).toBe(true);
    expect(r.tone).toBe("ok");
    expect(r.note).toMatch(/시간이 정해지지 않은/);
  });

  it("후보가 여럿이면 몇 개인지 말하고 고르게 한다", () => {
    const r = review({
      auto: false, schedule_checked: null, matched_by: ["과목명"],
      candidates: [offering({ id: 1 }), offering({ id: 2 }), offering({ id: 3 })],
    });

    expect(r.checked).toBe(false);
    expect(r.note).toMatch(/3개/);
  });

  it("후보가 없으면 체크할 것도 없다", () => {
    const r = review({ auto: false, schedule_checked: null, matched_by: [], candidates: [] });

    expect(r.checked).toBe(false);
    expect(r.tone).toBe("none");
    expect(r.note).toMatch(/찾지 못했어요/);
  });

  it("시간이 어긋난 것과 확인을 못 한 것을 다른 문장으로 말한다", () => {
    const mismatch = review({
      auto: false, schedule_checked: false, matched_by: ["과목명"], candidates: [offering()],
    });
    const unknown = review({
      auto: false, schedule_checked: null, matched_by: ["과목명"], candidates: [offering()],
    });

    expect(mismatch.note).toMatch(/시간표와 달라요/);
    expect(unknown.note).toMatch(/확인하지 못했어요/);
    expect(mismatch.note).not.toBe(unknown.note);
  });
});

describe("readAsText", () => {
  it("요일·시간과 강의실을 한 줄로 편다", () => {
    expect(readAsText({
      slots: [{ day: "화", start: "12:00", end: "13:30" },
              { day: "목", start: "12:00", end: "13:30" }],
      room: "센B110",
    })).toBe("화 12:00~13:30, 목 12:00~13:30 · 센B110");
  });

  it("시간도 강의실도 없으면 '시간 없음'이라고 말한다", () => {
    expect(readAsText({ slots: [], room: "" })).toBe("시간 없음");
  });
});
