import * as vscode from 'vscode';
import * as path from 'path';
import { SCHEMES } from '../constants';
import { StorageService } from '../services/storageService';
import { PythonService } from '../services/pythonService';
import { DiagnosticsManager } from '../diagnostics/diagnosticsManager';
import { OptimizationCodeLensProvider } from '../codelens/optimizationCodeLensProvider';
import { GreenCodeFileDecorationProvider } from '../decorations/fileDecorationProvider';
import {
  candidateForReview,
  candidateReplacementForRange,
  nextPendingIndex,
  sourceRangesOverlap,
  ReviewQueueStatus,
} from './patchPolicy';

interface ReviewQueueEntry {
  documentUri: vscode.Uri;
  opportunity: import('../contracts/types').OptimizationOpportunity;
  status: ReviewQueueStatus;
}

export class DiffManager implements vscode.TextDocumentContentProvider {
  private _onDidChange: vscode.EventEmitter<vscode.Uri> =
    new vscode.EventEmitter<vscode.Uri>();
  public readonly onDidChange: vscode.Event<vscode.Uri> =
    this._onDidChange.event;

  // Map of candidate URI string -> optimized code content
  private diffContentMap: Map<string, string> = new Map();
  private reviewQueue: ReviewQueueEntry[] = [];
  private reviewQueueIndex = -1;
  private acceptedSaveUris = new Set<string>();

  // Corner badges for energy savings at the top of files
  private topCornerEnergyDecorationType: vscode.TextEditorDecorationType;
  private topCornerInefficientDecorationType: vscode.TextEditorDecorationType;

  constructor(
    private storageService: StorageService,
    private pythonService: PythonService,
    private diagnosticsManager: DiagnosticsManager,
    private codeLensProvider: OptimizationCodeLensProvider,
    private fileDecorationProvider?: GreenCodeFileDecorationProvider
  ) {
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
  }

  public provideTextDocumentContent(uri: vscode.Uri): string {
    return this.diffContentMap.get(uri.toString()) ?? '';
  }

  /** Resolve commands invoked while the native diff's virtual candidate is active. */
  public resolveOriginalDocumentUri(uri: vscode.Uri): vscode.Uri {
    if (uri.scheme !== SCHEMES.DIFF) return uri;
    const original = new URLSearchParams(uri.query).get('originalUri');
    return original ? vscode.Uri.parse(original) : uri;
  }

  public consumeAcceptedSave(uri: vscode.Uri): boolean {
    const key = uri.toString();
    if (!this.acceptedSaveUris.has(key)) return false;
    this.acceptedSaveUris.delete(key);
    return true;
  }

  /** Start/restart a single-editor review queue from verified workspace results. */
  public async startWorkspaceReviewQueue(
    candidates: Array<{ documentUri: vscode.Uri; opportunity: import('../contracts/types').OptimizationOpportunity }>
  ): Promise<void> {
    const seen = new Set<string>();
    const queue: ReviewQueueEntry[] = [];
    for (const candidate of candidates) {
      const key = `${candidate.documentUri.toString()}::${candidate.opportunity.id}::${candidate.opportunity.patch.original_code}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const gate = candidateForReview(candidate.opportunity.patch.original_code, candidate.opportunity);
      if (!gate.ok) {
        this.pythonService.getOutputChannel().appendLine(`[Review Queue] withheld file=${candidate.documentUri.fsPath} id=${candidate.opportunity.id} reason=${gate.reason}`);
        continue;
      }
      const overlaps = queue.filter((entry) => entry.documentUri.toString() === candidate.documentUri.toString()
        && sourceRangesOverlap(entry.opportunity.patch, candidate.opportunity.patch));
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

  public async resumeWorkspaceReviewQueue(): Promise<void> {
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
    if (!opened) await this.openNextPending(next);
  }

  public async navigateWorkspaceReview(direction: -1 | 1): Promise<void> {
    if (!this.reviewQueue.length) {
      vscode.window.showInformationMessage('GreenCode AI: No workspace review queue is active.');
      return;
    }
    const target = nextPendingIndex(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, direction);
    if (target === undefined) {
      vscode.window.showInformationMessage(direction > 0 ? 'GreenCode AI: No later pending optimization.' : 'GreenCode AI: No earlier pending optimization.');
      return;
    }
    this.reviewQueueIndex = target;
    const entry = this.reviewQueue[target];
    const opened = await this.showDiff(entry.documentUri, entry.opportunity.id);
    if (!opened) await this.openNextPending(target);
  }

  private async openNextPending(afterIndex: number): Promise<void> {
    const next = nextPendingIndex(this.reviewQueue.map((entry) => entry.status), afterIndex, 1);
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

  private queueEntry(documentUri: vscode.Uri, opportunityId: string): ReviewQueueEntry | undefined {
    return this.reviewQueue.find((entry) => entry.documentUri.toString() === documentUri.toString()
      && entry.opportunity.id === opportunityId && entry.status === 'pending');
  }

  private activeOpportunityId(): string | undefined {
    const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
    if (!(input instanceof vscode.TabInputTextDiff)) return undefined;
    return new URLSearchParams(input.modified.query).get('opportunityId') || undefined;
  }

  private async closeReviewDiff(documentUri: vscode.Uri): Promise<void> {
    const activeTab = vscode.window.tabGroups.activeTabGroup.activeTab;
    const input = activeTab?.input;
    if (!(input instanceof vscode.TabInputTextDiff)) return;
    if (input.original.toString() !== documentUri.toString()) return;
    await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
  }

  /**
   * Opens a native side-by-side diff comparing original file to candidate optimization
   */
  public async showDiff(
    documentUri: vscode.Uri,
    opportunityId?: string
  ): Promise<boolean> {
    const activeOpt = this.storageService.getOptimizations(documentUri);
    if (!activeOpt || activeOpt.opportunities.length === 0) {
      vscode.window.showInformationMessage(
        'No active GreenCode optimization candidates found for this file. Run "GreenCode: Analyze Current File" first.'
      );
      return false;
    }

    const opp = opportunityId
      ? activeOpt.opportunities.find((o) => o.id === opportunityId)
      : activeOpt.opportunities[0];

    if (!opp) {
      vscode.window.showErrorMessage(
        `Optimization opportunity "${opportunityId}" not found.`
      );
      return false;
    }

    const sourceDocument = await vscode.workspace.openTextDocument(documentUri);
    const originalCode = sourceDocument.getText();
    const review = candidateForReview(originalCode, opp);
    if (!review.ok && review.reason === 'stale') {
      this.pythonService.getOutputChannel().appendLine(
        `[Diff] refused stale candidate id=${opp.id} analyzedChars=${opp.patch.original_code.length} currentChars=${originalCode.length}`
      );
      this.storageService.removeOpportunity(documentUri, opp.id);
      vscode.window.showWarningMessage('GreenCode AI: The source changed after analysis. This candidate was discarded; analyze the file again.');
      const staleQueueEntry = this.queueEntry(documentUri, opp.id);
      if (staleQueueEntry) staleQueueEntry.status = 'stale';
      return false;
    }
    if (!review.ok) {
      this.pythonService.getOutputChannel().appendLine(
        `[Diff] refused display id=${opp.id} reason=${review.reason} originalChars=${originalCode.length} candidateChars=${opp.patch.optimized_code.length}`
      );
      vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be reviewed (${review.reason}).`);
      const withheldQueueEntry = this.queueEntry(documentUri, opp.id);
      if (withheldQueueEntry) withheldQueueEntry.status = 'stale';
      return false;
    }
    const candidateCode = review.code;
    this.pythonService.getOutputChannel().appendLine(
      `[Diff] originalChars=${originalCode.length} candidateChars=${candidateCode.length} identical=${candidateCode === originalCode} provider=${opp.patch.provider || 'unknown'} mode=${opp.patch.provider_mode || 'unknown'}`
    );

    const fileName = path.basename(documentUri.fsPath);
    const diffUri = vscode.Uri.from({
      scheme: SCHEMES.DIFF,
      authority: 'candidate',
      path: `/${encodeURIComponent(opp.id)}-${Date.now()}/${encodeURIComponent(fileName)}`,
      query: `originalUri=${encodeURIComponent(documentUri.toString())}&opportunityId=${encodeURIComponent(opp.id)}`,
    });


    // Register candidate patch text for this diff URI
    this.diffContentMap.set(diffUri.toString(), candidateCode);
    this._onDidChange.fire(diffUri);

    const queueEntry = this.queueEntry(documentUri, opp.id);
    const queuePosition = queueEntry ? this.reviewQueue.indexOf(queueEntry) + 1 : undefined;
    const title = `${fileName} â†” GreenCode AI Optimization (${opp.category})`;

    // Open side-by-side diff
    await vscode.commands.executeCommand(
      'vscode.diff',
      documentUri,
      diffUri,
      title
    );

    // Prompt user with concise action choices
    const confPercent = Math.round(opp.confidence * 100);
    const queueInfo = queuePosition ? ` Review ${queuePosition} of ${this.reviewQueue.length}.` : '';
    const message = `GreenCode AI ${queueInfo} ${path.relative(vscode.workspace.workspaceFolders?.[0]?.uri.fsPath || path.dirname(documentUri.fsPath), documentUri.fsPath)} :: ${opp.function_name} [${opp.id}] (${opp.patch.provider_mode || 'mode unknown'}/${opp.patch.provider || 'provider unknown'}/${opp.patch.generation_status || 'status unknown'}; static checks passed; runtime equivalence not proven): ${opp.patch.explanation} (${confPercent}% confidence).`;
    const buttons = queueEntry
      ? [
          'Accept Optimization', 'Reject Optimization',
          ...(nextPendingIndex(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, -1) !== undefined ? ['Previous Optimization'] : []),
          ...(nextPendingIndex(this.reviewQueue.map((entry) => entry.status), this.reviewQueueIndex, 1) !== undefined ? ['Next Optimization'] : []),
          'Dismiss',
        ]
      : ['Accept Optimization', 'Reject Optimization', 'Dismiss'];
    const action = await vscode.window.showInformationMessage(message, ...buttons);

    if (action === 'Accept Optimization') {
      await this.acceptPatch(documentUri, opp.id);
    } else if (action === 'Reject Optimization') {
      await this.rejectPatch(documentUri, opp.id);
    } else if (action === 'Previous Optimization') {
      await this.navigateWorkspaceReview(-1);
    } else if (action === 'Next Optimization') {
      await this.navigateWorkspaceReview(1);
    }
    return true;
  }

  /**
   * Accepts the patch, writes changes to document, logs to ExperimentStore learning loop
   */
  public async acceptPatch(
    documentUri: vscode.Uri,
    opportunityId?: string
  ): Promise<void> {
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
      const review = candidateForReview(document.getText(), opp);
      if (!review.ok) {
        const staleEntry = this.queueEntry(documentUri, opp.id);
        if (staleEntry) staleEntry.status = 'stale';
        this.storageService.removeOpportunity(documentUri, opp.id);
        vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be applied (${review.reason}). Analyze the file again if its source changed.`);
        if (staleEntry) await this.openNextPending(this.reviewQueueIndex);
        return;
      }
      const replacement = candidateReplacementForRange(
        document.getText(), review.code, opp.patch.line_start, opp.patch.line_end
      );
      if (!replacement.ok) {
        vscode.window.showErrorMessage('GreenCode AI: The candidate changes code outside its verified target range and was withheld.');
        const invalidEntry = this.queueEntry(documentUri, opp.id);
        if (invalidEntry) invalidEntry.status = 'stale';
        this.storageService.removeOpportunity(documentUri, opp.id);
        if (invalidEntry) await this.openNextPending(this.reviewQueueIndex);
        return;
      }
      let verification: { status: string; verification_passed: boolean; message?: string };
      try {
        verification = await this.pythonService.verifyCandidate(
          documentUri.fsPath, document.getText(), replacement.replacement,
          opp.patch.line_start, opp.patch.line_end, opp.id, opp.id
        );
      } catch (error) {
        verification = { status: 'error', verification_passed: false, message: (error as Error).message };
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
      const intendedRange = new vscode.Range(
        document.positionAt(replacement.startOffset),
        document.positionAt(replacement.endOffset)
      );
      let sourceStillCurrent = true;
      const success = await editor.edit((edit) => {
        if (document.version !== expectedVersion || !candidateForReview(document.getText(), opp).ok) {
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
        if (acceptedEntry) acceptedEntry.status = 'accepted';
        await this.closeReviewDiff(documentUri);
        // Clear any previous warning squiggles and amber highlights
        this.diagnosticsManager.clearDiagnostics(documentUri);

        // Reveal the updated document in the editor
        // Record feedback in learning loop
        await this.pythonService.recordFeedback(
          documentUri.fsPath,
          'accept',
          opp
        );

        // Update state
        this.storageService.removeOpportunity(documentUri, opp.id);
        const remaining = this.storageService.getOptimizations(documentUri);
        this.diagnosticsManager.updateDiagnostics(
          document,
          remaining ? remaining.opportunities : []
        );
        this.codeLensProvider.refresh();

        if (this.fileDecorationProvider) {
          this.fileDecorationProvider.updateFile(
            documentUri,
            remaining ? remaining.opportunities.length : 0
          );
        }

        this.acceptedSaveUris.add(documentUri.toString());
        const saved = await document.save();
        if (!saved) {
          this.acceptedSaveUris.delete(documentUri.toString());
          vscode.window.showWarningMessage(`GreenCode AI applied the accepted patch in the editor, but ${path.basename(documentUri.fsPath)} could not be saved. Save it manually.`);
        }

        // Accepted edits change the source snapshot. Re-analyze that file and
        // replace its still-pending snapshots so no sibling candidate is stale.
        if (acceptedEntry) await this.refreshQueueForChangedFile(documentUri, document, opp.id);

        vscode.window.showInformationMessage(
          `GreenCode optimization accepted and applied to ${path.basename(
            documentUri.fsPath
          )}. Changes can be undone with Ctrl+Z.`
        );
        if (acceptedEntry) await this.openNextPending(this.reviewQueueIndex);
      } else {
        vscode.window.showErrorMessage('Failed to apply workspace edit for optimization patch.');
      }

    } catch (err) {
      vscode.window.showErrorMessage(
        `Error applying GreenCode patch: ${(err as Error).message}`
      );
    }
  }

  /**
   * Rejects the patch and logs rejection to ExperimentStore learning loop
   */
  public async rejectPatch(
    documentUri: vscode.Uri,
    opportunityId?: string
  ): Promise<void> {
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
    if (rejectedEntry) rejectedEntry.status = 'rejected';

    await this.closeReviewDiff(documentUri);

    // Record feedback in learning loop
    await this.pythonService.recordFeedback(
      documentUri.fsPath,
      'reject',
      opp
    );

    // Update state
    this.storageService.removeOpportunity(documentUri, opp.id);
    const document = vscode.workspace.textDocuments.find(
      (d) => d.uri.toString() === documentUri.toString()
    );
    const remaining = this.storageService.getOptimizations(documentUri);
    if (document) {
      this.diagnosticsManager.updateDiagnostics(
        document,
        remaining ? remaining.opportunities : []
      );
    }
    this.codeLensProvider.refresh();

    if (this.fileDecorationProvider) {
      this.fileDecorationProvider.updateFile(
        documentUri,
        remaining ? remaining.opportunities.length : 0
      );
    }


    vscode.window.showInformationMessage(
      `GreenCode AI optimization rejected. Source code remains unchanged.`
    );
    if (rejectedEntry) await this.openNextPending(this.reviewQueueIndex);
  }

  private async refreshQueueForChangedFile(
    documentUri: vscode.Uri,
    document: vscode.TextDocument,
    acceptedId: string
  ): Promise<void> {
    for (const entry of this.reviewQueue) {
      if (entry.documentUri.toString() === documentUri.toString() && entry.status === 'pending') {
        entry.status = 'stale';
      }
    }
    let response;
    try {
      response = await this.pythonService.analyzeFile(documentUri.fsPath, document.getText());
    } catch (error) {
      this.storageService.clearOptimizations(documentUri);
      this.diagnosticsManager.clearDiagnostics(documentUri);
      this.pythonService.getOutputChannel().appendLine(`[Review Queue] post-accept re-analysis error file=${documentUri.fsPath} accepted=${acceptedId} reason=${(error as Error).message}`);
      return;
    }
    if (response.status === 'error' || response.status === 'syntax_error' || response.status === 'warning') {
      this.storageService.clearOptimizations(documentUri);
      if (response.detected_findings?.length) {
        this.diagnosticsManager.updateFindingWarnings(document, response.detected_findings);
      } else {
        this.diagnosticsManager.clearDiagnostics(documentUri);
      }
      this.pythonService.getOutputChannel().appendLine(`[Review Queue] post-accept re-analysis failed/withheld file=${documentUri.fsPath} accepted=${acceptedId} status=${response.status} reason=${response.message || 'candidate withheld'}`);
      return;
    }
    const opportunities = (response.opportunities || []).filter((opportunity) =>
      candidateForReview(document.getText(), opportunity).ok
    );
    if (opportunities.length) {
      this.storageService.setOptimizations(documentUri, opportunities);
      this.diagnosticsManager.updateDiagnostics(document, opportunities);
    } else {
      this.storageService.clearOptimizations(documentUri);
      this.diagnosticsManager.clearDiagnostics(documentUri);
    }
    for (const opportunity of opportunities) {
      const duplicate = this.reviewQueue.some((entry) =>
        entry.documentUri.toString() === documentUri.toString()
        && entry.opportunity.id === opportunity.id
        && entry.opportunity.patch.original_code === opportunity.patch.original_code
      );
      if (!duplicate) this.reviewQueue.push({ documentUri, opportunity, status: 'pending' });
    }
    if (this.fileDecorationProvider) {
      this.fileDecorationProvider.updateFile(documentUri, opportunities.length);
    }
    this.codeLensProvider.refresh();
  }

  /**
   * Clears stale badges when the user edits code.
   */
  public clearAppliedDecorations(documentUri: vscode.Uri): void {
    for (const editor of vscode.window.visibleTextEditors) {
      if (editor.document.uri.toString() === documentUri.toString()) {
        editor.setDecorations(this.topCornerEnergyDecorationType, []);
      }
    }
  }

  public dispose(): void {
    this.diffContentMap.clear();
    this.topCornerEnergyDecorationType.dispose();
    this.topCornerInefficientDecorationType.dispose();
  }
}

