import react from '@vitejs/plugin-react';
import { cpSync, createReadStream, existsSync } from 'node:fs';
import { dirname, extname, join, normalize } from 'node:path';
import { createRequire } from 'node:module';
import { defineConfig, type Plugin } from 'vite';

const CESIUM = join(dirname(createRequire(import.meta.url).resolve('cesium/package.json')), 'Build/Cesium'), PARTS = ['Assets', 'ThirdParty', 'Widgets', 'Workers'];
const TYPES: Record<string, string> = { '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.wasm': 'application/wasm', '.xml': 'application/xml' };
/** The files Cesium loads by itself while it runs, at ./cesium/: copied into the build, and served from the package while developing. */
function cesiumFiles(): Plugin {
  let out = 'dist';
  return {
    name: 'cesium-files', configResolved: c => { out = join(c.root, c.build.outDir); },
    configureServer: s => { s.middlewares.use('/cesium', (req, res, next) => { const path = normalize(decodeURIComponent((req.url ?? '').split('?')[0])), file = join(CESIUM, path); if (!file.startsWith(CESIUM) || !PARTS.some(p => file.startsWith(join(CESIUM, p))) || !existsSync(file)) return next(); res.setHeader('Content-Type', TYPES[extname(file)] ?? 'application/octet-stream'); createReadStream(file).pipe(res); }); },
    writeBundle: () => { for (const p of PARTS) cpSync(join(CESIUM, p), join(out, 'cesium', p), { recursive: true }); },
  };
}
// The one .env file lives in the project root. Only the server's address reaches the page; no key does.
export default defineConfig({ plugins: [react(), cesiumFiles()], base: './', envDir: '../../', envPrefix: 'RAAHI_API_', server: { port: 5173 }, build: { cssTarget: ['chrome123', 'edge123', 'firefox120', 'safari17.5'], chunkSizeWarningLimit: 6000 } });
