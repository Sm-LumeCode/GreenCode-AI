import * as vscode from 'vscode';
import { CONTEXT_KEYS } from '../constants';
import { OptimizationOpportunity } from '../contracts/types';

export interface ActiveFileOptimization {
  documentUri: vscode.Uri;
  opportunities: OptimizationOpportunity[];
  selectedOpportunityId?: string;
  analyzedAt: Date;
}

export class StorageService {
  private activeOptimizations: Map<string, ActiveFileOptimization> = new Map();

  /**
   * Stores opportunities for a given document URI
   */
  public setOptimizations(
    uri: vscode.Uri,
    opportunities: OptimizationOpportunity[]
  ): void {
    const key = uri.toString();
    this.activeOptimizations.set(key, {
      documentUri: uri,
      opportunities,
      selectedOpportunityId: opportunities[0]?.id,
      analyzedAt: new Date(),
    });
    this.updateContext();
  }

  /**
   * Retrieves active optimizations for a document
   */
  public getOptimizations(uri: vscode.Uri): ActiveFileOptimization | undefined {
    return this.activeOptimizations.get(uri.toString());
  }

  /**
   * Selects an opportunity for viewing/actions
   */
  public setSelectedOpportunity(uri: vscode.Uri, oppId: string): void {
    const opt = this.activeOptimizations.get(uri.toString());
    if (opt) {
      opt.selectedOpportunityId = oppId;
    }
  }

  /**
   * Removes an opportunity after accept/reject
   */
  public removeOpportunity(uri: vscode.Uri, oppId: string): void {
    const opt = this.activeOptimizations.get(uri.toString());
    if (!opt) {
      return;
    }
    opt.opportunities = opt.opportunities.filter((o) => o.id !== oppId);
    if (opt.selectedOpportunityId === oppId) {
      opt.selectedOpportunityId = opt.opportunities[0]?.id;
    }
    if (opt.opportunities.length === 0) {
      this.activeOptimizations.delete(uri.toString());
    }
    this.updateContext();
  }

  /**
   * Clears optimizations for a document
   */
  public clearOptimizations(uri: vscode.Uri): void {
    this.activeOptimizations.delete(uri.toString());
    this.updateContext();
  }

  /**
   * Clears all stored optimizations
   */
  public clearAll(): void {
    this.activeOptimizations.clear();
    this.updateContext();
  }

  /**
   * Returns true if any active optimizations are stored
   */
  public hasAnyOptimizations(): boolean {
    return this.activeOptimizations.size > 0;
  }

  private updateContext(): void {
    const hasActive = Array.from(this.activeOptimizations.values()).some(
      (opt) => opt.opportunities.length > 0
    );
    vscode.commands.executeCommand(
      'setContext',
      CONTEXT_KEYS.HAS_ACTIVE_OPTIMIZATION,
      hasActive
    );
  }
}
