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
exports.scanWorkspaceCommand = scanWorkspaceCommand;
const vscode = __importStar(require("vscode"));
const path = __importStar(require("path"));
async function scanWorkspaceCommand(pythonService, storageService, diagnosticsManager, fileDecorationProvider, diffManager, targetFolderUri, promptFolderPicker = false) {
    // Determine root directory to scan
    let targetPath = '';
    if (targetFolderUri && targetFolderUri.fsPath) {
        targetPath = targetFolderUri.fsPath;
    }
    else if (promptFolderPicker) {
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
    else if (vscode.workspace.workspaceFolders &&
        vscode.workspace.workspaceFolders.length > 0) {
        targetPath = vscode.workspace.workspaceFolders[0].uri.fsPath;
    }
    else {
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
        vscode.window.showWarningMessage('GreenCode AI: No workspace or folder open to scan.');
        return;
    }
    const folderName = path.basename(targetPath) || targetPath;
    let response;
    try {
        await vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification,
            title: `GreenCode AI: Scanning "${folderName}" for energy bottlenecks...`,
            cancellable: false,
        }, async (progress) => {
            progress.report({ message: 'Analyzing Python files and evaluating ML features...' });
            response = await pythonService.scanWorkspace(targetPath);
        });
    }
    catch (err) {
        vscode.window.showErrorMessage(`GreenCode AI Scan Error: ${err.message}`);
        return;
    }
    if (!response || response.status === 'error') {
        vscode.window.showErrorMessage(`GreenCode AI Scan Failed: ${response?.message || 'Unknown scan error'}`);
        return;
    }
    const summary = response.summary;
    const files = response.files || {};
    // 1. Update file explorer tree decorations (badges on files & folders)
    fileDecorationProvider.setScanResults(files, targetPath);
    // 2. Populate diagnostics and storage for each file
    let firstBottleneckUri;
    let firstOppId;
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
            }
            catch {
                // If not immediately openable, diagnostics will update upon opening
            }
        }
        else {
            storageService.clearOptimizations(fileUri);
            diagnosticsManager.clearDiagnostics(fileUri);
        }
    }
    // 3. User feedback & automatic diff opening
    if (summary.files_with_bottlenecks > 0 && firstBottleneckUri) {
        // Automatically show 2 files (side-by-side diff with original on left, green optimized on right)
        await diffManager.showDiff(firstBottleneckUri, firstOppId);
    }
    else {
        // Clean repository: show only 1 file and notification telling all good
        if (!vscode.window.activeTextEditor && vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders.length > 0) {
            try {
                const pyFiles = await vscode.workspace.findFiles('**/*.py', '**/node_modules/**', 1);
                if (pyFiles.length > 0) {
                    await vscode.window.showTextDocument(pyFiles[0], { preview: false });
                }
            }
            catch { }
        }
        try {
            await vscode.commands.executeCommand('notifications.clearAll');
        }
        catch { }
        vscode.window.showInformationMessage(`GreenCode AI: All good! Analyzed all ${summary.total_files_analyzed} files in "${folderName}". Zero energy bottlenecks found. Your repository is clean and energy efficient.`);
    }
}
//# sourceMappingURL=scanWorkspace.js.map