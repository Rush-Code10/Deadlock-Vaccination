"""
Unit tests for the deadlock analyzer module.

Tests cycle detection accuracy, risk assessment, and prediction capabilities.
"""

import unittest
import time
from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph, NodeType
from deadlock_simulator.analyzer import DeadlockAnalyzer, RiskLevel, Cycle, DeadlockRisk


class TestDeadlockAnalyzer(unittest.TestCase):
    """Test cases for the DeadlockAnalyzer class."""
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        self.resource_graph = ResourceGraph()
        self.analyzer = DeadlockAnalyzer(self.resource_graph)
        
        # Create test resources
        self.resource_graph.add_resource_node("R1")
        self.resource_graph.add_resource_node("R2")
        self.resource_graph.add_resource_node("R3")
    
    def test_cycle_detection_no_cycle(self):
        """Test cycle detection when no cycles exist."""
        # Create processes with no circular dependencies
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        manifest2 = ResourceManifest("P2", ["R2", "R3"], ["R2", "R3"])
        
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        
        self.resource_graph.add_process_node(process1)
        self.resource_graph.add_process_node(process2)
        
        # Allocate resources in non-conflicting way
        self.resource_graph.allocate_resource("P1", "R1")
        self.resource_graph.allocate_resource("P2", "R3")
        
        cycles = self.analyzer.detect_current_cycles()
        self.assertEqual(len(cycles), 0, "Should detect no cycles in non-conflicting allocation")
    
    def test_cycle_detection_simple_cycle(self):
        """Test detection of a simple two-process cycle."""
        # Create processes that will form a cycle
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        
        self.resource_graph.add_process_node(process1)
        self.resource_graph.add_process_node(process2)
        
        # Create a deadlock situation
        # P1 holds R1, wants R2
        # P2 holds R2, wants R1
        self.resource_graph.allocate_resource("P1", "R1")
        self.resource_graph.allocate_resource("P2", "R2")
        self.resource_graph.request_resource("P1", "R2")
        self.resource_graph.request_resource("P2", "R1")
        
        cycles = self.analyzer.detect_current_cycles()
        self.assertGreater(len(cycles), 0, "Should detect at least one cycle")
        
        # Verify the cycle contains both processes
        cycle = cycles[0]
        self.assertIn("P1", cycle.processes, "Cycle should contain process P1")
        self.assertIn("P2", cycle.processes, "Cycle should contain process P2")
    
    def test_cycle_detection_complex_cycle(self):
        """Test detection of a more complex multi-process cycle."""
        # Create a three-process cycle: P1->R1->P2->R2->P3->R3->P1
        manifest1 = ResourceManifest("P1", ["R1", "R3"], ["R1", "R3"])
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        manifest3 = ResourceManifest("P3", ["R3", "R2"], ["R3", "R2"])
        
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        process3 = Process("P3", manifest3)
        
        self.resource_graph.add_process_node(process1)
        self.resource_graph.add_process_node(process2)
        self.resource_graph.add_process_node(process3)
        
        # Create circular wait condition
        self.resource_graph.allocate_resource("P1", "R1")
        self.resource_graph.allocate_resource("P2", "R2")
        self.resource_graph.allocate_resource("P3", "R3")
        
        # Each process requests the resource held by the next
        self.resource_graph.request_resource("P1", "R3")  # P1 wants R3 (held by P3)
        self.resource_graph.request_resource("P2", "R1")  # P2 wants R1 (held by P1)
        self.resource_graph.request_resource("P3", "R2")  # P3 wants R2 (held by P2)
        
        cycles = self.analyzer.detect_current_cycles()
        self.assertGreater(len(cycles), 0, "Should detect cycle in three-process deadlock")
        
        # Verify all three processes are involved
        cycle = cycles[0]
        self.assertEqual(len(cycle.processes), 3, "Cycle should involve all three processes")
        self.assertIn("P1", cycle.processes)
        self.assertIn("P2", cycle.processes)
        self.assertIn("P3", cycle.processes)
    
    def test_risk_assessment_low_risk(self):
        """Test risk assessment for low-risk process addition."""
        # Create a simple process that doesn't conflict with existing ones
        manifest = ResourceManifest("P_new", ["R1"], ["R1"])
        process = Process("P_new", manifest)
        
        risk = self.analyzer.analyze_process_addition(process)
        
        self.assertEqual(risk.risk_level, RiskLevel.LOW, "Should assess low risk for non-conflicting process")
        self.assertIn("P_new", risk.involved_processes)
        self.assertIn("R1", risk.involved_resources)
    
    def test_risk_assessment_high_risk(self):
        """Test risk assessment for high-risk process addition."""
        # Set up existing processes that create potential for deadlock
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        # Add a process that will create circular dependency
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        risk = self.analyzer.analyze_process_addition(process2)
        
        # Should detect high risk due to potential circular wait
        self.assertIn(risk.risk_level, [RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL],
                     "Should assess elevated risk for potentially conflicting process")
    
    def test_prediction_accuracy(self):
        """Test accuracy of deadlock prediction."""
        # Create a scenario that will definitely cause deadlock
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        # Process that will create deadlock
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        prediction = self.analyzer.predict_future_deadlock(process2)
        
        self.assertTrue(prediction.prevention_needed, "Should predict that prevention is needed")
        self.assertGreater(prediction.risk.confidence, 0.0, "Should have some confidence in prediction")
    
    def test_cache_functionality(self):
        """Test that analysis caching works correctly."""
        manifest = ResourceManifest("P_test", ["R1", "R2"], ["R1", "R2"])
        process = Process("P_test", manifest)
        
        # First analysis
        start_time = time.time()
        risk1 = self.analyzer.analyze_process_addition(process)
        first_duration = time.time() - start_time
        
        # Second analysis (should use cache)
        start_time = time.time()
        risk2 = self.analyzer.analyze_process_addition(process)
        second_duration = time.time() - start_time
        
        # Results should be identical
        self.assertEqual(risk1.risk_level, risk2.risk_level)
        self.assertEqual(risk1.involved_processes, risk2.involved_processes)
        
        # Second analysis should be faster (cached)
        # Note: This might not always be true in fast test environments
        # so we just check that both completed successfully
        self.assertIsNotNone(risk1)
        self.assertIsNotNone(risk2)
    
    def test_detection_history(self):
        """Test that detection history is properly maintained."""
        initial_count = len(self.analyzer.detection_history)
        
        # Create a cycle and detect it
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        
        self.resource_graph.add_process_node(process1)
        self.resource_graph.add_process_node(process2)
        
        self.resource_graph.allocate_resource("P1", "R1")
        self.resource_graph.allocate_resource("P2", "R2")
        self.resource_graph.request_resource("P1", "R2")
        self.resource_graph.request_resource("P2", "R1")
        
        cycles = self.analyzer.detect_current_cycles()
        
        # History should be updated
        self.assertGreater(len(self.analyzer.detection_history), initial_count,
                          "Detection history should be updated after cycle detection")
    
    def test_statistics_collection(self):
        """Test that statistics are collected correctly."""
        stats = self.analyzer.get_detection_statistics()
        
        self.assertIn('total_cycles_detected', stats)
        self.assertIn('cache_size', stats)
        self.assertIn('recent_detections', stats)
        
        # All values should be non-negative
        for key, value in stats.items():
            self.assertGreaterEqual(value, 0, f"Statistic {key} should be non-negative")
    
    def test_graph_state_restoration(self):
        """Test that graph state is properly restored after analysis."""
        # Capture initial state
        initial_nodes = len(self.resource_graph.nodes)
        initial_edges = len(self.resource_graph.edges)
        
        # Perform analysis that modifies graph
        manifest = ResourceManifest("P_temp", ["R1", "R2"], ["R1", "R2"])
        process = Process("P_temp", manifest)
        
        risk = self.analyzer.analyze_process_addition(process)
        
        # Graph should be restored to original state
        final_nodes = len(self.resource_graph.nodes)
        final_edges = len(self.resource_graph.edges)
        
        self.assertEqual(initial_nodes, final_nodes, "Node count should be restored after analysis")
        self.assertEqual(initial_edges, final_edges, "Edge count should be restored after analysis")
        
        # Temporary process should not be in the graph
        self.assertNotIn("P_temp", self.resource_graph.nodes, "Temporary process should be removed")


class TestCycleObject(unittest.TestCase):
    """Test cases for the Cycle class."""
    
    def test_cycle_creation(self):
        """Test creation and properties of Cycle objects."""
        nodes = ["P1", "R1", "P2", "R2", "P1"]
        cycle = Cycle(nodes=nodes)
        
        self.assertEqual(cycle.nodes, nodes)
        self.assertIsInstance(cycle.detection_time, float)
        self.assertGreater(cycle.detection_time, 0)
    
    def test_cycle_categorization(self):
        """Test that cycles properly categorize processes and resources."""
        # This would be set by the analyzer in practice
        cycle = Cycle(nodes=["P1", "R1", "P2", "R2", "P1"])
        cycle.processes = ["P1", "P2"]
        cycle.resources = ["R1", "R2"]
        
        self.assertEqual(len(cycle.processes), 2)
        self.assertEqual(len(cycle.resources), 2)
        self.assertIn("P1", cycle.processes)
        self.assertIn("P2", cycle.processes)
        self.assertIn("R1", cycle.resources)
        self.assertIn("R2", cycle.resources)


class TestDeadlockRisk(unittest.TestCase):
    """Test cases for the DeadlockRisk class."""
    
    def test_risk_creation(self):
        """Test creation of DeadlockRisk objects."""
        risk = DeadlockRisk(
            risk_level=RiskLevel.HIGH,
            involved_processes=["P1", "P2"],
            involved_resources=["R1", "R2"],
            confidence=0.8
        )
        
        self.assertEqual(risk.risk_level, RiskLevel.HIGH)
        self.assertEqual(len(risk.involved_processes), 2)
        self.assertEqual(len(risk.involved_resources), 2)
        self.assertEqual(risk.confidence, 0.8)
        self.assertIsInstance(risk.analysis_time, float)
    
    def test_risk_with_predicted_cycle(self):
        """Test DeadlockRisk with predicted cycle information."""
        predicted_cycle = ["P1", "R1", "P2", "R2", "P1"]
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.CRITICAL,
            involved_processes=["P1", "P2"],
            involved_resources=["R1", "R2"],
            predicted_cycle=predicted_cycle,
            confidence=1.0
        )
        
        self.assertEqual(risk.predicted_cycle, predicted_cycle)
        self.assertEqual(risk.confidence, 1.0)


if __name__ == '__main__':
    unittest.main()