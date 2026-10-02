import { OptimizationCandidate } from '../types';
import * as path from 'path';
import * as vscode from 'vscode';

export class DemoModeHelper {
    public static async getDemoOptimizations(): Promise<OptimizationCandidate[]> {
        const workspaceFolders = vscode.workspace.workspaceFolders;
        let basePath = workspaceFolders ? workspaceFolders[0].uri.fsPath : '';

        return [
            {
                id: 'demo-1',
                file: path.join(basePath, 'demo-project', 'backend', 'example.py'),
                line: 15,
                language: 'python',
                problem: 'Repeated linear search inside a loop.',
                explanation: 'Converting the list to a set before the loop changes the lookup time from O(N) to O(1), drastically reducing CPU cycles and energy consumption.',
                originalCode: `    results = []
    for item in data:
        if item in valid_keys:  # Linear search on a list
            results.append(item * 2)`,
                optimizedCode: `    valid_keys_set = set(valid_keys)
    results = [item * 2 for item in data if item in valid_keys_set]`,
                optimizationType: 'Algorithmic',
                expectedImpact: 'High',
                verified: true,
                verificationMessage: 'Passed syntax check.',
                originalRuntime: '2.4s',
                optimizedRuntime: '0.1s',
                energyEstimate: '-95% (Estimated)',
                carbonEstimate: '-2.1g CO2',
                isDemo: true
            },
            {
                id: 'demo-2',
                file: path.join(basePath, 'demo-project', 'frontend', 'app.js'),
                line: 22,
                language: 'javascript',
                problem: 'Repeated DOM access in a loop.',
                explanation: 'Caching the DOM element length or using a DocumentFragment prevents repeated layout thrashing.',
                originalCode: `    for (let i = 0; i < items.length; i++) {
        document.getElementById('list').innerHTML += '<li>' + items[i] + '</li>';
    }`,
                optimizedCode: `    const listEl = document.getElementById('list');
    let html = '';
    for (let i = 0; i < items.length; i++) {
        html += '<li>' + items[i] + '</li>';
    }
    listEl.innerHTML += html;`,
                optimizationType: 'DOM Manipulation',
                expectedImpact: 'Medium',
                verified: false,
                verificationMessage: 'Automated tests unavailable.',
                originalRuntime: '0.8s',
                optimizedRuntime: '0.2s',
                energyEstimate: '-60% (Estimated)',
                carbonEstimate: '-0.5g CO2',
                isDemo: true
            }
        ];
    }
}
