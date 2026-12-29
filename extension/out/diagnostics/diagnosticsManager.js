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
    topCornerEnergyDecorationType;
    decorationMap = new Map();
    energyBadgeMap = new Map();
    activeEditorListener;
    constructor() {
        this.diagnosticCollection =
            vscode.languages.createDiagnosticCollection('greencode');
        // Red background highlight for inefficient code
        this.warningDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(239, 68, 68, 0.22)',
                border: '1px solid rgba(239, 68, 68, 0.65)',
                borderRadius: '3px',
                isWholeLine: true,
                overviewRulerColor: '#ef4444',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
            });
        // Top-of-file corner badge showing energy savings
        this.topCornerEnergyDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
            });
        // Reapply decorations if user switches tabs
        this.activeEditorListener = vscode.window.onDidChangeActiveTextEditor((editor) => {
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
            const message = `[GreenCode AI - ${opp.category}] ${opp.reason} (Confidence: ${confPercent}%)`;
            const diagnostic = new vscode.Diagnostic(range, message, severity);
            diagnostic.source = 'GreenCode AI';
            diagnostic.code = opp.id;
            diagnostics.push(diagnostic);
            highlightRanges.push(range);
        }
        const cornerBadges = [
            {
                range: new vscode.Range(0, 0, 0, 0),
                hoverMessage: new vscode.MarkdownString(`### GreenCode AI: Optimization Opportunity\n\n` +
                    `- **Runtime, energy, and carbon:** Unavailable (benchmark not run)\n` +
                    `- **Opportunities:** ${opportunities.length} bottleneck(s) detected\n\n` +
                    `*Click "Review Diff" or CodeLens to inspect and accept candidate patches.*`),
                renderOptions: {
                    after: {
                        contentText: '   GreenCode AI: optimization candidate available; benchmark unavailable',
                        color: '#22c55e',
                        backgroundColor: 'rgba(34, 197, 94, 0.15)',
                        border: '1px solid rgba(34, 197, 94, 0.5)',
                        fontWeight: 'bold',
                        fontStyle: 'normal',
                        margin: '0 0 0 24px',
                    },
                },
            },
        ];
        this.diagnosticCollection.set(document.uri, diagnostics);
        this.decorationMap.set(docKey, highlightRanges);
        this.energyBadgeMap.set(docKey, cornerBadges);
        // Apply visible highlights and top corner energy badge to matching real file editors only
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.scheme === 'file' && editor.document.uri.fsPath.toLowerCase() === docKey) {
                editor.setDecorations(this.warningDecorationType, highlightRanges);
                editor.setDecorations(this.topCornerEnergyDecorationType, cornerBadges);
            }
        }
        // Also explicitly apply to active editor if it matches a real file
        if (vscode.window.activeTextEditor &&
            vscode.window.activeTextEditor.document.uri.scheme === 'file' &&
            vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey) {
            vscode.window.activeTextEditor.setDecorations(this.warningDecorationType, highlightRanges);
            vscode.window.activeTextEditor.setDecorations(this.topCornerEnergyDecorationType, cornerBadges);
        }
    }
    /** Shows detector findings whose candidates were withheld or unsupported. */
    updateFindingWarnings(document, findings) {
        const config = vscode.workspace.getConfiguration();
        if (!config.get(constants_1.CONFIG_KEYS.ENABLE_DIAGNOSTICS, true) || findings.length === 0) {
            this.clearDiagnostics(document.uri);
            return;
        }
        const docKey = document.uri.fsPath.toLowerCase();
        const diagnostics = [];
        const highlightRanges = [];
        for (const finding of findings) {
            const start = Math.max(0, Math.min(document.lineCount - 1, finding.start_line - 1));
            const end = Math.max(start, Math.min(document.lineCount - 1, finding.end_line - 1));
            const range = new vscode.Range(start, 0, end, document.lineAt(end).text.length);
            const reasons = [...finding.safety_reasons, ...finding.scorer_suppression_reasons].join(' ');
            const diagnostic = new vscode.Diagnostic(range, `[GreenCode AI - ${finding.pattern}] Detected, candidate withheld (${finding.safety_status}; score ${finding.score.toFixed(2)}, ${finding.score_bucket}). ${reasons}`, vscode.DiagnosticSeverity.Warning);
            diagnostic.source = 'GreenCode AI';
            diagnostic.code = finding.id;
            diagnostics.push(diagnostic);
            highlightRanges.push(range);
        }
        this.diagnosticCollection.set(document.uri, diagnostics);
        this.decorationMap.set(docKey, highlightRanges);
        this.energyBadgeMap.delete(docKey);
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.scheme === 'file' && editor.document.uri.fsPath.toLowerCase() === docKey) {
                editor.setDecorations(this.warningDecorationType, highlightRanges);
                editor.setDecorations(this.topCornerEnergyDecorationType, []);
            }
        }
    }
    applyDecorations(editor) {
        if (editor.document.uri.scheme !== 'file') {
            editor.setDecorations(this.warningDecorationType, []);
            editor.setDecorations(this.topCornerEnergyDecorationType, []);
            return;
        }
        const docKey = editor.document.uri.fsPath.toLowerCase();
        const ranges = this.decorationMap.get(docKey);
        if (ranges && ranges.length > 0) {
            editor.setDecorations(this.warningDecorationType, ranges);
        }
        const badges = this.energyBadgeMap.get(docKey);
        if (badges && badges.length > 0) {
            editor.setDecorations(this.topCornerEnergyDecorationType, badges);
        }
    }
    /**
     * Clears diagnostics and highlights for a given URI
     */
    clearDiagnostics(uri) {
        const docKey = uri.fsPath.toLowerCase();
        this.diagnosticCollection.delete(uri);
        this.decorationMap.delete(docKey);
        this.energyBadgeMap.delete(docKey);
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.fsPath.toLowerCase() === docKey) {
                editor.setDecorations(this.warningDecorationType, []);
                editor.setDecorations(this.topCornerEnergyDecorationType, []);
            }
        }
        if (vscode.window.activeTextEditor &&
            vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey) {
            vscode.window.activeTextEditor.setDecorations(this.warningDecorationType, []);
            vscode.window.activeTextEditor.setDecorations(this.topCornerEnergyDecorationType, []);
        }
    }
    /**
     * Clears all diagnostics and highlights
     */
    clearAll() {
        this.diagnosticCollection.clear();
        this.decorationMap.clear();
        this.energyBadgeMap.clear();
        for (const editor of vscode.window.visibleTextEditors) {
            editor.setDecorations(this.warningDecorationType, []);
            editor.setDecorations(this.topCornerEnergyDecorationType, []);
        }
    }
    dispose() {
        this.diagnosticCollection.dispose();
        this.activeEditorListener.dispose();
        this.warningDecorationType.dispose();
        this.topCornerEnergyDecorationType.dispose();
        this.decorationMap.clear();
        this.energyBadgeMap.clear();
    }
}
exports.DiagnosticsManager = DiagnosticsManager;
//# sourceMappingURL=diagnosticsManager.js.map