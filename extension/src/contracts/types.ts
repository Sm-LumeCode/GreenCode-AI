/**
 * Data contracts and type definitions for GreenCode AI
 * Matches backend data structures from greencode/core/types.py
 */

export type Priority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type OptimizationCategory =
  | 'REPEATED_COMPUTATION'
  | 'INEFFICIENT_LOOP'
  | 'ALGORITHMIC_COMPLEXITY'
  | 'EXCESSIVE_ALLOCATION'
  | 'REDUNDANT_IO'
  | 'N_PLUS_ONE_QUERY'
  | 'GENERAL';

export interface CodeFeatureVector {
  cyclomatic_complexity: number;
  loop_depth: number;
  nested_loops: number;
  function_calls: number;
  memory_allocations: number;
  io_operations: number;
  db_calls: number;
  code_size_loc: number;
  repeated_computations: number;
  raw_ast_tokens: number;
}

export interface CandidatePatch {
  line_start: number;
  line_end: number;
  original_code: string;
  optimized_code: string;
  explanation: string;
  category: OptimizationCategory;
  confidence: number;
}

export interface EnergyEstimate {
  energy_joules: number;
  energy_kwh: number;
  is_estimated?: boolean;
  methodology?: string;
}

export interface CarbonEstimate {
  carbon_g_co2: number;
  grid_intensity_g_kwh?: number;
  is_estimated?: boolean;
}

export interface OptimizationOpportunity {
  id: string;
  function_name: string;
  line_start: number;
  line_end: number;
  category: OptimizationCategory;
  priority: Priority;
  confidence: number;
  reason: string;
  features: CodeFeatureVector;
  patch: CandidatePatch;
  energy?: EnergyEstimate;
  carbon?: CarbonEstimate;
  unified_diff?: string;
  verification_passed?: boolean;
}

export interface AnalysisSummary {
  total_functions_analyzed: number;
  opportunities_found: number;
}

export interface AnalysisResponse {
  status: 'success' | 'error' | 'syntax_error' | 'warning';
  file?: string;
  language?: string;
  summary?: AnalysisSummary;
  opportunities?: OptimizationOpportunity[];
  all_features?: CodeFeatureVector[];
  error_code?: string;
  message?: string;
}

export interface DependencyStatus {
  available: boolean;
  version?: string;
  error?: string;
}

export interface EnvironmentReport {
  python_version: string;
  executable: string;
  repo_path_found: boolean;
  repo_path: string;
  dependencies: Record<string, DependencyStatus>;
  ready: boolean;
  greencode_modules?: {
    adapter?: boolean;
    detector?: boolean;
    ai_provider?: boolean;
    error?: string;
  };
}

export interface EnvCheckResponse {
  status: 'success' | 'warning' | 'error';
  data?: EnvironmentReport;
  message?: string;
}

export interface BenchmarkMetrics {
  median_time_ms: number;
  cpu_percent: number;
  peak_memory_mb: number;
  runs: number;
}


export interface FileScanResult {
  opportunities_count: number;
  opportunities: OptimizationOpportunity[];
  functions_analyzed: number;
}

export interface WorkspaceScanSummary {
  total_files_analyzed: number;
  files_with_bottlenecks: number;
  total_opportunities: number;
}

export interface WorkspaceScanResponse {
  status: 'success' | 'error';
  root_dir: string;
  summary: WorkspaceScanSummary;
  files: Record<string, FileScanResult>;
  message?: string;
}

export type float = number;

