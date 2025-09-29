"""
Proactive deadlock analysis system.

This module implements the proactive analysis system that examines process manifests
at load time to detect and prevent potential deadlocks before they occur in the system.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from enum import Enum
import time
import logging
from .models import Process, ResourceManifest, ResourceGraph
from .analyzer import DeadlockAnalyzer, DeadlockRisk, RiskLevel
from .prevention import PreventionEngine, VaccinationResult


class LoadDecision(Enum):
    """Enumeration of load decisions for processes."""
    ACCEPT = "accept"
    ACCEPT_WITH_VACCINATION = "accept_with_vaccination"
    DELAY = "delay"
    REJECT = "reject"


@dataclass
class LoadAnalysis:
    """
    Result of proactive load-time analysis.
    
    Attributes:
        process_id: ID of the analyzed process
        decision: Load decision for the process
        risk_assessment: Deadlock risk assessment
        vaccination_result: Result of vaccination (if applied)
        reasoning: Human-readable explanation of the decision
        analysis_time: Time taken for analysis (in seconds)
        timestamp: When the analysis was performed
    """
    process_id: str
    decision: LoadDecision
    risk_assessment: DeadlockRisk
    vaccination_result: Optional[VaccinationResult] = None
    reasoning: str = ""
    analysis_time: float = 0.0
    timestamp: float = field(default_factory=time.time)


@dataclass
class SystemState:
    """
    Snapshot of the current system state for analysis.
    
    Attributes:
        active_processes: Currently active processes
        resource_allocation: Current resource allocation state
        pending_requests: Pending resource requests
        system_load: Current system load metrics
    """
    active_processes: List[str]
    resource_allocation: Dict[str, Optional[str]]
    pending_requests: Dict[str, Set[str]]
    system_load: float = 0.0


class ProactiveAnalysisSystem:
    """
    Proactive analysis system that examines process manifests at load time.
    
    This system performs comprehensive analysis of incoming processes to determine
    if they can be safely loaded into the system without causing deadlocks.
    It uses vaccination strategies to modify processes when necessary.
    """
    
    def __init__(self, resource_graph: ResourceGraph, max_system_load: float = 0.8):
        """
        Initialize the proactive analysis system.
        
        Args:
            resource_graph: The resource graph to analyze
            max_system_load: Maximum allowed system load (0.0 to 1.0)
        """
        self.resource_graph = resource_graph
        self.analyzer = DeadlockAnalyzer(resource_graph)
        self.prevention_engine = PreventionEngine(resource_graph, self.analyzer)
        self.max_system_load = max_system_load
        
        # Analysis history and statistics
        self.load_history: List[LoadAnalysis] = []
        self.rejected_processes: List[str] = []
        self.vaccinated_processes: List[str] = []
        
        # Configuration parameters
        self.risk_thresholds = {
            RiskLevel.LOW: LoadDecision.ACCEPT,
            RiskLevel.MEDIUM: LoadDecision.ACCEPT_WITH_VACCINATION,
            RiskLevel.HIGH: LoadDecision.ACCEPT_WITH_VACCINATION,
            RiskLevel.CRITICAL: LoadDecision.REJECT
        }
        
        # Setup logging
        self.logger = logging.getLogger(__name__)
    
    def analyze_process_load(self, process: Process) -> LoadAnalysis:
        """
        Perform comprehensive load-time analysis of a process.
        
        This is the main entry point for proactive analysis. It examines
        the process manifest, assesses deadlock risk, and determines the
        appropriate load decision.
        
        Args:
            process: The process to analyze for loading
            
        Returns:
            LoadAnalysis with decision and reasoning
        """
        start_time = time.time()
        
        try:
            # Step 1: Validate process manifest
            self._validate_process_manifest(process)
            
            # Step 2: Assess current system state
            system_state = self._capture_system_state()
            
            # Step 3: Check system load capacity
            if not self._check_system_capacity(system_state):
                analysis = LoadAnalysis(
                    process_id=process.pid,
                    decision=LoadDecision.DELAY,
                    risk_assessment=DeadlockRisk(
                        risk_level=RiskLevel.MEDIUM,
                        involved_processes=[process.pid],
                        involved_resources=process.manifest.required_resources,
                        confidence=1.0
                    ),
                    reasoning="System at capacity - delaying process load",
                    analysis_time=time.time() - start_time
                )
                self.load_history.append(analysis)
                return analysis
            
            # Step 4: Perform deadlock risk analysis
            risk_assessment = self.analyzer.analyze_process_addition(process)
            
            # Step 5: Determine load decision based on risk
            decision = self._determine_load_decision(risk_assessment)
            
            # Step 6: Apply vaccination if needed
            vaccination_result = None
            modified_process = process
            
            if decision == LoadDecision.ACCEPT_WITH_VACCINATION:
                vaccination_result = self.prevention_engine.apply_vaccination(process)
                if vaccination_result.success and vaccination_result.modified_process:
                    modified_process = vaccination_result.modified_process
                    self.vaccinated_processes.append(process.pid)
                else:
                    # Vaccination failed, escalate decision
                    decision = LoadDecision.REJECT if risk_assessment.risk_level == RiskLevel.HIGH else LoadDecision.DELAY
            
            # Step 7: Handle rejection
            if decision == LoadDecision.REJECT:
                self.rejected_processes.append(process.pid)
            
            # Step 8: Create analysis result
            analysis = LoadAnalysis(
                process_id=process.pid,
                decision=decision,
                risk_assessment=risk_assessment,
                vaccination_result=vaccination_result,
                reasoning=self._generate_reasoning(decision, risk_assessment, vaccination_result),
                analysis_time=time.time() - start_time
            )
            
            self.load_history.append(analysis)
            
            # Log the decision
            self.logger.info(f"Process {process.pid} analysis: {decision.value} - {analysis.reasoning}")
            
            return analysis
            
        except Exception as e:
            # Handle analysis errors gracefully
            error_analysis = LoadAnalysis(
                process_id=process.pid,
                decision=LoadDecision.REJECT,
                risk_assessment=DeadlockRisk(
                    risk_level=RiskLevel.CRITICAL,
                    involved_processes=[process.pid],
                    involved_resources=[],
                    confidence=0.0
                ),
                reasoning=f"Analysis error: {str(e)}",
                analysis_time=time.time() - start_time
            )
            
            self.load_history.append(error_analysis)
            self.logger.error(f"Error analyzing process {process.pid}: {e}")
            
            return error_analysis
    
    def batch_analyze_processes(self, processes: List[Process]) -> List[LoadAnalysis]:
        """
        Analyze multiple processes for batch loading.
        
        This method considers inter-process dependencies and optimizes
        the loading order to minimize deadlock risk.
        
        Args:
            processes: List of processes to analyze
            
        Returns:
            List of LoadAnalysis results in recommended load order
        """
        # Sort processes by priority and resource complexity
        sorted_processes = self._sort_processes_for_analysis(processes)
        
        analyses = []
        
        for process in sorted_processes:
            analysis = self.analyze_process_load(process)
            analyses.append(analysis)
            
            # If this process was accepted, temporarily add it to the graph
            # for subsequent analyses in this batch
            if analysis.decision in [LoadDecision.ACCEPT, LoadDecision.ACCEPT_WITH_VACCINATION]:
                try:
                    final_process = analysis.vaccination_result.modified_process if analysis.vaccination_result and analysis.vaccination_result.modified_process else process
                    
                    # Only add process if it doesn't already exist
                    if final_process.pid not in self.resource_graph.nodes:
                        self.resource_graph.add_process_node(final_process)
                    
                    # Add required resources if they don't exist
                    for resource_id in final_process.manifest.required_resources:
                        if resource_id not in self.resource_graph.nodes:
                            self.resource_graph.add_resource_node(resource_id)
                            
                except Exception as e:
                    self.logger.warning(f"Error temporarily adding process {process.pid} to graph: {e}")
        
        return analyses
    
    def _validate_process_manifest(self, process: Process):
        """
        Validate that a process manifest is well-formed and safe.
        
        Args:
            process: The process to validate
            
        Raises:
            ValueError: If the manifest is invalid
        """
        manifest = process.manifest
        
        # Check for empty or invalid resource lists
        if not manifest.required_resources:
            raise ValueError("Process manifest must specify required resources")
        
        if not manifest.request_order:
            raise ValueError("Process manifest must specify resource request order")
        
        # Check for duplicate resources
        if len(set(manifest.required_resources)) != len(manifest.required_resources):
            raise ValueError("Process manifest contains duplicate resources")
        
        # Check for reasonable resource counts (prevent resource exhaustion attacks)
        if len(manifest.required_resources) > 20:
            raise ValueError("Process requests too many resources (max 20)")
        
        # Check for reasonable hold durations
        for resource, duration in manifest.hold_duration.items():
            if duration > 300:  # 5 minutes max
                raise ValueError(f"Hold duration too long for resource {resource} (max 300s)")
    
    def _capture_system_state(self) -> SystemState:
        """
        Capture the current state of the system for analysis.
        
        Returns:
            SystemState snapshot
        """
        active_processes = [
            node_id for node_id, node in self.resource_graph.nodes.items()
            if node.node_type.value == "process"
        ]
        
        resource_allocation = self.resource_graph.get_resource_allocation_state()
        
        pending_requests = {}
        for process_id in active_processes:
            if process_id in self.resource_graph.process_requests:
                pending_requests[process_id] = self.resource_graph.process_requests[process_id].copy()
        
        # Calculate system load based on resource utilization
        total_resources = len([n for n in self.resource_graph.nodes.values() if n.node_type.value == "resource"])
        allocated_resources = len([owner for owner in resource_allocation.values() if owner is not None])
        system_load = allocated_resources / total_resources if total_resources > 0 else 0.0
        
        return SystemState(
            active_processes=active_processes,
            resource_allocation=resource_allocation,
            pending_requests=pending_requests,
            system_load=system_load
        )
    
    def _check_system_capacity(self, system_state: SystemState) -> bool:
        """
        Check if the system has capacity for additional processes.
        
        Args:
            system_state: Current system state
            
        Returns:
            True if system can accept more processes
        """
        # Check system load
        if system_state.system_load > self.max_system_load:
            return False
        
        # Check for too many waiting processes (potential thrashing)
        waiting_processes = len([
            proc for proc, requests in system_state.pending_requests.items()
            if requests
        ])
        
        if waiting_processes > len(system_state.active_processes) * 0.5:
            return False
        
        return True
    
    def _determine_load_decision(self, risk_assessment: DeadlockRisk) -> LoadDecision:
        """
        Determine the load decision based on risk assessment.
        
        Args:
            risk_assessment: The deadlock risk assessment
            
        Returns:
            LoadDecision for the process
        """
        return self.risk_thresholds.get(risk_assessment.risk_level, LoadDecision.REJECT)
    
    def _generate_reasoning(self, decision: LoadDecision, risk: DeadlockRisk, vaccination: Optional[VaccinationResult]) -> str:
        """
        Generate human-readable reasoning for the load decision.
        
        Args:
            decision: The load decision
            risk: The risk assessment
            vaccination: Vaccination result (if applicable)
            
        Returns:
            Reasoning string
        """
        base_reason = f"Risk level: {risk.risk_level.value} (confidence: {risk.confidence:.2f})"
        
        if decision == LoadDecision.ACCEPT:
            return f"Safe to load - {base_reason}"
        elif decision == LoadDecision.ACCEPT_WITH_VACCINATION:
            vaccination_info = ""
            if vaccination and vaccination.success:
                vaccination_info = f" - Applied {vaccination.prevention_strategy.value if vaccination.prevention_strategy else 'vaccination'}"
            return f"Loaded with vaccination{vaccination_info} - {base_reason}"
        elif decision == LoadDecision.DELAY:
            return f"Delayed due to system conditions - {base_reason}"
        elif decision == LoadDecision.REJECT:
            return f"Rejected due to high deadlock risk - {base_reason}"
        else:
            return f"Unknown decision - {base_reason}"
    
    def _sort_processes_for_analysis(self, processes: List[Process]) -> List[Process]:
        """
        Sort processes for optimal analysis order.
        
        Args:
            processes: List of processes to sort
            
        Returns:
            Sorted list of processes
        """
        def process_priority(process: Process) -> Tuple[int, int, int]:
            # Sort by: priority (desc), resource count (asc), complexity (asc)
            resource_count = len(process.manifest.required_resources)
            complexity = len(set(process.manifest.request_order))  # Unique resources in order
            return (-process.manifest.priority, resource_count, complexity)
        
        return sorted(processes, key=process_priority)
    
    def get_system_statistics(self) -> Dict[str, any]:
        """
        Get comprehensive statistics about the proactive analysis system.
        
        Returns:
            Dictionary with system statistics
        """
        total_analyses = len(self.load_history)
        
        if total_analyses == 0:
            return {
                'total_analyses': 0,
                'decisions': {},
                'average_analysis_time': 0.0,
                'rejection_rate': 0.0,
                'vaccination_rate': 0.0
            }
        
        # Count decisions
        decision_counts = {}
        total_analysis_time = 0.0
        
        for analysis in self.load_history:
            decision = analysis.decision.value
            decision_counts[decision] = decision_counts.get(decision, 0) + 1
            total_analysis_time += analysis.analysis_time
        
        # Calculate rates
        rejection_rate = len(self.rejected_processes) / total_analyses
        vaccination_rate = len(self.vaccinated_processes) / total_analyses
        average_analysis_time = total_analysis_time / total_analyses
        
        return {
            'total_analyses': total_analyses,
            'decisions': decision_counts,
            'average_analysis_time': average_analysis_time,
            'rejection_rate': rejection_rate,
            'vaccination_rate': vaccination_rate,
            'rejected_processes': len(self.rejected_processes),
            'vaccinated_processes': len(self.vaccinated_processes),
            'analyzer_stats': self.analyzer.get_detection_statistics(),
            'prevention_stats': self.prevention_engine.get_prevention_statistics()
        }
    
    def reset_statistics(self):
        """Reset all statistics and history."""
        self.load_history.clear()
        self.rejected_processes.clear()
        self.vaccinated_processes.clear()
        self.analyzer.clear_cache()
    
    def configure_risk_thresholds(self, thresholds: Dict[RiskLevel, LoadDecision]):
        """
        Configure risk level thresholds for load decisions.
        
        Args:
            thresholds: Mapping of risk levels to load decisions
        """
        self.risk_thresholds.update(thresholds)
    
    def set_max_system_load(self, max_load: float):
        """
        Set the maximum allowed system load.
        
        Args:
            max_load: Maximum system load (0.0 to 1.0)
        """
        if not 0.0 <= max_load <= 1.0:
            raise ValueError("Max system load must be between 0.0 and 1.0")
        self.max_system_load = max_load