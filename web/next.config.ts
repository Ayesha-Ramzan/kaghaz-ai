import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  // The repo has no root package.json; pin the root so Next does not guess one.
  turbopack: { root: import.meta.dirname },
};

export default config;
