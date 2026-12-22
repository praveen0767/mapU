import path from 'node:path';
import { fileURLToPath } from 'node:url';
import type { NextConfig } from 'next';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const API_ORIGIN = process.env.MAPU_API_ORIGIN || 'http://127.0.0.1:8010';

const nextConfig: NextConfig = {
  output: 'standalone',
  outputFileTracingRoot: __dirname,
  poweredByHeader: false,
  reactStrictMode: true,
  images: {
    unoptimized: true,
  },
  async rewrites() {
    if (process.env.NODE_ENV === 'production') {
      // Cloud (Vercel) deployment: proxy same-origin /api/* to the Railway FastAPI service.
      // Docker/Nginx deployments leave MAPU_API_ORIGIN unset and keep Nginx routing.
      const cloudApi = process.env.MAPU_API_ORIGIN;
      return cloudApi ? [{ source: '/api/:path*', destination: `${cloudApi}/api/:path*` }] : [];
    }
    return [
      {
        source: '/api/:path*',
        destination: `${API_ORIGIN}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
