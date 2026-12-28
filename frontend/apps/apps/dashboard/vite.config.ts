import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// The one .env file lives in the project root. Only names starting with RAAHI_ reach the app.
export default defineConfig({ plugins: [react()], base: './', envDir: '../../', envPrefix: 'RAAHI_', server: { port: 5173 }, build: { cssTarget: ['chrome123', 'edge123', 'firefox120', 'safari17.5'], chunkSizeWarningLimit: 2500 } });
