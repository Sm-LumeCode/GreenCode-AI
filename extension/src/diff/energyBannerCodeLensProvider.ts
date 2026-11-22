import * as vscode from 'vscode';
import { EnergyBenchmarkComparison } from '../contracts/types';
import { formatEnergyReviewBanners } from './energySummary';

interface EnergyReviewBanners {
  readonly sourceUri: vscode.Uri;
  readonly sourceFileUri: vscode.Uri;
  readonly candidateUri: vscode.Uri;
  readonly opportunityId: string;
  readonly original: string;
  readonly optimized: string;
}

/** Decoration type for the amber "Inefficiency" banner on the original (left) pane. */
const AMBER_DECORATION = vscode.window.createTextEditorDecorationType({
  isWholeLine: true,
  backgroundColor: 'rgba(210, 153, 34, 0.18)',
  borderColor: 'rgba(210, 153, 34, 0.5)',
  borderWidth: '0 0 1px 0',
  borderStyle: 'solid',
  before: {
    margin: '0 4px 0 0',
  },
  overviewRulerColor: 'rgba(210, 153, 34, 0.7)',
  overviewRulerLane: vscode.OverviewRulerLane.Full,
});

/** Decoration type for the green "Energy Saved" banner on the optimized (right) pane. */
const GREEN_DECORATION = vscode.window.createTextEditorDecorationType({
  isWholeLine: true,
  backgroundColor: 'rgba(63, 185, 80, 0.15)',
  borderColor: 'rgba(63, 185, 80, 0.4)',
  borderWidth: '0 0 1px 0',
  borderStyle: 'solid',
  before: {
    margin: '0 4px 0 0',
  },
  overviewRulerColor: 'rgba(63, 185, 80, 0.7)',
  overviewRulerLane: vscode.OverviewRulerLane.Full,
});

/** Decoration type for green line highlights on changed lines in the optimized pane. */
const GREEN_LINE_DECORATION = vscode.window.createTextEditorDecorationType({
  isWholeLine: true,
  backgroundColor: 'rgba(63, 185, 80, 0.12)',
  after: {
    contentText: ' ✔ GreenCode: Optimized',
    color: 'rgba(63, 185, 80, 0.85)',
    fontStyle: 'italic',
    margin: '0 0 0 12px',
  },
});

/** Adds a compact native CodeLens header to each document in a diff editor,
 *  PLUS full-width amber/green inline decorations on line 0 of each pane. */
export class EnergyBannerCodeLensProvider implements vscode.CodeLensProvider, vscode.Disposable {
  private readonly reviews = new Map<string, EnergyReviewBanners>();
  private readonly reviewByDocument = new Map<string, string>();
  private readonly reviewsBySourceFile = new Map<string, Set<string>>();
  private readonly reviewBySourceFileAndDocument = new Map<string, string>();
  private readonly changed = new vscode.EventEmitter<void>();
  public readonly onDidChangeCodeLenses = this.changed.event;

  private readonly editorChangeListener: vscode.Disposable;

  constructor() {
    // Re-apply decorations whenever the visible editors change (e.g. diff editor opens)
    this.editorChangeListener = vscode.window.onDidChangeVisibleTextEditors(() => {
      this._applyAllDecorations();
    });
  }

  public setReview(
    sourceUri: vscode.Uri,
    candidateUri: vscode.Uri,
    benchmark: EnergyBenchmarkComparison | undefined,
    failureReason: string,
    sourceFileUri: vscode.Uri,
    opportunityId: string
  ): void {
    const review: EnergyReviewBanners = {
      sourceUri, sourceFileUri, candidateUri, opportunityId,
      ...formatEnergyReviewBanners(benchmark, failureReason),
    };
    const key = candidateUri.toString();
    const sourceKey = sourceFileUri.toString();
    const sourceDocumentKey = `${sourceKey}::${sourceUri.toString()}`;
    const previousKey = this.reviewBySourceFileAndDocument.get(sourceDocumentKey);
    if (previousKey && previousKey !== key) {
      const previous = this.reviews.get(previousKey);
      if (previous) {
        this.reviews.delete(previousKey);
        this.reviewByDocument.delete(previous.candidateUri.toString());
        this.reviewsBySourceFile.get(sourceKey)?.delete(previousKey);
      }
    }
    this.reviews.set(key, review);
    this.reviewByDocument.set(candidateUri.toString(), key);
    this.reviewBySourceFileAndDocument.set(sourceDocumentKey, key);
    const keys = this.reviewsBySourceFile.get(sourceKey) ?? new Set<string>();
    keys.add(key);
    this.reviewsBySourceFile.set(sourceKey, keys);
    this.changed.fire();

    // Apply decorations immediately + schedule retries for diff editor timing
    this._scheduleDecorationApplication(review);
  }

  private _scheduleDecorationApplication(review: EnergyReviewBanners): void {
    this._applyDecorationsForReview(review);
    setTimeout(() => this._applyDecorationsForReview(review), 200);
    setTimeout(() => this._applyDecorationsForReview(review), 600);
    setTimeout(() => this._applyDecorationsForReview(review), 1500);
  }

  private _applyAllDecorations(): void {
    for (const review of this.reviews.values()) {
      this._applyDecorationsForReview(review);
    }
  }

  private _stripCodicons(text: string): string {
    // Replace VS Code codicon tokens like $(warning) with emoji for decoration text
    return text
      .replace(/\$\(warning\)/g, '⚠️')
      .replace(/\$\(pass-filled\)/g, '⚡')
      .replace(/\$\(check\)/g, '✔')
      .replace(/\$\([^)]+\)/g, '');
  }

  private _applyDecorationsForReview(review: EnergyReviewBanners): void {
    const sourceUriStr = review.sourceUri.toString();
    const candidateUriStr = review.candidateUri.toString();

    for (const editor of vscode.window.visibleTextEditors) {
      const editorUriStr = editor.document.uri.toString();

      if (editorUriStr === sourceUriStr) {
        // Left pane (original) — amber banner
        const bannerText = this._stripCodicons(review.original);
        const range = new vscode.Range(0, 0, 0, Number.MAX_SAFE_INTEGER);
        editor.setDecorations(AMBER_DECORATION, [{
          range,
          renderOptions: {
            before: {
              contentText: bannerText,
              color: 'rgba(210, 153, 34, 1)',
              fontWeight: 'bold',
              backgroundColor: 'rgba(210, 153, 34, 0.18)',
              border: '0 0 1px 0',
              margin: '0 8px 0 0',
            },
          },
        }]);
      } else if (editorUriStr === candidateUriStr) {
        // Right pane (optimized) — green banner
        const bannerText = this._stripCodicons(review.optimized);
        const range = new vscode.Range(0, 0, 0, Number.MAX_SAFE_INTEGER);
        editor.setDecorations(GREEN_DECORATION, [{
          range,
          renderOptions: {
            before: {
              contentText: bannerText,
              color: 'rgba(63, 185, 80, 1)',
              fontWeight: 'bold',
              backgroundColor: 'rgba(63, 185, 80, 0.15)',
              margin: '0 8px 0 0',
            },
          },
        }]);

        // Also apply green line highlights for changed lines
        this._applyChangedLineDecorations(editor, review);
      }
    }
  }

  private _applyChangedLineDecorations(
    editor: vscode.TextEditor,
    review: EnergyReviewBanners
  ): void {
    // Find the matching review data to get original vs optimized code for diff
    const reviewKey = this.reviewByDocument.get(editor.document.uri.toString());
    if (!reviewKey) return;

    const candidateCode = editor.document.getText();
    // We need the original code to compare - get it from the source document
    const sourceDoc = vscode.workspace.textDocuments.find(
      (d) => d.uri.toString() === review.sourceUri.toString()
    );
    if (!sourceDoc) return;

    const originalLines = sourceDoc.getText().split('\n');
    const candidateLines = candidateCode.split('\n');

    const changedRanges: vscode.DecorationOptions[] = [];
    for (let i = 0; i < candidateLines.length; i++) {
      if (i >= originalLines.length || candidateLines[i] !== originalLines[i]) {
        changedRanges.push({ range: new vscode.Range(i, 0, i, candidateLines[i].length) });
      }
    }

    if (changedRanges.length > 0) {
      editor.setDecorations(GREEN_LINE_DECORATION, changedRanges);
    }
  }

  public refreshVisibleEditors(): void {
    this._applyAllDecorations();
  }

  public provideCodeLenses(document: vscode.TextDocument): vscode.CodeLens[] {
    const uri = document.uri.toString();
    const reviewKey = this.reviewByDocument.get(uri)
      ?? [...this.reviews.entries()].find(([, review]) => review.sourceUri.toString() === uri)?.[0];
    const review = reviewKey ? this.reviews.get(reviewKey) : undefined;
    if (!review) return [];
    const title = uri === review.sourceUri.toString()
      ? review.original
      : uri === review.candidateUri.toString() ? review.optimized : undefined;
    if (!title) return [];
    return [new vscode.CodeLens(new vscode.Range(0, 0, 0, 0), {
      title,
      command: 'greencode.energyBannerDetails',
      arguments: [review.opportunityId],
    })];
  }

  public releaseDocument(uri: vscode.Uri): void {
    const key = this.reviewByDocument.get(uri.toString());
    if (!key) return;
    this.reviewByDocument.delete(uri.toString());
    const review = this.reviews.get(key);
    if (!review) return;
    if (uri.toString() === review.candidateUri.toString()) {
      // Clear decorations from editors showing this candidate
      for (const editor of vscode.window.visibleTextEditors) {
        const editorUri = editor.document.uri.toString();
        if (editorUri === review.sourceUri.toString()) {
          editor.setDecorations(AMBER_DECORATION, []);
        } else if (editorUri === review.candidateUri.toString()) {
          editor.setDecorations(GREEN_DECORATION, []);
          editor.setDecorations(GREEN_LINE_DECORATION, []);
        }
      }
      this.reviews.delete(key);
      const sourceKey = review.sourceFileUri.toString();
      this.reviewBySourceFileAndDocument.delete(`${sourceKey}::${review.sourceUri.toString()}`);
      const keys = this.reviewsBySourceFile.get(sourceKey);
      keys?.delete(key);
      if (keys?.size === 0) this.reviewsBySourceFile.delete(sourceKey);
    }
    this.changed.fire();
  }

  public clearSource(sourceUri: vscode.Uri): void {
    const sourceKey = sourceUri.toString();
    const keys = this.reviewsBySourceFile.get(sourceKey);
    if (!keys?.size) return;
    for (const key of keys) {
      const review = this.reviews.get(key);
      if (!review) continue;
      this.reviews.delete(key);
      this.reviewBySourceFileAndDocument.delete(`${sourceKey}::${review.sourceUri.toString()}`);
      this.reviewByDocument.delete(review.candidateUri.toString());
    }
    this.reviewsBySourceFile.delete(sourceKey);
    this.changed.fire();
  }

  public dispose(): void {
    this.reviews.clear();
    this.reviewByDocument.clear();
    this.reviewBySourceFileAndDocument.clear();
    this.reviewsBySourceFile.clear();
    this.editorChangeListener.dispose();
    this.changed.dispose();
    AMBER_DECORATION.dispose();
    GREEN_DECORATION.dispose();
    GREEN_LINE_DECORATION.dispose();
  }
}
