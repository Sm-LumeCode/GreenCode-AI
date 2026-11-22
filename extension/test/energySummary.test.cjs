const test = require('node:test');
const assert = require('node:assert/strict');
const {
  classifyMeasurement,
  formatEnergyHeadline,
  formatEnergyTopBanner,
  formatEnergyReviewBanners,
  renderDiffReviewHtml,
  formatEnergyComparisonDetails,
  renderEnergyWebviewHtml,
} = require('../out/diff/energySummary.js');

test('renderDiffReviewHtml shows both real energy banners above their code panes', () => {
  const comparison = {
    original: { energy: { status: 'estimated', method: 'model_based', joules: 4 } },
    optimized: { energy: { status: 'estimated', method: 'model_based', joules: 2 } },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 4 },
      optimized_energy: { joules: 2 },
      energy_savings_joules: 2,
      energy_savings_percent: 50,
    },
  };
  const html = renderDiffReviewHtml('print(1)\n', 'print(2)\n', comparison, '', { previous: true, next: true });
  assert.match(html, /Inefficiency: \+2 J excess energy/);
  assert.match(html, /Energy Saved: 2 J \(50\.0%\)/);
  assert.ok(html.indexOf('Original Energy:') < html.indexOf('<pre><code>'));
  assert.match(html, /data-action="previous"/);
  assert.match(html, /data-action="next"/);
});

test('CodeLens energy headers are distinct and preserve measured status', () => {
  const Module = require('node:module');
  const originalLoad = Module._load;
  Module._load = function (request, parent, isMain) {
    if (request === 'vscode') {
      return {
        EventEmitter: class { constructor() { this.event = () => {}; } fire() {} dispose() {} },
        CodeLens: class { constructor(range, command) { this.range = range; this.command = command; } },
        Range: class { constructor(...args) { this.args = args; } },
      };
    }
    return originalLoad.call(this, request, parent, isMain);
  };
  const { EnergyBannerCodeLensProvider } = require('../out/diff/energyBannerCodeLensProvider.js');
  Module._load = originalLoad;
  const provider = new EnergyBannerCodeLensProvider();
  const uri = (value) => ({ toString: () => value });
  const originalUri = uri('file:///workspace/example.py');
  const candidateUri = uri('greencode-diff:///workspace/example.py?opportunityId=op-1');
  provider.setReview(originalUri, candidateUri, {
    original: { energy: { status: 'estimated', method: 'model_based', joules: 3 }, timing: { median_ms: 8 } },
    optimized: { energy: { status: 'estimated', method: 'model_based', joules: 2 }, timing: { median_ms: 5 } },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 3 },
      optimized_energy: { joules: 2 },
      energy_savings_joules: 1,
      energy_savings_percent: 33.3,
    },
  }, '', originalUri, 'op-1');
  const sourceLens = provider.provideCodeLenses({ uri: originalUri });
  const candidateLens = provider.provideCodeLenses({ uri: candidateUri });
  assert.match(sourceLens[0].command.title, /Inefficiency: \+1 J excess energy/);
  assert.match(sourceLens[0].command.title, /Estimated/);
  assert.match(candidateLens[0].command.title, /Energy Saved: 1 J/);
  assert.match(candidateLens[0].command.title, /33\.3%/);
  provider.dispose();
});

test('renderDiffReviewHtml escapes source and shows unavailable without invented savings', () => {
  const html = renderDiffReviewHtml('<script>alert(1)</script>', 'safe', undefined, 'No benchmark', { previous: false, next: false });
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.match(html, /Energy unavailable: No benchmark/);
  assert.doesNotMatch(html, /3\.42 J|Energy Saved:/);
});

test('formatEnergyReviewBanners uses canonical energy and provenance-backed carbon values', () => {
  const comparison = {
    original: {
      energy: { status: 'estimated', method: 'model_based', joules: 4 },
      carbon: { metric: 'CO2e', grid_intensity: { intensity_g_per_kwh: 700, provenance: { source: 'Grid source', region: 'IN', applicable_period: '2025', metric: 'CO2e' } } },
    },
    optimized: {
      energy: { status: 'estimated', method: 'model_based', joules: 2 },
      carbon: { metric: 'CO2e', grid_intensity: { intensity_g_per_kwh: 700, provenance: { source: 'Grid source', region: 'IN', applicable_period: '2025', metric: 'CO2e' } } },
    },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 4 },
      optimized_energy: { joules: 2 },
      energy_savings_joules: 2,
      energy_savings_percent: 50,
    },
    carbon_comparison: {
      is_valid_comparison: true,
      carbon_savings_gco2e: 0.25,
    },
  };
  const banners = formatEnergyReviewBanners(comparison, '');
  assert.match(banners.original, /Inefficiency: \+2 J excess energy/);
  assert.match(banners.optimized, /Energy Saved: 2 J \(50\.0%\).*0\.25000 g CO2e saved/);
  assert.equal(banners.original.includes('3.42'), false);
});

test('formatEnergyReviewBanners never invents unavailable or negative energy savings', () => {
  const unavailable = formatEnergyReviewBanners(undefined, 'Benchmark failed');
  assert.match(unavailable.original, /Energy unavailable: Benchmark failed/);
  assert.match(unavailable.optimized, /Energy unavailable: Benchmark failed/);

  const increased = formatEnergyReviewBanners({
    original: { energy: { status: 'estimated', method: 'model_based' } },
    optimized: { energy: { status: 'estimated', method: 'model_based' } },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 1 },
      optimized_energy: { joules: 2 },
      energy_savings_joules: -1,
      energy_savings_percent: -100,
    },
  }, '');
  assert.match(increased.optimized, /Energy increased: 1 J/);
  assert.equal(increased.optimized.includes('Energy Saved'), false);
});

test('unavailable energy is explicit and does not invent savings', () => {
  const result = {
    is_valid_comparison: true,
    original: { energy: { explanation: 'CPU utilization measurement is unavailable.' } },
    optimized: { energy: { explanation: 'No CPU utilization.' } },
    energy_comparison: { is_valid_comparison: false },
  };
  const headline = formatEnergyHeadline(result, 'bridge failed');
  assert.equal(headline, 'Energy unavailable: CPU utilization measurement is unavailable.');
  assert.equal(headline.includes('saved'), false);
});

test('unavailable banners identify each candidate-specific cause', () => {
  const banners = formatEnergyReviewBanners({
    original: { energy: { status: 'unavailable', explanation: 'Original CPU sample unavailable.' } },
    optimized: { energy: { status: 'unavailable', explanation: 'Optimized benchmark failed.' } },
    energy_comparison: { is_valid_comparison: false, comparison_summary: 'Energy comparison invalid.' },
  }, 'Bridge failed');
  assert.match(banners.original, /Original CPU sample unavailable/);
  assert.match(banners.optimized, /Optimized benchmark failed/);
});

test('valid energy headline uses the canonical comparison values', () => {
  const result = {
    original: { energy: { joules: 4 } },
    optimized: { energy: { joules: 2 } },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 4 },
      optimized_energy: { joules: 2 },
      energy_savings_joules: 2,
      energy_savings_percent: 50,
    },
  };
  assert.equal(formatEnergyHeadline(result, ''), '4 J → 2 J; saved 2 J (50%)');
});

test('classifyMeasurement accurately classifies Measured vs Estimated vs Unavailable', () => {
  assert.equal(classifyMeasurement(undefined), 'Unavailable');

  // Both direct hardware measured
  const measuredResult = {
    is_valid_comparison: true,
    original: { energy: { status: 'measured', method: 'measured' } },
    optimized: { energy: { status: 'measured', method: 'measured' } },
    energy_comparison: { is_valid_comparison: true },
  };
  assert.equal(classifyMeasurement(measuredResult), 'Measured');

  // Model-based estimate
  const estimatedResult = {
    is_valid_comparison: true,
    original: { energy: { status: 'estimated', method: 'model_based' } },
    optimized: { energy: { status: 'estimated', method: 'model_based' } },
    energy_comparison: { is_valid_comparison: true },
  };
  assert.equal(classifyMeasurement(estimatedResult), 'Estimated');

  // Invalid comparison returns Unavailable
  const invalidResult = {
    is_valid_comparison: false,
    original: { energy: { status: 'estimated', method: 'model_based' } },
    optimized: { energy: { status: 'estimated', method: 'model_based' } },
    energy_comparison: { is_valid_comparison: false },
  };
  assert.equal(classifyMeasurement(invalidResult), 'Unavailable');
});

test('formatEnergyTopBanner formats complete metrics and classification badge', () => {
  const result = {
    is_valid_comparison: true,
    speedup: 2.0,
    time_improvement_percent: 50.0,
    memory_improvement_percent: 10.0,
    original: {
      status: 'success',
      timing: { median_ms: 10.0 },
      resources: { cpu_percent: 50.0, peak_memory_mb: 20.0 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.1 },
      carbon: { status: 'estimated', metric: 'CO2', g_co2e: 0.001 },
    },
    optimized: {
      status: 'success',
      timing: { median_ms: 5.0 },
      resources: { cpu_percent: 40.0, peak_memory_mb: 18.0 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.04 },
      carbon: { status: 'estimated', metric: 'CO2', g_co2e: 0.0004 },
    },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 0.1 },
      optimized_energy: { joules: 0.04 },
      energy_savings_joules: 0.06,
      energy_savings_percent: 60.0,
      comparison_summary: 'Energy reduced by +60.0%',
    },
    carbon_comparison: {
      is_valid_comparison: true,
      original_carbon: { g_co2e: 0.001, metric: 'CO2' },
      optimized_carbon: { g_co2e: 0.0004, metric: 'CO2' },
      carbon_savings_gco2e: 0.0006,
      carbon_savings_percent: 60.0,
    },
  };

  const banner = formatEnergyTopBanner(result, '');
  assert.match(banner, /^\[Estimated\]/);
  assert.match(banner, /Orig: 0.1 J \(10ms, 50% CPU, 20MB\)/);
  assert.match(banner, /Opt: 0.04 J \(5ms, 40% CPU, 18MB\)/);
  assert.match(banner, /Saved: 0.06 J \(\+60%\)/);
  assert.match(banner, /Time: \+50%/);
  assert.match(banner, /RAM: \+10%/);
  assert.match(banner, /CO2 saved: 0.0006g CO2/);
});

test('formatEnergyTopBanner handles unavailable energy clearly without fake values', () => {
  const result = {
    is_valid_comparison: false,
    original: { energy: { status: 'unavailable', explanation: 'No hardware power model provided.' } },
    optimized: { energy: { status: 'unavailable' } },
    energy_comparison: { is_valid_comparison: false },
  };
  const banner = formatEnergyTopBanner(result, 'No power model');
  assert.match(banner, /^\[Unavailable\] Energy unavailable: No hardware power model provided\./);
  assert.equal(banner.includes('Saved'), false);
});

test('formatEnergyComparisonDetails renders complete Markdown with formula and methodology', () => {
  const result = {
    is_valid_comparison: true,
    time_improvement_percent: 45.0,
    memory_improvement_percent: 5.0,
    comparison_summary: 'Optimization is 1.8x faster.',
    original: {
      status: 'success',
      timing: { median_ms: 12.5, iterations: 5 },
      resources: { cpu_percent: 55.0, peak_memory_mb: 32.0 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.25, kwh: 6.94e-8 },
      carbon: {
        status: 'estimated',
        metric: 'CO2',
        g_co2e: 0.025,
        grid_intensity: {
          intensity_g_per_kwh: 373.35,
          provenance: {
            source: 'EPA eGRID 2022',
            region: 'US',
            applicable_period: '2022',
            metric: 'CO2',
          },
        },
      },
    },
    optimized: {
      status: 'success',
      timing: { median_ms: 6.88, iterations: 5 },
      resources: { cpu_percent: 50.0, peak_memory_mb: 30.4 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.12, kwh: 3.33e-8 },
      carbon: {
        status: 'estimated',
        metric: 'CO2',
        g_co2e: 0.012,
        grid_intensity: {
          intensity_g_per_kwh: 373.35,
          provenance: {
            source: 'EPA eGRID 2022',
            region: 'US',
            applicable_period: '2022',
            metric: 'CO2',
          },
        },
      },
    },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 0.25 },
      optimized_energy: { joules: 0.12 },
      energy_savings_joules: 0.13,
      energy_savings_percent: 52.0,
      comparison_summary: 'Energy reduced by +52.0%',
    },
    carbon_comparison: {
      is_valid_comparison: true,
      original_carbon: { g_co2e: 0.025, metric: 'CO2' },
      optimized_carbon: { g_co2e: 0.012, metric: 'CO2' },
      carbon_savings_gco2e: 0.013,
      carbon_savings_percent: 52.0,
    },
  };

  const md = formatEnergyComparisonDetails(result, '', { id: 'opp-1', function_name: 'process_data' });
  assert.match(md, /### GreenCode AI — Energy & Performance Comparison/);
  assert.match(md, /\*\*Classification\*\*: `Estimated`/);
  assert.match(md, /\| \*\*Energy Consumption\*\* \| 0\.25 J \| 0\.12 J \| \*\*0\.13 J \(\+52%\)\*\*/);
  assert.match(md, /\| \*\*Execution Runtime\*\* \| 12\.5 ms \| 6\.88 ms \| \*\*\+45%\*\*/);
  assert.match(md, /\| \*\*CPU Utilization\*\* \| 55% \| 50% \|/);
  assert.match(md, /\| \*\*Peak Memory \(RSS\)\*\* \| 32 MB \| 30\.4 MB \| \*\*\+5%\*\*/);
  assert.match(md, /E = \(P_{\\text{cpu}} \+ P_{\\text{mem}}\) \\times t/);
  assert.match(md, /not included unless explicitly configured/);
  assert.match(md, /373\.35 gCO2\/kWh/);
  assert.match(md, /EPA eGRID 2022/);
  assert.match(md, /Limitations and Warnings/);
});

test('renderEnergyWebviewHtml renders valid HTML containing cards, details, and formula', () => {
  const result = {
    is_valid_comparison: true,
    time_improvement_percent: 30.0,
    memory_improvement_percent: 0.0,
    comparison_summary: 'Optimization is faster.',
    original: {
      timing: { median_ms: 10.0, iterations: 5 },
      resources: { cpu_percent: 50.0, peak_memory_mb: 24.0 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.05 },
    },
    optimized: {
      timing: { median_ms: 7.0, iterations: 5 },
      resources: { cpu_percent: 48.0, peak_memory_mb: 24.0 },
      energy: { status: 'estimated', method: 'model_based', joules: 0.035 },
    },
    energy_comparison: {
      is_valid_comparison: true,
      original_energy: { joules: 0.05 },
      optimized_energy: { joules: 0.035 },
      energy_savings_joules: 0.015,
      energy_savings_percent: 30.0,
      comparison_summary: 'Energy reduced by +30.0%',
    },
  };

  const html = renderEnergyWebviewHtml(result, '', { id: 'opp-2', function_name: 'filter_items' });
  assert.match(html, /<!DOCTYPE html>/);
  assert.match(html, /<title>GreenCode AI Energy Details<\/title>/);
  assert.match(html, /Original Code/);
  assert.match(html, /Optimized Code/);
  assert.match(html, /Comparison & Savings/);
  assert.match(html, /<details open>/);
  assert.match(html, /Energy Details & Scientific Methodology/);
  assert.match(html, /E = \(Pcpu \+ Pmem\) × t/);
  assert.match(html, /0\.38 W\/GB/);
});
