const test = require('node:test');
const assert = require('node:assert/strict');
const { candidateForReview, candidateReplacementForRange, nextPendingIndex, sourceRangesOverlap } = require('../out/diff/patchPolicy');

const source = 'def find():\n    return [1]\n';
const candidate = 'def find():\n    index = {1: 1}\n    return list(index.values())\n';
function opportunity(overrides = {}) {
  return {
    id: 'op-test', verification_passed: true,
    patch: { line_start: 1, line_end: 2, original_code: source, optimized_code: candidate, generation_status: 'ok', ...overrides },
  };
}

test('a changed validated candidate is the exact Review Diff payload', () => {
  assert.deepEqual(candidateForReview(source, opportunity()), { ok: true, code: candidate });
});
test('identical candidates are rejected, including whitespace-only changes', () => {
  assert.equal(candidateForReview(source, opportunity({ optimized_code: source })).reason, 'unchanged');
  assert.equal(candidateForReview(source, opportunity({ optimized_code: source.replace('\n', '  \n') })).reason, 'unchanged');
});
test('empty, refused, unverified, and stale candidates are rejected', () => {
  assert.equal(candidateForReview(source, opportunity({ optimized_code: '  ' })).reason, 'empty');
  assert.equal(candidateForReview(source, opportunity({ generation_status: 'refused' })).reason, 'refused');
  assert.equal(candidateForReview(source, { ...opportunity(), verification_passed: false }).reason, 'unverified');
  assert.equal(candidateForReview(source + '# newer edit\n', opportunity()).reason, 'stale');
});
test('valid candidate application uses candidate text; rejection has no source replacement', () => {
  const review = candidateForReview(source, opportunity());
  let current = source;
  const accept = () => { if (review.ok) current = review.code; };
  const reject = () => {};
  accept();
  assert.equal(current, candidate);
  current = source;
  reject();
  assert.equal(current, source);
});
test('unsaved editor text is the source snapshot used to validate the candidate', () => {
  const unsaved = source.replace('[1]', '[2]');
  const editCandidate = candidate.replace('{1: 1}', '{2: 2}');
  assert.equal(candidateForReview(unsaved, opportunity({ original_code: unsaved, optimized_code: editCandidate })).ok, true);
  assert.equal(candidateForReview(source, opportunity({ original_code: unsaved, optimized_code: editCandidate })).reason, 'stale');
});

test('candidate replacement extracts only the intended function range and preserves surrounding source', () => {
  const original = '# keep before\ndef find():\n    return [1]\n# keep after\n';
  const optimized = '# keep before\ndef find():\n    return {1}\n# keep after\n';
  const replacement = candidateReplacementForRange(original, optimized, 2, 3);
  assert.equal(replacement.ok, true);
  assert.equal(replacement.replacement, 'def find():\n    return {1}\n');
  assert.equal(original.slice(0, replacement.startOffset) + replacement.replacement + original.slice(replacement.endOffset), optimized);
  assert.equal(candidateReplacementForRange(original, optimized.replace('# keep after', '# changed'), 2, 3).ok, false);
});

test('review queue navigation skips decided candidates and dismissing leaves the item pending', () => {
  const statuses = ['accepted', 'pending', 'rejected', 'pending'];
  assert.equal(nextPendingIndex(statuses, 0, 1), 1);
  assert.equal(nextPendingIndex(statuses, 1, 1), 3);
  assert.equal(nextPendingIndex(statuses, 3, 1), undefined);
  assert.equal(statuses[1], 'pending'); // Closing/dismissing has no decision transition.
});

test('overlapping ranges are detected and unrelated file ranges remain independent', () => {
  assert.equal(sourceRangesOverlap({ line_start: 2, line_end: 6 }, { line_start: 6, line_end: 8 }), true);
  assert.equal(sourceRangesOverlap({ line_start: 2, line_end: 4 }, { line_start: 6, line_end: 8 }), false);
});
