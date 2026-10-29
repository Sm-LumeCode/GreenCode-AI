import * as vscode from 'vscode';
import { CONFIG_KEYS } from '../constants';
import { OptimizationOpportunity } from '../contracts/types';

export class DiagnosticsManager {
  private diagnosticCollection: vscode.DiagnosticCollection;
  private warningDecorationType: vscode.TextEditorDecorationType;
  private decorationMap: Map<string, vscode.Range[]> = new Map();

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
  public updateDiagnostics(
    document: vscode.TextDocument,
    opportunities: OptimizationOpportunity[]
  ): void {
    const config = vscode.workspace.getConfiguration();
    const enabled = config.get<boolean>(CONFIG_KEYS.ENABLE_DIAGNOSTICS, true);

    const docKey = document.uri.fsPath.toLowerCase();

    if (!enabled || opportunities.length === 0) {
      this.clearDiagnostics(document.uri);
      return;
    }

    const diagnostics: vscode.Diagnostic[] = [];
    const highlightRanges: vscode.Range[] = [];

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
    if (
      vscode.window.activeTextEditor &&
      vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey
    ) {
      vscode.window.activeTextEditor.setDecorations(
        this.warningDecorationType,
        highlightRanges
      );
    }
  }

  private applyDecorations(editor: vscode.TextEditor): void {
    const docKey = editor.document.uri.fsPath.toLowerCase();
    const ranges = this.decorationMap.get(docKey);
    if (ranges && ranges.length > 0) {
      editor.setDecorations(this.warningDecorationType, ranges);
    }
  }

  /**
   * Clears diagnostics and highlights for a given URI
   */
  public clearDiagnostics(uri: vscode.Uri): void {
    const docKey = uri.fsPath.toLowerCase();
    this.diagnosticCollection.delete(uri);
    this.decorationMap.delete(docKey);

    for (const editor of vscode.window.visibleTextEditors) {
      if (editor.document.uri.fsPath.toLowerCase() === docKey) {
        editor.setDecorations(this.warningDecorationType, []);
      }
    }

    if (
      vscode.window.activeTextEditor &&
      vscode.window.activeTextEditor.document.uri.fsPath.toLowerCase() === docKey
    ) {
      vscode.window.activeTextEditor.setDecorations(
        this.warningDecorationType,
        []
      );
    }
  }

  /**
   * Clears all diagnostics and highlights
   */
  public clearAll(): void {
    this.diagnosticCollection.clear();
    this.decorationMap.clear();

    for (const editor of vscode.window.visibleTextEditors) {
      editor.setDecorations(this.warningDecorationType, []);
    }
  }

  public dispose(): void {
    this.diagnosticCollection.dispose();
    this.warningDecorationType.dispose();
    this.decorationMap.clear();
  }
}
