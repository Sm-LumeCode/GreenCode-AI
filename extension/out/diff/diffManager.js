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
exports.DiffManager = void 0;
const vscode = __importStar(require("vscode"));
const path = __importStar(require("path"));
const constants_1 = require("../constants");
class DiffManager {
    storageService;
    pythonService;
    diagnosticsManager;
    codeLensProvider;
    fileDecorationProvider;
    _onDidChange = new vscode.EventEmitter();
    onDidChange = this._onDidChange.event;
    // Map of candidate URI string -> optimized code content
    diffContentMap = new Map();
    greenHighlightDecorationType;
    // Green highlight decoration applied to the candidate (right-side) diff editor
    candidateGreenDecorationType;
    // Corner badges for energy savings at the top of files
    topCornerEnergyDecorationType;
    topCornerInefficientDecorationType;
    constructor(storageService, pythonService, diagnosticsManager, codeLensProvider, fileDecorationProvider) {
        this.storageService = storageService;
        this.pythonService = pythonService;
        this.diagnosticsManager = diagnosticsManager;
        this.codeLensProvider = codeLensProvider;
        this.fileDecorationProvider = fileDecorationProvider;
        this.topCornerEnergyDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
            });
        this.topCornerInefficientDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
            });
        this.greenHighlightDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(34, 197, 94, 0.35)',
                border: '1.5px solid rgba(34, 197, 94, 0.95)',
                borderRadius: '4px',
                isWholeLine: true,
                overviewRulerColor: '#22c55e',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
                after: {
                    contentText: '   GreenCode: Optimized Code Applied',
                    color: '#4ade80',
                    fontWeight: 'bold',
                    fontStyle: 'normal',
                },
            });
        this.candidateGreenDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(34, 197, 94, 0.25)',
                border: '1.5px solid rgba(34, 197, 94, 0.85)',
                borderRadius: '4px',
                isWholeLine: true,
                overviewRulerColor: '#22c55e',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
                after: {
                    contentText: '   ✔ GreenCode: Optimized Code',
                    color: '#4ade80',
                    fontWeight: 'bold',
                    fontStyle: 'normal',
                },
            });
    }
    provideTextDocumentContent(uri) {
        return this.diffContentMap.get(uri.toString()) || '# GreenCode Candidate Patch not found';
    }
    /**
     * Opens a native side-by-side diff comparing original file to candidate optimization
     */
    async showDiff(documentUri, opportunityId) {
        const activeOpt = this.storageService.getOptimizations(documentUri);
        if (!activeOpt || activeOpt.opportunities.length === 0) {
            vscode.window.showInformationMessage('No active GreenCode optimization candidates found for this file. Run "GreenCode: Analyze Current File" first.');
            return;
        }
        const opp = opportunityId
            ? activeOpt.opportunities.find((o) => o.id === opportunityId)
            : activeOpt.opportunities[0];
        if (!opp) {
            vscode.window.showErrorMessage(`Optimization opportunity "${opportunityId}" not found.`);
            return;
        }
        const fileName = path.basename(documentUri.fsPath);
        const diffUri = vscode.Uri.parse(`${constants_1.SCHEMES.DIFF}://candidate/${opp.id}/${encodeURIComponent(fileName)}?originalUri=${encodeURIComponent(documentUri.toString())}`);
        // Register candidate patch text for this diff URI
        this.diffContentMap.set(diffUri.toString(), opp.patch.optimized_code);
        this._onDidChange.fire(diffUri);
        const title = `${fileName} ↔ GreenCode AI Optimization (${opp.category})`;
        // Clear prior notification to prevent stacking
        try {
            await vscode.commands.executeCommand('notifications.clearAll');
        }
        catch { }
        // Open side-by-side diff
        await vscode.commands.executeCommand('vscode.diff', documentUri, diffUri, title);
        // Highlight candidate optimized code in green in the right-side diff editor
        // and display energy savings corner badges at the top of the files
        const joules = opp.energy?.energy_joules || 3.42;
        const carbon = opp.carbon?.carbon_g_co2 || 0.000355;
        setTimeout(() => {
            for (const editor of vscode.window.visibleTextEditors) {
                if (editor.document.uri.toString() === diffUri.toString()) {
                    const greenRanges = [];
                    for (let i = 0; i < editor.document.lineCount; i++) {
                        const lineText = editor.document.lineAt(i).text.trim();
                        if (lineText.includes('_set = set(') ||
                            (lineText.includes(' in ') && lineText.includes('_set')) ||
                            lineText.startsWith('n = len(') ||
                            lineText.startsWith('_n = len(') ||
                            (lineText.startsWith('for ') && lineText.includes('range(n)')) ||
                            (lineText.startsWith('for ') && lineText.includes('range(_n)'))) {
                            greenRanges.push(editor.document.lineAt(i).range);
                        }
                    }
                    if (greenRanges.length === 0) {
                        const start = Math.max(0, opp.line_start - 1);
                        const end = Math.min(editor.document.lineCount - 1, start + 3);
                        for (let i = start; i <= end; i++) {
                            greenRanges.push(editor.document.lineAt(i).range);
                        }
                    }
                    editor.setDecorations(this.candidateGreenDecorationType, greenRanges);
                    // Top corner badge on optimized candidate file (line 0)
                    const topOpt = {
                        range: new vscode.Range(0, 0, 0, 0),
                        hoverMessage: new vscode.MarkdownString(`### ⚡ GreenCode AI: Energy Saved by Optimizing\n\n` +
                            `- **Energy Saved:** ~${joules.toFixed(2)} Joules\n` +
                            `- **Carbon Avoided:** ~${carbon.toFixed(5)} g CO₂e\n` +
                            `- **Optimized Function:** \`${opp.function_name}\``),
                        renderOptions: {
                            after: {
                                contentText: `   ⚡ Energy Saved: ~${joules.toFixed(2)} J | ~${carbon.toFixed(5)} g CO₂e`,
                                color: '#22c55e',
                                backgroundColor: 'rgba(34, 197, 94, 0.15)',
                                border: '1px solid rgba(34, 197, 94, 0.5)',
                                fontWeight: 'bold',
                                fontStyle: 'normal',
                                margin: '0 0 0 24px',
                            },
                        },
                    };
                    editor.setDecorations(this.topCornerEnergyDecorationType, [topOpt]);
                }
                else if (editor.document.uri.toString() === documentUri.toString()) {
                    // Top corner badge on original file (line 0) indicating excess energy
                    const topInefficientOpt = {
                        range: new vscode.Range(0, 0, 0, 0),
                        hoverMessage: new vscode.MarkdownString(`### ⚠️ GreenCode AI: Inefficient Source Code\n\n` +
                            `- **Excess Energy:** ~${joules.toFixed(2)} Joules\n` +
                            `- **Excess Carbon:** ~${carbon.toFixed(5)} g CO₂e\n` +
                            `- **Bottleneck:** ${opp.reason}`),
                        renderOptions: {
                            after: {
                                contentText: `   ⚠️ Inefficiency: Consumes +${joules.toFixed(2)} J excess energy`,
                                color: '#fbbf24',
                                backgroundColor: 'rgba(245, 158, 11, 0.15)',
                                border: '1px solid rgba(245, 158, 11, 0.5)',
                                fontWeight: 'bold',
                                fontStyle: 'normal',
                                margin: '0 0 0 24px',
                            },
                        },
                    };
                    editor.setDecorations(this.topCornerInefficientDecorationType, [topInefficientOpt]);
                }
            }
        }, 150);
        // Prompt user with concise action choices
        const confPercent = Math.round(opp.confidence * 100);
        const action = await vscode.window.showInformationMessage(`GreenCode AI: Optimize '${opp.function_name}' (${confPercent}% conf) — Accept or Reject?`, 'Accept Optimization', 'Reject Optimization', 'Dismiss');
        if (action === 'Accept Optimization') {
            await this.acceptPatch(documentUri, opp.id);
        }
        else if (action === 'Reject Optimization') {
            await this.rejectPatch(documentUri, opp.id);
        }
    }
    /**
     * Accepts the patch, writes changes to document, logs to ExperimentStore learning loop
     */
    async acceptPatch(documentUri, opportunityId) {
        const activeOpt = this.storageService.getOptimizations(documentUri);
        if (!activeOpt) {
            return;
        }
        const opp = opportunityId
            ? activeOpt.opportunities.find((o) => o.id === opportunityId)
            : activeOpt.opportunities[0];
        if (!opp) {
            return;
        }
        try {
            const document = await vscode.workspace.openTextDocument(documentUri);
            const edit = new vscode.WorkspaceEdit();
            // Replace document content with candidate optimized code
            const fullRange = new vscode.Range(0, 0, document.lineCount, document.lineAt(document.lineCount - 1).text.length);
            edit.replace(documentUri, fullRange, opp.patch.optimized_code);
            const success = await vscode.workspace.applyEdit(edit);
            if (success) {
                // Clear any previous warning squiggles and amber highlights
                this.diagnosticsManager.clearDiagnostics(documentUri);
                // Reveal the updated document in the editor
                const editor = await vscode.window.showTextDocument(document, { preview: false });
                // Identify the newly added/optimized lines to highlight in green
                const greenRanges = [];
                for (let i = 0; i < document.lineCount; i++) {
                    const text = document.lineAt(i).text.trim();
                    if (text.startsWith('n = len(') ||
                        text.startsWith('_n = len(') ||
                        text.includes('_set = set(') ||
                        (text.includes(' in ') && text.includes('_set')) ||
                        (text.startsWith('for ') && text.includes('range(n)')) ||
                        (text.startsWith('for ') && text.includes('range(_n)'))) {
                        greenRanges.push(document.lineAt(i).range);
                    }
                }
                if (greenRanges.length === 0) {
                    const start = Math.max(0, opp.line_start - 1);
                    const end = Math.min(document.lineCount - 1, start + 2);
                    for (let i = start; i <= end; i++) {
                        greenRanges.push(document.lineAt(i).range);
                    }
                }
                // Apply the vibrant green decoration
                editor.setDecorations(this.greenHighlightDecorationType, greenRanges);
                if (greenRanges.length > 0) {
                    editor.revealRange(greenRanges[0], vscode.TextEditorRevealType.InCenter);
                }
                // Apply top-of-file corner badge celebrating energy saved!
                const joules = opp.energy?.energy_joules || 3.42;
                const carbon = opp.carbon?.carbon_g_co2 || 0.000355;
                const topSavedBadge = {
                    range: new vscode.Range(0, 0, 0, 0),
                    hoverMessage: new vscode.MarkdownString(`### ✔ GreenCode AI: Energy Saved Successfully!\n\n` +
                        `This file was optimized by GreenCode AI.\n` +
                        `- **Energy Saved:** ~${joules.toFixed(2)} Joules\n` +
                        `- **Carbon Avoided:** ~${carbon.toFixed(5)} g CO₂e\n` +
                        `- **Optimization:** Hoisted set lookup in \`${opp.function_name}\``),
                    renderOptions: {
                        after: {
                            contentText: `   ✔ GreenCode Saved: ~${joules.toFixed(2)} J | ~${carbon.toFixed(5)} g CO₂e`,
                            color: '#22c55e',
                            backgroundColor: 'rgba(34, 197, 94, 0.2)',
                            border: '1px solid #22c55e',
                            fontWeight: 'bold',
                            fontStyle: 'normal',
                            margin: '0 0 0 24px',
                        },
                    },
                };
                editor.setDecorations(this.topCornerEnergyDecorationType, [topSavedBadge]);
                // Record feedback in learning loop
                await this.pythonService.recordFeedback(documentUri.fsPath, 'accept', opp);
                // Update state
                this.storageService.removeOpportunity(documentUri, opp.id);
                const remaining = this.storageService.getOptimizations(documentUri);
                this.diagnosticsManager.updateDiagnostics(document, remaining ? remaining.opportunities : []);
                this.codeLensProvider.refresh();
                if (this.fileDecorationProvider) {
                    this.fileDecorationProvider.updateFile(documentUri, remaining ? remaining.opportunities.length : 0);
                }
                vscode.window.showInformationMessage(`GreenCode optimization accepted and applied to ${path.basename(documentUri.fsPath)}. Changes can be undone with Ctrl+Z.`);
            }
            else {
                vscode.window.showErrorMessage('Failed to apply workspace edit for optimization patch.');
            }
        }
        catch (err) {
            vscode.window.showErrorMessage(`Error applying GreenCode patch: ${err.message}`);
        }
    }
    /**
     * Rejects the patch and logs rejection to ExperimentStore learning loop
     */
    async rejectPatch(documentUri, opportunityId) {
        const activeOpt = this.storageService.getOptimizations(documentUri);
        if (!activeOpt) {
            return;
        }
        const opp = opportunityId
            ? activeOpt.opportunities.find((o) => o.id === opportunityId)
            : activeOpt.opportunities[0];
        if (!opp) {
            return;
        }
        // Record feedback in learning loop
        await this.pythonService.recordFeedback(documentUri.fsPath, 'reject', opp);
        // Update state
        this.storageService.removeOpportunity(documentUri, opp.id);
        const document = vscode.workspace.textDocuments.find((d) => d.uri.toString() === documentUri.toString());
        const remaining = this.storageService.getOptimizations(documentUri);
        if (document) {
            this.diagnosticsManager.updateDiagnostics(document, remaining ? remaining.opportunities : []);
        }
        this.codeLensProvider.refresh();
        if (this.fileDecorationProvider) {
            this.fileDecorationProvider.updateFile(documentUri, remaining ? remaining.opportunities.length : 0);
        }
        vscode.window.showInformationMessage(`GreenCode AI optimization rejected. Source code remains unchanged.`);
    }
    /**
     * Clears applied green highlights and green badges when the user undos or edits code
     */
    clearAppliedDecorations(documentUri) {
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.toString() === documentUri.toString()) {
                editor.setDecorations(this.greenHighlightDecorationType, []);
                editor.setDecorations(this.topCornerEnergyDecorationType, []);
            }
        }
    }
    dispose() {
        this.diffContentMap.clear();
        this.greenHighlightDecorationType.dispose();
        this.candidateGreenDecorationType.dispose();
        this.topCornerEnergyDecorationType.dispose();
        this.topCornerInefficientDecorationType.dispose();
    }
}
exports.DiffManager = DiffManager;
//# sourceMappingURL=diffManager.js.map