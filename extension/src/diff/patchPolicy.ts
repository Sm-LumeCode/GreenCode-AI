import { OptimizationOpportunity } from '../contracts/types';

export type CandidateReview =
  | { ok: true; code: string }
  | { ok: false; reason: 'stale' | 'unverified' | 'empty' | 'refused' | 'unchanged' | 'invalid_patch' };

export type CandidateReplacement =
  | { ok: true; startOffset: number; endOffset: number; replacement: string }
  | { ok: false; reason: 'invalid_patch' };

/** Extract the replacement span from the full-file candidate without touching its context. */
export function candidateReplacementForRange(
  original: string,
  candidate: string,
  lineStart: number,
  lineEnd: number
): CandidateReplacement {
  const originalLines = original.split(/\r?\n/);
  if (lineStart < 1 || lineEnd < lineStart || lineEnd > originalLines.length) {
    return { ok: false, reason: 'invalid_patch' };
  }
  const lineOffset = (zeroBasedLine: number): number => {
    if (zeroBasedLine <= 0) return 0;
    let offset = 0;
    for (let line = 0; line < zeroBasedLine; line += 1) {
      const newline = original.indexOf('\n', offset);
      if (newline < 0) return original.length;
      offset = newline + 1;
    }
    return offset;
  };
  const startOffset = lineOffset(lineStart - 1);
  const endOffset = lineEnd < originalLines.length ? lineOffset(lineEnd) : original.length;
  const prefix = original.slice(0, startOffset);
  const suffix = original.slice(endOffset);
  if (candidate.length < prefix.length + suffix.length
      || !candidate.startsWith(prefix)
      || (suffix.length > 0 && !candidate.endsWith(suffix))) {
    return { ok: false, reason: 'invalid_patch' };
  }
  const replacementEnd = suffix.length ? candidate.length - suffix.length : candidate.length;
  return {
    ok: true,
    startOffset,
    endOffset,
    replacement: candidate.slice(prefix.length, replacementEnd),
  };
}

export type ReviewQueueStatus = 'pending' | 'accepted' | 'rejected' | 'stale';

/** Locate the next/previous pending item; dismissed items remain pending. */
export function nextPendingIndex(
  statuses: ReviewQueueStatus[],
  currentIndex: number,
  direction: -1 | 1
): number | undefined {
  for (let index = currentIndex + direction; index >= 0 && index < statuses.length; index += direction) {
    if (statuses[index] === 'pending') return index;
  }
  return undefined;
}

export function sourceRangesOverlap(
  left: { line_start: number; line_end: number },
  right: { line_start: number; line_end: number }
): boolean {
  return left.line_start <= right.line_end && right.line_start <= left.line_end;
}

/** One gate shared by Review Diff and Accept so neither can use a different patch. */
export function candidateForReview(
  currentSource: string,
  opportunity: OptimizationOpportunity
): CandidateReview {
  const patch = opportunity.patch;
  if (currentSource !== patch.original_code) return { ok: false, reason: 'stale' };
  if (opportunity.verification_passed !== true) return { ok: false, reason: 'unverified' };
  if (patch.generation_status === 'refused' || patch.generation_status === 'no_change') {
    return { ok: false, reason: 'refused' };
  }
  if (!patch.optimized_code.trim()) return { ok: false, reason: 'empty' };
  const normalize = (value: string) => value.replace(/\r\n/g, '\n').split('\n').map((line) => line.trimEnd()).join('\n').trim();
  if (normalize(patch.optimized_code) === normalize(patch.original_code)) {
    return { ok: false, reason: 'unchanged' };
  }
  if (!candidateReplacementForRange(
    patch.original_code,
    patch.optimized_code,
    patch.line_start,
    patch.line_end
  ).ok) return { ok: false, reason: 'invalid_patch' };
  return { ok: true, code: patch.optimized_code };
}
