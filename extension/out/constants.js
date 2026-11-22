"use strict";
/**
 * Global Constants for GreenCode AI VS Code Extension
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.CONFIG_KEYS = exports.SCHEMES = exports.CONTEXT_KEYS = exports.COMMANDS = exports.OUTPUT_CHANNEL_NAME = exports.EXTENSION_ID = void 0;
exports.EXTENSION_ID = 'greencode-ai';
exports.OUTPUT_CHANNEL_NAME = 'GreenCode AI';
exports.COMMANDS = {
    ANALYZE_CURRENT_FILE: 'greencode.analyzeCurrentFile',
    SCAN_WORKSPACE: 'greencode.scanWorkspace',
    SCAN_FOLDER: 'greencode.scanFolder',
    VIEW_DIFF: 'greencode.viewDiff',
    ACCEPT_PATCH: 'greencode.acceptPatch',
    REJECT_PATCH: 'greencode.rejectPatch',
    REVIEW_NEXT: 'greencode.reviewNextOptimization',
    REVIEW_PREVIOUS: 'greencode.reviewPreviousOptimization',
    REVIEW_RESUME: 'greencode.resumeWorkspaceReview',
    ENERGY_BANNER_DETAILS: 'greencode.energyBannerDetails',
    ACCEPT_ACTIVE_REVIEW: 'greencode.acceptActiveOptimization',
    REJECT_ACTIVE_REVIEW: 'greencode.rejectActiveOptimization',
    DISMISS_ACTIVE_REVIEW: 'greencode.dismissOptimizationReview',
    CLEAR_DIAGNOSTICS: 'greencode.clearDiagnostics',
};
exports.CONTEXT_KEYS = {
    HAS_ACTIVE_OPTIMIZATION: 'greencode.hasActiveOptimization',
};
exports.SCHEMES = {
    DIFF: 'greencode-diff',
    ORIGINAL: 'greencode-original',
};
exports.CONFIG_KEYS = {
    PYTHON_PATH: 'greencode.pythonPath',
    ENABLE_DIAGNOSTICS: 'greencode.enableDiagnostics',
    ENABLE_CODELENS: 'greencode.enableCodeLens',
    BACKEND_PATH: 'greencode.backendPath',
    MODE: 'greencode.mode',
    PROVIDER: 'greencode.provider',
};
//# sourceMappingURL=constants.js.map