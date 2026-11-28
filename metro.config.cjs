const { execFileSync } = require('node:child_process');
const { getDefaultConfig } = require('expo/metro-config');

// Metro is also used directly by native release builds, outside npm lifecycle hooks.
execFileSync('python', ['-m', 'tooling.production.prepare'], {
  cwd: __dirname,
  stdio: 'inherit',
});
const config = getDefaultConfig(__dirname);
config.resolver.assetExts = [...new Set([...config.resolver.assetExts, 'vdata'])];
module.exports = config;
