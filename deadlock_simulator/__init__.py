"""
Deadlock Vaccination Simulator

A proactive deadlock prevention system that analyzes process resource manifests
at load time to detect and prevent potential deadlocks before they occur.
"""

__version__ = "1.0.0"
__author__ = "Deadlock Research Team"

from .models import Process, ResourceManifest, ResourceGraph
from .workload_generator import WorkloadGenerator
from .analyzer import DeadlockAnalyzer, DeadlockRisk, Cycle, PredictionResult, RiskLevel
from .prevention import PreventionEngine, PreventionRule, VaccinationResult, PreventionStrategy, RuleType
from .proactive_system import ProactiveAnalysisSystem, LoadAnalysis, LoadDecision, SystemState

__all__ = [
    "Process",
    "ResourceManifest", 
    "ResourceGraph",
    "WorkloadGenerator",
    "DeadlockAnalyzer",
    "DeadlockRisk",
    "Cycle",
    "PredictionResult",
    "RiskLevel",
    "PreventionEngine",
    "PreventionRule",
    "VaccinationResult",
    "PreventionStrategy",
    "RuleType",
    "ProactiveAnalysisSystem",
    "LoadAnalysis",
    "LoadDecision",
    "SystemState"
]