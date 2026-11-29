import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

/**
 * SPA Fallback Guard Plugin
 * Prevents sub-path routes (/pre-ipo/) from silently falling back to ProfSur root index.html (Login)
 * if the candidate service is unreachable or proxy disconnects.
 */
function spaFallbackGuard(): Plugin {
  return {
    name: 'spa-fallback-guard',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url && req.url.startsWith('/pre-ipo') && !req.headers.upgrade) {
          req.on('error', () => {
            if (!res.headersSent) {
              res.writeHead(502, { 'Content-Type': 'text/plain' });
              res.end('502 Bad Gateway: Pre-IPO candidate service on port 5177 is unreachable.');
            }
          });
        }
        next();
      });
    },
  };
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    spaFallbackGuard(),
  ],
  server: {
    port: 5175,
    host: true,
    proxy: {
      // 1. Native ProfSur FIBO Knowledge Graph engine (Port 8000)
      '/api/pre-ipo/kg': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      // 2. Canonical Yash224 Pre-IPO statutory backend (Port 8011)
      '/api/pre-ipo': {
        target: 'http://127.0.0.1:8011',
        changeOrigin: true,
      },
      // 3. Yash224 Phase A-E Dual-Source Peer & Warranted Multiples Engine (Port 8011)
      '/api/v1/pre-ipo': {
        target: 'http://127.0.0.1:8011',
        changeOrigin: true,
      },
      // 4. Yash224 Phase D Formula-Driven Financial Model Export (Port 8011)
      '/api/v1/export': {
        target: 'http://127.0.0.1:8011',
        changeOrigin: true,
      },
      // 5. Core ProfSur financial analytics & auth API (Port 8000)
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      // 4. Yash224 Pre-IPO Terminal frontend preview (Port 5177)
      '/pre-ipo': {
        target: 'http://127.0.0.1:5177',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/pre-ipo/, '') || '/',
      },
      // 5. Static chunk asset proxy for Pre-IPO terminal
      '/assets': {
        target: 'http://127.0.0.1:5177',
        changeOrigin: true,
      },
    },
  },
});
