import * as vscode from 'vscode';
import { OptimizationCandidate } from '../types';
import { AIProvider } from './AIProvider';

export class RepositoryAnalyzer {
    private aiProvider: AIProvider;

    constructor() {
        this.aiProvider = new AIProvider();
    }

    public async analyzeWorkspace(): Promise<OptimizationCandidate[]> {
        const files = await vscode.workspace.findFiles('**/*.{py,js,ts}', '**/node_modules/**');
        let allOptimizations: OptimizationCandidate[] = [];

        // For demo purposes, we'll only analyze a few files to keep it fast
        for (const file of files.slice(0, 3)) {
            const document = await vscode.workspace.openTextDocument(file);
            const opts = await this.analyzeFile(document);
            allOptimizations = allOptimizations.concat(opts);
        }

        return allOptimizations;
    }

    public async analyzeFile(document: vscode.TextDocument): Promise<OptimizationCandidate[]> {
        const text = document.getText();
        const optimizations: OptimizationCandidate[] = [];

        // Simple pattern matching to mock ML/AST analysis
        if (document.languageId === 'python' && text.includes(' for ') && text.includes(' in ') && text.includes('.append(')) {
            // Find a block that looks like a slow list build
            const match = text.match(/for\s+\w+\s+in\s+\w+:[\s\S]*?\.append\(/);
            if (match) {
                const opt = await this.aiProvider.generateOptimization(
                    match[0] + "...", 
                    document.languageId, 
                    document.uri.fsPath
                );
                optimizations.push(opt);
            }
        } else if ((document.languageId === 'javascript' || document.languageId === 'typescript') && text.includes('.forEach')) {
             const match = text.match(/\.forEach\(/);
             if (match) {
                const opt = await this.aiProvider.generateOptimization(
                    "// Found forEach usage", 
                    document.languageId, 
                    document.uri.fsPath
                );
                optimizations.push(opt);
             }
        }

        return optimizations;
    }
}
