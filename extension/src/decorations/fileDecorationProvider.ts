import * as vscode from 'vscode';
import * as path from 'path';
import { FileScanResult } from '../contracts/types';

interface DecorationData {
  badge: string;
  tooltip: string;
  color: vscode.ThemeColor;
}

export class GreenCodeFileDecorationProvider
  implements vscode.FileDecorationProvider
{
  private _onDidChangeFileDecorations: vscode.EventEmitter<
    vscode.Uri | vscode.Uri[] | undefined
  > = new vscode.EventEmitter<vscode.Uri | vscode.Uri[] | undefined>();
  public readonly onDidChangeFileDecorations: vscode.Event<
    vscode.Uri | vscode.Uri[] | undefined
  > = this._onDidChangeFileDecorations.event;

  // Normalized lower-case fsPath -> DecorationData
  private decorations: Map<string, DecorationData> = new Map();

  public provideFileDecoration(
    uri: vscode.Uri,
    _token: vscode.CancellationToken
  ): vscode.FileDecoration | undefined {
    const key = uri.fsPath.toLowerCase();
    const data = this.decorations.get(key);

    if (!data) {
      return undefined;
    }

    return new vscode.FileDecoration(data.badge, data.tooltip, data.color);
  }

  /**
   * Applies scan results to the file explorer tree, decorating files and ancestor folders
   */
  public setScanResults(
    files: Record<string, FileScanResult>,
    rootDir: string
  ): void {
    this.decorations.clear();
    const rootNorm = path.resolve(rootDir).toLowerCase();

    for (const [filePath, result] of Object.entries(files)) {
      const fileKey = path.resolve(filePath).toLowerCase();

      if (result.opportunities_count > 0) {
        // Decorate the file with an energy bottleneck badge
        this.decorations.set(fileKey, {
          badge: '⚡',
          tooltip: `GreenCode AI: ${result.opportunities_count} computational bottleneck(s) detected`,
          color: new vscode.ThemeColor('charts.orange'),
        });

        // Mark all parent folders up to workspace root so they stand out in the tree
        let parentDir = path.dirname(path.resolve(filePath));
        while (parentDir.toLowerCase().startsWith(rootNorm) && parentDir.length >= rootNorm.length) {
          const parentKey = parentDir.toLowerCase();
          if (!this.decorations.has(parentKey)) {
            this.decorations.set(parentKey, {
              badge: '⚡',
              tooltip: 'GreenCode AI: Contains code with computational bottlenecks',
              color: new vscode.ThemeColor('charts.orange'),
            });
          }
          const nextParent = path.dirname(parentDir);
          if (nextParent === parentDir) {
            break;
          }
          parentDir = nextParent;
        }
      } else if (result.detected_findings?.length) {
        const count = result.detected_findings.length;
        this.decorations.set(fileKey, {
          badge: '!',
          tooltip: `GreenCode AI: ${count} finding(s) detected; candidate withheld or unsupported. See Problems and the GreenCode AI Output channel.`,
          color: new vscode.ThemeColor('charts.orange'),
        });
        let parentDir = path.dirname(path.resolve(filePath));
        while (parentDir.toLowerCase().startsWith(rootNorm) && parentDir.length >= rootNorm.length) {
          const parentKey = parentDir.toLowerCase();
          if (!this.decorations.has(parentKey)) {
            this.decorations.set(parentKey, {
              badge: '!',
              tooltip: 'GreenCode AI: Contains detected findings without a verified candidate.',
              color: new vscode.ThemeColor('charts.orange'),
            });
          }
          const nextParent = path.dirname(parentDir);
          if (nextParent === parentDir) break;
          parentDir = nextParent;
        }
      } else {
        // Clean, energy-efficient file (no badge needed)
        // No decoration is added for clean files; only bottleneck files get the ⚡ badge.
      }
    }

    // Refresh entire file explorer tree decorations
    this._onDidChangeFileDecorations.fire(undefined);
  }

  /**
   * Updates decoration for a single file (e.g. after patch accepted)
   */
  public updateFile(uri: vscode.Uri, remainingOpportunities: number): void {
    const key = uri.fsPath.toLowerCase();
    if (remainingOpportunities <= 0) {
      this.decorations.delete(key);
    } else {
      this.decorations.set(key, {
        badge: '⚡',
        tooltip: `GreenCode AI: ${remainingOpportunities} computational bottleneck(s) remaining`,
        color: new vscode.ThemeColor('charts.orange'),
      });
    }
    this._onDidChangeFileDecorations.fire(uri);
  }

  /**
   * Clears all file decorations
   */
  public clearAll(): void {
    this.decorations.clear();
    this._onDidChangeFileDecorations.fire(undefined);
  }

  public dispose(): void {
    this.decorations.clear();
    this._onDidChangeFileDecorations.dispose();
  }
}
