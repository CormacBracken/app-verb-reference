const { execFileSync } = require('node:child_process');
const { getDefaultConfig } = require('expo/metro-config');

// Metro is also used directly by native release builds, outside npm lifecycle hooks.
execFileSync('python', ['-m', 'tooling.production.prepare'], {
  cwd: __dirname,
  stdio: 'inherit',
});
module.exports = getDefaultConfig(__dirname);
