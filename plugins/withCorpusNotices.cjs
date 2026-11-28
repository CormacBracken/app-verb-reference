'use strict';

const { copyFile, mkdir } = require('node:fs/promises');
const path = require('node:path');
const { withDangerousMod } = require('expo/config-plugins');

const NOTICE_FILES = [
  'ATTRIBUTION.md',
  'conjugate-esp-MIT.txt',
  'freedict-COPYING.txt',
  'freedict-tei-header.xml',
];

function androidNoticesPath(projectRoot) {
  return path.join(projectRoot, 'android/app/src/main/assets/notices');
}

async function copyCorpusNotices(projectRoot, destination = androidNoticesPath(projectRoot)) {
  const source = path.join(projectRoot, 'corpus/production/notices');
  await mkdir(destination, { recursive: true });
  await Promise.all(NOTICE_FILES.map((file) => copyFile(
    path.join(source, file),
    path.join(destination, file),
  )));
}

function withCorpusNotices(config) {
  return withDangerousMod(config, ['android', async (config) => {
    await copyCorpusNotices(config.modRequest.projectRoot);
    return config;
  }]);
}

module.exports = withCorpusNotices;
module.exports.NOTICE_FILES = NOTICE_FILES;
module.exports.androidNoticesPath = androidNoticesPath;
module.exports.copyCorpusNotices = copyCorpusNotices;
