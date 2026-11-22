"use strict";
/**
 * Data contracts and type definitions for GreenCode AI
 * Matches backend data structures from greencode/core/types.py
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.isBenchmarkError = isBenchmarkError;
function isBenchmarkError(response) {
    return 'status' in response && response.status === 'error';
}
//# sourceMappingURL=types.js.map