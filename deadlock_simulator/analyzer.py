"""
Deadlock analysis and cycle detection engine.

This module implements the core deadlock detection algorithms using DFS-based
cycle detection and provides proactive analysis capabilities for process manifests.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from enum import Enum
import time
from .models import Process, ResourceManifest, ResourceGraph, NodeType


class RiskLevel(Enum):
    """Enumeration of deadlock risk levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Cycle:
    """
    Represents a detected cycle in the resource graph.
    
    Attributes:
        nodes: List of node IDs forming the cycle
        processes: Process IDs involved in the cycle
        resources: Resource IDs involved in the cycle
        detection_time: When the cycle was detected
    """
    nodes: List[str]
    processes: List[str] = field(default_factory=list)
    resources: List[str] = field(default_factory=list)
    detection_time: float = field(default_factory=time.time)
    
    def __post_init__(self):
        """Categorize nodes into processes and resources."""
        # This will be populated by the analyzer based on node types
        pass


@dataclass
class DeadlockRisk:
    """
    Assessment of deadlock risk for a process or system state.
    
    Attributes:
        risk_level: Assessed risk level
        involved_processes: Process IDs that would be involved
        involved_resources: Resource IDs that would be involved
        predicted_cycle: Predicted cycle if deadlock occurs
        confidence: Confidence level of the prediction (0.0 to 1.0)
        analysis_time: When the analysis was performed
    """
    risk_level: RiskLevel
    involved_processes: List[str]
    involved_resources: List[str]
    predicted_cycle: Optional[List[str]] = None
    confidence: float = 0.0
    analysis_time: float = field(default_factory=time.time)


@dataclass
class PredictionResult:
    """
    Result of deadlock prediction analysis.
    
    Attributes:
        will_deadlock: Whether a deadlock is predicted
        risk: Risk assessment details
        prevention_needed: Whether prevention measures are required
        suggested_actions: List of suggested prevention actions
    """
    will_deadlock: bool
    risk: DeadlockRisk
    prevention_needed: bool = False
    suggested_actions: List[str] = field(default_factory=list)


class DeadlockAnalyzer:
    """
    Implements deadlock detection and prediction using graph algorithms.
    
    This analyzer uses DFS-based cycle detection to identify current deadlocks
    and predictive analysis to assess future deadlock risks when new processes
    are added to the system.
    """
    
    def __init__(self, resource_graph: ResourceGraph):
        """
        Initialize the deadlock analyzer.
        
        Args:
            resource_graph: The resource graph to analyze
        """
        self.resource_graph = resource_graph
        self.detection_history: List[Cycle] = []
        self.analysis_cache: Dict[str, DeadlockRisk] = {}
        
    def analyze_process_addition(self, process: Process) -> DeadlockRisk:
        """
        Analyze the risk of adding a new process to the system.
        
        This method performs proactive analysis by simulating the addition
        of a process and its resource requests to predict potential deadlocks.
        
        Args:
            process: The process to analyze
            
        Returns:
            DeadlockRisk assessment for adding this process
        """
        # Create a cache key for this analysis
        cache_key = self._generate_cache_key(process)
        if cache_key in self.analysis_cache:
            return self.analysis_cache[cache_key]
        
        # Simulate adding the process to the graph
        original_state = self._capture_graph_state()
        
        try:
            # Add process node to graph only if it doesn't exist
            if process.pid not in self.resource_graph.nodes:
                self.resource_graph.add_process_node(process)
            
            # Add resource nodes if they don't exist
            for resource_id in process.manifest.required_resources:
                if resource_id not in self.resource_graph.nodes:
                    self.resource_graph.add_resource_node(resource_id)
            
            # Simulate the process's resource requests
            risk = self._simulate_process_execution(process)
            
            # Cache the result
            self.analysis_cache[cache_key] = risk
            
            return risk
            
        finally:
            # Restore original graph state
            self._restore_graph_state(original_state)
    
    def detect_current_cycles(self) -> List[Cycle]:
        """
        Detect all cycles currently present in the resource graph.
        
        Uses DFS-based cycle detection to find all strongly connected
        components that represent deadlock situations.
        
        Returns:
            List of detected cycles
        """
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs_cycle_detection(node_id: str, path: List[str]) -> None:
            """DFS helper for cycle detection with path tracking."""
            if node_id in rec_stack:
                # Found a cycle - extract it from the path
                try:
                    cycle_start_idx = path.index(node_id)
                    cycle_nodes = path[cycle_start_idx:] + [node_id]
                    
                    # Create cycle object with categorized nodes
                    cycle = self._create_cycle_object(cycle_nodes)
                    cycles.append(cycle)
                except ValueError:
                    # Node not in path (shouldn't happen, but handle gracefully)
                    pass
                return
            
            if node_id in visited:
                return
            
            visited.add(node_id)
            rec_stack.add(node_id)
            
            # Explore all outgoing edges
            for neighbor in self.resource_graph.edges.get(node_id, []):
                new_path = path + [node_id]
                dfs_cycle_detection(neighbor, new_path)
            
            rec_stack.remove(node_id)
        
        # Start DFS from all unvisited nodes
        for node_id in self.resource_graph.nodes:
            if node_id not in visited:
                dfs_cycle_detection(node_id, [])
        
        # Update detection history
        self.detection_history.extend(cycles)
        
        return cycles
    
    def predict_future_deadlock(self, process: Process) -> PredictionResult:
        """
        Predict if adding a process will cause future deadlocks.
        
        This method performs comprehensive analysis including:
        - Current system state assessment
        - Resource conflict prediction
        - Circular wait condition analysis
        
        Args:
            process: The process to analyze
            
        Returns:
            PredictionResult with deadlock prediction and recommendations
        """
        # Analyze the risk of adding this process
        risk = self.analyze_process_addition(process)
        
        # Determine if deadlock will occur
        will_deadlock = risk.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]
        
        # Determine if prevention is needed
        prevention_needed = risk.risk_level in [RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]
        
        # Generate suggested actions based on risk level
        suggested_actions = self._generate_prevention_suggestions(risk)
        
        return PredictionResult(
            will_deadlock=will_deadlock,
            risk=risk,
            prevention_needed=prevention_needed,
            suggested_actions=suggested_actions
        )
    
    def _simulate_process_execution(self, process: Process) -> DeadlockRisk:
        """
        Simulate the execution of a process to assess deadlock risk.
        
        Args:
            process: The process to simulate
            
        Returns:
            DeadlockRisk assessment
        """
        involved_processes = [process.pid]
        involved_resources = process.manifest.required_resources.copy()
        risk_level = RiskLevel.LOW
        confidence = 0.0
        predicted_cycle = None
        
        # First, check for potential circular wait conditions before simulation
        existing_processes = [
            node_id for node_id, node in self.resource_graph.nodes.items()
            if node.node_type == NodeType.PROCESS and node_id != process.pid
        ]
        
        for existing_pid in existing_processes:
            existing_node = self.resource_graph.nodes[existing_pid]
            existing_process = existing_node.metadata.get("process")
            if existing_process:
                # Check for resource overlap and ordering conflicts
                process_resources = set(process.manifest.required_resources)
                existing_resources = set(existing_process.manifest.required_resources)
                common_resources = process_resources.intersection(existing_resources)
                
                if len(common_resources) >= 2:
                    # Check if ordering could create circular wait
                    process_order = {res: i for i, res in enumerate(process.manifest.request_order)}
                    existing_order = {res: i for i, res in enumerate(existing_process.manifest.request_order)}
                    
                    # Look for ordering conflicts
                    for res1 in common_resources:
                        for res2 in common_resources:
                            if res1 != res2 and res1 in process_order and res2 in process_order:
                                if res1 in existing_order and res2 in existing_order:
                                    process_first = process_order[res1] < process_order[res2]
                                    existing_first = existing_order[res1] < existing_order[res2]
                                    if process_first != existing_first:
                                        risk_level = RiskLevel.HIGH
                                        confidence = 0.8
                                        involved_processes.append(existing_pid)
                                        predicted_cycle = [process.pid, res1, existing_pid, res2, process.pid]
        
        # Simulate each resource request in order
        for i, resource_id in enumerate(process.manifest.request_order):
            # Check if resource is currently held
            current_owner = self.resource_graph.resource_owners.get(resource_id)
            
            if current_owner is not None:
                # Resource is held - simulate waiting
                self.resource_graph.request_resource(process.pid, resource_id)
                
                # Check for cycles after this request
                cycles = self.detect_current_cycles()
                
                if cycles:
                    # Found a cycle involving this process
                    for cycle in cycles:
                        if process.pid in cycle.processes:
                            risk_level = RiskLevel.CRITICAL
                            confidence = 1.0
                            predicted_cycle = cycle.nodes
                            involved_processes.extend(cycle.processes)
                            involved_resources.extend(cycle.resources)
                            break
                    break
                else:
                    # No immediate cycle, but assess risk based on dependencies
                    risk_assessment = self._assess_dependency_risk(process, resource_id, i)
                    current_risk_level = RiskLevel(risk_assessment)
                    if self._risk_level_value(current_risk_level) > self._risk_level_value(risk_level):
                        risk_level = current_risk_level
                        confidence = min(confidence + 0.2, 0.8)
                        if current_owner not in involved_processes:
                            involved_processes.append(current_owner)
            else:
                # Resource is available - simulate allocation
                self.resource_graph.allocate_resource(process.pid, resource_id)
        
        # Remove duplicate entries
        involved_processes = list(set(involved_processes))
        involved_resources = list(set(involved_resources))
        
        return DeadlockRisk(
            risk_level=risk_level,
            involved_processes=involved_processes,
            involved_resources=involved_resources,
            predicted_cycle=predicted_cycle,
            confidence=confidence
        )
    
    def _risk_level_value(self, risk_level: RiskLevel) -> int:
        """Convert risk level to numeric value for comparison."""
        risk_values = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3
        }
        return risk_values.get(risk_level, 0)
    
    def _assess_dependency_risk(self, process: Process, resource_id: str, request_index: int) -> str:
        """
        Assess the risk level based on resource dependencies.
        
        Args:
            process: The process making the request
            resource_id: The resource being requested
            request_index: Index of this request in the process's order
            
        Returns:
            Risk level as string
        """
        current_owner = self.resource_graph.resource_owners.get(resource_id)
        if not current_owner:
            return RiskLevel.LOW.value
        
        # Check if the current owner needs resources that this process might hold
        owner_node = self.resource_graph.nodes.get(current_owner)
        if not owner_node or owner_node.node_type != NodeType.PROCESS:
            return RiskLevel.LOW.value
        
        owner_process = owner_node.metadata.get("process")
        if not owner_process:
            return RiskLevel.LOW.value
        
        # Check for potential circular dependencies
        remaining_resources = process.manifest.request_order[request_index + 1:]
        owner_needed_resources = set(owner_process.manifest.required_resources) - owner_process.held_resources
        
        # If owner needs resources that this process will hold, there's risk
        if owner_needed_resources.intersection(set(remaining_resources)):
            return RiskLevel.HIGH.value
        
        # Check for reverse dependency (circular wait potential)
        process_resources = set(process.manifest.required_resources)
        owner_resources = set(owner_process.manifest.required_resources)
        
        # If there's overlap in required resources with different ordering, it's risky
        if len(process_resources.intersection(owner_resources)) > 1:
            # Check if the ordering could create a cycle
            process_order = {res: i for i, res in enumerate(process.manifest.request_order)}
            owner_order = {res: i for i, res in enumerate(owner_process.manifest.request_order)}
            
            common_resources = list(process_resources.intersection(owner_resources))
            if len(common_resources) >= 2:
                # Check if ordering is different (potential for circular wait)
                for i in range(len(common_resources) - 1):
                    res1, res2 = common_resources[i], common_resources[i + 1]
                    if (res1 in process_order and res2 in process_order and 
                        res1 in owner_order and res2 in owner_order):
                        process_first = process_order[res1] < process_order[res2]
                        owner_first = owner_order[res1] < owner_order[res2]
                        if process_first != owner_first:
                            return RiskLevel.HIGH.value
        
        # Check for indirect dependencies through other processes
        if self._check_indirect_dependencies(process, current_owner):
            return RiskLevel.MEDIUM.value
        
        return RiskLevel.LOW.value
    
    def _check_indirect_dependencies(self, process: Process, owner_process_id: str) -> bool:
        """
        Check for indirect dependencies that could lead to deadlock.
        
        Args:
            process: The requesting process
            owner_process_id: The process currently owning the resource
            
        Returns:
            True if indirect dependencies exist
        """
        # This is a simplified check - in a full implementation,
        # this would perform more sophisticated dependency analysis
        waiting_processes = self.resource_graph.get_waiting_processes()
        
        # If there are multiple waiting processes, risk increases
        return len(waiting_processes) > 1
    
    def _create_cycle_object(self, cycle_nodes: List[str]) -> Cycle:
        """
        Create a Cycle object from a list of node IDs.
        
        Args:
            cycle_nodes: List of node IDs forming the cycle
            
        Returns:
            Cycle object with categorized nodes
        """
        processes = []
        resources = []
        
        for node_id in cycle_nodes[:-1]:  # Exclude duplicate last node
            node = self.resource_graph.nodes.get(node_id)
            if node:
                if node.node_type == NodeType.PROCESS:
                    processes.append(node_id)
                elif node.node_type == NodeType.RESOURCE:
                    resources.append(node_id)
        
        cycle = Cycle(nodes=cycle_nodes)
        cycle.processes = processes
        cycle.resources = resources
        
        return cycle
    
    def _generate_cache_key(self, process: Process) -> str:
        """Generate a cache key for process analysis."""
        # Create a key based on process requirements and current graph state
        resource_state = tuple(sorted(self.resource_graph.resource_owners.items()))
        process_key = f"{process.pid}:{':'.join(process.manifest.request_order)}"
        return f"{process_key}:{hash(resource_state)}"
    
    def _capture_graph_state(self) -> Dict:
        """Capture the current state of the resource graph."""
        return {
            'nodes': dict(self.resource_graph.nodes),
            'edges': dict(self.resource_graph.edges),
            'resource_owners': dict(self.resource_graph.resource_owners),
            'process_requests': dict(self.resource_graph.process_requests)
        }
    
    def _restore_graph_state(self, state: Dict):
        """Restore the resource graph to a previous state."""
        self.resource_graph.nodes = state['nodes']
        self.resource_graph.edges = state['edges']
        self.resource_graph.resource_owners = state['resource_owners']
        self.resource_graph.process_requests = state['process_requests']
    
    def _generate_prevention_suggestions(self, risk: DeadlockRisk) -> List[str]:
        """
        Generate prevention suggestions based on risk assessment.
        
        Args:
            risk: The risk assessment
            
        Returns:
            List of suggested prevention actions
        """
        suggestions = []
        
        if risk.risk_level == RiskLevel.CRITICAL:
            suggestions.extend([
                "Reject process - high deadlock probability",
                "Modify resource request order",
                "Implement resource preemption"
            ])
        elif risk.risk_level == RiskLevel.HIGH:
            suggestions.extend([
                "Delay process execution",
                "Modify resource allocation order",
                "Implement timeout mechanisms"
            ])
        elif risk.risk_level == RiskLevel.MEDIUM:
            suggestions.extend([
                "Monitor closely during execution",
                "Consider alternative resource allocation"
            ])
        else:
            suggestions.append("Proceed with normal execution")
        
        return suggestions
    
    def get_detection_statistics(self) -> Dict[str, any]:
        """Get statistics about deadlock detection performance."""
        return {
            'total_cycles_detected': len(self.detection_history),
            'cache_size': len(self.analysis_cache),
            'recent_detections': len([c for c in self.detection_history 
                                    if time.time() - c.detection_time < 60])
        }
    
    def clear_cache(self):
        """Clear the analysis cache."""
        self.analysis_cache.clear()