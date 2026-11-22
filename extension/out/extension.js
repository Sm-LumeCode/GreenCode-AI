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
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = __importStar(require("vscode"));
const constants_1 = require("./constants");
const pythonService_1 = require("./services/pythonService");
const storageService_1 = require("./services/storageService");
const diagnosticsManager_1 = require("./diagnostics/diagnosticsManager");
const optimizationCodeLensProvider_1 = require("./codelens/optimizationCodeLensProvider");
const diffManager_1 = require("./diff/diffManager");
const fileDecorationProvider_1 = require("./decorations/fileDecorationProvider");
const analyzeFile_1 = require("./commands/analyzeFile");
const scanWorkspace_1 = require("./commands/scanWorkspace");
const codeActionProvider_1 = require("./codeactions/codeActionProvider");
function activate(context) {
    // 1. Initialize core services and managers
    const pythonService = new pythonService_1.PythonService(context);
    const storageService = new storageService_1.StorageService();
    const diagnosticsManager = new diagnosticsManager_1.DiagnosticsManager();
    const codeLensProvider = new optimizationCodeLensProvider_1.OptimizationCodeLensProvider(storageService);
    const fileDecorationProvider = new fileDecorationProvider_1.GreenCodeFileDecorationProvider();
    const diffManager = new diffManager_1.DiffManager(storageService, pythonService, diagnosticsManager, codeLensProvider, fileDecorationProvider);
    const outputChannel = pythonService.getOutputChannel();
    const overrides = pythonService.getGenerationOverrides();
    outputChannel.appendLine('========================================');
    outputChannel.appendLine('GreenCode AI Extension Activated');
    outputChannel.appendLine(`Version: ${context.extension.packageJSON.version}`);
    outputChannel.appendLine(`Extension Path: ${context.extensionPath}`);
    outputChannel.appendLine(`Workspace Folders: ${(vscode.workspace.workspaceFolders || []).map((folder) => folder.uri.fsPath).join('; ') || 'none'}`);
    outputChannel.appendLine(`Backend Path: ${pythonService.getBackendPath() || 'not resolved'}`);
    outputChannel.appendLine(`Python Executable: ${pythonService.getPythonExecutable()}`);
    outputChannel.appendLine(`Bridge Script: ${pythonService.getBridgeScriptPath()}`);
    outputChannel.appendLine(`Mode/Provider overrides: ${overrides.mode || 'from process/.env'}/${overrides.provider || 'from process/.env'}`);
    outputChannel.appendLine('========================================');
    // 2. Register Diff Provider (greencode-diff scheme)
    const diffProviderDisposable = vscode.workspace.registerTextDocumentContentProvider(constants_1.SCHEMES.DIFF, diffManager);
    const originalReviewProviderDisposable = vscode.workspace.registerTextDocumentContentProvider(constants_1.SCHEMES.ORIGINAL, diffManager);
    // 3. Register CodeLens Provider for Python files
    const codeLensDisposable = vscode.languages.registerCodeLensProvider({ language: 'python', scheme: 'file' }, codeLensProvider);
    // 4. Register File Decoration Provider for file explorer badges
    const fileDecorationDisposable = vscode.window.registerFileDecorationProvider(fileDecorationProvider);
    // 4b. Register Code Action Provider (Quick Fix via Ctrl+. on warnings)
    const codeActionDisposable = vscode.languages.registerCodeActionsProvider({ language: 'python', scheme: 'file' }, new codeActionProvider_1.GreenCodeCodeActionProvider(), {
        providedCodeActionKinds: codeActionProvider_1.GreenCodeCodeActionProvider.providedCodeActionKinds,
    });
    // 5. Register Command: Analyze Current File
    const analyzeCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.ANALYZE_CURRENT_FILE, async () => {
        await (0, analyzeFile_1.analyzeCurrentFileCommand)(pythonService, storageService, diagnosticsManager, codeLensProvider, diffManager, fileDecorationProvider);
    });
    // 6. Register Command: Scan Entire Workspace
    const scanWorkspaceCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.SCAN_WORKSPACE, async () => {
        await (0, scanWorkspace_1.scanWorkspaceCommand)(pythonService, storageService, diagnosticsManager, fileDecorationProvider, diffManager);
    });
    // 7. Register Command: Scan Selected Folder (from Explorer context or folder picker)
    const scanFolderCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.SCAN_FOLDER, async (folderUri) => {
        await (0, scanWorkspace_1.scanWorkspaceCommand)(pythonService, storageService, diagnosticsManager, fileDecorationProvider, diffManager, folderUri, !folderUri // prompt folder picker dialog if triggered from Command Palette
        );
    });
    // 8. Register Command: View Diff
    const viewDiffCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.VIEW_DIFF, async (uri, oppId) => {
        const targetUri = uri || vscode.window.activeTextEditor?.document.uri;
        if (!targetUri) {
            vscode.window.showWarningMessage('No file selected to view diff.');
            return;
        }
        await diffManager.showDiff(targetUri, oppId);
    });
    // 9. Register Command: Accept Patch
    const acceptPatchCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.ACCEPT_PATCH, async (uri, oppId) => {
        const targetUri = uri || vscode.window.activeTextEditor?.document.uri;
        if (!targetUri) {
            vscode.window.showWarningMessage('No file selected to accept patch.');
            return;
        }
        await diffManager.acceptPatch(targetUri, oppId);
    });
    // 10. Register Command: Reject Patch
    const rejectPatchCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.REJECT_PATCH, async (uri, oppId) => {
        const targetUri = uri || vscode.window.activeTextEditor?.document.uri;
        if (!targetUri) {
            vscode.window.showWarningMessage('No file selected to reject patch.');
            return;
        }
        await diffManager.rejectPatch(targetUri, oppId);
    });
    const reviewNextDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.REVIEW_NEXT, async () => {
        if (!diffManager.getActiveDiffContext())
            return;
        await diffManager.navigateWorkspaceReview(1);
    });
    const reviewPreviousDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.REVIEW_PREVIOUS, async () => {
        if (!diffManager.getActiveDiffContext())
            return;
        await diffManager.navigateWorkspaceReview(-1);
    });
    const reviewResumeDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.REVIEW_RESUME, () => diffManager.resumeWorkspaceReviewQueue());
    const energyDetailsDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.ENERGY_BANNER_DETAILS, async (opportunityId) => {
        const active = diffManager.getActiveDiffContext();
        if (active)
            await diffManager.showEnergyDetailsForOpportunity(active.documentUri, opportunityId || active.opportunityId);
    });
    const dismissReviewDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.DISMISS_ACTIVE_REVIEW, () => diffManager.dismissActiveDiff());
    const acceptActiveReviewDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.ACCEPT_ACTIVE_REVIEW, async () => {
        const active = diffManager.getActiveDiffContext();
        if (active)
            await diffManager.acceptPatch(active.documentUri, active.opportunityId);
    });
    const rejectActiveReviewDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.REJECT_ACTIVE_REVIEW, async () => {
        const active = diffManager.getActiveDiffContext();
        if (active)
            await diffManager.rejectPatch(active.documentUri, active.opportunityId);
    });
    const updateDiffContext = () => vscode.commands.executeCommand('setContext', 'greencode.diffActive', Boolean(diffManager.getActiveDiffContext()));
    const diffContextEditorDisposable = vscode.window.onDidChangeActiveTextEditor(updateDiffContext);
    const diffContextTabsDisposable = vscode.window.tabGroups.onDidChangeTabs(updateDiffContext);
    updateDiffContext();
    // 11. Register Command: Clear Diagnostics
    const clearDiagnosticsCmdDisposable = vscode.commands.registerCommand(constants_1.COMMANDS.CLEAR_DIAGNOSTICS, () => {
        diagnosticsManager.clearAll();
        storageService.clearAll();
        fileDecorationProvider.clearAll();
        codeLensProvider.refresh();
        vscode.window.showInformationMessage('GreenCode AI diagnostics and badges cleared.');
    });
    // 12. Automatic background analysis when an active Python file is opened or saved
    const triggerAutoAnalysis = async (doc) => {
        if (doc.languageId !== 'python' || doc.uri.scheme !== 'file') {
            return;
        }
        // Don't re-analyze if already populated with active opportunities
        const existing = storageService.getOptimizations(doc.uri);
        if (existing && existing.opportunities.length > 0) {
            diagnosticsManager.updateDiagnostics(doc, existing.opportunities);
            codeLensProvider.refresh();
            return;
        }
        try {
            const codeContent = doc.isDirty ? doc.getText() : undefined;
            const res = await pythonService.analyzeFile(doc.fileName, codeContent);
            if (res && res.status === 'success' && res.opportunities) {
                storageService.setOptimizations(doc.uri, res.opportunities);
                diagnosticsManager.updateDiagnostics(doc, res.opportunities);
                codeLensProvider.refresh();
                fileDecorationProvider.updateFile(doc.uri, res.opportunities.length);
                updateStatusBar();
            }
        }
        catch (e) {
            outputChannel.appendLine(`[Auto-Analyze Warning] ${doc.fileName}: ${e.message}`);
        }
    };
    const openDocDisposable = vscode.workspace.onDidOpenTextDocument((doc) => {
        triggerAutoAnalysis(doc);
    });
    const saveDocDisposable = vscode.workspace.onDidSaveTextDocument((doc) => {
        if (diffManager.consumeAcceptedSave(doc.uri))
            return;
        triggerAutoAnalysis(doc);
    });
    // Automatically analyze current active document on startup
    if (vscode.window.activeTextEditor) {
        triggerAutoAnalysis(vscode.window.activeTextEditor.document);
    }
    // Also trigger when active editor changes to another Python file
    const activeChangeDisposable = vscode.window.onDidChangeActiveTextEditor((editor) => {
        if (editor) {
            triggerAutoAnalysis(editor.document);
        }
    });
    // 12b. Handle document edits & Undo (Ctrl+Z): clear stale accepted decorations and re-analyze live
    let changeDebounceTimer = null;
    const changeDocDisposable = vscode.workspace.onDidChangeTextDocument((event) => {
        const doc = event.document;
        if (doc.languageId !== 'python' || doc.uri.scheme !== 'file') {
            return;
        }
        // Clear any stale green applied highlights/badges from earlier accept
        diffManager.clearAppliedDecorations(doc.uri);
        if (changeDebounceTimer) {
            clearTimeout(changeDebounceTimer);
        }
        changeDebounceTimer = setTimeout(async () => {
            try {
                const res = await pythonService.analyzeFile(doc.fileName, doc.getText());
                if (res && res.status === 'success') {
                    const opps = res.opportunities || [];
                    if (opps.length > 0) {
                        storageService.setOptimizations(doc.uri, opps);
                        diagnosticsManager.updateDiagnostics(doc, opps);
                        fileDecorationProvider.updateFile(doc.uri, opps.length);
                    }
                    else {
                        storageService.clearOptimizations(doc.uri);
                        diagnosticsManager.clearDiagnostics(doc.uri);
                        fileDecorationProvider.updateFile(doc.uri, 0);
                    }
                    codeLensProvider.refresh();
                    updateStatusBar();
                }
            }
            catch (e) {
                outputChannel.appendLine(`[Live Change Warning] ${doc.fileName}: ${e.message}`);
            }
        }, 350);
    });
    // Safe document close: do NOT clear optimizations if just switching tabs or viewing diff
    const closeDocDisposable = vscode.workspace.onDidCloseTextDocument((doc) => {
        const isStillVisible = vscode.window.visibleTextEditors.some((e) => e.document.uri.toString() === doc.uri.toString());
        if (!isStillVisible) {
            codeLensProvider.refresh();
        }
    });
    // 13. Interactive Problem Navigation Listener (Problems tab click -> Accept/Reject notification without piling)
    let activeNotificationOppId = null;
    const selectionDisposable = vscode.window.onDidChangeTextEditorSelection(async (event) => {
        // Don't interrupt while the user is actively typing with keyboard
        if (event.kind === vscode.TextEditorSelectionChangeKind.Keyboard) {
            return;
        }
        const editor = event.textEditor;
        if (!editor || editor.document.languageId !== 'python' || editor.document.uri.scheme !== 'file') {
            return;
        }
        if (event.selections.length === 0) {
            return;
        }
        const cursorLine = event.selections[0].active.line + 1; // 1-based line number
        const activeOpt = storageService.getOptimizations(editor.document.uri);
        if (!activeOpt || activeOpt.opportunities.length === 0) {
            return;
        }
        // Check if cursor is on an optimization opportunity line
        const matchedOpp = activeOpt.opportunities.find((o) => cursorLine >= o.line_start && cursorLine <= o.line_end);
        if (!matchedOpp) {
            activeNotificationOppId = null;
            return;
        }
        // Don't re-trigger if already showing for this exact opportunity
        if (activeNotificationOppId === matchedOpp.id) {
            return;
        }
        activeNotificationOppId = matchedOpp.id;
        const targetOppId = matchedOpp.id;
        // Show 2 files throughout (side-by-side diff) and prompt for Accept / Reject
        await diffManager.showDiff(editor.document.uri, targetOppId);
    });
    // 14. Status Bar Item showing energy saved in the bottom-right corner of the window
    const statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    statusBarItem.command = constants_1.COMMANDS.VIEW_DIFF;
    const updateStatusBar = () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.document.uri.scheme !== 'file') {
            statusBarItem.hide();
            return;
        }
        const activeOpt = storageService.getOptimizations(editor.document.uri);
        if (activeOpt && activeOpt.opportunities.length > 0) {
            statusBarItem.text = `$(zap) GreenCode: ${activeOpt.opportunities.length} candidate(s)`;
            statusBarItem.tooltip = 'Benchmark metrics are unavailable until an actual benchmark is run. Click to review the candidate.';
            statusBarItem.color = '#22c55e';
            statusBarItem.show();
        }
        else {
            statusBarItem.hide();
        }
    };
    const statusEditorChange = vscode.window.onDidChangeActiveTextEditor(() => updateStatusBar());
    updateStatusBar();
    // 15. Push all disposables into context subscriptions
    context.subscriptions.push(outputChannel, pythonService, diagnosticsManager, diffManager, fileDecorationProvider, fileDecorationDisposable, diffProviderDisposable, originalReviewProviderDisposable, codeLensDisposable, analyzeCmdDisposable, scanWorkspaceCmdDisposable, scanFolderCmdDisposable, viewDiffCmdDisposable, acceptPatchCmdDisposable, rejectPatchCmdDisposable, reviewNextDisposable, reviewPreviousDisposable, reviewResumeDisposable, energyDetailsDisposable, dismissReviewDisposable, acceptActiveReviewDisposable, rejectActiveReviewDisposable, diffContextEditorDisposable, diffContextTabsDisposable, clearDiagnosticsCmdDisposable, closeDocDisposable, openDocDisposable, saveDocDisposable, activeChangeDisposable, changeDocDisposable, codeActionDisposable, selectionDisposable, statusBarItem, statusEditorChange);
}
function deactivate() {
    // Cleanup executed automatically via subscriptions
}
//# sourceMappingURL=extension.js.map