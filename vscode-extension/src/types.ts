export interface OptimizationCandidate {
    id: string;
    file: string;
    line: number;
    language: string;
    problem: string;
    explanation: string;
    originalCode: string;
    optimizedCode: string;
    optimizationType: string;
    expectedImpact: 'High' | 'Medium' | 'Low';
    verified: boolean;
    verificationMessage: string;
    originalRuntime: string;
    optimizedRuntime: string;
    energyEstimate: string;
    carbonEstimate: string;
    isDemo: boolean;
}

export interface MLFeatures {
    loopDepth: number;
    astCharacteristics: string;
    functionSize: number;
    complexity: number;
    repeatedOperations: boolean;
    memoryAllocationIndicators: boolean;
    ioOperations: boolean;
}

export interface MLPrediction {
    probability: number;
    category: string;
    impactCategory: 'High' | 'Medium' | 'Low';
}

export interface AIResponse {
    optimizedCode: string;
    explanation: string;
    optimizationType: string;
    expectedImpact: 'High' | 'Medium' | 'Low';
}
