# GreenCode AI — VS Code Extension

> **AI/ML-Driven Sustainable Code Optimization & Energy Reduction Extension for VS Code**

GreenCode AI detects computational bottlenecks, invariant repeated computations, and algorithmic inefficiencies directly inside your editor. It presents defensible energy insights, side-by-side optimization diffs, and an interactive Accept/Reject workflow that feeds back into the ML retraining loop.

---

## Features

- 🌿 **GreenCode: Analyze Current File**: Run real AST feature extraction and supervised ML opportunity detection on the active editor buffer.
- ⚡ **Interactive CodeLens**: Displays inline notifications directly above functions with detected bottlenecks (`REPEATED_COMPUTATION`, `INEFFICIENT_LOOP`, etc.).
- 🔍 **In-Editor Diagnostics**: Highlights inefficient lines and displays detailed reasoning and confidence percentages in the editor and Problems tab.
- 📊 **Side-by-Side Green Diff**: Inspect the candidate patch against original code using VS Code's native diff viewer (`greencode-diff:` scheme).
- 🔄 **Accept / Reject Workflow**: Apply verified patches directly to disk with a single click and log the decision into the SQLite experiment database (`greencode_experiments.db`) for continuous model retraining.
- 🛡️ **Zero Python Code Modifications**: Communicates with the existing `greencode` Python backend via a non-invasive bridge without modifying any backend modules.

---

## Prerequisites

1. **Node.js**: v18.0.0 or higher (`node -v`)
2. **npm**: v9.0.0 or higher (`npm -v`)
3. **Python**: Python 3.10+ with GreenCode dependencies installed:
   ```bash
   pip install -r requirements.txt
   ```
   *(Requires `scikit-learn`, `psutil`, `numpy`)*

---

## Folder Structure

```text
extension/
├── .vscode/
│   ├── launch.json          # F5 Extension Development Host launch config
│   └── tasks.json           # TypeScript build and watch tasks
├── docs/
│   └── CONTRACTS.md         # Documented JSON contracts & schemas
├── python/
│   └── bridge.py            # Non-invasive Python bridge executing greencode
├── src/
│   ├── constants.ts         # Command IDs, URI schemes, and config keys
│   ├── extension.ts         # Main extension entrypoint & lifecycle
│   ├── codelens/
│   │   └── optimizationCodeLensProvider.ts  # Inline CodeLens provider
│   ├── commands/
│   │   └── analyzeFile.ts   # "GreenCode: Analyze Current File" handler
│   ├── contracts/
│   │   └── types.ts         # TypeScript interfaces matching Python dataclasses
│   ├── diagnostics/
│   │   └── diagnosticsManager.ts # VS Code DiagnosticCollection manager
│   ├── diff/
│   │   └── diffManager.ts   # Native side-by-side diff & Accept/Reject actions
│   └── services/
│       ├── pythonService.ts # Process executor & environment resolution
│       └── storageService.ts# Active file optimization state store
├── package.json             # Extension manifest & contributions
├── tsconfig.json            # TypeScript configuration
└── README.md
```

---

## Build Instructions

### 1. Install Dependencies
Open a terminal in the `extension/` directory (or workspace root) and run:
```bash
cd extension
npm install
```

### 2. Compile TypeScript
To compile the TypeScript source into `out/`:
```bash
npm run compile
```

To run continuous compilation during development:
```bash
npm run watch
```

---

## Debugging Instructions (F5)

1. Open the project folder in **Visual Studio Code**.
2. Press **`F5`** (or go to **Run and Debug** -> select **"Run GreenCode Extension"** or **"Launch GreenCode Extension (F5)"**).
3. A new **Extension Development Host** window will open with the GreenCode AI extension loaded.

---

## Verification & Test Instructions

### Test 1: Verify Command in Command Palette
1. In the Extension Development Host window, open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`).
2. Type **`GreenCode: Analyze Current File`**.
3. Verify that the command appears in the list.

### Test 2: Test Non-Python File Behavior
1. In the Extension Development Host window, open any non-Python file (e.g. `README.md` or a `.json` file).
2. Run **`GreenCode: Analyze Current File`** from the Command Palette.
3. **Expected Result**: An informational message is displayed:
   > *"GreenCode AI currently supports Python files (.py). Active file 'README.md' is not a supported Python file."*

### Test 3: Test Python File Analysis (Real ML & Optimization)
1. In the Extension Development Host window, open:
   `examples/python_sample/calculator.py`
2. Run **`GreenCode: Analyze Current File`** from the Command Palette (or right-click editor -> **"GreenCode: Analyze Current File"**).
3. **Expected Result**:
   - A notification appears:
     > *"🌿 GreenCode AI detected 1 optimization opportunity in calculator.py [REPEATED_COMPUTATION - 10% confidence]."*
     with buttons: **[Review Diff]** and **[Dismiss]**.
   - An interactive CodeLens appears above `def compute_totals(items):`:
     > `🌿 GreenCode: REPEATED_COMPUTATION (10% conf)`  
     > `⚡ Review Green Optimization Diff`
   - A diagnostic warning appears in the **Problems** tab and as an editor squiggle on `compute_totals`.

### Test 4: Test Side-by-Side Diff & Accept/Reject
1. Click **"Review Diff"** on the notification or click the CodeLens **"Review Green Optimization Diff"**.
2. **Expected Result**:
   - A side-by-side diff opens: `calculator.py ↔ GreenCode AI Optimization (REPEATED_COMPUTATION)`.
   - The right pane displays the candidate code hoisting `len()`.
   - A prompt offers: **[Accept Optimization]** or **[Reject Optimization]**.
3. Click **"Accept Optimization"**:
   - The candidate patch is applied to the active file.
   - The decision is logged to `greencode_experiments.db`.
   - Diagnostics and CodeLenses update automatically.

---

## Extension Settings

You can customize GreenCode AI behavior under **Settings** (`Ctrl+,`) -> **Extensions** -> **GreenCode AI**:

| Setting | Default | Description |
|---------|---------|-------------|
| `greencode.pythonPath` | `"python"` | Path to the Python executable. |
| `greencode.enableDiagnostics` | `true` | Show inline warnings for energy bottlenecks. |
| `greencode.enableCodeLens` | `true` | Display CodeLens actions above bottleneck functions. |
| `greencode.backendPath` | `""` | Optional explicit path to the GreenCode Python repository root. |

---

## Technical Specifications & Contracts

See [`docs/CONTRACTS.md`](file:///c:/Users/LENOVO%20-4HIN/OneDrive/Desktop/aiml/GreenCode-AI/extension/docs/CONTRACTS.md) for detailed JSON schemas, payload structures, and future Language Server Protocol (LSP) roadmap.
