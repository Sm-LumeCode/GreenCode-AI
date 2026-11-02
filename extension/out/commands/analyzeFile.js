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
exports.analyzeCurrentFileCommand = analyzeCurrentFileCommand;
const vscode = __importStar(require("vscode"));
const path = __importStar(require("path"));
const constants_1 = require("../constants");
async function analyzeCurrentFileCommand(pythonService, storageService, diagnosticsManager, codeLensProvider, diffManager, fileDecorationProvider) {
    const editor = vscode.window.activeTextEditor;
    // 1. Validate active editor presence
    if (!editor) {
        vscode.window.showWarningMessage('GreenCode AI: No active editor found. Please open a Python file to analyze.');
        return;
    }
    let document = editor.document;
    // If the active editor is the virtual diff preview, resolve the original file on disk
    if (document.uri.scheme === constants_1.SCHEMES.DIFF) {
        const query = new URLSearchParams(document.uri.query);
        const orig = query.get('originalUri');
        if (orig) {
            try {
                const origUri = vscode.Uri.parse(orig);
                document = await vscode.workspace.openTextDocument(origUri);
            }
            catch {
                // fallback
            }
        }
    }
    // Ensure file is a real file on disk
    if (document.uri.scheme !== 'file') {
        vscode.window.showInformationMessage('Please switch to your Python source file (.py) to run GreenCode analysis.');
        return;
    }
    const fileName = path.basename(document.fileName);
    // 2. Validate Python language support
    const isPython = document.languageId === 'python' ||
        document.fileName.toLowerCase().endsWith('.py');
    if (!isPython) {
        vscode.window.showInformationMessage(`GreenCode AI currently supports Python files (.py). Active file "${fileName}" is not a supported Python file.`);
        return;
    }
    // 3. Execute analysis with progress indicator
    let response;
    const output = pythonService.getOutputChannel();
    output.appendLine(`[Analyze] command invoked file=${document.fileName} dirty=${document.isDirty}`);
    try {
        await vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification,
            title: `GreenCode AI: Analyzing ${fileName} for energy bottlenecks...`,
            cancellable: false,
        }, async (progress) => {
            progress.report({ message: 'Extracting AST features and running ML detector...' });
            const codeContent = document.isDirty ? document.getText() : undefined;
            response = await pythonService.analyzeFile(document.fileName, codeContent);
            const first = response?.opportunities?.[0];
            const firstFinding = response?.detected_findings?.[0];
            output.appendLine(`[Analyze] bridge response status=${response?.status || 'missing'} findings=${response?.detected_findings?.length || 0} firstFinding=${firstFinding?.id || 'none'} pattern=${firstFinding?.pattern || 'none'} score=${firstFinding?.score ?? 'none'} safety=${firstFinding?.safety_status || 'none'} providerSelected=${firstFinding?.provider_selected || first?.patch?.provider || 'none'} providerCalled=${firstFinding?.provider_called ?? (first ? true : false)} opportunities=${response?.opportunities?.length || 0} candidateChanged=${first ? first.patch.optimized_code !== first.patch.original_code : false}`);
        });
    }
    catch (err) {
        vscode.window.showErrorMessage(`GreenCode AI Error: ${err.message}`);
        return;
    }
    if (!response) {
        return;
    }
    if (response.status === 'error' || response.status === 'syntax_error') {
        const errMsg = response.message || 'Unknown analysis error.';
        vscode.window.showErrorMessage(`GreenCode AI Analysis Error: ${errMsg}`);
        return;
    }
    if (response.status === 'warning') {
        const message = response.message || 'No verified optimization candidate was generated.';
        output.appendLine(`[Analyze] candidate unavailable; status=warning reason=${message}`);
        vscode.window.showWarningMessage(`GreenCode AI: ${message}`);
        storageService.clearOptimizations(document.uri);
        if (response.detected_findings?.length) {
            diagnosticsManager.updateFindingWarnings(document, response.detected_findings);
        }
        else {
            diagnosticsManager.clearDiagnostics(document.uri);
        }
        codeLensProvider.refresh();
        fileDecorationProvider?.updateFile(document.uri, 0);
        return;
    }
    if (response.status === 'warning') {
        vscode.window.showWarningMessage(`GreenCode AI: ${response.message || 'No verified optimization candidate was generated.'}`);
        storageService.clearOptimizations(document.uri);
        diagnosticsManager.clearDiagnostics(document.uri);
        codeLensProvider.refresh();
        fileDecorationProvider?.updateFile(document.uri, 0);
        return;
    }
    const opportunities = response.opportunities || [];
    if (opportunities.length === 0) {
        storageService.clearOptimizations(document.uri);
        diagnosticsManager.clearDiagnostics(document.uri);
        codeLensProvider.refresh();
        fileDecorationProvider?.updateFile(document.uri, 0);
        vscode.window.showInformationMessage(`GreenCode AI: Analyzed ${response.summary?.total_functions_analyzed || 0} functions in ${fileName}. No actionable pattern was reported by the configured detector.`);
        return;
    }
    // Store opportunities and update editor integrations (amber highlight renders immediately!)
    storageService.setOptimizations(document.uri, opportunities);
    diagnosticsManager.updateDiagnostics(document, opportunities);
    codeLensProvider.refresh();
    fileDecorationProvider?.updateFile(document.uri, opportunities.length);
    // Automatically show 2 files throughout when inefficiencies are found
    const firstOpp = opportunities[0];
    await diffManager.showDiff(document.uri, firstOpp.id);
}
//# sourceMappingURL=analyzeFile.js.map