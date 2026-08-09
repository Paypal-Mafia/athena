import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  // 프로덕션 빌드는 Django WhiteNoise가 /static/ 아래서 서빙한다 (Task 6·7).
  // dev 서버까지 /static/에 묶이면 불편하므로 빌드에서만 적용.
  base: mode === "production" ? "/static/" : "/",
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.js",
    globals: true,
  },
}));
