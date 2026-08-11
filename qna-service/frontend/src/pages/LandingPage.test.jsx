import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import LandingPage from "./LandingPage";

// jsdom에는 matchMedia도 IntersectionObserver도 없다. LandingPage는 그 환경을
// "정적 모드"로 읽어 애니메이션 없이 최종 상태를 그린다 — 그래서 이 테스트가
// 검증하는 것은 곧 "모션을 끈 사용자에게도 정보가 전부 보인다"는 불변식이다.

function renderLanding() {
  return render(
    <MemoryRouter>
      <LandingPage />
    </MemoryRouter>,
  );
}

describe("LandingPage", () => {
  it("헤드라인이 있고, 데모 CTA는 /login으로 간다", () => {
    renderLanding();
    expect(
      screen.getByRole("heading", { level: 1 }),
    ).toHaveTextContent("근거 없는 답은");
    // 히어로 CTA와 푸터 링크 둘 다 "데모 시작하기" — 모두 /login으로 가야 한다
    const demoLinks = screen.getAllByRole("link", { name: /데모 시작하기/ });
    expect(demoLinks.length).toBeGreaterThanOrEqual(2);
    demoLinks.forEach((l) => expect(l).toHaveAttribute("href", "/login"));
    expect(
      screen.getByRole("link", { name: "동작 원리 보기" }),
    ).toHaveAttribute("href", "#how");
  });

  it("실측 수치는 정적 모드에서 즉시 최종값으로 보인다", () => {
    renderLanding();
    const strip = screen.getByRole("region", { name: "실측 지표" });
    expect(within(strip).getByLabelText("근거 성립률 100%")).toBeInTheDocument();
    expect(within(strip).getByLabelText("지연 p50 1303ms")).toBeInTheDocument();
    expect(within(strip).getByLabelText("테스트 481개")).toBeInTheDocument();
    expect(within(strip).getByLabelText("환각 검출 런타임")).toBeInTheDocument();
    // 카운트업이 정적 모드에서 0에 머물지 않는다
    expect(within(strip).getByText("1,303")).toBeInTheDocument();
  });

  it("검증 실패는 화면 문안에 정직하게 남아 있다 — 강의자료 밖 칩", () => {
    renderLanding();
    expect(screen.getByText(/「강의자료 밖」 칩/)).toBeInTheDocument();
    expect(screen.getByText("말이 아니라 코드로 근거를 댄다.")).toBeInTheDocument();
  });
});

describe("비로그인 첫 도달", () => {
  it("'/'에서 로그인 대신 랜딩을 보여준다", async () => {
    vi.resetModules();
    vi.doMock("../api", () => ({
      api: vi.fn(() => Promise.reject(new Error("401"))),
      setUnauthorizedHandler: () => {},
    }));
    const { default: App } = await import("../App");
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole("heading", { level: 1, name: /근거 없는 답은/ }),
    ).toBeInTheDocument();
    vi.doUnmock("../api");
  });
});
