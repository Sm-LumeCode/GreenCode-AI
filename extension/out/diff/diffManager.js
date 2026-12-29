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
const types_1 = require("../contracts/types");
const energySummary_1 = require("./energySummary");
const patchPolicy_1 = require("./patchPolicy");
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
    acceptedSaveUris = new Set();
    candidateUriByOpportunity = new Map();
    async navigateWorkspaceReview(_direction) { }
    async resumeWorkspaceReviewQueue() { }
    // Full-width banners & line highlights for side-by-side diff
    topCornerEnergyDecorationType;
    topCornerInefficientDecorationType;
    originalRedDecorationType;
    candidateGreenDecorationType;
    getActiveDiffContext() {
        const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
        if (!(input instanceof vscode.TabInputTextDiff))
            return undefined;
        const opportunityId = new URLSearchParams(input.modified.query).get('opportunityId');
        if (!opportunityId)
            return undefined;
        return { documentUri: this.resolveOriginalDocumentUri(input.original), opportunityId };
    }
    dismissActiveDiff() {
        const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
        if (!(input instanceof vscode.TabInputTextDiff))
            return;
        this.diffContentMap.delete(input.modified.toString());
        void vscode.commands.executeCommand('workbench.action.closeActiveEditor');
    }
    constructor(storageService, pythonService, diagnosticsManager, codeLensProvider, fileDecorationProvider) {
        this.storageService = storageService;
        this.pythonService = pythonService;
        this.diagnosticsManager = diagnosticsManager;
        this.codeLensProvider = codeLensProvider;
        this.fileDecorationProvider = fileDecorationProvider;
        // Right-side (candidate): green energy saved banner on line 0
        this.topCornerEnergyDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                backgroundColor: 'rgba(34, 197, 94, 0.15)',
                border: '1px solid rgba(34, 197, 94, 0.3)',
                after: {
                    color: '#22c55e',
                    fontWeight: '700',
                    margin: '0 0 0 12px',
                },
            });
        // Left-side (original): amber inefficiency warning banner on line 0
        this.topCornerInefficientDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                backgroundColor: 'rgba(245, 158, 11, 0.15)',
                border: '1px solid rgba(245, 158, 11, 0.3)',
                after: {
                    color: '#fbbf24',
                    fontWeight: '700',
                    margin: '0 0 0 12px',
                },
            });
        // Left-side (original): red highlight on removed/replaced lines
        this.originalRedDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(239, 68, 68, 0.22)',
                border: '1px solid rgba(239, 68, 68, 0.6)',
                borderRadius: '3px',
                isWholeLine: true,
                overviewRulerColor: '#ef4444',
                overviewRulerLane: vscode.OverviewRulerLane.Left,
            });
        // Right-side (candidate): green highlight on added/modified lines
        this.candidateGreenDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(34, 197, 94, 0.18)',
                border: '1px solid rgba(34, 197, 94, 0.6)',
                borderRadius: '3px',
                isWholeLine: true,
                overviewRulerColor: '#22c55e',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
            });
    }
    provideTextDocumentContent(uri) {
        return this.diffContentMap.get(uri.toString()) ?? '';
    }
    /** Resolve commands invoked while the native diff's virtual candidate is active. */
    resolveOriginalDocumentUri(uri) {
        if (uri.scheme !== constants_1.SCHEMES.DIFF && uri.scheme !== constants_1.SCHEMES.ORIGINAL)
            return uri;
        const original = new URLSearchParams(uri.query).get('originalUri');
        return original ? vscode.Uri.parse(original) : uri;
    }
    consumeAcceptedSave(uri) {
        const key = uri.toString();
        if (!this.acceptedSaveUris.has(key))
            return false;
        this.acceptedSaveUris.delete(key);
        return true;
    }
    activeOpportunityId() {
        const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
        if (!(input instanceof vscode.TabInputTextDiff))
            return undefined;
        return new URLSearchParams(input.modified.query).get('opportunityId') || undefined;
    }
    async closeReviewDiff(documentUri) {
        const activeTab = vscode.window.tabGroups.activeTabGroup.activeTab;
        const input = activeTab?.input;
        if (!(input instanceof vscode.TabInputTextDiff))
            return;
        if (this.resolveOriginalDocumentUri(input.original).toString() !== documentUri.toString())
            return;
        this.diffContentMap.delete(input.modified.toString());
        this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${new URLSearchParams(input.modified.query).get('opportunityId') || ''}`);
        await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
    }
    /**
     * Opens the native side-by-side diff comparing original file to candidate optimization.
     * Displays amber energy inefficiency banner on left, green energy savings on right,
     * and green highlights on optimized lines.
     */
    async showDiff(documentUri, opportunityId) {
        const activeOpt = this.storageService.getOptimizations(documentUri);
        if (!activeOpt || activeOpt.opportunities.length === 0) {
            vscode.window.showInformationMessage('No active GreenCode optimization candidates found for this file. Run "GreenCode: Analyze Current File" first.');
            return false;
        }
        const opp = opportunityId
            ? activeOpt.opportunities.find((o) => o.id === opportunityId)
            : activeOpt.opportunities[0];
        if (!opp) {
            vscode.window.showErrorMessage(`Optimization opportunity "${opportunityId}" not found.`);
            return false;
        }
        const sourceDocument = await vscode.workspace.openTextDocument(documentUri);
        const originalCode = sourceDocument.getText();
        const review = (0, patchPolicy_1.candidateForReview)(originalCode, opp);
        if (!review.ok && review.reason === 'stale') {
            this.pythonService.getOutputChannel().appendLine(`[Diff] refused stale candidate id=${opp.id} analyzedChars=${opp.patch.original_code.length} currentChars=${originalCode.length}`);
            this.storageService.removeOpportunity(documentUri, opp.id);
            vscode.window.showWarningMessage('GreenCode AI: The source changed after analysis. This candidate was discarded; analyze the file again.');
            return false;
        }
        if (!review.ok) {
            this.pythonService.getOutputChannel().appendLine(`[Diff] refused display id=${opp.id} reason=${review.reason} originalChars=${originalCode.length} candidateChars=${opp.patch.optimized_code.length}`);
            vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be reviewed (${review.reason}).`);
            return false;
        }
        const candidateCode = review.code;
        const fileName = path.basename(documentUri.fsPath);
        const candidateUri = vscode.Uri.from({
            scheme: constants_1.SCHEMES.DIFF,
            path: documentUri.path,
            query: new URLSearchParams({
                originalUri: documentUri.toString(),
                opportunityId: opp.id,
                candidateKey: `${opp.id}-${Date.now()}`,
            }).toString(),
        });
        this.diffContentMap.set(candidateUri.toString(), candidateCode);
        this.candidateUriByOpportunity.set(`${documentUri.toString()}::${opp.id}`, candidateUri);
        // Exact title matching Image 3: auth_service.py ↔ GreenCode AI Optimization (REPEATED_COMPUTATION)
        const title = `${fileName} ↔ GreenCode AI Optimization (${opp.category})`;
        // Open native VS Code diff editor
        await vscode.commands.executeCommand('vscode.diff', documentUri, candidateUri, title, {
            preview: false,
            viewColumn: vscode.ViewColumn.One,
        });
        // Apply decorations immediately with opportunity estimate
        this.applyEnergyDecorations(candidateUri, documentUri, undefined, 'Benchmark running…', opp, originalCode, candidateCode);
        // Prompt developer with clean action choices
        const buttons = ['Accept Optimization', 'Reject Optimization', 'Energy Details', 'Dismiss'];
        void vscode.window.showInformationMessage(`GreenCode AI Optimization: ${opp.function_name} (${opp.category})`, ...buttons).then(async (action) => {
            if (action === 'Accept Optimization') {
                await this.acceptPatch(documentUri, opp.id);
            }
            else if (action === 'Reject Optimization') {
                await this.rejectPatch(documentUri, opp.id);
            }
            else if (action === 'Energy Details') {
                await this.showEnergyDetailsWebview(undefined, '', opp);
            }
        });
        // Run benchmark in background and update decorations with actual measured/modeled values
        void (async () => {
            let benchmark;
            let benchmarkFailure = 'Benchmark did not return a result.';
            try {
                const response = await this.pythonService.benchmarkCandidates(documentUri.fsPath, originalCode, candidateCode);
                if ((0, types_1.isBenchmarkError)(response)) {
                    benchmarkFailure = response.message;
                }
                else {
                    benchmark = response;
                }
            }
            catch (error) {
                benchmarkFailure = error.message;
                this.pythonService.getOutputChannel().appendLine(`[Benchmark] unavailable file=${documentUri.fsPath} reason=${benchmarkFailure}`);
            }
            this.applyEnergyDecorations(candidateUri, documentUri, benchmark, benchmarkFailure, opp, originalCode, candidateCode);
        })();
        return true;
    }
    /**
     * Applies the energy comparison banners at line 0 and green line highlights:
     * - Left editor (original): amber "▲ Inefficiency: Consumes +X.XX J excess energy"
     * - Right editor (candidate): green "⚡ Energy Saved: ~X.XX J | ~X.XXXXX g CO₂e"
     * - Right editor changed lines: green background + "✔ GreenCode: Optimized Code"
     */
    applyEnergyDecorations(diffUri, documentUri, benchmark, failureReason, opp, originalFullCode, candidateFullCode) {
        const detailsMarkdown = (0, energySummary_1.formatEnergyComparisonDetails)(benchmark, failureReason, opp);
        const hoverMessage = new vscode.MarkdownString(detailsMarkdown);
        hoverMessage.isTrusted = true;
        const energy = benchmark?.energy_comparison;
        let leftBannerText = '';
        let rightBannerText = '';
        if (energy?.is_valid_comparison && typeof energy.energy_savings_joules === 'number') {
            const isMeasured = energy.original_energy?.method === 'measured';
            const badge = isMeasured ? 'MEASURED' : 'ESTIMATED';
            const savedJ = energy.energy_savings_joules;
            const carbon = benchmark?.carbon_comparison;
            const hasCarbon = carbon?.is_valid_comparison === true && typeof carbon.carbon_savings_gco2e === 'number';
            const carbonSaved = hasCarbon ? carbon.carbon_savings_gco2e : null;
            if (savedJ >= 0) {
                leftBannerText = `   Inefficiency: Consumes +${savedJ.toFixed(2)} J excess energy (${badge})`;
                rightBannerText = carbonSaved !== null
                    ? `   Energy Saved: ~${savedJ.toFixed(2)} J | ~${carbonSaved.toFixed(5)} g CO₂e (${badge})`
                    : `   Energy Saved: ~${savedJ.toFixed(2)} J (${badge})`;
            }
            else {
                leftBannerText = `   Energy Regression: Candidate consumes +${Math.abs(savedJ).toFixed(2)} J more (${badge})`;
                rightBannerText = `   Energy Increase: -${Math.abs(savedJ).toFixed(2)} J (${badge})`;
            }
        }
        else if (failureReason === 'Benchmark running…' || (!benchmark && !failureReason)) {
            leftBannerText = '   Inefficiency: Measuring energy via benchmark…';
            rightBannerText = '   Energy: Measuring candidate consumption…';
        }
        else {
            leftBannerText = '   Inefficiency: Energy measurement unavailable';
            rightBannerText = '   Energy comparison unavailable';
        }
        // Left editor: amber inefficiency warning banner
        const inefficientDecoration = {
            range: new vscode.Range(0, 0, 0, 0),
            renderOptions: {
                before: {
                    contentText: leftBannerText,
                    color: '#fbbf24',
                    backgroundColor: 'rgba(245, 158, 11, 0.2)',
                    border: '1px solid rgba(245, 158, 11, 0.6)',
                    fontWeight: '700',
                    margin: '0 8px 4px 0',
                },
            },
            hoverMessage,
        };
        // Right editor: green energy saved banner
        const energyDecoration = {
            range: new vscode.Range(0, 0, 0, 0),
            renderOptions: {
                before: {
                    contentText: rightBannerText,
                    color: '#22c55e',
                    backgroundColor: 'rgba(34, 197, 94, 0.2)',
                    border: '1px solid rgba(34, 197, 94, 0.6)',
                    fontWeight: '700',
                    margin: '0 8px 4px 0',
                },
            },
            hoverMessage,
        };
        // Compute exact added/removed lines using LCS so inserted lines never shift downstream highlights.
        const originalLines = originalFullCode.split('\n');
        const candidateLines = candidateFullCode.split('\n');
        const n = originalLines.length;
        const m = candidateLines.length;
        const dp = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
        for (let i = n - 1; i >= 0; i--) {
            for (let j = m - 1; j >= 0; j--) {
                dp[i][j] = originalLines[i] === candidateLines[j]
                    ? 1 + dp[i + 1][j + 1]
                    : Math.max(dp[i + 1][j], dp[i][j + 1]);
            }
        }
        const removedLineDecorations = [];
        const addedLineDecorations = [];
        let oi = 0;
        let ci = 0;
        while (oi < n && ci < m) {
            if (originalLines[oi] === candidateLines[ci]) {
                oi++;
                ci++;
            }
            else if (dp[oi + 1][ci] >= dp[oi][ci + 1]) {
                removedLineDecorations.push({ range: new vscode.Range(oi, 0, oi, originalLines[oi].length) });
                oi++;
            }
            else {
                addedLineDecorations.push({ range: new vscode.Range(ci, 0, ci, candidateLines[ci].length) });
                ci++;
            }
        }
        while (oi < n) {
            removedLineDecorations.push({ range: new vscode.Range(oi, 0, oi, originalLines[oi].length) });
            oi++;
        }
        while (ci < m) {
            addedLineDecorations.push({ range: new vscode.Range(ci, 0, ci, candidateLines[ci].length) });
            ci++;
        }
        const diffUriStr = diffUri.toString();
        const docUriStr = documentUri.toString();
        const applyNow = () => {
            for (const editor of vscode.window.visibleTextEditors) {
                const uriStr = editor.document.uri.toString();
                if (uriStr === diffUriStr) {
                    // Right editor = candidate (GREEN only on added/modified lines)
                    editor.setDecorations(this.topCornerEnergyDecorationType, [energyDecoration]);
                    editor.setDecorations(this.topCornerInefficientDecorationType, []);
                    editor.setDecorations(this.originalRedDecorationType, []);
                    editor.setDecorations(this.candidateGreenDecorationType, addedLineDecorations);
                }
                else if (uriStr === docUriStr) {
                    // Left editor = original (RED only on removed/replaced lines)
                    editor.setDecorations(this.topCornerInefficientDecorationType, [inefficientDecoration]);
                    editor.setDecorations(this.topCornerEnergyDecorationType, []);
                    editor.setDecorations(this.candidateGreenDecorationType, []);
                    editor.setDecorations(this.originalRedDecorationType, removedLineDecorations);
                }
            }
        };
        applyNow();
        setTimeout(applyNow, 80);
        setTimeout(applyNow, 200);
        setTimeout(applyNow, 500);
        setTimeout(applyNow, 1200);
        const visibilitySub = vscode.window.onDidChangeVisibleTextEditors(() => {
            applyNow();
        });
        setTimeout(() => visibilitySub.dispose(), 5000);
    }
    /**
     * Displays the expandable Energy Details view in a Webview panel (or modal fallback).
     */
    async showEnergyDetailsWebview(benchmark, failureReason, opp) {
        const details = (0, energySummary_1.formatEnergyComparisonDetails)(benchmark, failureReason, opp);
        try {
            const panel = vscode.window.createWebviewPanel('greencodeEnergyDetails', `GreenCode AI: Energy Details (${opp.function_name})`, vscode.ViewColumn.Beside, { enableScripts: true });
            panel.webview.html = (0, energySummary_1.renderEnergyWebviewHtml)(benchmark, failureReason, opp);
        }
        catch {
            await vscode.window.showInformationMessage(details, { modal: true }, 'Close');
        }
    }
    async showEnergyDetailsForActiveDiff() {
        const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
        if (!(input instanceof vscode.TabInputTextDiff))
            return;
        const documentUri = this.resolveOriginalDocumentUri(input.original);
        const opportunityId = new URLSearchParams(input.modified.query).get('opportunityId');
        await this.showEnergyDetailsForOpportunity(documentUri, opportunityId || '');
    }
    async showEnergyDetailsForOpportunity(documentUri, opportunityId) {
        const opportunity = this.storageService.getOptimizations(documentUri)?.opportunities
            .find((item) => item.id === opportunityId);
        if (!opportunity)
            return;
        const document = await vscode.workspace.openTextDocument(documentUri);
        const review = (0, patchPolicy_1.candidateForReview)(document.getText(), opportunity);
        if (!review.ok)
            return;
        const response = await this.pythonService.benchmarkCandidates(documentUri.fsPath, document.getText(), review.code);
        const failed = (0, types_1.isBenchmarkError)(response);
        await this.showEnergyDetailsWebview(failed ? undefined : response, failed ? response.message : '', opportunity);
    }
    /**
     * Accepts the patch, writes changes to document, logs to ExperimentStore learning loop
     */
    async acceptPatch(documentUri, opportunityId) {
        opportunityId = opportunityId || this.activeOpportunityId();
        documentUri = this.resolveOriginalDocumentUri(documentUri);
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
            const review = (0, patchPolicy_1.candidateForReview)(document.getText(), opp);
            if (!review.ok) {
                this.storageService.removeOpportunity(documentUri, opp.id);
                vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be applied (${review.reason}). Analyze the file again if its source changed.`);
                return;
            }
            const replacement = (0, patchPolicy_1.candidateReplacementForRange)(document.getText(), review.code, opp.patch.line_start, opp.patch.line_end);
            if (!replacement.ok) {
                vscode.window.showErrorMessage('GreenCode AI: The candidate changes code outside its verified target range and was withheld.');
                this.storageService.removeOpportunity(documentUri, opp.id);
                return;
            }
            let verification;
            try {
                verification = await this.pythonService.verifyCandidate(documentUri.fsPath, document.getText(), replacement.replacement, opp.patch.line_start, opp.patch.line_end, opp.id, opp.id);
            }
            catch (error) {
                verification = { status: 'error', verification_passed: false, message: error.message };
            }
            if (verification.verification_passed !== true) {
                const reason = verification.message || `Verification returned ${verification.status}.`;
                vscode.window.showErrorMessage(`GreenCode AI: Candidate was not applied because re-verification failed: ${reason}`);
                this.storageService.removeOpportunity(documentUri, opp.id);
                return;
            }
            const editor = await vscode.window.showTextDocument(document, { preview: false });
            const expectedVersion = document.version;
            const intendedRange = new vscode.Range(document.positionAt(replacement.startOffset), document.positionAt(replacement.endOffset));
            let sourceStillCurrent = true;
            const success = await editor.edit((edit) => {
                if (document.version !== expectedVersion || !(0, patchPolicy_1.candidateForReview)(document.getText(), opp).ok) {
                    sourceStillCurrent = false;
                    return;
                }
                edit.replace(intendedRange, replacement.replacement);
            });
            if (!sourceStillCurrent) {
                this.storageService.removeOpportunity(documentUri, opp.id);
                vscode.window.showWarningMessage('GreenCode AI: The source changed while applying the candidate. No changes were applied; analyze again.');
                return;
            }
            if (success) {
                const candidateUri = this.candidateUriByOpportunity.get(`${documentUri.toString()}::${opp.id}`);
                if (candidateUri) {
                    this.diffContentMap.delete(candidateUri.toString());
                    this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${opp.id}`);
                }
                await this.closeReviewDiff(documentUri);
                this.diagnosticsManager.clearDiagnostics(documentUri);
                await this.pythonService.recordFeedback(documentUri.fsPath, 'accept', opp);
                this.storageService.removeOpportunity(documentUri, opp.id);
                const remaining = this.storageService.getOptimizations(documentUri);
                this.diagnosticsManager.updateDiagnostics(document, remaining ? remaining.opportunities : []);
                this.codeLensProvider.refresh();
                if (this.fileDecorationProvider) {
                    this.fileDecorationProvider.updateFile(documentUri, remaining ? remaining.opportunities.length : 0);
                }
                this.acceptedSaveUris.add(documentUri.toString());
                const saved = await document.save();
                if (!saved) {
                    this.acceptedSaveUris.delete(documentUri.toString());
                    vscode.window.showWarningMessage(`GreenCode AI applied the accepted patch in the editor, but ${path.basename(documentUri.fsPath)} could not be saved. Save it manually.`);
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
        opportunityId = opportunityId || this.activeOpportunityId();
        documentUri = this.resolveOriginalDocumentUri(documentUri);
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
        const candidateUri = this.candidateUriByOpportunity.get(`${documentUri.toString()}::${opp.id}`);
        if (candidateUri) {
            this.diffContentMap.delete(candidateUri.toString());
            this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${opp.id}`);
        }
        await this.closeReviewDiff(documentUri);
        await this.pythonService.recordFeedback(documentUri.fsPath, 'reject', opp);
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
     * Clears stale decorations when the user edits code.
     */
    clearAppliedDecorations(documentUri) {
        const activeTab = vscode.window.tabGroups.activeTabGroup.activeTab;
        const input = activeTab?.input;
        if (input instanceof vscode.TabInputTextDiff && this.resolveOriginalDocumentUri(input.original).toString() === documentUri.toString()) {
            this.diffContentMap.delete(input.modified.toString());
            void vscode.commands.executeCommand('workbench.action.closeActiveEditor');
        }
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.toString() === documentUri.toString()) {
                editor.setDecorations(this.topCornerEnergyDecorationType, []);
                editor.setDecorations(this.topCornerInefficientDecorationType, []);
                editor.setDecorations(this.originalRedDecorationType, []);
                editor.setDecorations(this.candidateGreenDecorationType, []);
            }
        }
    }
    dispose() {
        this.diffContentMap.clear();
        this.candidateUriByOpportunity.clear();
        this.topCornerEnergyDecorationType.dispose();
        this.topCornerInefficientDecorationType.dispose();
        this.originalRedDecorationType.dispose();
        this.candidateGreenDecorationType.dispose();
    }
}
exports.DiffManager = DiffManager;
//# sourceMappingURL=diffManager.js.map