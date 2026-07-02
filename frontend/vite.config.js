import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// No TypeScript — JavaScript-only React per PRD v4.0 Sec 11.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
});
