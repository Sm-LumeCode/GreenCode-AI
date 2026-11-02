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
const patchPolicy_1 = require("../diff/patchPolicy");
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
    const output = pythonService.getOutputChannel();
    // The bridge scan reads disk files. Replace those snapshots with live editor
    // buffers for dirty Python documents so a review never drops unsaved edits.
    const rootResolved = path.resolve(targetPath).toLowerCase();
    for (const document of vscode.workspace.textDocuments) {
        if (!document.isDirty || document.uri.scheme !== 'file' || !document.fileName.toLowerCase().endsWith('.py'))
            continue;
        const relative = path.relative(rootResolved, path.resolve(document.fileName).toLowerCase());
        if (relative.startsWith('..') || path.isAbsolute(relative))
            continue;
        const fileKey = Object.keys(files).find((filePath) => path.resolve(filePath).toLowerCase() === path.resolve(document.fileName).toLowerCase());
        if (!fileKey)
            continue;
        try {
            const analysis = await pythonService.analyzeFile(document.fileName, document.getText());
            files[fileKey] = {
                opportunities_count: analysis.opportunities?.length || 0,
                opportunities: analysis.opportunities || [],
                functions_analyzed: analysis.summary?.total_functions_analyzed || 0,
                analysis_status: analysis.status,
                analysis_message: analysis.message,
                detected_findings: analysis.detected_findings || [],
                withheld_findings: analysis.withheld_findings || [],
            };
        }
        catch (error) {
            files[fileKey] = {
                opportunities_count: 0, opportunities: [], functions_analyzed: 0,
                analysis_status: 'error', analysis_message: error.message,
                detected_findings: [], withheld_findings: [],
            };
        }
    }
    summary.total_opportunities = Object.values(files).reduce((sum, file) => sum + file.opportunities.length, 0);
    summary.total_findings = Object.values(files).reduce((sum, file) => sum + (file.detected_findings?.length || 0), 0);
    summary.files_with_bottlenecks = Object.values(files).filter((file) => (file.detected_findings?.length || 0) > 0).length;
    summary.files_with_no_findings = Object.values(files).filter((file) => file.analysis_status === 'success' && !file.detected_findings?.length).length;
    summary.files_with_analysis_warnings = Object.values(files).filter((file) => file.analysis_status === 'warning').length;
    summary.files_with_errors = Object.values(files).filter((file) => file.analysis_status === 'error' || file.analysis_status === 'syntax_error').length;
    summary.files_with_suppressed_findings = Object.values(files).filter((file) => (file.withheld_findings?.length || 0) > 0).length;
    output.appendLine(`[Scan] root=${targetPath} discovered=${summary.total_python_files_discovered ?? summary.total_files_analyzed} analyzed=${summary.total_files_analyzed} skipped=${summary.total_files_skipped || 0} findings=${summary.total_findings || 0} candidates=${summary.total_opportunities} suppressedFiles=${summary.files_with_suppressed_findings || 0} warnings=${summary.files_with_analysis_warnings || 0} errors=${summary.files_with_errors || 0}`);
    for (const [filePath, fileData] of Object.entries(files)) {
        if (fileData.analysis_status !== 'success' || (fileData.detected_findings?.length || 0) > 0) {
            output.appendLine(`[Scan] file=${filePath} status=${fileData.analysis_status || 'unknown'} findings=${(fileData.detected_findings || []).map((f) => {
                const hasCandidate = fileData.opportunities.some((opp) => opp.function_name === f.symbol && opp.patch.line_start <= f.end_line && opp.patch.line_end >= f.start_line);
                const withheldReason = fileData.withheld_findings?.find((item) => item.id === f.id)?.reason || f.safety_reasons.join('|') || f.scorer_suppression_reasons.join('|') || fileData.analysis_message || 'no validated candidate';
                return `${f.pattern}:${f.id}:${f.symbol}:score=${f.score.toFixed(2)}:candidate=${hasCandidate ? 'available' : `withheld(${withheldReason})`}`;
            }).join('; ') || 'none'} message=${fileData.analysis_message || ''}`);
        }
    }
    for (const [skippedPath, reason] of Object.entries(response.skipped_files || {})) {
        output.appendLine(`[Scan] skipped=${skippedPath} reason=${reason}`);
    }
    for (const [skippedPath, reason] of Object.entries(response.skipped_directories || {})) {
        output.appendLine(`[Scan] skippedDirectory=${skippedPath} reason=${reason}`);
    }
    // 1. Update file explorer tree decorations (badges on files & folders)
    fileDecorationProvider.setScanResults(files, targetPath);
    // 2. Populate diagnostics and storage for each file
    let candidateCount = 0;
    let noOpportunityFiles = 0;
    const seenOpportunityIds = new Set();
    const reviewCandidates = [];
    for (const [filePath, fileData] of Object.entries(files)) {
        const fileUri = vscode.Uri.file(filePath);
        if (fileData.opportunities.length > 0) {
            const uniqueOpportunities = fileData.opportunities.filter((opportunity) => {
                const key = `${fileUri.toString()}::${opportunity.id}`;
                if (seenOpportunityIds.has(key))
                    return false;
                seenOpportunityIds.add(key);
                return true;
            });
            const reviewableOpportunities = uniqueOpportunities.filter((opportunity) => {
                const result = (0, patchPolicy_1.candidateForReview)(opportunity.patch.original_code, opportunity);
                if (!result.ok) {
                    output.appendLine(`[Scan] withheld file=${filePath} id=${opportunity.id} reason=${result.reason}`);
                    return false;
                }
                return true;
            });
            candidateCount += reviewableOpportunities.length;
            if (reviewableOpportunities.length)
                storageService.setOptimizations(fileUri, reviewableOpportunities);
            else
                storageService.clearOptimizations(fileUri);
            for (const opportunity of reviewableOpportunities) {
                reviewCandidates.push({ documentUri: fileUri, opportunity });
            }
            // Try to open document in background to populate diagnostics with accurate lines
            try {
                const doc = await vscode.workspace.openTextDocument(fileUri);
                if (reviewableOpportunities.length)
                    diagnosticsManager.updateDiagnostics(doc, reviewableOpportunities);
                else if (fileData.detected_findings?.length)
                    diagnosticsManager.updateFindingWarnings(doc, fileData.detected_findings);
                else
                    diagnosticsManager.clearDiagnostics(fileUri);
            }
            catch {
                // If not immediately openable, diagnostics will update upon opening
            }
        }
        else if (fileData.detected_findings?.length) {
            storageService.clearOptimizations(fileUri);
            try {
                const doc = await vscode.workspace.openTextDocument(fileUri);
                diagnosticsManager.updateFindingWarnings(doc, fileData.detected_findings);
            }
            catch {
                diagnosticsManager.clearDiagnostics(fileUri);
            }
        }
        else {
            if (fileData.analysis_status === 'success' && !fileData.detected_findings?.length)
                noOpportunityFiles += 1;
            storageService.clearOptimizations(fileUri);
            diagnosticsManager.clearDiagnostics(fileUri);
        }
    }
    const discovered = summary.total_python_files_discovered ?? summary.total_files_analyzed;
    const skipped = summary.total_files_skipped ?? 0;
    const withheld = Math.max(0, (summary.total_findings || 0) - candidateCount);
    const allWithheld = Object.values(files).flatMap((fileData) => fileData.withheld_findings || []);
    const generationFailures = allWithheld.filter((item) => /generation failed|provider.*failed/i.test(item.reason)).length;
    const verificationFailures = allWithheld.filter((item) => /verification failed|syntax|gate 1/i.test(item.reason)).length;
    output.appendLine(`[Scan Summary] discovered=${discovered} analyzed=${summary.total_files_analyzed} skipped=${skipped} findings=${summary.total_findings || 0} candidates=${candidateCount} withheld=${withheld} generationFailures=${generationFailures} verificationFailures=${verificationFailures} noOpportunityFiles=${noOpportunityFiles}`);
    void vscode.window.showInformationMessage(`GreenCode AI scan: ${discovered} Python files discovered; ${summary.total_files_analyzed} analyzed; ${skipped} skipped; ${summary.total_findings || 0} findings; ${candidateCount} candidates ready; ${withheld} withheld (${generationFailures} generation failures, ${verificationFailures} verification failures); ${noOpportunityFiles} files had no findings.`, 'Open Scan Details').then((action) => {
        if (action === 'Open Scan Details')
            output.show(true);
    });
    if (reviewCandidates.length > 0) {
        await diffManager.startWorkspaceReviewQueue(reviewCandidates);
    }
    else if ((summary.files_with_analysis_warnings || 0) > 0 || (summary.files_with_errors || 0) > 0 || withheld > 0 || (summary.total_findings || 0) > 0) {
        vscode.window.showWarningMessage(`GreenCode AI scan completed with findings or analysis failures. Discovered ${discovered} Python files; analyzed ${summary.total_files_analyzed}; skipped ${skipped}; findings ${summary.total_findings || 0}; candidates ${candidateCount}; withheld ${withheld}; generation failures ${generationFailures}; verification failures ${verificationFailures}. See GreenCode AI Output for per-file reasons.`);
    }
    else {
        vscode.window.showInformationMessage(`GreenCode AI: Discovered ${discovered} Python files and analyzed ${summary.total_files_analyzed} in "${folderName}"; skipped ${skipped}. No actionable pattern was reported by the configured detector.`);
    }
}
//# sourceMappingURL=scanWorkspace.js.map