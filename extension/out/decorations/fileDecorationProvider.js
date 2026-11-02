"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.GreenCodeFileDecorationProvider = void 0;
const vscode = __importStar(require("vscode"));
const path = __importStar(require("path"));
class GreenCodeFileDecorationProvider {
    _onDidChangeFileDecorations = new vscode.EventEmitter();
    onDidChangeFileDecorations = this._onDidChangeFileDecorations.event;
    // Normalized lower-case fsPath -> DecorationData
    decorations = new Map();
    provideFileDecoration(uri, _token) {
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
    setScanResults(files, rootDir) {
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
            }
            else if (result.detected_findings?.length) {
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
                    if (nextParent === parentDir)
                        break;
                    parentDir = nextParent;
                }
            }
            else {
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
    updateFile(uri, remainingOpportunities) {
        const key = uri.fsPath.toLowerCase();
        if (remainingOpportunities <= 0) {
            this.decorations.delete(key);
        }
        else {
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
    clearAll() {
        this.decorations.clear();
        this._onDidChangeFileDecorations.fire(undefined);
    }
    dispose() {
        this.decorations.clear();
        this._onDidChangeFileDecorations.dispose();
    }
}
exports.GreenCodeFileDecorationProvider = GreenCodeFileDecorationProvider;
//# sourceMappingURL=fileDecorationProvider.js.map