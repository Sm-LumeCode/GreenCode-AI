import * as vscode from 'vscode';
import * as path from 'path';
import { SCHEMES } from '../constants';
import { isBenchmarkError } from '../contracts/types';
import { StorageService } from '../services/storageService';
import { PythonService } from '../services/pythonService';
import { DiagnosticsManager } from '../diagnostics/diagnosticsManager';
import { OptimizationCodeLensProvider } from '../codelens/optimizationCodeLensProvider';
import { GreenCodeFileDecorationProvider } from '../decorations/fileDecorationProvider';
import {
  formatEnergyComparisonDetails,
  renderEnergyWebviewHtml,
} from './energySummary';
import {
  candidateForReview,
  candidateReplacementForRange,
} from './patchPolicy';

export class DiffManager implements vscode.TextDocumentContentProvider {
  private _onDidChange: vscode.EventEmitter<vscode.Uri> =
    new vscode.EventEmitter<vscode.Uri>();
  public readonly onDidChange: vscode.Event<vscode.Uri> =
    this._onDidChange.event;

  // Map of candidate URI string -> optimized code content
  private diffContentMap: Map<string, string> = new Map();
  private acceptedSaveUris = new Set<string>();
  private readonly candidateUriByOpportunity = new Map<string, vscode.Uri>();

  public async navigateWorkspaceReview(_direction: -1 | 1): Promise<void> {}
  public async resumeWorkspaceReviewQueue(): Promise<void> {}

  // Full-width banners & line highlights for side-by-side diff
  private topCornerEnergyDecorationType: vscode.TextEditorDecorationType;
  private topCornerInefficientDecorationType: vscode.TextEditorDecorationType;
  private originalRedDecorationType: vscode.TextEditorDecorationType;
  private candidateGreenDecorationType: vscode.TextEditorDecorationType;

  public getActiveDiffContext(): { documentUri: vscode.Uri; opportunityId: string } | undefined {
    const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
    if (!(input instanceof vscode.TabInputTextDiff)) return undefined;
    const opportunityId = new URLSearchParams(input.modified.query).get('opportunityId');
    if (!opportunityId) return undefined;
    return { documentUri: this.resolveOriginalDocumentUri(input.original), opportunityId };
  }

  public dismissActiveDiff(): void {
    const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
    if (!(input instanceof vscode.TabInputTextDiff)) return;
    this.diffContentMap.delete(input.modified.toString());
    void vscode.commands.executeCommand('workbench.action.closeActiveEditor');
  }

  constructor(
    private storageService: StorageService,
    private pythonService: PythonService,
    private diagnosticsManager: DiagnosticsManager,
    private codeLensProvider: OptimizationCodeLensProvider,
    private fileDecorationProvider?: GreenCodeFileDecorationProvider
  ) {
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

  public provideTextDocumentContent(uri: vscode.Uri): string {
    return this.diffContentMap.get(uri.toString()) ?? '';
  }

  /** Resolve commands invoked while the native diff's virtual candidate is active. */
  public resolveOriginalDocumentUri(uri: vscode.Uri): vscode.Uri {
    if (uri.scheme !== SCHEMES.DIFF && uri.scheme !== SCHEMES.ORIGINAL) return uri;
    const original = new URLSearchParams(uri.query).get('originalUri');
    return original ? vscode.Uri.parse(original) : uri;
  }

  public consumeAcceptedSave(uri: vscode.Uri): boolean {
    const key = uri.toString();
    if (!this.acceptedSaveUris.has(key)) return false;
    this.acceptedSaveUris.delete(key);
    return true;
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
    if (this.resolveOriginalDocumentUri(input.original).toString() !== documentUri.toString()) return;
    this.diffContentMap.delete(input.modified.toString());
    this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${new URLSearchParams(input.modified.query).get('opportunityId') || ''}`);
    await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
  }

  /**
   * Opens the native side-by-side diff comparing original file to candidate optimization.
   * Displays amber energy inefficiency banner on left, green energy savings on right,
   * and green highlights on optimized lines.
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
      return false;
    }
    if (!review.ok) {
      this.pythonService.getOutputChannel().appendLine(
        `[Diff] refused display id=${opp.id} reason=${review.reason} originalChars=${originalCode.length} candidateChars=${opp.patch.optimized_code.length}`
      );
      vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be reviewed (${review.reason}).`);
      return false;
    }
    const candidateCode = review.code;
    const fileName = path.basename(documentUri.fsPath);

    const candidateUri = vscode.Uri.from({
      scheme: SCHEMES.DIFF,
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
    void vscode.window.showInformationMessage(
      `GreenCode AI Optimization: ${opp.function_name} (${opp.category})`,
      ...buttons
    ).then(async (action) => {
      if (action === 'Accept Optimization') {
        await this.acceptPatch(documentUri, opp.id);
      } else if (action === 'Reject Optimization') {
        await this.rejectPatch(documentUri, opp.id);
      } else if (action === 'Energy Details') {
        await this.showEnergyDetailsWebview(undefined, '', opp);
      }
    });

    // Run benchmark in background and update decorations with actual measured/modeled values
    void (async () => {
      let benchmark: import('../contracts/types').EnergyBenchmarkComparison | undefined;
      let benchmarkFailure = 'Benchmark did not return a result.';
      try {
        const response = await this.pythonService.benchmarkCandidates(documentUri.fsPath, originalCode, candidateCode);
        if (isBenchmarkError(response)) {
          benchmarkFailure = response.message;
        } else {
          benchmark = response;
        }
      } catch (error) {
        benchmarkFailure = (error as Error).message;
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
  public applyEnergyDecorations(
    diffUri: vscode.Uri,
    documentUri: vscode.Uri,
    benchmark: import('../contracts/types').EnergyBenchmarkComparison | undefined,
    failureReason: string,
    opp: import('../contracts/types').OptimizationOpportunity,
    originalFullCode: string,
    candidateFullCode: string
  ): void {
    const detailsMarkdown = formatEnergyComparisonDetails(benchmark, failureReason, opp);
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
      const carbonSaved = hasCarbon ? (carbon.carbon_savings_gco2e as number) : null;

      if (savedJ >= 0) {
        leftBannerText = `   Inefficiency: Consumes +${savedJ.toFixed(2)} J excess energy (${badge})`;
        rightBannerText = carbonSaved !== null
          ? `   Energy Saved: ~${savedJ.toFixed(2)} J | ~${carbonSaved.toFixed(5)} g CO₂e (${badge})`
          : `   Energy Saved: ~${savedJ.toFixed(2)} J (${badge})`;
      } else {
        leftBannerText = `   Energy Regression: Candidate consumes +${Math.abs(savedJ).toFixed(2)} J more (${badge})`;
        rightBannerText = `   Energy Increase: -${Math.abs(savedJ).toFixed(2)} J (${badge})`;
      }
    } else if (failureReason === 'Benchmark running…' || (!benchmark && !failureReason)) {
      leftBannerText = '   Inefficiency: Measuring energy via benchmark…';
      rightBannerText = '   Energy: Measuring candidate consumption…';
    } else {
      leftBannerText = '   Inefficiency: Energy measurement unavailable';
      rightBannerText = '   Energy comparison unavailable';
    }

    // Left editor: amber inefficiency warning banner
    const inefficientDecoration: vscode.DecorationOptions = {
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
    const energyDecoration: vscode.DecorationOptions = {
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
    const dp: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        dp[i][j] = originalLines[i] === candidateLines[j]
          ? 1 + dp[i + 1][j + 1]
          : Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
    const removedLineDecorations: vscode.DecorationOptions[] = [];
    const addedLineDecorations: vscode.DecorationOptions[] = [];
    let oi = 0;
    let ci = 0;
    while (oi < n && ci < m) {
      if (originalLines[oi] === candidateLines[ci]) {
        oi++;
        ci++;
      } else if (dp[oi + 1][ci] >= dp[oi][ci + 1]) {
        removedLineDecorations.push({ range: new vscode.Range(oi, 0, oi, originalLines[oi].length) });
        oi++;
      } else {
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
        } else if (uriStr === docUriStr) {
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
  public async showEnergyDetailsWebview(
    benchmark: import('../contracts/types').EnergyBenchmarkComparison | undefined,
    failureReason: string,
    opp: import('../contracts/types').OptimizationOpportunity
  ): Promise<void> {
    const details = formatEnergyComparisonDetails(benchmark, failureReason, opp);
    try {
      const panel = vscode.window.createWebviewPanel(
        'greencodeEnergyDetails',
        `GreenCode AI: Energy Details (${opp.function_name})`,
        vscode.ViewColumn.Beside,
        { enableScripts: true }
      );
      panel.webview.html = renderEnergyWebviewHtml(benchmark, failureReason, opp);
    } catch {
      await vscode.window.showInformationMessage(details, { modal: true }, 'Close');
    }
  }

  public async showEnergyDetailsForActiveDiff(): Promise<void> {
    const input = vscode.window.tabGroups.activeTabGroup.activeTab?.input;
    if (!(input instanceof vscode.TabInputTextDiff)) return;
    const documentUri = this.resolveOriginalDocumentUri(input.original);
    const opportunityId = new URLSearchParams(input.modified.query).get('opportunityId');
    await this.showEnergyDetailsForOpportunity(documentUri, opportunityId || '');
  }

  public async showEnergyDetailsForOpportunity(documentUri: vscode.Uri, opportunityId: string): Promise<void> {
    const opportunity = this.storageService.getOptimizations(documentUri)?.opportunities
      .find((item) => item.id === opportunityId);
    if (!opportunity) return;
    const document = await vscode.workspace.openTextDocument(documentUri);
    const review = candidateForReview(document.getText(), opportunity);
    if (!review.ok) return;
    const response = await this.pythonService.benchmarkCandidates(documentUri.fsPath, document.getText(), review.code);
    const failed = isBenchmarkError(response);
    await this.showEnergyDetailsWebview(failed ? undefined : response,
      failed ? response.message : '', opportunity);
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
        this.storageService.removeOpportunity(documentUri, opp.id);
        vscode.window.showWarningMessage(`GreenCode AI: Candidate cannot be applied (${review.reason}). Analyze the file again if its source changed.`);
        return;
      }
      const replacement = candidateReplacementForRange(
        document.getText(), review.code, opp.patch.line_start, opp.patch.line_end
      );
      if (!replacement.ok) {
        vscode.window.showErrorMessage('GreenCode AI: The candidate changes code outside its verified target range and was withheld.');
        this.storageService.removeOpportunity(documentUri, opp.id);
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
        const candidateUri = this.candidateUriByOpportunity.get(`${documentUri.toString()}::${opp.id}`);
        if (candidateUri) {
          this.diffContentMap.delete(candidateUri.toString());
          this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${opp.id}`);
        }
        await this.closeReviewDiff(documentUri);
        this.diagnosticsManager.clearDiagnostics(documentUri);

        await this.pythonService.recordFeedback(
          documentUri.fsPath,
          'accept',
          opp
        );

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

        vscode.window.showInformationMessage(
          `GreenCode optimization accepted and applied to ${path.basename(
            documentUri.fsPath
          )}. Changes can be undone with Ctrl+Z.`
        );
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

    const candidateUri = this.candidateUriByOpportunity.get(`${documentUri.toString()}::${opp.id}`);
    if (candidateUri) {
      this.diffContentMap.delete(candidateUri.toString());
      this.candidateUriByOpportunity.delete(`${documentUri.toString()}::${opp.id}`);
    }

    await this.closeReviewDiff(documentUri);

    await this.pythonService.recordFeedback(
      documentUri.fsPath,
      'reject',
      opp
    );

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
  }

  /**
   * Clears stale decorations when the user edits code.
   */
  public clearAppliedDecorations(documentUri: vscode.Uri): void {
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

  public dispose(): void {
    this.diffContentMap.clear();
    this.candidateUriByOpportunity.clear();
    this.topCornerEnergyDecorationType.dispose();
    this.topCornerInefficientDecorationType.dispose();
    this.originalRedDecorationType.dispose();
    this.candidateGreenDecorationType.dispose();
  }
}
