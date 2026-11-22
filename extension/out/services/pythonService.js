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
exports.PythonService = void 0;
const vscode = __importStar(require("vscode"));
const path = __importStar(require("path"));
const fs = __importStar(require("fs"));
const child_process_1 = require("child_process");
const constants_1 = require("../constants");
class PythonService {
    outputChannel;
    extensionPath;
    constructor(extensionContext) {
        this.extensionPath = extensionContext.extensionPath;
        this.outputChannel = vscode.window.createOutputChannel(constants_1.OUTPUT_CHANNEL_NAME);
    }
    getOutputChannel() {
        return this.outputChannel;
    }
    /**
     * Resolves the Python executable to use
     */
    getPythonExecutable() {
        const config = vscode.workspace.getConfiguration();
        const configuredPath = config.get(constants_1.CONFIG_KEYS.PYTHON_PATH);
        if (configuredPath && configuredPath.trim().length > 0) {
            return configuredPath.trim();
        }
        return 'python';
    }
    /** Only explicit user/workspace values override the repository .env. */
    getGenerationOverrides() {
        const config = vscode.workspace.getConfiguration();
        const explicitValue = (key) => {
            const inspected = config.inspect(key);
            const value = inspected?.workspaceFolderValue ?? inspected?.workspaceValue ?? inspected?.globalValue;
            return typeof value === 'string' && value.trim() ? value.trim() : undefined;
        };
        return {
            mode: explicitValue(constants_1.CONFIG_KEYS.MODE),
            provider: explicitValue(constants_1.CONFIG_KEYS.PROVIDER),
        };
    }
    /**
     * Resolves the custom backend path if configured
     */
    /**
     * Resolves the custom backend path if configured or searches dynamically
     */
    getBackendPath(hintFile) {
        const config = vscode.workspace.getConfiguration();
        const customPath = config.get(constants_1.CONFIG_KEYS.BACKEND_PATH);
        if (customPath && customPath.trim().length > 0 && fs.existsSync(customPath.trim())) {
            return customPath.trim();
        }
        // Check environment variable
        if (process.env.GREENCODE_PATH && fs.existsSync(process.env.GREENCODE_PATH)) {
            return process.env.GREENCODE_PATH;
        }
        const checkCandidate = (dir) => {
            if (!dir || !fs.existsSync(dir))
                return null;
            if (fs.existsSync(path.join(dir, 'services', 'analysis', 'cli.py')) ||
                fs.existsSync(path.join(dir, 'services', 'analysis', '__init__.py'))) {
                return dir;
            }
            const sub = path.join(dir, 'GreenCode-AI');
            if (fs.existsSync(path.join(sub, 'services', 'analysis', 'cli.py')) ||
                fs.existsSync(path.join(sub, 'services', 'analysis', '__init__.py'))) {
                return sub;
            }
            return null;
        };
        // 1. Walk up from hintFile or active editor document
        const activeFile = hintFile || vscode.window.activeTextEditor?.document.fileName;
        if (activeFile && fs.existsSync(activeFile)) {
            let cur = fs.statSync(activeFile).isDirectory() ? activeFile : path.dirname(activeFile);
            for (let i = 0; i < 7; i++) {
                const found = checkCandidate(cur);
                if (found)
                    return found;
                const parent = path.dirname(cur);
                if (parent === cur)
                    break;
                cur = parent;
            }
        }
        // 2. Check workspace folders and parent directories
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (workspaceFolders) {
            for (const folder of workspaceFolders) {
                const found = checkCandidate(folder.uri.fsPath);
                if (found)
                    return found;
                let cur = folder.uri.fsPath;
                for (let i = 0; i < 5; i++) {
                    const upFound = checkCandidate(cur);
                    if (upFound)
                        return upFound;
                    const parent = path.dirname(cur);
                    if (parent === cur)
                        break;
                    cur = parent;
                }
            }
        }
        // 3. Check relative to extension folder
        const extParent = path.resolve(this.extensionPath, '..');
        const extFound = checkCandidate(extParent);
        if (extFound)
            return extFound;
        return '';
    }
    /**
     * Finds the python/bridge.py script path
     */
    getBridgeScriptPath() {
        // Check inside extension folder
        const directPath = path.join(this.extensionPath, 'python', 'bridge.py');
        if (fs.existsSync(directPath)) {
            return directPath;
        }
        // Check in workspace root if running from repo root
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (workspaceFolders) {
            for (const folder of workspaceFolders) {
                const candidate = path.join(folder.uri.fsPath, 'extension', 'python', 'bridge.py');
                if (fs.existsSync(candidate)) {
                    return candidate;
                }
            }
        }
        return directPath;
    }
    /**
     * Executes a command via the Python bridge script
     */
    async executeBridge(args, stdinContent, hintFile) {
        const pythonExe = this.getPythonExecutable();
        const bridgeScript = this.getBridgeScriptPath();
        const backendPath = this.getBackendPath(hintFile);
        const fullArgs = [bridgeScript];
        if (backendPath) {
            fullArgs.push('--backend-path', backendPath);
        }
        fullArgs.push(...args);
        this.outputChannel.appendLine(`[Bridge] launching python=${pythonExe} script=${bridgeScript} backend=${backendPath || 'not-found'} command=${args[0]}`);
        const overrides = this.getGenerationOverrides();
        this.outputChannel.appendLine(`[Bridge] explicit IDE overrides mode=${overrides.mode || 'none'} provider=${overrides.provider || 'none'}; precedence=IDE override > inherited environment > repository .env; subprocess (not HTTP backend)`);
        if (backendPath) {
            this.outputChannel.appendLine(`[Bridge] repository env file=${path.join(backendPath, 'services', 'ai-ml', '.env')} (Python Settings loads this absolute path)`);
        }
        const childEnvironment = {
            ...process.env,
            PYTHONIOENCODING: 'utf-8',
        };
        if (overrides.mode)
            childEnvironment.GREENCODE_MODE = overrides.mode;
        if (overrides.provider)
            childEnvironment.LLM_PROVIDER = overrides.provider;
        const configuredTimeout = vscode.workspace.getConfiguration().get('greencode.processTimeoutMs', 120000);
        const timeoutMs = Math.min(600000, Math.max(1000, Number.isFinite(configuredTimeout) ? configuredTimeout : 120000));
        return new Promise((resolve, reject) => {
            let stdoutData = '';
            let stderrData = '';
            let settled = false;
            const settleError = (error) => {
                if (settled)
                    return;
                settled = true;
                clearTimeout(timeoutHandle);
                reject(error);
            };
            const child = (0, child_process_1.spawn)(pythonExe, fullArgs, {
                cwd: backendPath || path.dirname(bridgeScript),
                env: childEnvironment,
            });
            const timeoutHandle = setTimeout(() => {
                child.kill();
                this.outputChannel.appendLine(`[Process Timeout] Bridge command ${args[0]} exceeded ${timeoutMs} ms and was terminated.`);
                settleError(new Error(`Python bridge command '${args[0]}' timed out after ${timeoutMs} ms.`));
            }, timeoutMs);
            if (child.stdin) {
                child.stdin.on('error', (err) => {
                    this.outputChannel.appendLine(`[Stdin Error] ${err.message}`);
                    settleError(new Error(`Failed to send input to the Python bridge: ${err.message}`));
                });
                if (stdinContent) {
                    child.stdin.write(stdinContent);
                }
                child.stdin.end();
            }
            child.stdout.on('data', (data) => {
                stdoutData += data.toString('utf-8');
            });
            child.stderr.on('data', (data) => {
                stderrData += data.toString('utf-8');
                this.outputChannel.append(`[stderr] ${data.toString('utf-8')}`);
            });
            child.on('error', (err) => {
                this.outputChannel.appendLine(`[Process Error] ${err.message}`);
                settleError(new Error(`Failed to start Python process (${pythonExe}). Ensure Python is installed and added to PATH, or configure 'greencode.pythonPath'. Error: ${err.message}`));
            });
            child.on('close', (code) => {
                if (settled)
                    return;
                clearTimeout(timeoutHandle);
                this.outputChannel.appendLine(`[Process Exit] Code: ${code}`);
                const trimmedOutput = stdoutData.trim();
                if (!trimmedOutput) {
                    if (code !== 0) {
                        settleError(new Error(`Python bridge exited with code ${code}. Stderr: ${stderrData || 'None'}`));
                    }
                    else {
                        settleError(new Error('Python bridge returned empty response.'));
                    }
                    return;
                }
                try {
                    const parsed = JSON.parse(trimmedOutput);
                    if (args[0] === 'analyze') {
                        const analysis = parsed;
                        const first = analysis.opportunities?.[0];
                        this.outputChannel.appendLine(`[Bridge] parsed response status=${analysis.status} opportunities=${analysis.opportunities?.length || 0} firstId=${first?.id || 'none'} provider=${first?.patch.provider || 'none'} mode=${first?.patch.provider_mode || 'none'} candidateChanged=${first ? first.patch.optimized_code !== first.patch.original_code : false}`);
                    }
                    settled = true;
                    resolve(parsed);
                }
                catch (e) {
                    this.outputChannel.appendLine(`[JSON Parse Error] Bridge response was not valid JSON (chars=${trimmedOutput.length}); body omitted for privacy.`);
                    settleError(new Error(`Failed to parse JSON response from Python bridge: ${e.message}`));
                }
            });
        });
    }
    /**
     * Verifies Python environment and dependencies
     */
    async checkEnvironment() {
        try {
            return await this.executeBridge(['check-env']);
        }
        catch (err) {
            return {
                status: 'error',
                message: err.message,
            };
        }
    }
    /**
     * Scans an entire directory or workspace for energy bottlenecks
     */
    async scanWorkspace(targetDir) {
        const args = ['scan-workspace', '--dir', targetDir];
        return this.executeBridge(args, undefined, targetDir);
    }
    /**
     * Analyzes a single file by passing its path and optional current text content
     */
    async analyzeFile(filePath, codeContent) {
        const args = ['analyze', '--file', filePath];
        if (codeContent !== undefined) {
            args.push('--stdin');
        }
        return this.executeBridge(args, codeContent, filePath);
    }
    /** Re-run the analysis service's static syntax/structure/safety gates at Accept time. */
    async verifyCandidate(filePath, originalSource, optimizedSnippet, startLine, endLine, candidateId, opportunityId) {
        return this.executeBridge(['verify-candidate', '--file', filePath, '--stdin'], JSON.stringify({ original_source: originalSource, optimized_snippet: optimizedSnippet,
            start_line: startLine, end_line: endLine, candidate_id: candidateId,
            opportunity_id: opportunityId }), filePath);
    }
    async benchmarkCandidates(filePath, originalSource, optimizedSource) {
        const config = vscode.workspace.getConfiguration();
        const payload = { original_source: originalSource, optimized_source: optimizedSource };
        const tdp = config.get('greencode.cpuTdpWatts') ?? 45.0;
        const idle = config.get('greencode.cpuIdleWatts', 5.0);
        const ram = config.get('greencode.memoryPowerWattsPerGb') ?? 0.3725;
        const grid = config.get('greencode.gridPreset') ?? 'US_EPA_EGRID_2022';
        if (typeof tdp === 'number' && tdp > 0)
            payload.cpu_tdp_watts = tdp;
        if (typeof idle === 'number' && idle >= 0)
            payload.cpu_idle_watts = idle;
        if (typeof ram === 'number' && ram >= 0)
            payload.memory_power_watts_per_gb = ram;
        if (typeof grid === 'string' && grid.trim())
            payload.grid_preset = grid.trim();
        return this.executeBridge(['benchmark-candidates', '--stdin'], JSON.stringify(payload), filePath);
    }
    /**
     * Records developer accept/reject action into the learning loop experiment database
     */
    async recordFeedback(filePath, decision, opportunity) {
        try {
            const args = [
                'record-feedback', '--decision', decision,
                '--candidate-id', opportunity.id,
                '--opportunity-id', opportunity.id,
                '--pattern', opportunity.patch.category,
                '--score', opportunity.confidence.toString(),
            ];
            const response = await this.executeBridge(args, undefined, filePath);
            this.outputChannel.appendLine(`[Feedback] decision=${decision} logged=${response.logged === true} message=${response.message || response.status}`);
            return response.logged === true;
        }
        catch (err) {
            this.outputChannel.appendLine(`[Feedback Warning] Could not record feedback: ${err.message}`);
            return false;
        }
    }
    dispose() {
        this.outputChannel.dispose();
    }
}
exports.PythonService = PythonService;
//# sourceMappingURL=pythonService.js.map