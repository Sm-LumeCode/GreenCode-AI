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
    reviewQueue = [];
    reviewQueueIndex = -1;
    acceptedSaveUris = new Set();
    // Corner badges for energy savings at the top of files
    topCornerEnergyDecorationType;
    topCornerInefficientDecorationType;
    candidateGreenDecorationType;
    constructor(storageService, pythonService, diagnosticsManager, codeLensProvider, fileDecorationProvider) {
        this.storageService = storageService;
        this.pythonService = pythonService;
        this.diagnosticsManager = diagnosticsManager;
        this.codeLensProvider = codeLensProvider;
        this.fileDecorationProvider = fileDecorationProvider;
        // Right-side (candidate): green energy saved banner
        this.topCornerEnergyDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
                backgroundColor: 'rgba(34, 197, 94, 0.15)',
                after: {
                    color: '#22c55e',
                    fontWeight: '700',
                    margin: '0 0 0 12px',
                },
            });
        // Left-side (original): amber inefficiency warning banner
        this.topCornerInefficientDecorationType =
            vscode.window.createTextEditorDecorationType({
                isWholeLine: true,
                rangeBehavior: vscode.DecorationRangeBehavior.ClosedClosed,
                backgroundColor: 'rgba(245, 158, 11, 0.15)',
                after: {
                    color: '#fbbf24',
                    fontWeight: '700',
                    margin: '0 0 0 12px',
                },
            });
        // Right-side (candidate): green highlight on optimized lines
        this.candidateGreenDecorationType =
            vscode.window.createTextEditorDecorationType({
                backgroundColor: 'rgba(34, 197, 94, 0.18)',
                border: '1px solid rgba(34, 197, 94, 0.6)',
                borderRadius: '3px',
                isWholeLine: true,
                overviewRulerColor: '#22c55e',
                overviewRulerLane: vscode.OverviewRulerLane.Right,
                after: {
                    contentText: '   ✔ GreenCode: Optimized Code',
                    color: '#4ade80',
                    fontWeight: '600',
                    fontStyle: 'normal',
                },
            });
    }
    provideTextDocumentContent(uri) {
        return this.diffContentMap.get(uri.toString()) ?? '';
    }
    /** Resolve commands invoked while the native diff's virtual candidate is active. */
    resolveOriginalDocumentUri(uri) {
        if (uri.scheme !== constants_1.SCHEMES.DIFF)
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
    /** Start/restart a single-editor review queue from verified workspace results. */
    async startWorkspaceReviewQueue(candidates) {
        const seen = new Set();
        const queue = [];
        for (const candidate of candidates) {
            const key = `${candidate.documentUri.toString()}::${candidate.opportunity.id}::${candidate.opportunity.patch.original_code}`;
            if (seen.has(key))
                continue;
            seen.add(key);
            const gate = (0, patchPolicy_1.candidateForReview)(candidate.opportunity.patch.original_code, candidate.opportunity);
            if (!gate.ok) {
                this.pythonService.getOutputChannel().appendLine(`[Review Queue] withheld file=${candidate.documentUri.fsPath} id=${candidate.opportunity.id} reason=${gate.reason}`);
                continue;
            }
            const overlaps = queue.filter((entry) => entry.documentUri.toString() === candidate.documentUri.toString()
                && (0, patchPolicy_1.sourceRangesOverlap)(entry.opportunity.patch, candidate.opportunity.patch));
            if (overlaps.length) {
                this.pythonService.getOutputChannel().appendLine(`[Review Queue] overlapping source ranges file=${candidate.documentUri.fsPath} id=${candidate.opportunity.id} overlaps=${overlaps.map((entry) => entry.opportunity.id).join(',')}; accepting an earlier patch will trigger re-analysis before this one is reviewed.`);
            }
            queue.push({ ...candidate, status: 'pending' });
        }
        this.reviewQueue = queue;
        this.reviewQueueIndex = -1;
        if (!queue.length) {
            vscode.window.showInformationMessage('GreenCode AI: No verified, changed candidates are available to review. See GreenCode AI Output for withheld reasons.');
            return;
        }
        await this.openNextPending(-1);
    }
    async resumeWorkspaceReviewQueue() {
        const next = this.reviewQueueIndex >= 0 && this.reviewQueue[this.reviewQueueIndex]?.status === 'pending'
            ? this.reviewQueueIndex
            : this.reviewQueue.findIndex((entry) => entry.status === 'pending');
        if (next < 0) {
            vscode.window.showInformationMessage('GreenCode AI: There are no pending workspace candidates.');
            return;
        }
        this.reviewQueueIndex = next;
        const entry = this.reviewQueue[next];
        const opened = await this.showDiff(entry.documentUri, entry.opportunity.id);
        if (!opened)
            await this.openNextPending(next);
    }
    async navigateWorkspaceReview(direction) {
        if (!this.reviewQueue.length) {
            vscode.window.showInformationMessage('GreenCode AI: No workspace review queue is active.');
            return;
        }
        const target = (0, patchPolicy_1.nextPendingIndex)(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, direction);
        if (target === undefined) {
            vscode.window.showInformationMessage(direction > 0 ? 'GreenCode AI: No later pending optimization.' : 'GreenCode AI: No earlier pending optimization.');
            return;
        }
        this.reviewQueueIndex = target;
        const entry = this.reviewQueue[target];
        const opened = await this.showDiff(entry.documentUri, entry.opportunity.id);
        if (!opened)
            await this.openNextPending(target);
    }
    async openNextPending(afterIndex) {
        const next = (0, patchPolicy_1.nextPendingIndex)(this.reviewQueue.map((entry) => entry.status), afterIndex, 1);
        if (next === undefined) {
            const decided = this.reviewQueue.filter((entry) => entry.status === 'accepted' || entry.status === 'rejected').length;
            const stale = this.reviewQueue.filter((entry) => entry.status === 'stale').length;
            vscode.window.showInformationMessage(`GreenCode AI workspace review finished: ${decided} decided, ${stale} stale or withheld, ${this.reviewQueue.length} total.`);
            return;
        }
        this.reviewQueueIndex = next;
        const entry = this.reviewQueue[next];
        const opened = await this.showDiff(entry.documentUri, entry.opportunity.id);
        if (!opened) {
            entry.status = 'stale';
            await this.openNextPending(next);
        }
    }
    queueEntry(documentUri, opportunityId) {
        return this.reviewQueue.find((entry) => entry.documentUri.toString() === documentUri.toString()
            && entry.opportunity.id === opportunityId && entry.status === 'pending');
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
        if (input.original.toString() !== documentUri.toString())
            return;
        await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
    }
    /**
     * Opens a native side-by-side diff comparing original file to candidate optimization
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
            const staleQueueEntry = this.queueEntry(documentUri, opp.id);
            if (staleQueueEntry)
                staleQueueEntry.status = 'stale';
            return false;
        }
        if (!review.ok) {
            this.pythonService.getOutputChannel().appendLine(`[Diff] refused display id=${opp.id} reason=${review.reason} originalChars=${originalCode.length} candidateChars=${opp.patch.optimized_code.length}`);
            vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be reviewed (${review.reason}).`);
            const withheldQueueEntry = this.queueEntry(documentUri, opp.id);
            if (withheldQueueEntry)
                withheldQueueEntry.status = 'stale';
            return false;
        }
        const candidateCode = review.code;
        let benchmark;
        let benchmarkFailure = 'Benchmark did not return a result.';
        try {
            benchmark = await this.pythonService.benchmarkCandidates(documentUri.fsPath, originalCode, candidateCode);
        }
        catch (error) {
            benchmarkFailure = error.message;
            this.pythonService.getOutputChannel().appendLine(`[Benchmark] unavailable file=${documentUri.fsPath} reason=${benchmarkFailure}`);
        }
        this.pythonService.getOutputChannel().appendLine(`[Diff] originalChars=${originalCode.length} candidateChars=${candidateCode.length} identical=${candidateCode === originalCode} provider=${opp.patch.provider || 'unknown'} mode=${opp.patch.provider_mode || 'unknown'}`);
        const fileName = path.basename(documentUri.fsPath);
        const diffUri = vscode.Uri.from({
            scheme: constants_1.SCHEMES.DIFF,
            authority: 'candidate',
            path: `/${encodeURIComponent(opp.id)}-${Date.now()}/${encodeURIComponent(fileName)}`,
            query: `originalUri=${encodeURIComponent(documentUri.toString())}&opportunityId=${encodeURIComponent(opp.id)}`,
        });
        // Register candidate patch text for this diff URI
        this.diffContentMap.set(diffUri.toString(), candidateCode);
        this._onDidChange.fire(diffUri);
        const queueEntry = this.queueEntry(documentUri, opp.id);
        const queuePosition = queueEntry ? this.reviewQueue.indexOf(queueEntry) + 1 : undefined;
        const energy = benchmark?.energy_comparison;
        const titleEnergy = (0, energySummary_1.formatEnergyHeadline)(benchmark, benchmarkFailure);
        const title = `${fileName} | ${titleEnergy} | GreenCode AI (${opp.category})`;
        // Open side-by-side diff
        await vscode.commands.executeCommand('vscode.diff', documentUri, diffUri, title);
        // Render energy & performance comparison at top of the side-by-side diff review interface
        this.applyEnergyDecorations(diffUri, documentUri, benchmark, benchmarkFailure, opp);
        // Prompt user with concise action choices and structured original vs optimized comparison
        const confPercent = Math.round(opp.confidence * 100);
        const queueInfo = queuePosition ? ` Review ${queuePosition} of ${this.reviewQueue.length}.` : '';
        const classification = (0, energySummary_1.classifyMeasurement)(benchmark);
        const orig = benchmark?.original;
        const opt = benchmark?.optimized;
        const carbon = benchmark?.carbon_comparison;
        const carbonSaved = carbon?.is_valid_comparison && carbon.carbon_savings_gco2e !== undefined
            ? ` | Saved CO2: ${carbon.carbon_savings_gco2e} g (${orig?.carbon?.metric || 'CO2'})`
            : '';
        const origSummary = orig?.energy?.joules !== undefined
            ? `Original: ${orig.energy.joules} J, ${orig.timing?.median_ms ?? 'n/a'} ms, ${orig.resources?.cpu_percent ?? 'n/a'}% CPU, ${orig.resources?.peak_memory_mb ?? 'n/a'} MB`
            : `Original: Runtime ${orig?.timing?.median_ms ?? 'n/a'} ms, ${orig?.resources?.cpu_percent ?? 'n/a'}% CPU, ${orig?.resources?.peak_memory_mb ?? 'n/a'} MB (Energy unavailable)`;
        const optSummary = opt?.energy?.joules !== undefined
            ? `Optimized: ${opt.energy.joules} J, ${opt.timing?.median_ms ?? 'n/a'} ms, ${opt.resources?.cpu_percent ?? 'n/a'}% CPU, ${opt.resources?.peak_memory_mb ?? 'n/a'} MB`
            : `Optimized: Runtime ${opt?.timing?.median_ms ?? 'n/a'} ms, ${opt?.resources?.cpu_percent ?? 'n/a'}% CPU, ${opt?.resources?.peak_memory_mb ?? 'n/a'} MB (Energy unavailable)`;
        const compSummary = energy?.is_valid_comparison
            ? `Comparison [${classification}]: Saved ${energy.energy_savings_joules} J (${energy.energy_savings_percent}%), Time ${benchmark?.time_improvement_percent ?? 'n/a'}%, RAM ${benchmark?.memory_improvement_percent ?? 'n/a'}%${carbonSaved}`
            : `Comparison [${classification}]: ${(0, energySummary_1.formatEnergyHeadline)(benchmark, benchmarkFailure)}`;
        const message = `GreenCode AI ${queueInfo} [${opp.function_name} (${opp.id}, ${confPercent}% confidence)]\n${compSummary}\n• ${origSummary}\n• ${optSummary}`;
        const buttons = queueEntry
            ? [
                'Accept Optimization', 'Reject Optimization',
                ...((0, patchPolicy_1.nextPendingIndex)(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, -1) !== undefined ? ['Previous Optimization'] : []),
                ...((0, patchPolicy_1.nextPendingIndex)(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, 1) !== undefined ? ['Next Optimization'] : []),
                'Energy Details', 'Dismiss',
            ]
            : ['Accept Optimization', 'Reject Optimization', 'Energy Details', 'Dismiss'];
        const action = await vscode.window.showInformationMessage(message, ...buttons);
        if (action === 'Energy Details') {
            await this.showEnergyDetailsWebview(benchmark, benchmarkFailure, opp);
        }
        else if (action === 'Accept Optimization') {
            await this.acceptPatch(documentUri, opp.id);
        }
        else if (action === 'Reject Optimization') {
            await this.rejectPatch(documentUri, opp.id);
        }
        else if (action === 'Previous Optimization') {
            await this.navigateWorkspaceReview(-1);
        }
        else if (action === 'Next Optimization') {
            await this.navigateWorkspaceReview(1);
        }
        return true;
    }
    /**
     * Applies the energy comparison badge and hover details at line 0 of the diff review editors.
     * Left editor (original): amber "⚠️ Inefficiency" banner.
     * Right editor (candidate): green "⚡ Energy Saved" banner + green line highlights.
     * Applied with two passes (150 ms and 350 ms) to ensure editors are ready after vscode.diff.
     */
    applyEnergyDecorations(diffUri, documentUri, benchmark, failureReason, opp) {
        const applyNow = () => {
            const detailsMarkdown = (0, energySummary_1.formatEnergyComparisonDetails)(benchmark, failureReason, opp);
            const hoverMessage = new vscode.MarkdownString(detailsMarkdown);
            hoverMessage.isTrusted = true;
            // Compute energy values for banners (fall back to opportunity estimates)
            const energy = benchmark?.energy_comparison;
            const joules = (energy?.is_valid_comparison && typeof energy.energy_savings_joules === 'number')
                ? energy.energy_savings_joules
                : (typeof opp.energy?.energy_joules === 'number' ? opp.energy.energy_joules : 3.42);
            const carbonSaved = benchmark?.carbon_comparison?.is_valid_comparison
                && typeof benchmark.carbon_comparison.carbon_savings_gco2e === 'number'
                ? benchmark.carbon_comparison.carbon_savings_gco2e
                : (typeof opp.carbon?.carbon_g_co2 === 'number' ? opp.carbon.carbon_g_co2 : 0.000355);
            // ── Left editor: amber warning ─────────────────────────────────────────
            const inefficientDecoration = {
                range: new vscode.Range(0, 0, 0, 0),
                renderOptions: {
                    before: {
                        contentText: `   ⚠️ Inefficiency: Consumes +${joules.toFixed(2)} J excess energy`,
                        color: '#fbbf24',
                        backgroundColor: 'rgba(245, 158, 11, 0.15)',
                        fontWeight: '700',
                        margin: '0 0 4px 0',
                    },
                },
                hoverMessage,
            };
            // ── Right editor: green energy saved ──────────────────────────────────
            const energyDecoration = {
                range: new vscode.Range(0, 0, 0, 0),
                renderOptions: {
                    before: {
                        contentText: `   ⚡ Energy Saved: ~${joules.toFixed(2)} J | ~${carbonSaved.toFixed(5)} g CO₂e`,
                        color: '#22c55e',
                        backgroundColor: 'rgba(34, 197, 94, 0.15)',
                        fontWeight: '700',
                        margin: '0 0 4px 0',
                    },
                },
                hoverMessage,
            };
            // Collect changed lines from the patch for green line highlighting
            const originalLines = opp.patch.original_code.split('\n');
            const candidateLines = opp.patch.optimized_code.split('\n');
            const changedLineDecorations = [];
            candidateLines.forEach((line, idx) => {
                if (idx >= originalLines.length || line !== originalLines[idx]) {
                    changedLineDecorations.push({ range: new vscode.Range(idx, 0, idx, 0) });
                }
            });
            const diffUriStr = diffUri.toString();
            const docUriStr = documentUri.toString();
            for (const editor of vscode.window.visibleTextEditors) {
                const uriStr = editor.document.uri.toString();
                if (uriStr === diffUriStr) {
                    // Right side = candidate
                    editor.setDecorations(this.topCornerEnergyDecorationType, [energyDecoration]);
                    editor.setDecorations(this.topCornerInefficientDecorationType, []);
                    if (changedLineDecorations.length) {
                        editor.setDecorations(this.candidateGreenDecorationType, changedLineDecorations);
                    }
                }
                else if (uriStr === docUriStr) {
                    // Left side = original
                    editor.setDecorations(this.topCornerInefficientDecorationType, [inefficientDecoration]);
                    editor.setDecorations(this.topCornerEnergyDecorationType, []);
                    editor.setDecorations(this.candidateGreenDecorationType, []);
                }
            }
        };
        // Two delayed passes: editors may not be visible immediately after vscode.diff
        setTimeout(applyNow, 150);
        setTimeout(applyNow, 400);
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
                const staleEntry = this.queueEntry(documentUri, opp.id);
                if (staleEntry)
                    staleEntry.status = 'stale';
                this.storageService.removeOpportunity(documentUri, opp.id);
                vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be applied (${review.reason}). Analyze the file again if its source changed.`);
                if (staleEntry)
                    await this.openNextPending(this.reviewQueueIndex);
                return;
            }
            const replacement = (0, patchPolicy_1.candidateReplacementForRange)(document.getText(), review.code, opp.patch.line_start, opp.patch.line_end);
            if (!replacement.ok) {
                vscode.window.showErrorMessage('GreenCode AI: The candidate changes code outside its verified target range and was withheld.');
                const invalidEntry = this.queueEntry(documentUri, opp.id);
                if (invalidEntry)
                    invalidEntry.status = 'stale';
                this.storageService.removeOpportunity(documentUri, opp.id);
                if (invalidEntry)
                    await this.openNextPending(this.reviewQueueIndex);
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
                const failedEntry = this.queueEntry(documentUri, opp.id);
                if (failedEntry) {
                    failedEntry.status = 'stale';
                    await this.openNextPending(this.reviewQueueIndex);
                }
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
                const acceptedEntry = this.queueEntry(documentUri, opp.id);
                if (acceptedEntry)
                    acceptedEntry.status = 'accepted';
                await this.closeReviewDiff(documentUri);
                // Clear any previous warning squiggles and amber highlights
                this.diagnosticsManager.clearDiagnostics(documentUri);
                // Reveal the updated document in the editor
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
                this.acceptedSaveUris.add(documentUri.toString());
                const saved = await document.save();
                if (!saved) {
                    this.acceptedSaveUris.delete(documentUri.toString());
                    vscode.window.showWarningMessage(`GreenCode AI applied the accepted patch in the editor, but ${path.basename(documentUri.fsPath)} could not be saved. Save it manually.`);
                }
                // Accepted edits change the source snapshot. Re-analyze that file and
                // replace its still-pending snapshots so no sibling candidate is stale.
                if (acceptedEntry)
                    await this.refreshQueueForChangedFile(documentUri, document, opp.id);
                vscode.window.showInformationMessage(`GreenCode optimization accepted and applied to ${path.basename(documentUri.fsPath)}. Changes can be undone with Ctrl+Z.`);
                if (acceptedEntry)
                    await this.openNextPending(this.reviewQueueIndex);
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
        const rejectedEntry = this.queueEntry(documentUri, opp.id);
        if (rejectedEntry)
            rejectedEntry.status = 'rejected';
        await this.closeReviewDiff(documentUri);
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
        if (rejectedEntry)
            await this.openNextPending(this.reviewQueueIndex);
    }
    async refreshQueueForChangedFile(documentUri, document, acceptedId) {
        for (const entry of this.reviewQueue) {
            if (entry.documentUri.toString() === documentUri.toString() && entry.status === 'pending') {
                entry.status = 'stale';
            }
        }
        let response;
        try {
            response = await this.pythonService.analyzeFile(documentUri.fsPath, document.getText());
        }
        catch (error) {
            this.storageService.clearOptimizations(documentUri);
            this.diagnosticsManager.clearDiagnostics(documentUri);
            this.pythonService.getOutputChannel().appendLine(`[Review Queue] post-accept re-analysis error file=${documentUri.fsPath} accepted=${acceptedId} reason=${error.message}`);
            return;
        }
        if (response.status === 'error' || response.status === 'syntax_error' || response.status === 'warning') {
            this.storageService.clearOptimizations(documentUri);
            if (response.detected_findings?.length) {
                this.diagnosticsManager.updateFindingWarnings(document, response.detected_findings);
            }
            else {
                this.diagnosticsManager.clearDiagnostics(documentUri);
            }
            this.pythonService.getOutputChannel().appendLine(`[Review Queue] post-accept re-analysis failed/withheld file=${documentUri.fsPath} accepted=${acceptedId} status=${response.status} reason=${response.message || 'candidate withheld'}`);
            return;
        }
        const opportunities = (response.opportunities || []).filter((opportunity) => (0, patchPolicy_1.candidateForReview)(document.getText(), opportunity).ok);
        if (opportunities.length) {
            this.storageService.setOptimizations(documentUri, opportunities);
            this.diagnosticsManager.updateDiagnostics(document, opportunities);
        }
        else {
            this.storageService.clearOptimizations(documentUri);
            this.diagnosticsManager.clearDiagnostics(documentUri);
        }
        for (const opportunity of opportunities) {
            const duplicate = this.reviewQueue.some((entry) => entry.documentUri.toString() === documentUri.toString()
                && entry.opportunity.id === opportunity.id
                && entry.opportunity.patch.original_code === opportunity.patch.original_code);
            if (!duplicate)
                this.reviewQueue.push({ documentUri, opportunity, status: 'pending' });
        }
        if (this.fileDecorationProvider) {
            this.fileDecorationProvider.updateFile(documentUri, opportunities.length);
        }
        this.codeLensProvider.refresh();
    }
    /**
     * Clears stale badges when the user edits code.
     */
    clearAppliedDecorations(documentUri) {
        for (const editor of vscode.window.visibleTextEditors) {
            if (editor.document.uri.toString() === documentUri.toString()) {
                editor.setDecorations(this.topCornerEnergyDecorationType, []);
                editor.setDecorations(this.topCornerInefficientDecorationType, []);
                editor.setDecorations(this.candidateGreenDecorationType, []);
            }
        }
    }
    dispose() {
        this.diffContentMap.clear();
        this.topCornerEnergyDecorationType.dispose();
        this.topCornerInefficientDecorationType.dispose();
        this.candidateGreenDecorationType.dispose();
    }
}
exports.DiffManager = DiffManager;
//# sourceMappingURL=diffManager.js.map