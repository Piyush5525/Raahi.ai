import react from '@vitejs/plugin-react';
import { cpSync, createReadStream, existsSync, readdirSync, rmSync, statSync } from 'node:fs';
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
/** A page that is open while the app is built again still asks for the old files: they stay for a week. Everything else of the old build goes. */
function keepOld(): Plugin {
  let out = 'dist';
  return {
    name: 'keep-old-files', apply: 'build', configResolved: c => { out = join(c.root, c.build.outDir); },
    buildStart: () => {
      if (!existsSync(out)) return;
      for (const f of readdirSync(out)) if (f !== 'assets') rmSync(join(out, f), { recursive: true });
      const assets = join(out, 'assets');
      if (existsSync(assets)) for (const f of readdirSync(assets)) if (Date.now() - statSync(join(assets, f)).mtimeMs > 7 * 86400000) rmSync(join(assets, f), { recursive: true });
    },
  };
}
// The one .env file lives in the project root. Only the server's address reaches the page; no key does.
export default defineConfig({ plugins: [react(), keepOld(), cesiumFiles()], base: './', envDir: '../../', envPrefix: 'RAAHI_API_', server: { port: 5173 }, build: { emptyOutDir: false, cssTarget: ['chrome123', 'edge123', 'firefox120', 'safari17.5'], chunkSizeWarningLimit: 6000 } });
