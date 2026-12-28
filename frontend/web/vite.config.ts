import { defineConfig, Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { cpSync, createReadStream, existsSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";

const CESIUM = resolve(import.meta.dirname, "node_modules/cesium/Build/Cesium"), PARTS = ["Assets", "ThirdParty", "Widgets", "Workers"];
const TYPES: Record<string, string> = { ".js": "text/javascript", ".json": "application/json", ".css": "text/css", ".wasm": "application/wasm", ".png": "image/png", ".jpg": "image/jpeg", ".xml": "text/xml" };
/** The files Cesium loads by itself while running, at /cesium/: copied into the build, served from the package while developing. */
function cesiumFiles(): Plugin {
  let out = "";
  return {
    name: "cesium-files",
    configResolved: (c) => { out = resolve(c.root, c.build.outDir); },
    configureServer: (s) => {
      s.middlewares.use("/cesium", (req, res, next) => {
        const file = normalize(join(CESIUM, decodeURIComponent((req.url ?? "").split("?")[0])));
        if (!file.startsWith(CESIUM) || !existsSync(file) || !statSync(file).isFile()) return next();
        res.setHeader("Content-Type", TYPES[extname(file)] ?? "application/octet-stream");
        createReadStream(file).pipe(res);
      });
    },
    writeBundle: () => PARTS.forEach((p) => cpSync(join(CESIUM, p), join(out, "cesium", p), { recursive: true })),
  };
}

export default defineConfig({
  plugins: [react(), cesiumFiles()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", ws: true, changeOrigin: true },
      "/map": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/v1": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/login": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
  build: {
    chunkSizeWarningLimit: 1500,
    rollupOptions: {
      input: {
        home: resolve(import.meta.dirname, "index.html"),
        ops: resolve(import.meta.dirname, "ops/index.html"),
        drive: resolve(import.meta.dirname, "drive/index.html"),
        gurugram: resolve(import.meta.dirname, "gurugram/index.html"),
      },
    },
  },
});
