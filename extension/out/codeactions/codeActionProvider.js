"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.GreenCodeCodeActionProvider = void 0;
const vscode = __importStar(require("vscode"));
const constants_1 = require("../constants");
/**
 * GreenCode AI Code Action Provider
 *
 * Provides Quick Fix actions (Ctrl + .) when the cursor is on a GreenCode
 * diagnostic warning. This gives a persistent, per-finding Accept/Reject/Diff
 * experience that doesn't disappear like notification toasts.
 */
class GreenCodeCodeActionProvider {
    static providedCodeActionKinds = [
        vscode.CodeActionKind.QuickFix,
    ];
    provideCodeActions(document, _range, context, _token) {
        const actions = [];
        for (const diagnostic of context.diagnostics) {
            if (diagnostic.source !== 'GreenCode AI') {
                continue;
            }
            const oppId = diagnostic.code;
            if (!oppId) {
                continue;
            }
            // Quick Fix 1: Accept this optimization (preferred action, shown first)
            const acceptAction = new vscode.CodeAction('GreenCode: Accept this optimization', vscode.CodeActionKind.QuickFix);
            acceptAction.command = {
                command: constants_1.COMMANDS.ACCEPT_PATCH,
                title: 'Accept Optimization',
                arguments: [document.uri, oppId],
            };
            acceptAction.diagnostics = [diagnostic];
            acceptAction.isPreferred = true;
            // Quick Fix 2: View side-by-side diff
            const diffAction = new vscode.CodeAction('GreenCode: View optimization diff', vscode.CodeActionKind.QuickFix);
            diffAction.command = {
                command: constants_1.COMMANDS.VIEW_DIFF,
                title: 'View Diff',
                arguments: [document.uri, oppId],
            };
            diffAction.diagnostics = [diagnostic];
            // Quick Fix 3: Reject this optimization
            const rejectAction = new vscode.CodeAction('GreenCode: Reject this optimization', vscode.CodeActionKind.QuickFix);
            rejectAction.command = {
                command: constants_1.COMMANDS.REJECT_PATCH,
                title: 'Reject Optimization',
                arguments: [document.uri, oppId],
            };
            rejectAction.diagnostics = [diagnostic];
            actions.push(acceptAction, diffAction, rejectAction);
        }
        return actions;
    }
}
exports.GreenCodeCodeActionProvider = GreenCodeCodeActionProvider;
//# sourceMappingURL=codeActionProvider.js.map