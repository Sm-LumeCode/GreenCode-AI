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
exports.DiagnosticsManager = void 0;
const vscode = __importStar(require("vscode"));
const constants_1 = require("../constants");
class DiagnosticsManager {
    diagnosticCollection;
    warningDecorationType;
    decorationMap = new Map();
    constructor() {
        this.diagnosticCollection =
            vscode.languages.createDiagnosticCollection('greencode');
        // Bold visible amber/orange background highlight for inefficient code
        this.warningDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(234, 88, 12, 0.35)',
                border: '1.5px solid rgba(234, 88, 12, 0.95)',
                borderRadius: '3px',
                isWholeLine: true,
                overviewRulerColor: '#ea580c',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
                after: {
                    contentText: '   ⚠️ GreenCode: Inefficient Code Detected',
                    color: '#fb923c',
                    fontWeight: 'bold',
                    fontStyle: 'normal',
                },
            });
        // Reapply decorations if user switches tabs
        vscode.window.onDidChangeActiveTextEditor((editor) => {
            if (editor) {
                this.applyDecorations(editor);
            }
        });
    }
    /**
     * Sets diagnostics and visible background highlights for detected opportunities
     */
    updateDiagnostics(document, opportunities) {
        const config = vscode.workspace.getConfiguration();
        const enabled = config.get(constants_1.CONFIG_KEYS.ENABLE_DIAGNOSTICS, true);
        const docKey = document.uri.fsPath.toLowerCase();
        if (!enabled || opportunities.length === 0) {
            this.clearDiagnostics(document.uri);
            return;
        }
        const diagnostics = [];
        const highlightRanges = [];
        for (const opp of opportunities) {
            const startLine = Math.max(0, opp.line_start - 1);
            const endLine = Math.max(startLine, opp.line_end - 1);
            // Protect against out-of-range line indices
            const lineCount = document.lineCount;
            const safeStartLine = Math.min(startLine, lineCount - 1);
            const safeEndLine = Math.min(endLine, lineCount - 1);
            // Find the specific bottleneck statement (loop or function header)
            let targetStartLine = safeStartLine;
            let targetEndLine = safeStartLine;
            for (let i = safeStartLine; i <= safeEndLine; i++) {
                const lineText = document.lineAt(i).text.trim();
                if (lineText.startsWith('for ') || lineText.startsWith('while ')) {
                    targetStartLine = i;
                    targetEndLine = i;
                    break;
                }
            }
            const startChar = document.lineAt(targetStartLine).firstNonWhitespaceCharacterIndex;
            const endChar = document.lineAt(targetEndLine).text.length;
            const range = new vscode.Range(targetStartLine, startChar, targetEndLine, endChar);
            let severity = vscode.DiagnosticSeverity.Warning;
            const confPercent = Math.round(opp.confidence * 100);
            const message = `🌿 [GreenCode AI - ${opp.category}] ${opp.reason} (Confidence: ${confPercent}%)`;
            const diagnostic = new vscode.Diagnostic(range, message, severity);
            diagnostic.source = 'GreenCode AI';
            diagnostic.code = opp.category;
            diagnostics.push(diagnostic);
            highlightRanges.push(range);
        }
        this.diagnosticCollection.set(document.uri, diagnostics);
        this.decorationMap.set(docKey, highlightRanges);
        // Apply visible background highlight to all matching visible editors
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.fsPath.toLowerCase() === docKey) {
                editor.setDecorations(this.warningDecorationType, highlightRanges);
            }
        }
        // Also explicitly apply to active editor if it matches
        if (vscode.window.activeTextEditor &&
            vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey) {
            vscode.window.activeTextEditor.setDecorations(this.warningDecorationType, highlightRanges);
        }
    }
    applyDecorations(editor) {
        const docKey = editor.document.uri.fsPath.toLowerCase();
        const ranges = this.decorationMap.get(docKey);
        if (ranges && ranges.length > 0) {
            editor.setDecorations(this.warningDecorationType, ranges);
        }
    }
    /**
     * Clears diagnostics and highlights for a given URI
     */
    clearDiagnostics(uri) {
        const docKey = uri.fsPath.toLowerCase();
        this.diagnosticCollection.delete(uri);
        this.decorationMap.delete(docKey);
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.fsPath.toLowerCase() === docKey) {
                editor.setDecorations(this.warningDecorationType, []);
            }
        }
        if (vscode.window.activeTextEditor &&
            vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey) {
            vscode.window.activeTextEditor.setDecorations(this.warningDecorationType, []);
        }
    }
    /**
     * Clears all diagnostics and highlights
     */
    clearAll() {
        this.diagnosticCollection.clear();
        this.decorationMap.clear();
        for (const editor of vscode.window.visibleTextEditors) {
            editor.setDecorations(this.warningDecorationType, []);
        }
    }
    dispose() {
        this.diagnosticCollection.dispose();
        this.warningDecorationType.dispose();
        this.decorationMap.clear();
    }
}
exports.DiagnosticsManager = DiagnosticsManager;
//# sourceMappingURL=diagnosticsManager.js.map