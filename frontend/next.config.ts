import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "X-Robots-Tag",
            value: "noindex, nofollow",
          },
        ],
      },
    ];
  },
  async rewrites() {
    return {
      beforeFiles: [
        {
          source: "/",
          destination: "/showcase/index.html",
        },
      ],
      afterFiles: [
        {
          source: "/showcase",
          destination: "/showcase/index.html",
        },
      ],
    };
  },
};

export default nextConfig;
