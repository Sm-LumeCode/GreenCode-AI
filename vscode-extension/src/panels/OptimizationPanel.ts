import * as vscode from 'vscode';
import { OptimizationCandidate } from '../types';
import * as path from 'path';

export class OptimizationPanel {
    public static currentPanel: OptimizationPanel | undefined;
    private readonly _panel: vscode.WebviewPanel;
    private _disposables: vscode.Disposable[] = [];
    private _opt: OptimizationCandidate;

    public static createOrShow(extensionUri: vscode.Uri, opt: OptimizationCandidate) {
        const column = vscode.window.activeTextEditor ? vscode.window.activeTextEditor.viewColumn : undefined;

        if (OptimizationPanel.currentPanel) {
            OptimizationPanel.currentPanel._panel.reveal(column);
            OptimizationPanel.currentPanel.update(opt);
            return;
        }

        const panel = vscode.window.createWebviewPanel(
            'greencodeOptimization',
            'Optimization Details',
            column || vscode.ViewColumn.One,
            {
                enableScripts: true,
                localResourceRoots: [vscode.Uri.joinPath(extensionUri, 'media')]
            }
        );

        OptimizationPanel.currentPanel = new OptimizationPanel(panel, extensionUri, opt);
    }

    private constructor(panel: vscode.WebviewPanel, extensionUri: vscode.Uri, opt: OptimizationCandidate) {
        this._panel = panel;
        this._opt = opt;

        this.update(this._opt);

        this._panel.onDidDispose(() => this.dispose(), null, this._disposables);

        this._panel.webview.onDidReceiveMessage(
            async message => {
                switch (message.command) {
                    case 'accept':
                        await this.applyOptimization();
                        return;
                    case 'reject':
                        vscode.window.showInformationMessage('Optimization rejected.');
                        this._panel.dispose();
                        return;
                    case 'viewDiff':
                        await this.showDiff();
                        return;
                }
            },
            null,
            this._disposables
        );
    }

    public update(opt: OptimizationCandidate) {
        this._opt = opt;
        this._panel.webview.html = this._getHtmlForWebview(this._panel.webview);
    }

    public dispose() {
        OptimizationPanel.currentPanel = undefined;

        this._panel.dispose();

        while (this._disposables.length) {
            const x = this._disposables.pop();
            if (x) {
                x.dispose();
            }
        }
    }

    private async showDiff() {
        const originalUri = vscode.Uri.file(this._opt.file);
        
        // Create a temporary file for the diff
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (!workspaceFolders) return;
        
        const tempFilePath = path.join(workspaceFolders[0].uri.fsPath, '.greencode_temp_' + path.basename(this._opt.file));
        const tempUri = vscode.Uri.file(tempFilePath);
        
        // Read original file, replace the code, and write to temp
        try {
            const document = await vscode.workspace.openTextDocument(originalUri);
            const content = document.getText();
            const newContent = content.replace(this._opt.originalCode.trim(), this._opt.optimizedCode.trim());
            await vscode.workspace.fs.writeFile(tempUri, Buffer.from(newContent, 'utf8'));
            
            await vscode.commands.executeCommand('vscode.diff', originalUri, tempUri, 'Original ↔ Optimized Candidate');
            
            // Note: In a real extension, we should clean up the temp file after diffing or on accept/reject.
        } catch (e) {
            vscode.window.showErrorMessage('Failed to generate diff.');
        }
    }

    private async applyOptimization() {
        const originalUri = vscode.Uri.file(this._opt.file);
        try {
            const document = await vscode.workspace.openTextDocument(originalUri);
            const content = document.getText();
            
            const startIndex = content.indexOf(this._opt.originalCode.trim());
            if (startIndex === -1) {
                vscode.window.showErrorMessage("Original code not found. File may have changed.");
                return;
            }

            const startPos = document.positionAt(startIndex);
            const endPos = document.positionAt(startIndex + this._opt.originalCode.trim().length);
            const range = new vscode.Range(startPos, endPos);

            const edit = new vscode.WorkspaceEdit();
            edit.replace(originalUri, range, this._opt.optimizedCode.trim());
            
            const success = await vscode.workspace.applyEdit(edit);
            if (success) {
                await document.save();
                vscode.window.showInformationMessage('✓ Optimization applied successfully.');
                this._panel.dispose();
            } else {
                vscode.window.showErrorMessage('Failed to apply optimization.');
            }
        } catch (e) {
            vscode.window.showErrorMessage('Error reading file to apply optimization.');
        }
    }

    private _getHtmlForWebview(webview: vscode.Webview) {
        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Optimization</title>
    <style>
        body { font-family: var(--vscode-font-family); padding: 20px; line-height: 1.6; }
        .card { background: var(--vscode-editor-background); padding: 15px; border-radius: 5px; border: 1px solid var(--vscode-panel-border); margin-bottom: 20px; }
        pre { background: #1e1e1e; padding: 10px; border-radius: 5px; overflow-x: auto; color: #d4d4d4;}
        .buttons { display: flex; gap: 10px; margin-top: 20px; }
        button { background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: none; padding: 10px 15px; cursor: pointer; border-radius: 3px; font-weight: bold; }
        button:hover { background: var(--vscode-button-hoverBackground); }
        .reject-btn { background: var(--vscode-errorForeground); color: white; }
        .metrics { display: flex; gap: 20px; font-size: 0.9em; margin-bottom: 15px;}
        .metric-box { background: var(--vscode-textBlockQuote-background); padding: 10px; border-radius: 4px; border-left: 4px solid var(--vscode-button-background);}
    </style>
</head>
<body>
    <h2>Optimization Candidate ${this._opt.isDemo ? ' [Demo Candidate]' : ''}</h2>
    
    <div class="metrics">
        <div class="metric-box">
            <strong>Runtime Change:</strong><br/>
            ${this._opt.originalRuntime} → ${this._opt.optimizedRuntime}
        </div>
        <div class="metric-box">
            <strong>Estimated Energy:</strong><br/>
            ${this._opt.energyEstimate}
        </div>
        <div class="metric-box">
            <strong>Estimated Carbon:</strong><br/>
            ${this._opt.carbonEstimate}
        </div>
    </div>

    <div class="card">
        <p><strong>File:</strong> ${this._opt.file}</p>
        <p><strong>Language:</strong> ${this._opt.language}</p>
        <p><strong>Problem:</strong> ${this._opt.problem}</p>
        <p><strong>Verification Status:</strong> ${this._opt.verified ? '✓ Passed Basic Checks' : '⚠ Automated tests unavailable.'}</p>
        <p><strong>Explanation:</strong> ${this._opt.explanation}</p>
    </div>

    <div style="display: flex; gap: 20px;">
        <div style="flex: 1;">
            <h3>Original</h3>
            <pre><code>${this._opt.originalCode.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</code></pre>
        </div>
        <div style="flex: 1;">
            <h3>Optimized</h3>
            <pre><code>${this._opt.optimizedCode.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</code></pre>
        </div>
    </div>

    <div class="buttons">
        <button onclick="viewDiff()">VIEW DIFF</button>
        <button onclick="accept()">ACCEPT</button>
        <button class="reject-btn" onclick="reject()">REJECT</button>
    </div>

    <script>
        const vscode = acquireVsCodeApi();
        function viewDiff() { vscode.postMessage({ command: 'viewDiff' }); }
        function accept() { vscode.postMessage({ command: 'accept' }); }
        function reject() { vscode.postMessage({ command: 'reject' }); }
    </script>
</body>
</html>`;
    }
}
