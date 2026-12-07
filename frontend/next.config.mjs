/** @type {import('next').NextConfig} */
const backendInternalUrl = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig = {
  reactStrictMode: true,
  images: {
    unoptimized: true,
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendInternalUrl}/api/v1/:path*`,
      },
      {
        source: "/api/docs",
        destination: `${backendInternalUrl}/docs`,
      },
      {
        source: "/openapi.json",
        destination: `${backendInternalUrl}/openapi.json`,
      },
    ];
  },
};

export default nextConfig;
