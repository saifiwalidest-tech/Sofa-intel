import type { NextConfig } from "next";

const isGithubPages = process.env.GITHUB_PAGES === "true";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  ...(isGithubPages
    ? {
        output: "export",
        basePath: "/Sofa-intel",
        assetPrefix: "/Sofa-intel/",
        images: { unoptimized: true },
      }
    : {
        images: { unoptimized: true },
      }),
};

export default nextConfig;
