"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.formatEnergyReviewBanners = formatEnergyReviewBanners;
exports.renderDiffReviewHtml = renderDiffReviewHtml;
exports.classifyMeasurement = classifyMeasurement;
exports.formatEnergyHeadline = formatEnergyHeadline;
exports.formatEnergyTopBanner = formatEnergyTopBanner;
exports.formatEnergyComparisonDetails = formatEnergyComparisonDetails;
exports.renderEnergyWebviewHtml = renderEnergyWebviewHtml;
function formatBannerNumber(value, significantDigits = 4) {
    return Number(value.toPrecision(significantDigits)).toString();
}
/** Build the two review banner labels from canonical benchmark data only. */
function formatEnergyReviewBanners(comparison, _failureReason) {
    const energy = comparison?.energy_comparison;
    const validEnergy = energy?.is_valid_comparison === true
        && Number.isFinite(energy.original_energy?.joules)
        && Number.isFinite(energy.optimized_energy?.joules)
        && Number.isFinite(energy.energy_savings_joules);
    if (!validEnergy) {
        return {
            original: `$(warning) Inefficiency: Energy measurement unavailable`,
            optimized: `$(warning) Energy comparison unavailable`,
        };
    }
    const originalJ = energy.original_energy.joules;
    const optimizedJ = energy.optimized_energy.joules;
    const savedJ = energy.energy_savings_joules;
    const savedPercent = energy.energy_savings_percent;
    const classification = classifyMeasurement(comparison);
    const originalGrid = comparison?.original.carbon?.grid_intensity;
    const optimizedGrid = comparison?.optimized.carbon?.grid_intensity;
    const provenance = originalGrid?.provenance;
    const optimizedProvenance = optimizedGrid?.provenance;
    const carbon = comparison?.carbon_comparison;
    const hasCompleteProvenance = (candidate) => typeof candidate?.source === 'string' && candidate.source.trim().length > 0
        && typeof candidate.region === 'string' && candidate.region.trim().length > 0
        && typeof candidate.applicable_period === 'string' && candidate.applicable_period.trim().length > 0
        && (candidate.metric === 'CO2' || candidate.metric === 'CO2e');
    const carbonProvenanceValid = Boolean(provenance && optimizedProvenance
        && Number.isFinite(originalGrid?.intensity_g_per_kwh) && (originalGrid?.intensity_g_per_kwh ?? 0) > 0
        && Number.isFinite(optimizedGrid?.intensity_g_per_kwh) && (optimizedGrid?.intensity_g_per_kwh ?? 0) > 0
        && hasCompleteProvenance(provenance)
        && hasCompleteProvenance(optimizedProvenance)
        && optimizedProvenance.metric === provenance.metric
        && comparison?.original.carbon?.metric === provenance.metric
        && comparison.optimized.carbon?.metric === optimizedProvenance.metric);
    const carbonSaved = carbon?.is_valid_comparison === true
        && carbonProvenanceValid
        && Number.isFinite(carbon.carbon_savings_gco2e)
        ? carbon.carbon_savings_gco2e
        : undefined;
    const carbonText = carbonSaved === undefined
        ? ''
        : carbonSaved >= 0
            ? ` • ${carbonSaved.toFixed(5)} g ${provenance?.metric} saved`
            : ` • ${Math.abs(carbonSaved).toFixed(5)} g ${provenance?.metric} increase`;
    if (savedJ > 0) {
        const percentText = Number.isFinite(savedPercent) ? ` (${savedPercent.toFixed(1)}%)` : '';
        return {
            original: `$(warning) Inefficiency: +${formatBannerNumber(savedJ)} J excess energy | ${classification}`,
            optimized: `$(pass-filled) Energy Saved: ${formatBannerNumber(savedJ)} J${percentText}${carbonText} | ${classification}`,
        };
    }
    if (savedJ === 0) {
        return {
            original: `$(warning) Original Energy: ${formatBannerNumber(originalJ)} J | ${classification}`,
            optimized: `$(warning) ⚡ Energy unchanged: ${formatBannerNumber(optimizedJ)} J${carbonText} · ${classification}`,
        };
    }
    return {
        original: `$(warning) Original Energy: ${formatBannerNumber(originalJ)} J | ${classification}`,
        optimized: `$(warning) ⚡ Energy increased: ${formatBannerNumber(Math.abs(savedJ))} J${carbonText} · ${classification}`,
    };
}
function escapeHtml(value) {
    return value.replace(/[&<>"']/g, (character) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    })[character]);
}
function renderCodeLines(source, other) {
    const lines = source.split('\n');
    const otherLines = other.split('\n');
    return lines.map((line, index) => {
        const changed = line !== otherLines[index];
        return `<span class="line${changed ? ' changed' : ''}"><span class="number">${index + 1}</span>${escapeHtml(line) || ' '}</span>`;
    }).join('\n');
}
/** Side-by-side review fallback with banners rendered in supported Webview DOM. */
function renderDiffReviewHtml(originalSource, optimizedSource, comparison, failureReason, options) {
    const banners = formatEnergyReviewBanners(comparison, failureReason);
    const leftBanner = escapeHtml(banners.original)
        .replace('$(warning)', '⚠️').replace('$(pass-filled)', '✓');
    const rightBanner = escapeHtml(banners.optimized)
        .replace('$(warning)', '⚠️').replace('$(pass-filled)', '✓');
    const classification = classifyMeasurement(comparison);
    const leftTone = classification === 'Unavailable' ? 'unavailable' : 'warning';
    const rightTone = classification === 'Unavailable'
        ? 'unavailable'
        : comparison?.energy_comparison?.is_valid_comparison && (comparison.energy_comparison.energy_savings_joules ?? 0) >= 0
            ? 'success'
            : 'warning';
    const nonce = `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
    const previousButton = options.previous ? '<button data-action="previous">‹ Previous</button>' : '';
    const nextButton = options.next ? '<button data-action="next">Next ›</button>' : '';
    return `<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}';">
<style nonce="${nonce}">
  :root { color-scheme: light dark; }
  body { margin: 0; padding: 16px; color: var(--vscode-editor-foreground); background: var(--vscode-editor-background); font: 13px var(--vscode-font-family); }
  .toolbar { display: flex; align-items: center; gap: 8px; margin: 0 auto 12px; max-width: 1500px; }
  .toolbar .spacer { flex: 1; }
  button { color: var(--vscode-button-foreground); background: var(--vscode-button-background); border: 0; border-radius: 2px; padding: 6px 10px; cursor: pointer; }
  button:hover { background: var(--vscode-button-hoverBackground); }
  .columns { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 12px; max-width: 1500px; margin: 0 auto; }
  .pane { min-width: 0; border: 1px solid var(--vscode-panel-border); background: var(--vscode-editor-background); }
  .heading { padding: 8px 12px; font-weight: 600; background: var(--vscode-sideBarSectionHeader-background); border-bottom: 1px solid var(--vscode-panel-border); }
  .banner { box-sizing: border-box; min-height: 38px; padding: 9px 12px; font-weight: 600; overflow-wrap: anywhere; border-bottom: 1px solid var(--vscode-panel-border); }
  .banner.warning { color: var(--vscode-editorWarning-foreground, #9a6700); background: color-mix(in srgb, var(--vscode-editorWarning-foreground, #d29922) 13%, var(--vscode-editor-background)); }
  .banner.success { color: var(--vscode-testing-iconPassed, #3fb950); background: color-mix(in srgb, var(--vscode-testing-iconPassed, #3fb950) 13%, var(--vscode-editor-background)); }
  .banner.unavailable { color: var(--vscode-descriptionForeground); background: var(--vscode-textBlockQuote-background); }
  pre { margin: 0; padding: 10px 0; overflow: auto; font: 12px var(--vscode-editor-font-family, monospace); line-height: 1.55; tab-size: 4; }
  .line { display: block; min-height: 1.55em; white-space: pre; padding-right: 12px; }
  .number { display: inline-block; width: 4em; padding-right: 1em; text-align: right; user-select: none; color: var(--vscode-editorLineNumber-foreground); }
  .line.changed { background: color-mix(in srgb, var(--vscode-diffEditor-insertedTextBackground, #2ea043) 22%, transparent); }
  .left .line.changed { background: color-mix(in srgb, var(--vscode-diffEditor-removedTextBackground, #f85149) 22%, transparent); }
  @media (max-width: 800px) { .columns { grid-template-columns: minmax(0, 1fr); } }
</style></head><body>
<nav class="toolbar">${previousButton}<span class="spacer"></span><button data-action="details">Energy Details</button><button data-action="accept">Accept Optimization</button><button data-action="reject">Reject Optimization</button>${nextButton}<button data-action="dismiss">Dismiss</button></nav>
<main class="columns">
  <section class="pane left"><header class="heading">Original Code</header><div class="banner ${leftTone}">${leftBanner}</div><pre><code>${renderCodeLines(originalSource, optimizedSource)}</code></pre></section>
  <section class="pane right"><header class="heading">Optimized Code</header><div class="banner ${rightTone}">${rightBanner}</div><pre><code>${renderCodeLines(optimizedSource, originalSource)}</code></pre></section>
</main>
<script nonce="${nonce}">const vscode = acquireVsCodeApi(); document.querySelectorAll('[data-action]').forEach(button => button.addEventListener('click', () => vscode.postMessage({ action: button.dataset.action }))); const panes = [...document.querySelectorAll('pre')]; panes[0].addEventListener('scroll', () => { if (!panes[1].dataset.sync) { panes[1].dataset.sync = '1'; panes[1].scrollTop = panes[0].scrollTop; panes[1].dataset.sync = ''; } }); panes[1].addEventListener('scroll', () => { if (!panes[0].dataset.sync) { panes[0].dataset.sync = '1'; panes[0].scrollTop = panes[1].scrollTop; panes[0].dataset.sync = ''; } });</script>
</body></html>`;
}
/**
 * Classifies the provenance of the energy and performance comparison.
 * Strictly distinguishes empirical hardware measurement from model-based estimation.
 */
function classifyMeasurement(comparison) {
    if (!comparison)
        return 'Unavailable';
    const origStatus = comparison.original?.energy?.status;
    const optStatus = comparison.optimized?.energy?.status;
    const origMethod = comparison.original?.energy?.method;
    const optMethod = comparison.optimized?.energy?.method;
    if (origStatus === 'measured' && optStatus === 'measured' && origMethod === 'measured' && optMethod === 'measured') {
        return 'Measured';
    }
    if ((origStatus === 'estimated' || origMethod === 'model_based') &&
        (optStatus === 'estimated' || optMethod === 'model_based') &&
        comparison.energy_comparison?.is_valid_comparison) {
        return 'Estimated';
    }
    if (origStatus === 'predicted' || optStatus === 'predicted') {
        return 'Predicted';
    }
    return 'Unavailable';
}
/** Formats canonical energy values for title; invalid or missing results never imply savings. */
function formatEnergyHeadline(comparison, failureReason) {
    const energy = comparison?.energy_comparison;
    if (!energy?.is_valid_comparison ||
        typeof energy.original_energy?.joules !== 'number' ||
        typeof energy.optimized_energy?.joules !== 'number' ||
        typeof energy.energy_savings_joules !== 'number' ||
        typeof energy.energy_savings_percent !== 'number') {
        const reason = energy?.comparison_summary ||
            comparison?.original?.energy?.explanation ||
            comparison?.optimized?.energy?.explanation ||
            failureReason;
        return `Energy unavailable: ${reason}`;
    }
    return `${energy.original_energy.joules} J → ${energy.optimized_energy.joules} J; saved ${energy.energy_savings_joules} J (${energy.energy_savings_percent}%)`;
}
/**
 * Single-line summary suitable for editor decorations at line 0 of the diff viewer.
 */
function formatEnergyTopBanner(comparison, failureReason) {
    const classification = classifyMeasurement(comparison);
    const energy = comparison?.energy_comparison;
    if (!energy?.is_valid_comparison ||
        typeof energy.original_energy?.joules !== 'number' ||
        typeof energy.optimized_energy?.joules !== 'number') {
        const reason = energy?.comparison_summary ||
            comparison?.original?.energy?.explanation ||
            comparison?.optimized?.energy?.explanation ||
            failureReason;
        return `[${classification}] Energy unavailable: ${reason}`;
    }
    const origJ = energy.original_energy.joules;
    const optJ = energy.optimized_energy.joules;
    const savedJ = energy.energy_savings_joules ?? 0;
    const savedPct = energy.energy_savings_percent ?? 0;
    const origMs = comparison?.original.timing?.median_ms !== undefined ? `${comparison.original.timing.median_ms}ms` : 'n/a';
    const optMs = comparison?.optimized.timing?.median_ms !== undefined ? `${comparison.optimized.timing.median_ms}ms` : 'n/a';
    const origCpu = comparison?.original.resources?.cpu_percent !== undefined ? `${comparison.original.resources.cpu_percent}%` : 'n/a';
    const optCpu = comparison?.optimized.resources?.cpu_percent !== undefined ? `${comparison.optimized.resources.cpu_percent}%` : 'n/a';
    const origMem = comparison?.original.resources?.peak_memory_mb !== undefined ? `${comparison.original.resources.peak_memory_mb}MB` : 'n/a';
    const optMem = comparison?.optimized.resources?.peak_memory_mb !== undefined ? `${comparison.optimized.resources.peak_memory_mb}MB` : 'n/a';
    const timeImp = comparison?.time_improvement_percent !== undefined ? `${comparison.time_improvement_percent > 0 ? '+' : ''}${comparison.time_improvement_percent}%` : 'n/a';
    const memImp = comparison?.memory_improvement_percent !== undefined ? `${comparison.memory_improvement_percent > 0 ? '+' : ''}${comparison.memory_improvement_percent}%` : 'n/a';
    const carbon = comparison?.carbon_comparison;
    const carbonMetric = comparison?.original.carbon?.metric || 'CO2';
    const carbonSaved = carbon?.is_valid_comparison && carbon.carbon_savings_gco2e !== undefined
        ? `${carbon.carbon_savings_gco2e}g ${carbonMetric}`
        : undefined;
    const carbonFragment = carbonSaved ? `, CO2 saved: ${carbonSaved}` : '';
    return `[${classification}] Orig: ${origJ} J (${origMs}, ${origCpu} CPU, ${origMem}) | Opt: ${optJ} J (${optMs}, ${optCpu} CPU, ${optMem}) | Saved: ${savedJ} J (${savedPct > 0 ? '+' : ''}${savedPct}%), Time: ${timeImp}, RAM: ${memImp}${carbonFragment}`;
}
/**
 * Comprehensive Markdown report for the expandable Energy Details dialog / hover tooltip.
 */
function formatEnergyComparisonDetails(comparison, failureReason, opp) {
    const classification = classifyMeasurement(comparison);
    const orig = comparison?.original;
    const opt = comparison?.optimized;
    const energy = comparison?.energy_comparison;
    const carbon = comparison?.carbon_comparison;
    const grid = orig?.carbon?.grid_intensity;
    const prov = grid?.provenance;
    const origJ = orig?.energy?.joules !== undefined ? `${orig.energy.joules} J` : 'unavailable';
    const origMs = orig?.timing?.median_ms !== undefined ? `${orig.timing.median_ms} ms` : 'unavailable';
    const origCpu = orig?.resources?.cpu_percent !== undefined ? `${orig.resources.cpu_percent}%` : 'unavailable';
    const origMem = orig?.resources?.peak_memory_mb !== undefined ? `${orig.resources.peak_memory_mb} MB` : 'unavailable';
    const optJ = opt?.energy?.joules !== undefined ? `${opt.energy.joules} J` : 'unavailable';
    const optMs = opt?.timing?.median_ms !== undefined ? `${opt.timing.median_ms} ms` : 'unavailable';
    const optCpu = opt?.resources?.cpu_percent !== undefined ? `${opt.resources.cpu_percent}%` : 'unavailable';
    const optMem = opt?.resources?.peak_memory_mb !== undefined ? `${opt.resources.peak_memory_mb} MB` : 'unavailable';
    const savedJ = energy?.is_valid_comparison && energy.energy_savings_joules !== undefined
        ? `${energy.energy_savings_joules} J`
        : 'unavailable';
    const savedPct = energy?.is_valid_comparison && energy.energy_savings_percent !== undefined
        ? `${energy.energy_savings_percent > 0 ? '+' : ''}${energy.energy_savings_percent}%`
        : 'unavailable';
    const timeImp = comparison?.time_improvement_percent !== undefined
        ? `${comparison.time_improvement_percent > 0 ? '+' : ''}${comparison.time_improvement_percent}%`
        : 'unavailable';
    const memImp = comparison?.memory_improvement_percent !== undefined
        ? `${comparison.memory_improvement_percent > 0 ? '+' : ''}${comparison.memory_improvement_percent}%`
        : 'unavailable';
    const carbonSaved = carbon?.is_valid_comparison && carbon.carbon_savings_gco2e !== undefined
        ? `${carbon.carbon_savings_gco2e} g (${orig?.carbon?.metric || 'CO2'})`
        : 'unavailable';
    const lines = [
        `### GreenCode AI — Energy & Performance Comparison`,
        `**Classification**: \`${classification}\`  `,
        `**Opportunity**: \`${opp?.id || 'candidate'}\` (${opp?.function_name || 'function'})  `,
        `**Summary**: ${comparison?.comparison_summary || failureReason}  `,
        ``,
        `| Metric | Original Code | Optimized Code | Comparison / Savings |`,
        `| :--- | :--- | :--- | :--- |`,
        `| **Energy Consumption** | ${origJ} | ${optJ} | **${savedJ} (${savedPct})** |`,
        `| **Execution Runtime** | ${origMs} | ${optMs} | **${timeImp}** |`,
        `| **CPU Utilization** | ${origCpu} | ${optCpu} | Clamped package load |`,
        `| **Peak Memory (RSS)** | ${origMem} | ${optMem} | **${memImp}** |`,
        `| **Carbon Emissions** | ${orig?.carbon?.g_co2e !== undefined ? `${orig.carbon.g_co2e} g ${orig.carbon.metric}` : 'unavailable'} | ${opt?.carbon?.g_co2e !== undefined ? `${opt.carbon.g_co2e} g ${opt.carbon.metric}` : 'unavailable'} | **${carbonSaved}** |`,
        ``,
        `---`,
        `#### Energy Details & Scientific Methodology`,
        ``,
        `- **Formula Used**:`,
        `  - $E = (P_{\\text{cpu}} + P_{\\text{mem}}) \\times t$`,
        `  - $P_{\\text{cpu}} = P_{\\text{idle}} + \\min(\\text{CPU\\_utilization} / 100, 1.0) \\times (P_{\\text{TDP}} - P_{\\text{idle}})$`,
        `  - $P_{\\text{mem}} = P_{\\text{per\\_gb}} \\times \\text{Memory\\_GB}$`,
        `  - $t = \\text{median\\_ms} / 1000$ [seconds]`,
        `  - $E_{\\text{kWh}} = E_{\\text{J}} / 3,600,000$`,
        `  - $\\text{Emissions} = E_{\\text{kWh}} \\times I_{\\text{grid}}$ [g]`,
        `- **Actual Parameter Values & Units**:`,
        `  - Original Duration: ${orig?.timing?.median_ms !== undefined ? `${(orig.timing.median_ms / 1000).toFixed(6)} s` : 'n/a'} (${orig?.timing?.median_ms ?? 'n/a'} ms)`,
        `  - Optimized Duration: ${opt?.timing?.median_ms !== undefined ? `${(opt.timing.median_ms / 1000).toFixed(6)} s` : 'n/a'} (${opt?.timing?.median_ms ?? 'n/a'} ms)`,
        `  - Original Energy: ${orig?.energy?.joules ?? 'n/a'} Joules (${orig?.energy?.kwh ?? 'n/a'} kWh)`,
        `  - Optimized Energy: ${opt?.energy?.joules ?? 'n/a'} Joules (${opt?.energy?.kwh ?? 'n/a'} kWh)`,
        `- **CPU Power Assumptions**:`,
        `  - Package TDP: Configured in power model; active range scaled by average sampled CPU percentage.`,
        `  - Idle Power: Included in total model energy over the measured interval.`,
        `- **Memory Power Assumptions**:`,
        `  - Configured Memory Factor: ${orig?.energy?.memory_joules !== undefined ? 'configured model factor (see energy explanation)' : 'not included unless explicitly configured'} applied to measured peak RSS.`,
        `- **Benchmark Repetitions & Execution**:`,
        `  - Measured Iterations: ${orig?.timing?.iterations ?? 'unavailable'} runs; Warmup: ${orig?.warmup_runs ?? 'unavailable'} runs.`,
        `  - Runtime Metric: Median execution time (excluding Python interpreter startup).`,
        `- **Hardware Measurement Source**:`,
        `  - ${orig?.energy?.method === 'measured' ? 'Direct physical hardware counter / meter.' : 'Model-based calculation (direct RAPL/perf hardware counters unavailable in userland).'}`,
        `- **Carbon Intensity Provenance**:`,
        `  - Intensity Factor: ${grid ? `${grid.intensity_g_per_kwh} g${prov?.metric || 'CO2'}/kWh` : 'unavailable'}`,
        `  - Authority / Source: ${prov?.source || 'unavailable'}`,
        `  - Geographic Region: ${prov?.region || 'unavailable'}`,
        `  - Published Period: ${prov?.applicable_period || 'unavailable'}`,
        `  - Accounting Metric: ${prov?.metric || 'unavailable'} (${prov?.metric === 'CO2' ? 'Direct carbon dioxide only' : 'CO2 equivalent including methane and N2O'})`,
        `- **Limitations and Warnings**:`,
        `  - CPU utilization is a software-reported activity metric, not physical power dissipation.`,
        `  - Rated TDP represents maximum package thermal capacity, not instantaneous draw.`,
        `  - Modeled total energy includes the CPU idle power baseline across the measured interval and is not an incremental, program-attributable energy reading.`,
        `  - Comparing empirical hardware measurements against model estimates is scientifically invalid and rejected by the validator.`,
    ];
    return lines.join('\n');
}
/**
 * Renders modern, responsive HTML for a dedicated VS Code Webview panel.
 */
function renderEnergyWebviewHtml(comparison, failureReason, opp) {
    const classification = classifyMeasurement(comparison);
    const orig = comparison?.original;
    const opt = comparison?.optimized;
    const energy = comparison?.energy_comparison;
    const carbon = comparison?.carbon_comparison;
    const grid = orig?.carbon?.grid_intensity;
    const prov = grid?.provenance;
    const origJ = orig?.energy?.joules !== undefined ? `${orig.energy.joules.toFixed(6)} J` : 'unavailable';
    const origMs = orig?.timing?.median_ms !== undefined ? `${orig.timing.median_ms.toFixed(2)} ms` : 'unavailable';
    const origCpu = orig?.resources?.cpu_percent !== undefined ? `${orig.resources.cpu_percent.toFixed(1)}%` : 'unavailable';
    const origMem = orig?.resources?.peak_memory_mb !== undefined ? `${orig.resources.peak_memory_mb.toFixed(2)} MB` : 'unavailable';
    const optJ = opt?.energy?.joules !== undefined ? `${opt.energy.joules.toFixed(6)} J` : 'unavailable';
    const optMs = opt?.timing?.median_ms !== undefined ? `${opt.timing.median_ms.toFixed(2)} ms` : 'unavailable';
    const optCpu = opt?.resources?.cpu_percent !== undefined ? `${opt.resources.cpu_percent.toFixed(1)}%` : 'unavailable';
    const optMem = opt?.resources?.peak_memory_mb !== undefined ? `${opt.resources.peak_memory_mb.toFixed(2)} MB` : 'unavailable';
    const savedJ = energy?.is_valid_comparison && energy.energy_savings_joules !== undefined
        ? `${energy.energy_savings_joules.toFixed(6)} J`
        : 'unavailable';
    const savedPct = energy?.is_valid_comparison && energy.energy_savings_percent !== undefined
        ? `${energy.energy_savings_percent > 0 ? '+' : ''}${energy.energy_savings_percent.toFixed(1)}%`
        : 'unavailable';
    const timeImp = comparison?.time_improvement_percent !== undefined
        ? `${comparison.time_improvement_percent > 0 ? '+' : ''}${comparison.time_improvement_percent.toFixed(1)}%`
        : 'unavailable';
    const memImp = comparison?.memory_improvement_percent !== undefined
        ? `${comparison.memory_improvement_percent > 0 ? '+' : ''}${comparison.memory_improvement_percent.toFixed(1)}%`
        : 'unavailable';
    const carbonSaved = carbon?.is_valid_comparison && carbon.carbon_savings_gco2e !== undefined
        ? `${carbon.carbon_savings_gco2e.toFixed(6)} g (${orig?.carbon?.metric || 'CO2'})`
        : 'unavailable';
    const savingsLabel = energy?.energy_savings_joules !== undefined
        ? energy.energy_savings_joules > 0 ? 'Energy Saved' : energy.energy_savings_joules < 0 ? 'Energy Increase' : 'Energy Change'
        : 'Energy Savings';
    const badgeColor = classification === 'Measured'
        ? '#2ea44f'
        : classification === 'Estimated'
            ? '#0969da'
            : '#cf222e';
    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>GreenCode AI Energy Details</title>
  <style>
    body {
      font-family: var(--vscode-font-family, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
      color: var(--vscode-editor-foreground, #cccccc);
      background-color: var(--vscode-editor-background, #1e1e1e);
      padding: 20px;
      line-height: 1.5;
    }
    h2, h3, h4 { color: var(--vscode-editor-foreground, #ffffff); margin-top: 1.2em; }
    .badge {
      display: inline-block;
      padding: 3px 10px;
      border-radius: 12px;
      font-size: 0.85em;
      font-weight: 600;
      color: #ffffff;
      background-color: ${badgeColor};
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
      margin: 16px 0;
    }
    .card {
      background-color: var(--vscode-editorWidget-background, #252526);
      border: 1px solid var(--vscode-editorWidget-border, #454545);
      border-radius: 8px;
      padding: 16px;
    }
    .card-title {
      font-size: 1.05em;
      font-weight: bold;
      border-bottom: 1px solid var(--vscode-editorWidget-border, #3c3c3c);
      padding-bottom: 8px;
      margin-bottom: 12px;
    }
    .metric-row {
      display: flex;
      justify-content: space-between;
      margin: 6px 0;
    }
    .metric-label { color: var(--vscode-descriptionForeground, #999999); }
    .metric-value { font-weight: 600; }
    .savings-positive { color: #3fb950; font-weight: bold; }
    .savings-negative { color: #f85149; font-weight: bold; }
    details {
      background-color: var(--vscode-editorWidget-background, #252526);
      border: 1px solid var(--vscode-editorWidget-border, #454545);
      border-radius: 8px;
      padding: 12px 16px;
      margin-top: 20px;
    }
    summary { font-weight: bold; cursor: pointer; padding: 4px 0; }
    ul { padding-left: 20px; }
    li { margin: 6px 0; }
    code {
      font-family: var(--vscode-editor-font-family, monospace);
      background-color: rgba(255, 255, 255, 0.08);
      padding: 2px 6px;
      border-radius: 4px;
    }
    .formula-box {
      background-color: rgba(0, 0, 0, 0.25);
      border-left: 3px solid #0969da;
      padding: 10px 14px;
      margin: 10px 0;
      font-family: var(--vscode-editor-font-family, monospace);
    }
  </style>
</head>
<body>
  <h2>GreenCode AI — Energy & Carbon Analysis</h2>
  <p>
    <span class="badge">${classification}</span>
    <strong>Target</strong>: <code>${opp?.function_name || 'function'}</code> (<code>${opp?.id || 'candidate'}</code>)
  </p>
  <p>${comparison?.comparison_summary || failureReason}</p>

  <div class="grid">
    <div class="card">
      <div class="card-title">Original Code</div>
      <div class="metric-row"><span class="metric-label">Energy</span><span class="metric-value">${origJ}</span></div>
      <div class="metric-row"><span class="metric-label">Runtime</span><span class="metric-value">${origMs}</span></div>
      <div class="metric-row"><span class="metric-label">CPU Utilization</span><span class="metric-value">${origCpu}</span></div>
      <div class="metric-row"><span class="metric-label">Peak RAM (RSS)</span><span class="metric-value">${origMem}</span></div>
      <div class="metric-row"><span class="metric-label">Emissions</span><span class="metric-value">${orig?.carbon?.g_co2e !== undefined ? `${orig.carbon.g_co2e.toFixed(6)} g` : 'n/a'}</span></div>
    </div>

    <div class="card">
      <div class="card-title">Optimized Code</div>
      <div class="metric-row"><span class="metric-label">Energy</span><span class="metric-value">${optJ}</span></div>
      <div class="metric-row"><span class="metric-label">Runtime</span><span class="metric-value">${optMs}</span></div>
      <div class="metric-row"><span class="metric-label">CPU Utilization</span><span class="metric-value">${optCpu}</span></div>
      <div class="metric-row"><span class="metric-label">Peak RAM (RSS)</span><span class="metric-value">${optMem}</span></div>
      <div class="metric-row"><span class="metric-label">Emissions</span><span class="metric-value">${opt?.carbon?.g_co2e !== undefined ? `${opt.carbon.g_co2e.toFixed(6)} g` : 'n/a'}</span></div>
    </div>

    <div class="card">
      <div class="card-title">Comparison & Savings</div>
      <div class="metric-row"><span class="metric-label">${savingsLabel}</span><span class="metric-value ${energy?.energy_savings_joules !== undefined && energy.energy_savings_joules < 0 ? 'savings-negative' : 'savings-positive'}">${savedJ}</span></div>
      <div class="metric-row"><span class="metric-label">Energy Savings</span><span class="metric-value savings-positive">${savedPct}</span></div>
      <div class="metric-row"><span class="metric-label">Time Improvement</span><span class="metric-value">${timeImp}</span></div>
      <div class="metric-row"><span class="metric-label">Memory Improvement</span><span class="metric-value">${memImp}</span></div>
      <div class="metric-row"><span class="metric-label">Carbon Saved</span><span class="metric-value savings-positive">${carbonSaved}</span></div>
    </div>
  </div>

  <details open>
    <summary>Energy Details & Scientific Methodology</summary>
    <div class="formula-box">
      E = (Pcpu + Pmem) × t<br>
      Pcpu = Pcpu_idle + min(CPU_utilization / 100, 1.0) × (Pcpu_TDP - Pcpu_idle)<br>
      Pmem = Pmem_per_gb × Memory_GB<br>
      t = median_ms / 1000 [seconds]<br>
      E_kWh = E_J / 3,600,000<br>
      Emissions_g = E_kWh × grid_intensity
    </div>
    <ul>
      <li><strong>CPU Power Model</strong>: Thermal Design Power (TDP) package rating; multi-core CPU load strictly clamped to 100% capacity.</li>
      <li><strong>Memory Power Model</strong>: DDR4 specification default of 0.38 W/GB applied to peak RSS memory consumption.</li>
      <li><strong>Execution Baseline</strong>: In-process median duration excluding interpreter startup (${orig?.timing?.iterations ?? 5} repetitions, 1 warmup).</li>
      <li><strong>Measurement Source</strong>: ${orig?.energy?.method === 'measured' ? 'Direct physical hardware reading.' : 'SCI-aligned model-based calculation (direct hardware counters unavailable in userland).'}</li>
      <li><strong>Grid Carbon Intensity</strong>: ${grid ? `${grid.intensity_g_per_kwh} g${prov?.metric || 'CO2'}/kWh (${prov?.source || 'registry'}, region '${prov?.region || 'n/a'}', period '${prov?.applicable_period || 'n/a'}')` : 'unavailable'}</li>
      <li><strong>Greenhouse Gas Accounting Metric</strong>: ${prov?.metric || 'CO2'} (${prov?.metric === 'CO2' ? 'Direct carbon dioxide only' : 'CO2 equivalent including methane and nitrous oxide'})</li>
      <li><strong>Limitations & Warnings</strong>: Modeled energy includes the configured idle baseline across the measurement window; it represents whole-process attributed energy, not isolated instruction energy. CPU utilization is an operating system load ratio and does not directly measure instantaneous voltage or current.</li>
    </ul>
  </details>
</body>
</html>`;
}
//# sourceMappingURL=energySummary.js.map