import * as vscode from 'vscode';
import * as path from 'path';
import { PythonService } from '../services/pythonService';
import { StorageService } from '../services/storageService';
import { DiagnosticsManager } from '../diagnostics/diagnosticsManager';
import { GreenCodeFileDecorationProvider } from '../decorations/fileDecorationProvider';
import { DiffManager } from '../diff/diffManager';
import { WorkspaceScanResponse } from '../contracts/types';

export async function scanWorkspaceCommand(
  pythonService: PythonService,
  storageService: StorageService,
  diagnosticsManager: DiagnosticsManager,
  fileDecorationProvider: GreenCodeFileDecorationProvider,
  diffManager: DiffManager,
  targetFolderUri?: vscode.Uri,
  promptFolderPicker: boolean = false
): Promise<void> {
  // Determine root directory to scan
  let targetPath = '';
  if (targetFolderUri && targetFolderUri.fsPath) {
    targetPath = targetFolderUri.fsPath;
  } else if (promptFolderPicker) {
    const selected = await vscode.window.showOpenDialog({
      canSelectFiles: false,
      canSelectFolders: true,
      canSelectMany: false,
      openLabel: 'Scan Folder with GreenCode AI',
      title: 'Select Any Folder or Project to Scan for Energy Bottlenecks',
    });
    if (!selected || selected.length === 0) {
      return;
    }
    targetPath = selected[0].fsPath;
  } else if (
    vscode.workspace.workspaceFolders &&
    vscode.workspace.workspaceFolders.length > 0
  ) {
    targetPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
  } else {
    // If no workspace is open, prompt the user to pick any folder
    const selected = await vscode.window.showOpenDialog({
      canSelectFiles: false,
      canSelectFolders: true,
      canSelectMany: false,
      openLabel: 'Scan Folder with GreenCode AI',
      title: 'Select Any Folder or Project to Scan for Energy Bottlenecks',
    });
    if (!selected || selected.length === 0) {
      return;
    }
    targetPath = selected[0].fsPath;
  }

  if (!targetPath) {
    vscode.window.showWarningMessage(
      'GreenCode AI: No workspace or folder open to scan.'
    );
    return;
  }

  const folderName = path.basename(targetPath) || targetPath;
  let response: WorkspaceScanResponse | undefined;

  try {
    await vscode.window.withProgress(
      {
        location: vscode.ProgressLocation.Notification,
        title: `GreenCode AI: Scanning "${folderName}" for energy bottlenecks...`,
        cancellable: false,
      },
      async (progress) => {
        progress.report({ message: 'Analyzing Python files and evaluating ML features...' });
        response = await pythonService.scanWorkspace(targetPath);
      }
    );
  } catch (err) {
    vscode.window.showErrorMessage(
      `GreenCode AI Scan Error: ${(err as Error).message}`
    );
    return;
  }

  if (!response || response.status === 'error') {
    vscode.window.showErrorMessage(
      `GreenCode AI Scan Failed: ${response?.message || 'Unknown scan error'}`
    );
    return;
  }

  const summary = response.summary;
  const files = response.files || {};

  // 1. Update file explorer tree decorations (badges on files & folders)
  fileDecorationProvider.setScanResults(files, targetPath);

  // 2. Populate diagnostics and storage for each file
  let firstBottleneckUri: vscode.Uri | undefined;
  let firstOppId: string | undefined;

  for (const [filePath, fileData] of Object.entries(files)) {
    const fileUri = vscode.Uri.file(filePath);

    if (fileData.opportunities_count > 0) {
      storageService.setOptimizations(fileUri, fileData.opportunities);

      if (!firstBottleneckUri) {
        firstBottleneckUri = fileUri;
        firstOppId = fileData.opportunities[0]?.id;
      }

      // Try to open document in background to populate diagnostics with accurate lines
      try {
        const doc = await vscode.workspace.openTextDocument(fileUri);
        diagnosticsManager.updateDiagnostics(doc, fileData.opportunities);
      } catch {
        // If not immediately openable, diagnostics will update upon opening
      }
    } else {
      storageService.clearOptimizations(fileUri);
      diagnosticsManager.clearDiagnostics(fileUri);
    }
  }

  // 3. User feedback notification
  const isInsideWorkspace = vscode.workspace.workspaceFolders?.some((wf) => {
    const wfPath = wf.uri.fsPath.toLowerCase();
    const tp = targetPath.toLowerCase();
    return tp === wfPath || tp.startsWith(wfPath + path.sep);
  });

  if (summary.files_with_bottlenecks > 0) {
    const actions: string[] = [];
    if (!isInsideWorkspace) {
      actions.push('Add to Workspace');
    }
    actions.push('Review First Diff', 'View Problems', 'Dismiss');

    const choice = await vscode.window.showWarningMessage(
      `⚡ GreenCode AI Scan Complete: Analyzed ${summary.total_files_analyzed} files in "${folderName}". Found ${summary.total_opportunities} bottleneck(s) across ${summary.files_with_bottlenecks} file(s).`,
      ...actions
    );

    if (choice === 'Add to Workspace') {
      const insertIndex = vscode.workspace.workspaceFolders
        ? vscode.workspace.workspaceFolders.length
        : 0;
      vscode.workspace.updateWorkspaceFolders(insertIndex, 0, {
        uri: vscode.Uri.file(targetPath),
        name: folderName,
      });
      vscode.window.showInformationMessage(
        `Added "${folderName}" to Explorer sidebar with GreenCode badges!`
      );
    } else if (choice === 'Review First Diff' && firstBottleneckUri) {
      await diffManager.showDiff(firstBottleneckUri, firstOppId);
    } else if (choice === 'View Problems') {
      await vscode.commands.executeCommand('workbench.action.problems.focus');
    }
  } else {
    const actions: string[] = [];
    if (!isInsideWorkspace) {
      actions.push('Add to Workspace');
    }

    const choice = await vscode.window.showInformationMessage(
      `🌿 GreenCode AI: Analyzed all ${summary.total_files_analyzed} files in "${folderName}". Zero energy bottlenecks found! Your repository is clean and energy efficient.`,
      ...actions
    );

    if (choice === 'Add to Workspace') {
      const insertIndex = vscode.workspace.workspaceFolders
        ? vscode.workspace.workspaceFolders.length
        : 0;
      vscode.workspace.updateWorkspaceFolders(insertIndex, 0, {
        uri: vscode.Uri.file(targetPath),
        name: folderName,
      });
    }
  }
}
