// 캡처 한 줄을 화면이 어떻게 다룰지 정하는 순수 함수. 컴포넌트에서 떼어 둔 이유는
// 여기가 "무엇을 미리 체크해 둘 것인가"라는 안전 판단이 사는 곳이기 때문이다.
// 이 판단은 jsdom 없이 그대로 시험할 수 있어야 한다.
//
// 미리 체크해 두는 기준: **확인할 수 있는 것을 다 확인했고 통과했는가.**
//  - 시간표가 있는 강좌 → 요일·시간까지 맞았다
//  - 시간표가 없는 강좌 → 확인할 게 애초에 없고, 그 이름이 카탈로그에서 유일하다
// 그 밖에는 전부 사람이 직접 켜야 한다. 이 페이지가 존재하는 이유가 "제가 이렇게
// 읽었는데 맞나요"를 묻는 것이라, 물어볼 것을 미리 켜 두면 페이지가 스스로를
// 무의미하게 만든다.

export function review(course) {
  const { auto, schedule_checked: checked, matched_by: how = [], candidates = [] } = course;

  if (candidates.length === 0) {
    return { checked: false, tone: "none", note: "이 이름의 강좌를 찾지 못했어요." };
  }
  if (candidates.length > 1) {
    return {
      checked: false, tone: "warn",
      note: `같은 이름이 ${candidates.length}개예요. 맞는 것을 골라 주세요.`,
    };
  }
  if (!auto) {
    return {
      checked: false, tone: "warn",
      note: checked === false
        ? "읽은 시간이 이 강좌의 시간표와 달라요. 맞는지 봐 주세요."
        : "시간표로 확인하지 못했어요. 맞는지 봐 주세요.",
    };
  }
  // 후보가 하나로 좁혀지긴 했는데, 그걸 좁힌 게 강의실뿐인 경우. 캡스톤처럼 같은
  // 이름·같은 시간표가 여러 반인 강좌가 여기 걸린다(카탈로그 518행). 강의실 번호를
  // 한 글자만 잘못 읽어도 다른 교수님 수업에 붙는데, 시간표 확인은 그걸 못 잡는다
  // — 시간표가 어차피 다 같으니까. 사람 눈이 유일한 안전장치다.
  if (how.includes("강의실")) {
    return {
      checked: false, tone: "warn",
      note: "이 이름의 수업이 여럿인데 시간표가 모두 같아서, 강의실로 골랐어요. 강의실이 맞는지 봐 주세요.",
    };
  }
  if (checked === null) {
    return { checked: true, tone: "ok", note: "시간이 정해지지 않은 강의라 이름으로 찾았어요." };
  }
  return { checked: true, tone: "ok", note: "요일·시간까지 맞아요." };
}

export function readAsText(read) {
  const slots = (read.slots || [])
    .map((s) => `${s.day} ${s.start}~${s.end}`)
    .join(", ");
  return [slots, read.room].filter(Boolean).join(" · ") || "시간 없음";
}
