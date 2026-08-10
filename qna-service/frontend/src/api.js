// 백엔드와의 계약이 사는 유일한 파일.
// - 경로는 /api 접두어 없이 받는다: api("GET", "/classes/mine")
// - trailing slash 금지 — 백엔드가 /api/classes/mine/ 을 404로 처리한다
// - GET 외 요청엔 csrftoken 쿠키를 X-CSRFToken 헤더로 되돌려준다 (Django 계약)
const API_BASE = "/api";

export class ApiError extends Error {
  constructor(status, data) {
    super(`API ${status}`);
    this.status = status;
    this.data = data;
  }
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? match[1] : null;
}

// 세션이 끊긴 뒤(만료·다른 탭 로그아웃·서버 재배포로 세션 스토어 초기화) 앱을
// 로그인 화면으로 되돌리는 훅. api.js는 라우터를 모르므로 콜백만 부르고,
// 실제로 me를 지우고 리다이렉트하는 일은 AuthProvider가 한다.
let onUnauthorized = null;

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

// 이 경로들의 401(/403, 방어적으로 함께 제외)은 "세션이 끊겼다"가 아니라
// 정상적인 실패 응답이다: 로그인/가입은 잘못된 자격 증명을 401/403으로 돌려줄
// 수 있고, /auth/me는 비로그인 방문자에게 401이 정상이며 AuthProvider가 이미
// 직접 처리한다. 여기서 전역 핸들러를 태우면 로그인 실패가 상태를 반복해서
// 지우는 루프가 된다.
const AUTH_ENDPOINTS = new Set(["/auth/login", "/auth/signup", "/auth/me"]);

export async function api(method, path, body) {
  // 파일 업로드는 multipart라 직렬화하면 안 된다. 경계 문자열은 브라우저가
  // 정하므로 Content-Type도 직접 달지 않는다 — 달면 multipart가 깨진다.
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  const headers = {};
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const token = csrfToken();
    if (token) headers["X-CSRFToken"] = token;
  }
  const response = await fetch(API_BASE + path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : (isForm ? body : JSON.stringify(body)),
  });
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text; // HTML 에러 페이지 등 — 원문을 그대로 담는다 (flattenErrors가 문자열 처리)
    }
  }
  if (!response.ok) {
    // 403은 여기서 로그아웃시키지 않는다 — 이 백엔드는 "수강 중인 수업만 볼 수
    // 있습니다" 같은 권한 거부(PermissionDenied)도 403으로 내려준다. 세션이
    // 실제로 끊겼을 때는 config/exception_handler.py가 401로 정규화해 돌려주므로,
    // 로그아웃 트리거는 401 하나로 좁힌다. AUTH_ENDPOINTS 제외는 그래도
    // 안전망으로 남겨둔다.
    if (response.status === 401 && !AUTH_ENDPOINTS.has(path)) {
      onUnauthorized?.();
    }
    throw new ApiError(response.status, data);
  }
  return data;
}

export function flattenErrors(data) {
  if (!data) return "요청이 실패했어요.";
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  return Object.values(data).flat().join(" ");
}
