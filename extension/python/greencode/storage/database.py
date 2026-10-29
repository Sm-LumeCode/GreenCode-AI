"""
SQLite Storage for Optimization Experiment History & Feedback Dataset
"""

import sqlite3
import json
import os
from typing import Dict, Any, List
from greencode.core.types import VerifiedCandidate


class ExperimentStore:
    """Stores benchmark metrics, candidates, and developer accept/reject decisions for learning loop."""

    def __init__(self, db_path: str = "greencode_experiments.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filepath TEXT,
                    language TEXT,
                    optimization_category TEXT,
                    original_time_ms REAL,
                    optimized_time_ms REAL,
                    runtime_diff_pct REAL,
                    energy_diff_pct REAL,
                    carbon_diff_pct REAL,
                    test_passed INTEGER,
                    accepted INTEGER,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def record_experiment(self, candidate: VerifiedCandidate, accepted: bool):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO experiments (
                    filepath, language, optimization_category,
                    original_time_ms, optimized_time_ms,
                    runtime_diff_pct, energy_diff_pct, carbon_diff_pct,
                    test_passed, accepted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    candidate.candidate.filepath,
                    "Python",
                    candidate.candidate.optimization_category.value,
                    candidate.original_metrics.median_time_ms,
                    candidate.optimized_metrics.median_time_ms,
                    candidate.runtime_diff_pct,
                    candidate.energy_diff_pct,
                    candidate.carbon_diff_pct,
                    1 if candidate.test_result.passed else 0,
                    1 if accepted else 0,
                ),
            )
            conn.commit()

    def get_summary_stats(self) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*), SUM(accepted) FROM experiments")
            row = cursor.fetchone()
            total = row[0] or 0
            accepted = row[1] or 0
            return {"total_experiments": total, "accepted_optimizations": accepted}
