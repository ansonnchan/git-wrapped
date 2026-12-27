import type { NextConfig } from 'next';

const config: NextConfig = {
  // stop next dev from adding an AGENTS.md file
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default config;
