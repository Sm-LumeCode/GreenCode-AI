import * as vscode from 'vscode';
import * as path from 'path';
import { SCHEMES } from '../constants';
import { PythonService } from '../services/pythonService';
import { StorageService } from '../services/storageService';
import { DiagnosticsManager } from '../diagnostics/diagnosticsManager';
import { OptimizationCodeLensProvider } from '../codelens/optimizationCodeLensProvider';
import { DiffManager } from '../diff/diffManager';
import { GreenCodeFileDecorationProvider } from '../decorations/fileDecorationProvider';

export async function analyzeCurrentFileCommand(
  pythonService: PythonService,
  storageService: StorageService,
  diagnosticsManager: DiagnosticsManager,
  codeLensProvider: OptimizationCodeLensProvider,
  diffManager: DiffManager,
  fileDecorationProvider?: GreenCodeFileDecorationProvider
): Promise<void> {
  const editor = vscode.window.activeTextEditor;

  // 1. Validate active editor presence
  if (!editor) {
    vscode.window.showWarningMessage(
      'GreenCode AI: No active editor found. Please open a Python file to analyze.'
    );
    return;
  }

  let document = editor.document;

  // If the active editor is the virtual diff preview, resolve the original file on disk
  if (document.uri.scheme === SCHEMES.DIFF) {
    const query = new URLSearchParams(document.uri.query);
    const orig = query.get('originalUri');
    if (orig) {
      try {
        const origUri = vscode.Uri.parse(orig);
        document = await vscode.workspace.openTextDocument(origUri);
      } catch {
        // fallback
      }
    }
  }

  // Ensure file is a real file on disk
  if (document.uri.scheme !== 'file') {
    vscode.window.showInformationMessage(
      'Please switch to your Python source file (.py) to run GreenCode analysis.'
    );
    return;
  }

  const fileName = path.basename(document.fileName);

  // 2. Validate Python language support
  const isPython =
    document.languageId === 'python' ||
    document.fileName.toLowerCase().endsWith('.py');

  if (!isPython) {
    vscode.window.showInformationMessage(
      `GreenCode AI currently supports Python files (.py). Active file "${fileName}" is not a supported Python file.`
    );
    return;
  }


  // 3. Execute analysis with progress indicator
  let response: any;

  try {
    await vscode.window.withProgress(
      {
        location: vscode.ProgressLocation.Notification,
        title: `GreenCode AI: Analyzing ${fileName} for energy bottlenecks...`,
        cancellable: false,
      },
      async (progress) => {
        progress.report({ message: 'Extracting AST features and running ML detector...' });
        const codeContent = document.isDirty ? document.getText() : undefined;
        response = await pythonService.analyzeFile(
          document.fileName,
          codeContent
        );
      }
    );
  } catch (err) {
    vscode.window.showErrorMessage(
      `GreenCode AI Error: ${(err as Error).message}`
    );
    return;
  }

  if (!response) {
    return;
  }

  if (response.status === 'error' || response.status === 'syntax_error') {
    const errMsg = response.message || 'Unknown analysis error.';
    vscode.window.showErrorMessage(
      `GreenCode AI Analysis Error: ${errMsg}`
    );
    return;
  }

  const opportunities = response.opportunities || [];

  if (opportunities.length === 0) {
    storageService.clearOptimizations(document.uri);
    diagnosticsManager.clearDiagnostics(document.uri);
    codeLensProvider.refresh();
    fileDecorationProvider?.updateFile(document.uri, 0);

    vscode.window.showInformationMessage(
      `🌿 GreenCode AI: Analyzed ${response.summary?.total_functions_analyzed || 0} functions in ${fileName}. No computational bottlenecks detected. Your code is energy efficient!`
    );
    return;
  }

  // Store opportunities and update editor integrations (amber highlight renders immediately!)
  storageService.setOptimizations(document.uri, opportunities);
  diagnosticsManager.updateDiagnostics(document, opportunities);
  codeLensProvider.refresh();
  fileDecorationProvider?.updateFile(document.uri, opportunities.length);

  const count = opportunities.length;
  const firstOpp = opportunities[0];
  const confPercent = Math.round(firstOpp.confidence * 100);

  const choice = await vscode.window.showInformationMessage(
    `🌿 GreenCode AI detected ${count} optimization opportunit${
      count > 1 ? 'ies' : 'y'
    } in ${fileName} [${firstOpp.category} - ${confPercent}% confidence].`,
    'Accept Optimization',
    'Review Diff',
    'Reject'
  );

  if (choice === 'Accept Optimization') {
    await diffManager.acceptPatch(document.uri, firstOpp.id);
  } else if (choice === 'Review Diff') {
    await diffManager.showDiff(document.uri, firstOpp.id);
  } else if (choice === 'Reject') {
    await diffManager.rejectPatch(document.uri, firstOpp.id);
  }

}
