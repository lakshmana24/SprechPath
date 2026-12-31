import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { viteStaticCopy } from "vite-plugin-static-copy";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    viteStaticCopy({
      targets: [
        {
          src: "node_modules/@ricky0123/vad-web/dist/vad.worklet.bundle.min.js",
          dest: "vad",
        },
        {
          src: "node_modules/@ricky0123/vad-web/dist/*.onnx",
          dest: "vad",
        },
        {
          src: "node_modules/onnxruntime-web/dist/*.wasm",
          dest: "vad",
        },
        {
          src: "node_modules/onnxruntime-web/dist/*.mjs",
          dest: "vad",
        },
      ],
    }),
  ],
  server: {
    host: "127.0.0.1",
    port: Number(process.env.VITE_PORT || 5173),
    allowedHosts: [".ts.net"],
    proxy: {
      "/api": {
        target: process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/ws": {
        target: process.env.VITE_WS_PROXY_TARGET || "ws://127.0.0.1:8000",
        ws: true,
      },
    },
  },
  preview: {
    host: "127.0.0.1",
    port: Number(process.env.VITE_PORT || 5173),
    allowedHosts: [".ts.net"],
    proxy: {
      "/api": {
        target: process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/ws": {
        target: process.env.VITE_WS_PROXY_TARGET || "ws://127.0.0.1:8000",
        ws: true,
      },
    },
  },
});
