const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const Module = require('node:module');

const repoRoot = path.resolve(__dirname, '../..');
const extensionPath = path.join(repoRoot, 'extension');
const fakeVscode = {
  workspace: {
    workspaceFolders: [{ uri: { fsPath: repoRoot } }],
    getConfiguration: () => ({
      get: (key, fallback) => key === 'greencode.cpuTdpWatts' ? 45 : fallback,
      inspect: () => undefined,
    }),
  },
  window: {
    createOutputChannel: () => ({ appendLine() {}, append() {}, dispose() {} }),
    activeTextEditor: undefined,
  },
};
const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === 'vscode') return fakeVscode;
  return originalLoad.call(this, request, parent, isMain);
};
const { PythonService } = require('../out/services/pythonService.js');
Module._load = originalLoad;

test('PythonService spawns bridge and receives canonical benchmark schema', async () => {
  const service = new PythonService({ extensionPath });
  const result = await service.benchmarkCandidates(
    path.join(repoRoot, 'example.py'),
    'sum(range(1000))\n',
    'sum(range(100))\n',
  );
  assert.equal(result.original.status, 'success');
  assert.equal(result.optimized.status, 'success');
  assert.equal(result.energy_comparison.is_valid_comparison, true);
  assert.equal(result.original.energy.status, 'estimated');
  assert.equal(result.optimized.energy.status, 'estimated');
  assert.equal(typeof result.original.energy.joules, 'number');
  assert.equal(typeof result.optimized.energy.joules, 'number');
  assert.equal(typeof result.energy_comparison.energy_savings_joules, 'number');
  assert.equal(result.original.timing.median_ms > 0, true);
  assert.equal(result.optimized.timing.median_ms > 0, true);
  service.dispose();
});
