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
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}

export function flattenErrors(data) {
  if (!data) return "요청이 실패했어요.";
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  return Object.values(data).flat().join(" ");
}
