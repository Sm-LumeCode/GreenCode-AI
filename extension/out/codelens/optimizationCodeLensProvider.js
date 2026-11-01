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
exports.OptimizationCodeLensProvider = void 0;
const vscode = __importStar(require("vscode"));
const constants_1 = require("../constants");
class OptimizationCodeLensProvider {
    storageService;
    _onDidChangeCodeLenses = new vscode.EventEmitter();
    onDidChangeCodeLenses = this._onDidChangeCodeLenses.event;
    constructor(storageService) {
        this.storageService = storageService;
    }
    refresh() {
        this._onDidChangeCodeLenses.fire();
    }
    provideCodeLenses(document, _token) {
        const config = vscode.workspace.getConfiguration();
        const enabled = config.get(constants_1.CONFIG_KEYS.ENABLE_CODELENS, true);
        if (!enabled) {
            return [];
        }
        const activeOpt = this.storageService.getOptimizations(document.uri);
        if (!activeOpt || activeOpt.opportunities.length === 0) {
            return [];
        }
        const lenses = [];
        // Calculate total estimated energy and carbon savings for this file
        const totalJoules = activeOpt.opportunities.reduce((acc, o) => acc + (o.energy?.energy_joules || 3.42), 0);
        const totalCarbon = activeOpt.opportunities.reduce((acc, o) => acc + (o.carbon?.carbon_g_co2 || 0.000355), 0);
        // Top-of-file Lens: Prominent Potential Energy Savings indicator at line 1
        const topRange = new vscode.Range(0, 0, 0, 0);
        lenses.push(new vscode.CodeLens(topRange, {
            title: `⚡ Potential Energy Savings: ~${totalJoules.toFixed(2)} Joules | ~${totalCarbon.toFixed(5)} g CO₂e (Click to Optimize)`,
            command: constants_1.COMMANDS.VIEW_DIFF,
            arguments: [document.uri, activeOpt.opportunities[0].id],
            tooltip: `GreenCode AI: Optimizing this file can save an estimated ${totalJoules.toFixed(2)} Joules and avoid ${totalCarbon.toFixed(5)} g CO₂e emissions. Click to review diff.`,
        }));
        for (const opp of activeOpt.opportunities) {
            const line = Math.max(0, Math.min(opp.line_start - 1, document.lineCount - 1));
            const range = new vscode.Range(line, 0, line, 0);
            const confPercent = Math.round(opp.confidence * 100);
            // Lens 1: Info title
            lenses.push(new vscode.CodeLens(range, {
                title: `GreenCode: ${opp.category} (${confPercent}% conf)`,
                command: constants_1.COMMANDS.VIEW_DIFF,
                arguments: [document.uri, opp.id],
                tooltip: opp.reason,
            }));
            // Lens 2: Direct Accept
            lenses.push(new vscode.CodeLens(range, {
                title: `Accept Optimization`,
                command: constants_1.COMMANDS.ACCEPT_PATCH,
                arguments: [document.uri, opp.id],
                tooltip: 'Apply this optimization directly and highlight in green',
            }));
            // Lens 3: Action - Review Diff
            lenses.push(new vscode.CodeLens(range, {
                title: `Review Diff`,
                command: constants_1.COMMANDS.VIEW_DIFF,
                arguments: [document.uri, opp.id],
                tooltip: 'Open side-by-side diff to inspect the changes',
            }));
            // Lens 4: Action - Reject
            lenses.push(new vscode.CodeLens(range, {
                title: `Reject`,
                command: constants_1.COMMANDS.REJECT_PATCH,
                arguments: [document.uri, opp.id],
                tooltip: 'Reject candidate patch and record feedback',
            }));
        }
        return lenses;
    }
}
exports.OptimizationCodeLensProvider = OptimizationCodeLensProvider;
//# sourceMappingURL=optimizationCodeLensProvider.js.map