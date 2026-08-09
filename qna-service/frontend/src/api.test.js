import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, flattenErrors, setUnauthorizedHandler } from "./api";

const ok = (data) =>
  Promise.resolve(new Response(JSON.stringify(data), { status: 200 }));

describe("api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    document.cookie = "csrftoken=tok123";
  });
  afterEach(() => vi.unstubAllGlobals());

  it("경로 앞에 /api를 붙이고 trailing slash를 만들지 않는다", async () => {
    fetch.mockReturnValue(ok([]));
    await api("GET", "/classes/mine");
    expect(fetch.mock.calls[0][0]).toBe("/api/classes/mine");
  });

  it("GET 외 요청에 쿠키의 CSRF 토큰을 X-CSRFToken 헤더로 싣는다", async () => {
    fetch.mockReturnValue(ok({}));
    await api("POST", "/auth/logout");
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["X-CSRFToken"]).toBe("tok123");
  });

  it("GET에는 CSRF 헤더를 붙이지 않는다", async () => {
    fetch.mockReturnValue(ok([]));
    await api("GET", "/classes/mine");
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["X-CSRFToken"]).toBeUndefined();
  });

  it("본문이 있으면 JSON으로 직렬화하고 Content-Type을 단다", async () => {
    fetch.mockReturnValue(ok({}));
    await api("POST", "/auth/login", { student_id: "20211234", password: "pw" });
    const [, init] = fetch.mock.calls[0];
    expect(init.headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(init.body).student_id).toBe("20211234");
  });

  it("FormData는 직렬화하지 않고 그대로 보낸다", async () => {
    // 파일 업로드는 multipart여야 한다. JSON으로 감싸면 파일이 사라진다.
    fetch.mockReturnValue(ok({}));
    const form = new FormData();
    form.append("week", "5");

    await api("POST", "/classes/1/materials", form);

    const [, init] = fetch.mock.calls[0];
    expect(init.body).toBe(form);
  });

  it("FormData에는 Content-Type을 달지 않는다", async () => {
    // 경계 문자열은 브라우저가 정한다. 직접 달면 multipart가 깨진다.
    fetch.mockReturnValue(ok({}));

    await api("POST", "/classes/1/materials", new FormData());

    const [, init] = fetch.mock.calls[0];
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("실패 응답은 상태·본문을 담은 ApiError를 던진다", async () => {
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "수강 중인 수업만 볼 수 있습니다." }),
      { status: 403 },
    )));
    const err = await api("GET", "/classes/1/questions").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(403);
    expect(err.data.detail).toContain("수강 중인");
  });

  it("204처럼 본문 없는 응답은 null을 돌려준다", async () => {
    fetch.mockReturnValue(Promise.resolve(new Response(null, { status: 204 })));
    expect(await api("POST", "/auth/logout")).toBeNull();
  });

  it("JSON이 아닌 에러 본문(HTML 502 등)도 ApiError로 감싼다", async () => {
    fetch.mockReturnValue(Promise.resolve(new Response(
      "<html><body>Bad Gateway</body></html>", { status: 502 },
    )));
    const err = await api("GET", "/classes/mine").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(502);
    expect(flattenErrors(err.data)).toContain("Bad Gateway");
  });
});

describe("세션 만료 훅 (setUnauthorizedHandler)", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => {
    vi.unstubAllGlobals();
    setUnauthorizedHandler(null); // 다음 테스트로 핸들러가 새지 않게
  });

  it("보통 엔드포인트의 403은 핸들러를 부르지 않는다 — 수강 미등록 등 권한 거부일 수 있다 (회귀 테스트)", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "수강 중인 수업만 볼 수 있습니다." }), { status: 403 })));

    await api("GET", "/classes/1/questions").catch(() => {});

    expect(handler).not.toHaveBeenCalled();
  });

  it("보통 엔드포인트의 401은 핸들러를 부른다 — 세션 만료", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(Promise.resolve(new Response(null, { status: 401 })));

    await api("GET", "/classes/7/questions").catch(() => {});

    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("로그인 실패(401/403)는 핸들러를 부르지 않는다 — 안 그러면 실패한 로그인이 상태를 반복 초기화한다", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "학번 또는 비밀번호가 올바르지 않습니다." }), { status: 401 })));

    await api("POST", "/auth/login", { student_id: "x", password: "y" }).catch(() => {});

    expect(handler).not.toHaveBeenCalled();
  });

  it("가입 실패(403)도 핸들러를 부르지 않는다", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "이미 가입된 학번입니다." }), { status: 403 })));

    await api("POST", "/auth/signup", { student_id: "x", password: "y", name: "z" }).catch(() => {});

    expect(handler).not.toHaveBeenCalled();
  });

  it("/auth/me의 401(비로그인 방문자)은 정상이므로 핸들러를 부르지 않는다", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(Promise.resolve(new Response(
      JSON.stringify({ detail: "자격 인증데이터가 제공되지 않았습니다." }), { status: 401 })));

    await api("GET", "/auth/me").catch(() => {});

    expect(handler).not.toHaveBeenCalled();
  });

  it("성공 응답에서는 핸들러를 부르지 않는다", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    fetch.mockReturnValue(ok({}));

    await api("GET", "/classes/mine");

    expect(handler).not.toHaveBeenCalled();
  });
});

describe("flattenErrors", () => {
  it("detail 문자열을 그대로 편다", () => {
    expect(flattenErrors({ detail: "이미 등록한 수업입니다." }))
      .toBe("이미 등록한 수업입니다.");
  });

  it("필드 에러 사전을 문장으로 편다", () => {
    expect(flattenErrors({ week: ["이 값이 16보다 작거나 같은지 확인하세요."] }))
      .toContain("16보다");
  });

  it("빈 본문에는 기본 문구를 준다", () => {
    expect(flattenErrors(null)).toBe("요청이 실패했어요.");
  });
});
