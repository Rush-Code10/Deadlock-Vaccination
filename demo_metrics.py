#!/usr/bin/env python3
"""
Demo script for the metrics collection system.

This script demonstrates the metrics collection and dashboard functionality
without requiring the full GUI.
"""

import time
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.models import ResourceGraph
from deadlock_simulator.workload_generator import WorkloadGenerator
from deadlock_simulator.proactive_system import ProactiveAnalysisSystem
from deadlock_simulator.metrics import MetricsCollector, TraditionalDeadlockSimulator


def demo_metrics_collection():
    """Demonstrate metrics collection functionality."""
    print("=== Deadlock Vaccination Simulator - Metrics Demo ===\n")
    
    # Initialize components
    resource_graph = ResourceGraph()
    proactive_system = ProactiveAnalysisSystem(resource_graph)
    workload_generator = WorkloadGenerator()
    metrics_collector = MetricsCollector(collection_interval=0.5)
    traditional_simulator = TraditionalDeadlockSimulator(metrics_collector)
    
    print("1. Starting metrics collection...")
    metrics_collector.start_collection()
    
    # Generate and analyze workloads
    print("2. Generating mixed workload...")
    processes = workload_generator.generate_mixed_workload(3, 2)
    
    print(f"   Generated {len(processes)} processes:")
    for process in processes:
        print(f"   - {process.pid}: {process.manifest.required_resources}")
        metrics_collector.record_process_start(process)
        traditional_simulator.simulate_process_execution(process)
    
    # Perform proactive analysis
    print("\n3. Performing proactive analysis...")
    start_time = time.time()
    analyses = proactive_system.batch_analyze_processes(processes)
    analysis_time = (time.time() - start_time) * 1000
    
    metrics_collector.record_analysis_overhead(analysis_time)
    
    prevention_count = 0
    for analysis in analyses:
        print(f"   - {analysis.process_id}: {analysis.decision.value}")
        if analysis.vaccination_result:
            metrics_collector.record_vaccination_attempt(analysis.vaccination_result)
            if analysis.vaccination_result.success:
                prevention_count += 1
    
    print(f"   Analysis completed in {analysis_time:.2f}ms")
    print(f"   Prevented {prevention_count} potential deadlocks")
    
    # Simulate process execution
    print("\n4. Simulating process execution...")
    for i, process in enumerate(processes):
        time.sleep(0.1)  # Simulate execution time
        metrics_collector.record_process_completion(process)
        print(f"   - Process {process.pid} completed")
    
    # Update resource utilization
    metrics_collector.update_resource_utilization(resource_graph)
    
    # Wait for metrics collection
    print("\n5. Collecting metrics...")
    time.sleep(1.0)
    
    # Display results
    print("\n=== PERFORMANCE METRICS ===")
    metrics = metrics_collector.get_current_metrics()
    
    print(f"Processes Analyzed: {metrics.total_processes_analyzed}")
    print(f"Processes Completed: {metrics.total_processes_completed}")
    print(f"Deadlocks Prevented: {metrics.deadlocks_prevented}")
    print(f"Throughput: {metrics.throughput:.2f} processes/sec")
    print(f"Analysis Overhead: {metrics.analysis_overhead:.2f} ms")
    print(f"Prevention Success Rate: {metrics.prevention_success_rate:.1%}")
    print(f"Resource Utilization: {metrics.resource_utilization_rate:.1%}")
    
    # Display comparison
    print("\n=== COMPARISON WITH TRADITIONAL APPROACH ===")
    comparison_data = metrics_collector.get_comparison_data()
    
    vaccination_data = comparison_data['vaccination']
    traditional_data = comparison_data['traditional']
    
    print("Vaccination Approach:")
    print(f"  - Deadlocks Prevented: {vaccination_data['deadlocks_prevented']}")
    print(f"  - Success Rate: {vaccination_data['prevention_success_rate']:.1%}")
    print(f"  - Average Overhead: {vaccination_data['average_overhead']:.2f} ms")
    
    print("Traditional Approach (simulated):")
    print(f"  - Deadlocks Detected: {traditional_data['deadlocks_detected']}")
    print(f"  - Average Detection Time: {traditional_data['average_detection_time']:.2f} ms")
    print(f"  - Processes Terminated: {traditional_data['processes_terminated']}")
    print(f"  - System Downtime: {traditional_data['system_downtime']:.2f} ms")
    
    # Export metrics
    print("\n6. Exporting metrics...")
    export_file = "metrics_demo_export.json"
    metrics_collector.export_metrics(export_file, 'json')
    print(f"   Metrics exported to {export_file}")
    
    # Stop collection
    metrics_collector.stop_collection()
    print("\n7. Metrics collection stopped.")
    
    print("\n=== Demo completed successfully! ===")


if __name__ == "__main__":
    try:
        demo_metrics_collection()
    except KeyboardInterrupt:
        print("\nDemo interrupted by user.")
    except Exception as e:
        print(f"\nError during demo: {e}")
        import traceback
        traceback.print_exc()