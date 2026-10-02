import * as vscode from 'vscode';
import { OptimizationCandidate } from '../types';

export class SidebarProvider implements vscode.WebviewViewProvider {
  _view?: vscode.WebviewView;
  _doc?: vscode.TextDocument;
  private optimizations: OptimizationCandidate[] = [];

  constructor(private readonly _extensionUri: vscode.Uri) {}

  public resolveWebviewView(webviewView: vscode.WebviewView) {
    this._view = webviewView;

    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [this._extensionUri],
    };

    webviewView.webview.html = this._getHtmlForWebview(webviewView.webview);

    webviewView.webview.onDidReceiveMessage(async (data) => {
      switch (data.type) {
        case "analyze": {
          vscode.commands.executeCommand("greencode.analyzeRepository");
          break;
        }
        case "view": {
          vscode.commands.executeCommand("greencode.viewOptimizations", data.value);
          break;
        }
      }
    });
  }

  public updateOptimizations(opts: OptimizationCandidate[]) {
    this.optimizations = opts;
    if (this._view) {
      this._view.webview.html = this._getHtmlForWebview(this._view.webview);
    }
  }

  public getOptimizations(): OptimizationCandidate[] {
      return this.optimizations;
  }

  private _getHtmlForWebview(webview: vscode.Webview) {
    const workspaceName = vscode.workspace.workspaceFolders ? vscode.workspace.workspaceFolders[0].name : "Unknown";
    
    let optCards = this.optimizations.map(o => `
      <div style="border: 1px solid var(--vscode-editorGroup-border); padding: 10px; margin-bottom: 10px; border-radius: 4px;">
        <h3 style="color: ${o.expectedImpact === 'High' ? '#f48771' : '#cca700'}; margin-top: 0;">${o.expectedImpact === 'High' ? '🔴' : '🟡'} ${o.expectedImpact.toUpperCase()} IMPACT</h3>
        <p><strong>File:</strong> ${o.file.split('/').pop() || o.file.split('\\').pop()}</p>
        <p><strong>Problem:</strong> ${o.problem}</p>
        <p><strong>Estimated runtime:</strong> ${o.optimizedRuntime}</p>
        <p><strong>Estimated energy:</strong> ${o.energyEstimate}</p>
        <button onclick="viewOpt('${o.id}')" style="background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: none; padding: 4px 8px; cursor: pointer;">VIEW</button>
      </div>
    `).join('');

    if (this.optimizations.length === 0) {
        optCards = `<p>No optimizations found yet. Click Analyze.</p>`;
    }

    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>GreenCode AI</title>
  <style>
    body { font-family: var(--vscode-font-family); padding: 10px; }
    h2 { font-size: 1.2em; }
    .status { margin-bottom: 20px; }
  </style>
</head>
<body>
  <h2>🌱 GreenCode AI</h2>
  <div class="status">
    <p><strong>Project:</strong> ${workspaceName}</p>
    <p><strong>Status:</strong> ${this.optimizations.length > 0 ? 'Complete' : 'Ready'}</p>
    <p><strong>Optimization opportunities:</strong> ${this.optimizations.length}</p>
    <button onclick="analyze()" style="width: 100%; padding: 8px; background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: none; cursor: pointer; margin-bottom: 15px;">Analyze Repository</button>
  </div>
  
  <div>
    ${optCards}
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    function analyze() {
      vscode.postMessage({ type: 'analyze' });
    }
    function viewOpt(id) {
      vscode.postMessage({ type: 'view', value: id });
    }
  </script>
</body>
</html>`;
  }
}
