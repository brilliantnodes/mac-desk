import { defineConfig } from "vite";

// The version 2 try page alone, so version 1's built page and assets stay as they were.
export default defineConfig({
  base: "./",
  build: { outDir: "../docs", emptyOutDir: false, target: "es2022", rollupOptions: { input: { tryv2: "try-v2.html" } } },
});
