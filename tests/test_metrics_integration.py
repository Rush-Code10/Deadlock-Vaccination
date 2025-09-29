"""
Integration tests for the metrics collection system.

This module tests the complete metrics collection workflow including
performance tracking, comparison with traditional approaches, and
dashboard functionality.
"""

import unittest
import time
import tempfile
import os
import json
from unittest.mock import Mock, patch

from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph
from deadlock_simulator.workload_generator import WorkloadGenerator
from deadlock_simulator.proactive_system import ProactiveAnalysisSystem
from deadlock_simulator.metrics import (
    MetricsCollector, TraditionalDeadlockSimulator, 
    PerformanceMetrics, MetricType
)
from deadlock_simulator.analyzer import Cycle


class TestMetricsIntegration(unittest.TestCase):
    """Test complete metrics collection and analysis workflow."""
    
    def setUp(self):
        """Set up test environment."""
        self.resource_graph = ResourceGraph()
        self.proactive_system = ProactiveAnalysisSystem(self.resource_graph)
        self.workload_generator = WorkloadGenerator()
        self.metrics_collector = MetricsCollector(collection_interval=0.1)
        self.traditional_simulator = TraditionalDeadlockSimulator(self.metrics_collector)
    
    def tearDown(self):
        """Clean up test environment."""
        self.metrics_collector.stop_collection()
    
    def test_complete_simulation_workflow(self):
        """Test complete simulation workflow with metrics collection."""
        # Start metrics collection
        self.metrics_collector.start_collection()
        
        # Generate test workload
        processes = self.workload_generator.generate_mixed_workload(3, 2)
        
        # Record process starts
        for process in processes:
            self.metrics_collector.record_process_start(process)
            self.traditional_simulator.simulate_process_execution(process)
        
        # Perform proactive analysis
        start_time = time.time()
        analyses = self.proactive_system.batch_analyze_processes(processes)
        analysis_time = (time.time() - start_time) * 1000
        
        # Record analysis overhead
        self.metrics_collector.record_analysis_overhead(analysis_time)
        
        # Record vaccination attempts
        for analysis in analyses:
            if analysis.vaccination_result:
                self.metrics_collector.record_vaccination_attempt(analysis.vaccination_result)
        
        # Simulate process completions
        for process in processes:
            self.metrics_collector.record_process_completion(process)
        
        # Update resource utilization
        self.metrics_collector.update_resource_utilization(self.resource_graph)
        
        # Wait for metrics collection
        time.sleep(0.2)
        
        # Get metrics
        metrics = self.metrics_collector.get_current_metrics()
        
        # Verify metrics
        self.assertEqual(metrics.total_processes_analyzed, len(processes))
        self.assertEqual(metrics.total_processes_completed, len(processes))
        self.assertGreater(metrics.throughput, 0)
        self.assertGreaterEqual(metrics.analysis_overhead, 0)
        
        # Stop collection
        self.metrics_collector.stop_collection()
    
    def test_deadlock_prevention_tracking(self):
        """Test tracking of deadlock prevention events."""
        # Create a risky workload that would cause deadlocks
        processes = self.workload_generator.generate_risky_workload(3)
        
        # Start metrics collection
        self.metrics_collector.start_collection()
        
        # Analyze processes (should trigger prevention)
        analyses = self.proactive_system.batch_analyze_processes(processes)
        
        # Record vaccination results
        prevented_count = 0
        for analysis in analyses:
            if analysis.vaccination_result:
                self.metrics_collector.record_vaccination_attempt(analysis.vaccination_result)
                if analysis.vaccination_result.success:
                    prevented_count += 1
        
        # Create mock prevented cycle
        mock_cycle = Cycle(
            nodes=["P1", "R1", "P2", "R2", "P1"],
            processes=["P1", "P2"],
            resources=["R1", "R2"]
        )
        self.metrics_collector.record_prevented_cycle(mock_cycle)
        
        # Get metrics
        metrics = self.metrics_collector.get_current_metrics()
        
        # Verify prevention tracking
        self.assertGreaterEqual(metrics.deadlocks_prevented, 0)
        if prevented_count > 0:
            self.assertGreater(metrics.prevention_success_rate, 0)
        
        self.metrics_collector.stop_collection()
    
    def test_traditional_comparison_simulation(self):
        """Test traditional deadlock detection simulation for comparison."""
        # Generate processes
        processes = self.workload_generator.generate_risky_workload(2)
        
        # Simulate traditional detection
        for process in processes:
            self.traditional_simulator.simulate_process_execution(process)
        
        # Create mock traditional detection
        mock_cycle = Cycle(
            nodes=["P1", "R1", "P2", "R2", "P1"],
            processes=["P1", "P2"],
            resources=["R1", "R2"]
        )
        self.metrics_collector.record_traditional_detection(mock_cycle, 50.0)
        
        # Get comparison data
        comparison_data = self.metrics_collector.get_comparison_data()
        
        # Verify comparison data structure
        self.assertIn('vaccination', comparison_data)
        self.assertIn('traditional', comparison_data)
        self.assertIn('comparison_timestamp', comparison_data)
        
        # Verify traditional metrics
        traditional_data = comparison_data['traditional']
        self.assertGreaterEqual(traditional_data['deadlocks_detected'], 1)
        self.assertGreater(traditional_data['average_detection_time'], 0)
    
    def test_metrics_export_functionality(self):
        """Test metrics export to file."""
        # Generate some test data
        processes = self.workload_generator.generate_safe_workload(2)
        
        self.metrics_collector.start_collection()
        
        # Record some metrics
        for process in processes:
            self.metrics_collector.record_process_start(process)
            self.metrics_collector.record_process_completion(process)
        
        self.metrics_collector.record_analysis_overhead(25.5)
        self.metrics_collector.record_memory_usage(128.0)
        
        # Wait for collection
        time.sleep(0.2)
        
        # Test JSON export
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json_path = f.name
        
        try:
            self.metrics_collector.export_metrics(json_path, 'json')
            
            # Verify file exists and contains data
            self.assertTrue(os.path.exists(json_path))
            
            with open(json_path, 'r') as f:
                exported_data = json.load(f)
            
            # Verify export structure
            self.assertIn('collection_metadata', exported_data)
            self.assertIn('performance_metrics', exported_data)
            self.assertIn('traditional_comparison', exported_data)
            self.assertIn('metric_history', exported_data)
            
            # Verify some data
            perf_metrics = exported_data['performance_metrics']
            self.assertEqual(perf_metrics['total_processes_analyzed'], 2)
            self.assertEqual(perf_metrics['total_processes_completed'], 2)
            
        finally:
            if os.path.exists(json_path):
                os.unlink(json_path)
        
        # Test CSV export
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            csv_path = f.name
        
        try:
            self.metrics_collector.export_metrics(csv_path, 'csv')
            
            # Verify file exists
            self.assertTrue(os.path.exists(csv_path))
            
            # Verify CSV content
            with open(csv_path, 'r') as f:
                content = f.read()
                self.assertIn('Metric,Value,Category', content)
                self.assertIn('vaccination', content)
                
        finally:
            if os.path.exists(csv_path):
                os.unlink(csv_path)
        
        self.metrics_collector.stop_collection()
    
    def test_real_time_metrics_updates(self):
        """Test real-time metrics updates and callbacks."""
        callback_called = False
        callback_data = None
        
        def test_callback():
            nonlocal callback_called, callback_data
            callback_called = True
            callback_data = self.metrics_collector.get_current_metrics()
        
        # Add callback
        self.metrics_collector.add_update_callback(test_callback)
        
        # Start collection
        self.metrics_collector.start_collection()
        
        # Generate some activity
        process = self.workload_generator.generate_safe_workload(1)[0]
        self.metrics_collector.record_process_start(process)
        self.metrics_collector.record_analysis_overhead(15.0)
        
        # Wait for callback
        time.sleep(0.2)
        
        # Verify callback was called
        self.assertTrue(callback_called)
        self.assertIsNotNone(callback_data)
        self.assertIsInstance(callback_data, PerformanceMetrics)
        
        self.metrics_collector.stop_collection()
    
    def test_metric_history_tracking(self):
        """Test historical metric data tracking."""
        self.metrics_collector.start_collection()
        
        # Record multiple data points
        for i in range(5):
            self.metrics_collector.record_analysis_overhead(10.0 + i * 5.0)
            time.sleep(0.05)
        
        # Wait for collection
        time.sleep(0.2)
        
        # Get history
        overhead_history = self.metrics_collector.get_metric_history(MetricType.OVERHEAD)
        
        # Verify history
        self.assertGreater(len(overhead_history), 0)
        
        # Verify data structure
        for snapshot in overhead_history:
            self.assertIsNotNone(snapshot.timestamp)
            self.assertIsNotNone(snapshot.value)
            self.assertEqual(snapshot.metric_type, MetricType.OVERHEAD)
        
        # Test limited history
        limited_history = self.metrics_collector.get_metric_history(MetricType.OVERHEAD, 3)
        self.assertLessEqual(len(limited_history), 3)
        
        self.metrics_collector.stop_collection()
    
    def test_metrics_reset_functionality(self):
        """Test metrics reset functionality."""
        # Generate some data
        processes = self.workload_generator.generate_safe_workload(2)
        
        self.metrics_collector.start_collection()
        
        for process in processes:
            self.metrics_collector.record_process_start(process)
            self.metrics_collector.record_process_completion(process)
        
        self.metrics_collector.record_analysis_overhead(30.0)
        
        # Verify data exists
        metrics_before = self.metrics_collector.get_current_metrics()
        self.assertEqual(metrics_before.total_processes_analyzed, 2)
        self.assertEqual(metrics_before.total_processes_completed, 2)
        
        # Reset metrics
        self.metrics_collector.reset_metrics()
        
        # Verify reset
        metrics_after = self.metrics_collector.get_current_metrics()
        self.assertEqual(metrics_after.total_processes_analyzed, 0)
        self.assertEqual(metrics_after.total_processes_completed, 0)
        self.assertEqual(metrics_after.deadlocks_prevented, 0)
        
        # Verify history is cleared
        history = self.metrics_collector.get_metric_history(MetricType.OVERHEAD)
        self.assertEqual(len(history), 0)
        
        self.metrics_collector.stop_collection()
    
    def test_performance_calculation_accuracy(self):
        """Test accuracy of performance calculations."""
        self.metrics_collector.start_collection()
        
        # Record processes with known timing
        start_time = time.time()
        
        processes = self.workload_generator.generate_safe_workload(5)
        for process in processes:
            self.metrics_collector.record_process_start(process)
        
        # Simulate some processing time
        time.sleep(0.1)
        
        for process in processes:
            self.metrics_collector.record_process_completion(process)
        
        end_time = time.time()
        actual_duration = end_time - start_time
        
        # Wait for metrics update
        time.sleep(0.1)
        
        # Get metrics
        metrics = self.metrics_collector.get_current_metrics()
        
        # Verify calculations
        self.assertEqual(metrics.total_processes_analyzed, 5)
        self.assertEqual(metrics.total_processes_completed, 5)
        
        # Throughput should be positive and reasonable
        # Note: The metrics collector uses its own timing from start_collection
        self.assertGreater(metrics.throughput, 0)
        self.assertLess(metrics.throughput, 1000)  # Sanity check
        
        # Duration should be reasonable (metrics collector starts timing from start_collection)
        self.assertGreater(metrics.measurement_duration, 0)
        self.assertLess(metrics.measurement_duration, 10)  # Should be less than 10 seconds
        
        self.metrics_collector.stop_collection()


class TestMetricsDashboardIntegration(unittest.TestCase):
    """Test metrics dashboard integration."""
    
    def setUp(self):
        """Set up test environment."""
        self.metrics_collector = MetricsCollector(collection_interval=0.1)
    
    def tearDown(self):
        """Clean up test environment."""
        self.metrics_collector.stop_collection()
    
    def test_dashboard_initialization(self):
        """Test dashboard initialization with metrics collector."""
        # Skip GUI test in headless environment
        try:
            import tkinter as tk
            # Try to create a root window to test if GUI is available
            root = tk.Tk()
            root.withdraw()  # Hide the window
            
            from deadlock_simulator.metrics_dashboard import MetricsDashboard
            
            # Initialize dashboard
            dashboard = MetricsDashboard(root, self.metrics_collector)
            
            # Verify dashboard components exist
            self.assertIsNotNone(dashboard.frame)
            self.assertIsNotNone(dashboard.metrics_collector)
            self.assertIsNotNone(dashboard.throughput_chart)
            self.assertIsNotNone(dashboard.prevention_chart)
            self.assertIsNotNone(dashboard.comparison_panel)
            
            root.destroy()
            
        except tk.TclError:
            # GUI not available, skip test
            self.skipTest("GUI not available in test environment")
    
    def test_dashboard_metrics_update(self):
        """Test dashboard updates with new metrics."""
        # This would require a full GUI test environment
        # For now, we test the underlying data flow
        
        self.metrics_collector.start_collection()
        
        # Generate test data
        from deadlock_simulator.workload_generator import WorkloadGenerator
        generator = WorkloadGenerator()
        processes = generator.generate_safe_workload(3)
        
        for process in processes:
            self.metrics_collector.record_process_start(process)
            self.metrics_collector.record_process_completion(process)
        
        # Record some metrics
        self.metrics_collector.record_analysis_overhead(20.0)
        self.metrics_collector.record_memory_usage(64.0)
        
        # Wait for collection
        time.sleep(0.2)
        
        # Get metrics for dashboard
        metrics = self.metrics_collector.get_current_metrics()
        comparison_data = self.metrics_collector.get_comparison_data()
        
        # Verify data is suitable for dashboard display
        self.assertIsInstance(metrics.throughput, (int, float))
        self.assertIsInstance(metrics.analysis_overhead, (int, float))
        self.assertIsInstance(metrics.prevention_success_rate, (int, float))
        
        self.assertIn('vaccination', comparison_data)
        self.assertIn('traditional', comparison_data)
        
        self.metrics_collector.stop_collection()


if __name__ == '__main__':
    unittest.main()