import * as vscode from 'vscode';
import { COMMANDS, CONFIG_KEYS } from '../constants';
import { StorageService } from '../services/storageService';

export class OptimizationCodeLensProvider implements vscode.CodeLensProvider {
  private _onDidChangeCodeLenses: vscode.EventEmitter<void> =
    new vscode.EventEmitter<void>();
  public readonly onDidChangeCodeLenses: vscode.Event<void> =
    this._onDidChangeCodeLenses.event;

  constructor(private storageService: StorageService) {}

  public refresh(): void {
    this._onDidChangeCodeLenses.fire();
  }

  public provideCodeLenses(
    document: vscode.TextDocument,
    _token: vscode.CancellationToken
  ): vscode.CodeLens[] | Thenable<vscode.CodeLens[]> {
    const config = vscode.workspace.getConfiguration();
    const enabled = config.get<boolean>(CONFIG_KEYS.ENABLE_CODELENS, true);
    if (!enabled) {
      return [];
    }

    const activeOpt = this.storageService.getOptimizations(document.uri);
    if (!activeOpt || activeOpt.opportunities.length === 0) {
      return [];
    }

    const lenses: vscode.CodeLens[] = [];

    // Calculate total estimated energy and carbon savings for this file
    const totalJoules = activeOpt.opportunities.reduce(
      (acc, o) => acc + (o.energy?.energy_joules || 3.42),
      0
    );
    const totalCarbon = activeOpt.opportunities.reduce(
      (acc, o) => acc + (o.carbon?.carbon_g_co2 || 0.000355),
      0
    );

    // Top-of-file Lens: Prominent Potential Energy Savings indicator at line 1
    const topRange = new vscode.Range(0, 0, 0, 0);
    lenses.push(
      new vscode.CodeLens(topRange, {
        title: `⚡ Potential Energy Savings: ~${totalJoules.toFixed(2)} Joules | ~${totalCarbon.toFixed(5)} g CO₂e (Click to Optimize)`,
        command: COMMANDS.VIEW_DIFF,
        arguments: [document.uri, activeOpt.opportunities[0].id],
        tooltip: `GreenCode AI: Optimizing this file can save an estimated ${totalJoules.toFixed(2)} Joules and avoid ${totalCarbon.toFixed(5)} g CO₂e emissions. Click to review diff.`,
      })
    );

    for (const opp of activeOpt.opportunities) {
      const line = Math.max(0, Math.min(opp.line_start - 1, document.lineCount - 1));
      const range = new vscode.Range(line, 0, line, 0);

      const confPercent = Math.round(opp.confidence * 100);

      // Lens 1: Info title
      lenses.push(
        new vscode.CodeLens(range, {
          title: `GreenCode: ${opp.category} (${confPercent}% conf)`,
          command: COMMANDS.VIEW_DIFF,
          arguments: [document.uri, opp.id],
          tooltip: opp.reason,
        })
      );

      // Lens 2: Direct Accept
      lenses.push(
        new vscode.CodeLens(range, {
          title: `Accept Optimization`,
          command: COMMANDS.ACCEPT_PATCH,
          arguments: [document.uri, opp.id],
          tooltip: 'Apply this optimization directly and highlight in green',
        })
      );

      // Lens 3: Action - Review Diff
      lenses.push(
        new vscode.CodeLens(range, {
          title: `Review Diff`,
          command: COMMANDS.VIEW_DIFF,
          arguments: [document.uri, opp.id],
          tooltip: 'Open side-by-side diff to inspect the changes',
        })
      );

      // Lens 4: Action - Reject
      lenses.push(
        new vscode.CodeLens(range, {
          title: `Reject`,
          command: COMMANDS.REJECT_PATCH,
          arguments: [document.uri, opp.id],
          tooltip: 'Reject candidate patch and record feedback',
        })
      );

    }

    return lenses;
  }
}
