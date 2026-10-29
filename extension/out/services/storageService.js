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
exports.StorageService = void 0;
const vscode = __importStar(require("vscode"));
const constants_1 = require("../constants");
class StorageService {
    activeOptimizations = new Map();
    /**
     * Stores opportunities for a given document URI
     */
    setOptimizations(uri, opportunities) {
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
    getOptimizations(uri) {
        return this.activeOptimizations.get(uri.toString());
    }
    /**
     * Selects an opportunity for viewing/actions
     */
    setSelectedOpportunity(uri, oppId) {
        const opt = this.activeOptimizations.get(uri.toString());
        if (opt) {
            opt.selectedOpportunityId = oppId;
        }
    }
    /**
     * Removes an opportunity after accept/reject
     */
    removeOpportunity(uri, oppId) {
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
    clearOptimizations(uri) {
        this.activeOptimizations.delete(uri.toString());
        this.updateContext();
    }
    /**
     * Clears all stored optimizations
     */
    clearAll() {
        this.activeOptimizations.clear();
        this.updateContext();
    }
    /**
     * Returns true if any active optimizations are stored
     */
    hasAnyOptimizations() {
        return this.activeOptimizations.size > 0;
    }
    updateContext() {
        const hasActive = Array.from(this.activeOptimizations.values()).some((opt) => opt.opportunities.length > 0);
        vscode.commands.executeCommand('setContext', constants_1.CONTEXT_KEYS.HAS_ACTIVE_OPTIMIZATION, hasActive);
    }
}
exports.StorageService = StorageService;
//# sourceMappingURL=storageService.js.map