"""
Performance metrics collection and analysis system.

This module implements comprehensive metrics tracking for deadlock prevention
effectiveness, system throughput, and performance comparison between traditional
and vaccination approaches.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
import time
import threading
import json
from collections import defaultdict, deque

from .models import Process, ResourceGraph
from .analyzer import Cycle, DeadlockRisk, RiskLevel
from .prevention import VaccinationResult, PreventionRule


class MetricType(Enum):
    """Types of metrics collected by the system."""
    DEADLOCK_PREVENTION = "deadlock_prevention"
    THROUGHPUT = "throughput"
    OVERHEAD = "overhead"
    RESOURCE_UTILIZATION = "resource_utilization"
    SYSTEM_PERFORMANCE = "system_performance"


@dataclass
class MetricSnapshot:
    """A single metric measurement at a point in time."""
    timestamp: float
    metric_type: MetricType
    value: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PerformanceMetrics:
    """
    Comprehensive performance metrics for the deadlock vaccination system.
    
    Attributes:
        deadlocks_prevented: Number of deadlocks prevented through vaccination
        throughput: System throughput in processes per second
        analysis_overhead: Analysis overhead in milliseconds
        memory_usage: Memory usage in MB
        prevention_success_rate: Success rate of prevention measures
        comparison_baseline: Metrics from traditional deadlock detection
    """
    deadlocks_prevented: int = 0
    throughput: float = 0.0
    analysis_overhead: float = 0.0
    memory_usage: float = 0.0
    prevention_success_rate: float = 0.0
    comparison_baseline: Optional['TraditionalMetrics'] = None
    
    # Additional detailed metrics
    total_processes_analyzed: int = 0
    total_processes_completed: int = 0
    average_process_completion_time: float = 0.0
    resource_utilization_rate: float = 0.0
    vaccination_overhead: float = 0.0
    
    # Time-based metrics
    measurement_start_time: float = field(default_factory=time.time)
    measurement_duration: float = 0.0
    
    def update_measurement_duration(self):
        """Update the measurement duration to current time."""
        self.measurement_duration = time.time() - self.measurement_start_time
    
    def calculate_throughput(self) -> float:
        """Calculate current throughput in processes per second."""
        if self.measurement_duration > 0:
            return self.total_processes_completed / self.measurement_duration
        return 0.0
    
    def calculate_prevention_success_rate(self, total_prevention_attempts: int) -> float:
        """Calculate the success rate of prevention measures."""
        if total_prevention_attempts > 0:
            return self.deadlocks_prevented / total_prevention_attempts
        return 0.0


@dataclass
class TraditionalMetrics:
    """Metrics for traditional deadlock detection approach."""
    deadlocks_detected: int = 0
    detection_time: float = 0.0
    recovery_time: float = 0.0
    processes_terminated: int = 0
    rollbacks_performed: int = 0
    system_downtime: float = 0.0


class MetricsCollector:
    """
    Collects and aggregates performance metrics in real-time.
    
    This class tracks various performance indicators and provides
    real-time updates for dashboard display and analysis export.
    """
    
    def __init__(self, collection_interval: float = 1.0):
        """
        Initialize the metrics collector.
        
        Args:
            collection_interval: How often to collect metrics (in seconds)
        """
        self.collection_interval = collection_interval
        self.metrics = PerformanceMetrics()
        self.traditional_metrics = TraditionalMetrics()
        
        # Real-time data storage
        self.metric_history: Dict[MetricType, deque] = {
            metric_type: deque(maxlen=1000) for metric_type in MetricType
        }
        
        # Process tracking
        self.active_processes: Dict[str, Process] = {}
        self.completed_processes: List[Process] = []
        self.process_start_times: Dict[str, float] = {}
        self.process_completion_times: Dict[str, float] = {}
        
        # Prevention tracking
        self.prevention_attempts: List[VaccinationResult] = []
        self.active_prevention_rules: List[PreventionRule] = []
        self.prevented_cycles: List[Cycle] = []
        
        # Traditional detection simulation
        self.simulated_traditional_cycles: List[Cycle] = []
        self.traditional_detection_times: List[float] = []
        
        # Collection thread
        self.collection_thread: Optional[threading.Thread] = None
        self.collecting = False
        self.lock = threading.Lock()
        
        # Callbacks for real-time updates
        self.update_callbacks: List[callable] = []
    
    def start_collection(self):
        """Start real-time metrics collection."""
        if self.collecting:
            return
        
        self.collecting = True
        self.metrics.measurement_start_time = time.time()
        
        self.collection_thread = threading.Thread(
            target=self._collection_loop, daemon=True
        )
        self.collection_thread.start()
    
    def stop_collection(self):
        """Stop metrics collection."""
        self.collecting = False
        if self.collection_thread and self.collection_thread.is_alive():
            self.collection_thread.join(timeout=2.0)
    
    def record_process_start(self, process: Process):
        """Record the start of a process."""
        with self.lock:
            self.active_processes[process.pid] = process
            self.process_start_times[process.pid] = time.time()
            self.metrics.total_processes_analyzed += 1
    
    def record_process_completion(self, process: Process):
        """Record the completion of a process."""
        with self.lock:
            if process.pid in self.active_processes:
                del self.active_processes[process.pid]
            
            self.completed_processes.append(process)
            completion_time = time.time()
            self.process_completion_times[process.pid] = completion_time
            
            # Update completion metrics
            self.metrics.total_processes_completed += 1
            
            # Calculate average completion time
            if process.pid in self.process_start_times:
                execution_time = completion_time - self.process_start_times[process.pid]
                total_time = (self.metrics.average_process_completion_time * 
                             (self.metrics.total_processes_completed - 1) + execution_time)
                self.metrics.average_process_completion_time = (
                    total_time / self.metrics.total_processes_completed
                )
    
    def record_vaccination_attempt(self, result: VaccinationResult):
        """Record a vaccination attempt and its result."""
        with self.lock:
            self.prevention_attempts.append(result)
            
            if result.success:
                self.metrics.deadlocks_prevented += 1
                
                # Record prevention rules
                if result.rules_applied:
                    self.active_prevention_rules.extend(result.rules_applied)
    
    def record_prevented_cycle(self, cycle: Cycle):
        """Record a cycle that was prevented by vaccination."""
        with self.lock:
            self.prevented_cycles.append(cycle)
    
    def record_traditional_detection(self, cycle: Cycle, detection_time: float):
        """Record a traditional deadlock detection event for comparison."""
        with self.lock:
            self.simulated_traditional_cycles.append(cycle)
            self.traditional_detection_times.append(detection_time)
            self.traditional_metrics.deadlocks_detected += 1
            self.traditional_metrics.detection_time += detection_time
    
    def record_analysis_overhead(self, overhead_ms: float):
        """Record analysis overhead measurement."""
        with self.lock:
            # Update running average
            current_count = len(self.metric_history[MetricType.OVERHEAD])
            if current_count > 0:
                current_avg = self.metrics.analysis_overhead
                self.metrics.analysis_overhead = (
                    (current_avg * current_count + overhead_ms) / (current_count + 1)
                )
            else:
                self.metrics.analysis_overhead = overhead_ms
            
            # Add to history
            self._add_metric_snapshot(MetricType.OVERHEAD, overhead_ms)
    
    def record_memory_usage(self, memory_mb: float):
        """Record current memory usage."""
        with self.lock:
            self.metrics.memory_usage = memory_mb
            self._add_metric_snapshot(MetricType.SYSTEM_PERFORMANCE, memory_mb, 
                                    {"metric": "memory_usage"})
    
    def update_resource_utilization(self, resource_graph: ResourceGraph):
        """Update resource utilization metrics based on current graph state."""
        with self.lock:
            total_resources = len([n for n in resource_graph.nodes.values() 
                                 if n.node_type.value == "resource"])
            
            if total_resources > 0:
                allocated_resources = len([owner for owner in 
                                         resource_graph.resource_owners.values() 
                                         if owner is not None])
                utilization = allocated_resources / total_resources
                self.metrics.resource_utilization_rate = utilization
                
                self._add_metric_snapshot(MetricType.RESOURCE_UTILIZATION, utilization)
    
    def get_current_metrics(self) -> PerformanceMetrics:
        """Get the current performance metrics snapshot."""
        with self.lock:
            # Update calculated fields
            self.metrics.update_measurement_duration()
            self.metrics.throughput = self.metrics.calculate_throughput()
            
            if self.prevention_attempts:
                success_count = len([r for r in self.prevention_attempts if r.success])
                self.metrics.prevention_success_rate = success_count / len(self.prevention_attempts)
            
            # Create a copy to avoid race conditions
            return PerformanceMetrics(
                deadlocks_prevented=self.metrics.deadlocks_prevented,
                throughput=self.metrics.throughput,
                analysis_overhead=self.metrics.analysis_overhead,
                memory_usage=self.metrics.memory_usage,
                prevention_success_rate=self.metrics.prevention_success_rate,
                comparison_baseline=self._get_traditional_metrics_copy(),
                total_processes_analyzed=self.metrics.total_processes_analyzed,
                total_processes_completed=self.metrics.total_processes_completed,
                average_process_completion_time=self.metrics.average_process_completion_time,
                resource_utilization_rate=self.metrics.resource_utilization_rate,
                vaccination_overhead=self.metrics.vaccination_overhead,
                measurement_start_time=self.metrics.measurement_start_time,
                measurement_duration=self.metrics.measurement_duration
            )
    
    def get_metric_history(self, metric_type: MetricType, 
                          last_n_points: Optional[int] = None) -> List[MetricSnapshot]:
        """Get historical data for a specific metric type."""
        with self.lock:
            history = list(self.metric_history[metric_type])
            if last_n_points:
                return history[-last_n_points:]
            return history
    
    def get_comparison_data(self) -> Dict[str, Any]:
        """Get comparison data between vaccination and traditional approaches."""
        with self.lock:
            vaccination_data = {
                'deadlocks_prevented': self.metrics.deadlocks_prevented,
                'prevention_success_rate': self.metrics.prevention_success_rate,
                'average_overhead': self.metrics.analysis_overhead,
                'throughput': self.metrics.throughput,
                'total_processes': self.metrics.total_processes_completed
            }
            
            traditional_data = {
                'deadlocks_detected': self.traditional_metrics.deadlocks_detected,
                'average_detection_time': (
                    self.traditional_metrics.detection_time / 
                    max(1, self.traditional_metrics.deadlocks_detected)
                ),
                'processes_terminated': self.traditional_metrics.processes_terminated,
                'system_downtime': self.traditional_metrics.system_downtime,
                'rollbacks_performed': self.traditional_metrics.rollbacks_performed
            }
            
            return {
                'vaccination': vaccination_data,
                'traditional': traditional_data,
                'comparison_timestamp': time.time()
            }
    
    def export_metrics(self, filepath: str, format: str = 'json'):
        """
        Export collected metrics to a file for research analysis.
        
        Args:
            filepath: Path to save the metrics file
            format: Export format ('json' or 'csv')
        """
        with self.lock:
            export_data = {
                'collection_metadata': {
                    'start_time': self.metrics.measurement_start_time,
                    'duration': self.metrics.measurement_duration,
                    'collection_interval': self.collection_interval,
                    'export_timestamp': time.time()
                },
                'performance_metrics': {
                    'deadlocks_prevented': self.metrics.deadlocks_prevented,
                    'throughput': self.metrics.throughput,
                    'analysis_overhead': self.metrics.analysis_overhead,
                    'memory_usage': self.metrics.memory_usage,
                    'prevention_success_rate': self.metrics.prevention_success_rate,
                    'total_processes_analyzed': self.metrics.total_processes_analyzed,
                    'total_processes_completed': self.metrics.total_processes_completed,
                    'average_process_completion_time': self.metrics.average_process_completion_time,
                    'resource_utilization_rate': self.metrics.resource_utilization_rate
                },
                'traditional_comparison': {
                    'deadlocks_detected': self.traditional_metrics.deadlocks_detected,
                    'detection_time': self.traditional_metrics.detection_time,
                    'recovery_time': self.traditional_metrics.recovery_time,
                    'processes_terminated': self.traditional_metrics.processes_terminated,
                    'rollbacks_performed': self.traditional_metrics.rollbacks_performed,
                    'system_downtime': self.traditional_metrics.system_downtime
                },
                'metric_history': {
                    metric_type.value: [
                        {
                            'timestamp': snapshot.timestamp,
                            'value': snapshot.value,
                            'metadata': snapshot.metadata
                        }
                        for snapshot in self.metric_history[metric_type]
                    ]
                    for metric_type in MetricType
                },
                'prevention_attempts': [
                    {
                        'success': attempt.success,
                        'strategy': attempt.prevention_strategy.value if attempt.prevention_strategy else None,
                        'confidence': attempt.confidence,
                        'rules_count': len(attempt.rules_applied),
                        'message': attempt.message
                    }
                    for attempt in self.prevention_attempts
                ],
                'prevented_cycles': [
                    {
                        'nodes': cycle.nodes,
                        'processes': cycle.processes,
                        'resources': cycle.resources,
                        'detection_time': cycle.detection_time
                    }
                    for cycle in self.prevented_cycles
                ]
            }
            
            if format.lower() == 'json':
                with open(filepath, 'w') as f:
                    json.dump(export_data, f, indent=2, default=str)
            elif format.lower() == 'csv':
                self._export_to_csv(export_data, filepath)
            else:
                raise ValueError(f"Unsupported export format: {format}")
    
    def add_update_callback(self, callback: callable):
        """Add a callback to be called when metrics are updated."""
        self.update_callbacks.append(callback)
    
    def reset_metrics(self):
        """Reset all collected metrics."""
        with self.lock:
            self.metrics = PerformanceMetrics()
            self.traditional_metrics = TraditionalMetrics()
            
            for metric_type in MetricType:
                self.metric_history[metric_type].clear()
            
            self.active_processes.clear()
            self.completed_processes.clear()
            self.process_start_times.clear()
            self.process_completion_times.clear()
            self.prevention_attempts.clear()
            self.active_prevention_rules.clear()
            self.prevented_cycles.clear()
            self.simulated_traditional_cycles.clear()
            self.traditional_detection_times.clear()
    
    def _collection_loop(self):
        """Main collection loop running in separate thread."""
        while self.collecting:
            try:
                self._collect_periodic_metrics()
                self._notify_update_callbacks()
                time.sleep(self.collection_interval)
            except Exception as e:
                print(f"Error in metrics collection: {e}")
    
    def _collect_periodic_metrics(self):
        """Collect metrics that need periodic sampling."""
        with self.lock:
            # Update throughput
            self.metrics.update_measurement_duration()
            current_throughput = self.metrics.calculate_throughput()
            self._add_metric_snapshot(MetricType.THROUGHPUT, current_throughput)
            
            # Update prevention success rate
            if self.prevention_attempts:
                success_count = len([r for r in self.prevention_attempts if r.success])
                success_rate = success_count / len(self.prevention_attempts)
                self._add_metric_snapshot(MetricType.DEADLOCK_PREVENTION, success_rate)
    
    def _add_metric_snapshot(self, metric_type: MetricType, value: float, 
                           metadata: Optional[Dict[str, Any]] = None):
        """Add a metric snapshot to the history."""
        snapshot = MetricSnapshot(
            timestamp=time.time(),
            metric_type=metric_type,
            value=value,
            metadata=metadata or {}
        )
        self.metric_history[metric_type].append(snapshot)
    
    def _get_traditional_metrics_copy(self) -> TraditionalMetrics:
        """Get a copy of traditional metrics."""
        return TraditionalMetrics(
            deadlocks_detected=self.traditional_metrics.deadlocks_detected,
            detection_time=self.traditional_metrics.detection_time,
            recovery_time=self.traditional_metrics.recovery_time,
            processes_terminated=self.traditional_metrics.processes_terminated,
            rollbacks_performed=self.traditional_metrics.rollbacks_performed,
            system_downtime=self.traditional_metrics.system_downtime
        )
    
    def _notify_update_callbacks(self):
        """Notify all registered update callbacks."""
        for callback in self.update_callbacks:
            try:
                callback()
            except Exception as e:
                print(f"Error in update callback: {e}")
    
    def _export_to_csv(self, data: Dict[str, Any], filepath: str):
        """Export metrics data to CSV format."""
        import csv
        
        # Create CSV with flattened metrics data
        with open(filepath, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write headers
            writer.writerow(['Metric', 'Value', 'Category'])
            
            # Write performance metrics
            for key, value in data['performance_metrics'].items():
                writer.writerow([key, value, 'vaccination'])
            
            # Write traditional metrics
            for key, value in data['traditional_comparison'].items():
                writer.writerow([key, value, 'traditional'])
            
            # Write time series data
            for metric_type, snapshots in data['metric_history'].items():
                for snapshot in snapshots:
                    writer.writerow([
                        f"{metric_type}_timeseries",
                        snapshot['value'],
                        f"timeseries_{snapshot['timestamp']}"
                    ])


class TraditionalDeadlockSimulator:
    """
    Simulates traditional deadlock detection for comparison purposes.
    
    This class runs alongside the vaccination system to provide
    baseline metrics for performance comparison.
    """
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.simulated_processes: Dict[str, Process] = {}
        self.simulated_graph = ResourceGraph()
        self.detection_enabled = True
    
    def simulate_process_execution(self, process: Process):
        """
        Simulate how a process would execute under traditional detection.
        
        Args:
            process: The process to simulate
        """
        if not self.detection_enabled:
            return
        
        # Add process to simulated environment
        self.simulated_processes[process.pid] = process
        
        try:
            # Only add process if it doesn't already exist
            if process.pid not in self.simulated_graph.nodes:
                self.simulated_graph.add_process_node(process)
            
            # Add required resources
            for resource_id in process.manifest.required_resources:
                if resource_id not in self.simulated_graph.nodes:
                    self.simulated_graph.add_resource_node(resource_id)
            
            # Simulate resource requests
            self._simulate_resource_requests(process)
            
        except Exception as e:
            print(f"Error in traditional simulation for {process.pid}: {e}")
    
    def _simulate_resource_requests(self, process: Process):
        """Simulate the resource request sequence for a process."""
        for resource_id in process.manifest.request_order:
            # Simulate request
            start_time = time.time()
            
            try:
                self.simulated_graph.request_resource(process.pid, resource_id)
                
                # Check for deadlocks after each request
                cycle_lists = self.simulated_graph.detect_cycles()
                
                if cycle_lists:
                    detection_time = (time.time() - start_time) * 1000  # Convert to ms
                    
                    # Convert cycle lists to Cycle objects
                    from .analyzer import Cycle
                    cycles = []
                    for cycle_nodes in cycle_lists:
                        # Separate processes and resources
                        processes = []
                        resources = []
                        for node_id in cycle_nodes[:-1]:  # Exclude duplicate last node
                            if node_id in self.simulated_graph.nodes:
                                node = self.simulated_graph.nodes[node_id]
                                if node.node_type.value == "process":
                                    processes.append(node_id)
                                elif node.node_type.value == "resource":
                                    resources.append(node_id)
                        
                        cycle = Cycle(nodes=cycle_nodes)
                        cycle.processes = processes
                        cycle.resources = resources
                        cycles.append(cycle)
                    
                    # Record traditional detection
                    for cycle in cycles:
                        self.metrics_collector.record_traditional_detection(
                            cycle, detection_time
                        )
                    
                    # Simulate recovery (process termination)
                    self._simulate_deadlock_recovery(cycles)
                    break
                    
            except Exception as e:
                print(f"Error simulating request for {resource_id}: {e}")
    
    def _simulate_deadlock_recovery(self, cycles: List[Cycle]):
        """Simulate traditional deadlock recovery mechanisms."""
        recovery_start = time.time()
        
        # Simulate process termination (choose victim from cycle)
        for cycle in cycles:
            if cycle.processes:
                victim_process = cycle.processes[0]  # Simple victim selection
                
                # Record termination
                self.metrics_collector.traditional_metrics.processes_terminated += 1
                
                # Remove from simulation
                if victim_process in self.simulated_processes:
                    self.simulated_graph.remove_process(victim_process)
                    del self.simulated_processes[victim_process]
        
        # Record recovery time
        recovery_time = (time.time() - recovery_start) * 1000
        self.metrics_collector.traditional_metrics.recovery_time += recovery_time
        
        # Simulate system downtime
        downtime = recovery_time + 100  # Additional overhead
        self.metrics_collector.traditional_metrics.system_downtime += downtime
    
    def enable_simulation(self):
        """Enable traditional detection simulation."""
        self.detection_enabled = True
    
    def disable_simulation(self):
        """Disable traditional detection simulation."""
        self.detection_enabled = False
    
    def reset_simulation(self):
        """Reset the simulation state."""
        self.simulated_processes.clear()
        self.simulated_graph = ResourceGraph()