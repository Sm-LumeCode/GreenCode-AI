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
    /**
     * Resolves the custom backend path if configured
     */
    getBackendPath() {
        const config = vscode.workspace.getConfiguration();
        const customPath = config.get(constants_1.CONFIG_KEYS.BACKEND_PATH);
        if (customPath && customPath.trim().length > 0) {
            return customPath.trim();
        }
        // Check environment variable
        if (process.env.GREENCODE_PATH && fs.existsSync(process.env.GREENCODE_PATH)) {
            return process.env.GREENCODE_PATH;
        }
        // Check if the backend is adjacent to extension folder (bundled/monorepo layout)
        const extParent = path.resolve(this.extensionPath, '..');
        if (fs.existsSync(path.join(extParent, 'services', 'analysis', 'cli.py')) ||
            fs.existsSync(path.join(extParent, 'greencode', 'core', 'interfaces.py'))) {
            return extParent;
        }
        const extSubParent = path.resolve(this.extensionPath, '..', 'GreenCode-AI');
        if (fs.existsSync(path.join(extSubParent, 'services', 'analysis', 'cli.py')) ||
            fs.existsSync(path.join(extSubParent, 'greencode', 'core', 'interfaces.py'))) {
            return extSubParent;
        }
        // Known local development repository path
        const localFallback = 'c:/Users/LENOVO -4HIN/OneDrive/Desktop/aiml/GreenCode-AI';
        if (fs.existsSync(path.join(localFallback, 'services', 'analysis', 'cli.py')) ||
            fs.existsSync(path.join(localFallback, 'greencode', 'core', 'interfaces.py'))) {
            return localFallback;
        }
        // Default to workspace root if available
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (workspaceFolders && workspaceFolders.length > 0) {
            return workspaceFolders[0].uri.fsPath;
        }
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
    async executeBridge(args, stdinContent) {
        const pythonExe = this.getPythonExecutable();
        const bridgeScript = this.getBridgeScriptPath();
        const backendPath = this.getBackendPath();
        const fullArgs = [bridgeScript];
        if (backendPath) {
            fullArgs.push('--backend-path', backendPath);
        }
        fullArgs.push(...args);
        this.outputChannel.appendLine(`[${new Date().toLocaleTimeString()}] Executing: ${pythonExe} ${fullArgs.join(' ')}`);
        return new Promise((resolve, reject) => {
            let stdoutData = '';
            let stderrData = '';
            const child = (0, child_process_1.spawn)(pythonExe, fullArgs, {
                cwd: path.dirname(bridgeScript),
                env: {
                    ...process.env,
                    PYTHONIOENCODING: 'utf-8',
                },
            });
            if (child.stdin) {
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
                reject(new Error(`Failed to start Python process (${pythonExe}). Ensure Python is installed and added to PATH, or configure 'greencode.pythonPath'. Error: ${err.message}`));
            });
            child.on('close', (code) => {
                this.outputChannel.appendLine(`[Process Exit] Code: ${code}`);
                const trimmedOutput = stdoutData.trim();
                if (!trimmedOutput) {
                    if (code !== 0) {
                        reject(new Error(`Python bridge exited with code ${code}. Stderr: ${stderrData || 'None'}`));
                    }
                    else {
                        reject(new Error('Python bridge returned empty response.'));
                    }
                    return;
                }
                try {
                    const parsed = JSON.parse(trimmedOutput);
                    resolve(parsed);
                }
                catch (e) {
                    this.outputChannel.appendLine(`[JSON Parse Error] Raw output:\n${trimmedOutput}`);
                    reject(new Error(`Failed to parse JSON response from Python bridge: ${e.message}`));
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
        return this.executeBridge(args);
    }
    /**
     * Analyzes a single file by passing its path and optional current text content
     */
    async analyzeFile(filePath, codeContent) {
        const args = ['analyze', '--file', filePath];
        if (codeContent !== undefined) {
            args.push('--stdin');
        }
        return this.executeBridge(args, codeContent);
    }
    /**
     * Records developer accept/reject action into the learning loop experiment database
     */
    async recordFeedback(filePath, decision, opportunity) {
        try {
            const args = [
                'record-feedback',
                '--file',
                filePath,
                '--decision',
                decision,
                '--category',
                opportunity.category,
                '--confidence',
                opportunity.confidence.toString(),
                '--explanation',
                opportunity.patch.explanation,
                '--line-start',
                opportunity.line_start.toString(),
                '--line-end',
                opportunity.line_end.toString(),
            ];
            await this.executeBridge(args);
            return true;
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