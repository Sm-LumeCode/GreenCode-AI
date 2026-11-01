import * as vscode from 'vscode';
import { COMMANDS } from '../constants';

/**
 * GreenCode AI Code Action Provider
 *
 * Provides Quick Fix actions (Ctrl + .) when the cursor is on a GreenCode
 * diagnostic warning. This gives a persistent, per-finding Accept/Reject/Diff
 * experience that doesn't disappear like notification toasts.
 */
export class GreenCodeCodeActionProvider implements vscode.CodeActionProvider {
  public static readonly providedCodeActionKinds = [
    vscode.CodeActionKind.QuickFix,
  ];

  public provideCodeActions(
    document: vscode.TextDocument,
    _range: vscode.Range | vscode.Selection,
    context: vscode.CodeActionContext,
    _token: vscode.CancellationToken
  ): vscode.CodeAction[] {
    const actions: vscode.CodeAction[] = [];

    for (const diagnostic of context.diagnostics) {
      if (diagnostic.source !== 'GreenCode AI') {
        continue;
      }

      const oppId = diagnostic.code as string;
      if (!oppId) {
        continue;
      }

      // Quick Fix 1: Accept this optimization (preferred action, shown first)
      const acceptAction = new vscode.CodeAction(
        'GreenCode: Accept this optimization',
        vscode.CodeActionKind.QuickFix
      );
      acceptAction.command = {
        command: COMMANDS.ACCEPT_PATCH,
        title: 'Accept Optimization',
        arguments: [document.uri, oppId],
      };
      acceptAction.diagnostics = [diagnostic];
      acceptAction.isPreferred = true;

      // Quick Fix 2: View side-by-side diff
      const diffAction = new vscode.CodeAction(
        'GreenCode: View optimization diff',
        vscode.CodeActionKind.QuickFix
      );
      diffAction.command = {
        command: COMMANDS.VIEW_DIFF,
        title: 'View Diff',
        arguments: [document.uri, oppId],
      };
      diffAction.diagnostics = [diagnostic];

      // Quick Fix 3: Reject this optimization
      const rejectAction = new vscode.CodeAction(
        'GreenCode: Reject this optimization',
        vscode.CodeActionKind.QuickFix
      );
      rejectAction.command = {
        command: COMMANDS.REJECT_PATCH,
        title: 'Reject Optimization',
        arguments: [document.uri, oppId],
      };
      rejectAction.diagnostics = [diagnostic];

      actions.push(acceptAction, diffAction, rejectAction);
    }

    return actions;
  }
}
