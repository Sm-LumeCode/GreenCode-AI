import * as vscode from 'vscode';
import { SidebarProvider } from './panels/SidebarProvider';
import { OptimizationPanel } from './panels/OptimizationPanel';
import { RepositoryAnalyzer } from './core/RepositoryAnalyzer';
import { DemoModeHelper } from './demo/DemoModeHelper';

export function activate(context: vscode.ExtensionContext) {
    console.log('GreenCode AI extension is now active!');

    const sidebarProvider = new SidebarProvider(context.extensionUri);

    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(
            "greencode-sidebar",
            sidebarProvider
        )
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('greencode.analyzeRepository', async () => {
            vscode.window.showInformationMessage('GreenCode: Analyzing Repository...');
            const analyzer = new RepositoryAnalyzer();
            const optimizations = await analyzer.analyzeWorkspace();
            sidebarProvider.updateOptimizations(optimizations);
            vscode.window.showInformationMessage(`GreenCode: Found ${optimizations.length} optimization opportunities.`);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('greencode.analyzeCurrentFile', async () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                vscode.window.showErrorMessage('No active file to analyze.');
                return;
            }
            vscode.window.showInformationMessage(`GreenCode: Analyzing ${editor.document.fileName}...`);
            const analyzer = new RepositoryAnalyzer();
            const optimizations = await analyzer.analyzeFile(editor.document);
            sidebarProvider.updateOptimizations(optimizations);
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('greencode.optimizeSelectedCode', () => {
            vscode.window.showInformationMessage('GreenCode: Optimizing Selected Code is not implemented in the current demo scope.');
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('greencode.viewOptimizations', (optId?: string) => {
            const optimizations = sidebarProvider.getOptimizations();
            let optToView = optimizations.length > 0 ? optimizations[0] : null;
            
            if (optId) {
                optToView = optimizations.find(o => o.id === optId) || optToView;
            }

            if (optToView) {
                OptimizationPanel.createOrShow(context.extensionUri, optToView);
            } else {
                vscode.window.showInformationMessage('No optimizations to view. Analyze a file or repository first.');
            }
        })
    );

    context.subscriptions.push(
        vscode.commands.registerCommand('greencode.demoMode', async () => {
            vscode.window.showInformationMessage('GreenCode: Running in Demo Mode.');
            const demoOptimizations = await DemoModeHelper.getDemoOptimizations();
            sidebarProvider.updateOptimizations(demoOptimizations);
            vscode.window.showInformationMessage(`GreenCode Demo: Loaded ${demoOptimizations.length} predefined optimizations.`);
        })
    );
}

export function deactivate() {}
