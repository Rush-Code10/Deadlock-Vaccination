"""
Unit tests for the proactive analysis system.

Tests proactive analysis, load decisions, and system integration.
"""

import unittest
import time
from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph
from deadlock_simulator.proactive_system import (
    ProactiveAnalysisSystem, LoadDecision, LoadAnalysis, SystemState
)
from deadlock_simulator.analyzer import RiskLevel


class TestProactiveAnalysisSystem(unittest.TestCase):
    """Test cases for the ProactiveAnalysisSystem class."""
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        self.resource_graph = ResourceGraph()
        self.system = ProactiveAnalysisSystem(self.resource_graph, max_system_load=0.8)
        
        # Create test resources
        self.resource_graph.add_resource_node("R1")
        self.resource_graph.add_resource_node("R2")
        self.resource_graph.add_resource_node("R3")
    
    def test_low_risk_process_acceptance(self):
        """Test that low-risk processes are accepted."""
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        self.assertEqual(analysis.decision, LoadDecision.ACCEPT, 
                        "Low-risk process should be accepted")
        self.assertEqual(analysis.process_id, "P1")
        self.assertIsNone(analysis.vaccination_result, 
                         "No vaccination should be needed for low-risk process")
        self.assertIn("safe", analysis.reasoning.lower())
    
    def test_high_risk_process_vaccination(self):
        """Test that high-risk processes receive vaccination."""
        # Create existing process that will conflict
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        # Process that will create potential deadlock
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        analysis = self.system.analyze_process_load(process2)
        
        # Should either be accepted with vaccination or rejected
        self.assertIn(analysis.decision, [LoadDecision.ACCEPT_WITH_VACCINATION, LoadDecision.REJECT],
                     "High-risk process should be vaccinated or rejected")
        
        if analysis.decision == LoadDecision.ACCEPT_WITH_VACCINATION:
            self.assertIsNotNone(analysis.vaccination_result, 
                               "Vaccination result should be provided")
            self.assertTrue(analysis.vaccination_result.success, 
                          "Vaccination should be successful")
    
    def test_system_capacity_check(self):
        """Test system capacity checking."""
        # Fill up the system to near capacity
        for i in range(5):
            resource_id = f"R{i+10}"
            process_id = f"P{i+10}"
            
            self.resource_graph.add_resource_node(resource_id)
            manifest = ResourceManifest(process_id, [resource_id], [resource_id])
            process = Process(process_id, manifest)
            self.resource_graph.add_process_node(process)
            self.resource_graph.allocate_resource(process_id, resource_id)
        
        # Try to add another process
        manifest = ResourceManifest("P_new", ["R_new"], ["R_new"])
        process = Process("P_new", manifest)
        
        # System state should reflect high load
        system_state = self.system._capture_system_state()
        self.assertGreater(system_state.system_load, 0.0, "System load should be greater than 0")
    
    def test_batch_analysis(self):
        """Test batch analysis of multiple processes."""
        processes = []
        for i in range(3):
            manifest = ResourceManifest(f"P{i}", [f"R{i}"], [f"R{i}"])
            process = Process(f"P{i}", manifest)
            processes.append(process)
        
        analyses = self.system.batch_analyze_processes(processes)
        
        self.assertEqual(len(analyses), 3, "Should analyze all processes")
        
        # All analyses should have valid decisions
        for analysis in analyses:
            self.assertIsInstance(analysis.decision, LoadDecision)
            self.assertIsInstance(analysis.analysis_time, float)
            self.assertGreater(analysis.analysis_time, 0.0)
    
    def test_process_sorting_for_analysis(self):
        """Test that processes are sorted appropriately for analysis."""
        # Create processes with different priorities and complexities
        manifest1 = ResourceManifest("P1", ["R1"], ["R1"], priority=1)
        manifest2 = ResourceManifest("P2", ["R1", "R2", "R3"], ["R1", "R2", "R3"], priority=5)
        manifest3 = ResourceManifest("P3", ["R2"], ["R2"], priority=3)
        
        processes = [
            Process("P1", manifest1),
            Process("P2", manifest2),
            Process("P3", manifest3)
        ]
        
        sorted_processes = self.system._sort_processes_for_analysis(processes)
        
        # Higher priority processes should come first
        self.assertEqual(sorted_processes[0].pid, "P2", "Highest priority process should be first")
        self.assertEqual(sorted_processes[1].pid, "P3", "Medium priority process should be second")
        self.assertEqual(sorted_processes[2].pid, "P1", "Lowest priority process should be last")
    
    def test_manifest_validation(self):
        """Test validation of process manifests."""
        # Valid manifest should pass
        valid_manifest = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        valid_process = Process("P1", valid_manifest)
        
        try:
            self.system._validate_process_manifest(valid_process)
        except ValueError:
            self.fail("Valid manifest should not raise ValueError")
        
        # Test excessive resources (this will pass manifest creation but fail system validation)
        many_resources = [f"R{i}" for i in range(25)]  # More than limit of 20
        excessive_manifest = ResourceManifest("P_excessive", many_resources, many_resources)
        excessive_process = Process("P_excessive", excessive_manifest)
        
        with self.assertRaises(ValueError):
            self.system._validate_process_manifest(excessive_process)
    
    def test_excessive_resource_requests(self):
        """Test handling of processes with excessive resource requests."""
        # Create process with too many resources
        many_resources = [f"R{i}" for i in range(25)]  # More than limit of 20
        manifest = ResourceManifest("P_excessive", many_resources, many_resources)
        process = Process("P_excessive", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        self.assertEqual(analysis.decision, LoadDecision.REJECT, 
                        "Process with excessive resources should be rejected")
        self.assertIn("error", analysis.reasoning.lower())
    
    def test_long_hold_durations(self):
        """Test handling of processes with excessive hold durations."""
        manifest = ResourceManifest(
            "P_long_hold", 
            ["R1"], 
            ["R1"], 
            hold_duration={"R1": 500.0}  # More than 300s limit
        )
        process = Process("P_long_hold", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        self.assertEqual(analysis.decision, LoadDecision.REJECT, 
                        "Process with excessive hold duration should be rejected")
    
    def test_system_state_capture(self):
        """Test capturing of system state."""
        # Add some processes and resources
        manifest1 = ResourceManifest("P1", ["R1"], ["R1"])
        process1 = Process("P1", manifest1)
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        system_state = self.system._capture_system_state()
        
        self.assertIsInstance(system_state, SystemState)
        self.assertIn("P1", system_state.active_processes)
        self.assertEqual(system_state.resource_allocation["R1"], "P1")
        self.assertGreaterEqual(system_state.system_load, 0.0)
        self.assertLessEqual(system_state.system_load, 1.0)
    
    def test_risk_threshold_configuration(self):
        """Test configuration of risk thresholds."""
        # Change risk thresholds
        new_thresholds = {
            RiskLevel.LOW: LoadDecision.ACCEPT,
            RiskLevel.MEDIUM: LoadDecision.DELAY,  # Changed from ACCEPT_WITH_VACCINATION
            RiskLevel.HIGH: LoadDecision.REJECT,   # Changed from ACCEPT_WITH_VACCINATION
            RiskLevel.CRITICAL: LoadDecision.REJECT
        }
        
        self.system.configure_risk_thresholds(new_thresholds)
        
        # Verify thresholds were updated
        self.assertEqual(self.system.risk_thresholds[RiskLevel.MEDIUM], LoadDecision.DELAY)
        self.assertEqual(self.system.risk_thresholds[RiskLevel.HIGH], LoadDecision.REJECT)
    
    def test_max_system_load_configuration(self):
        """Test configuration of maximum system load."""
        # Valid load setting
        self.system.set_max_system_load(0.9)
        self.assertEqual(self.system.max_system_load, 0.9)
        
        # Invalid load settings
        with self.assertRaises(ValueError):
            self.system.set_max_system_load(-0.1)  # Negative
        
        with self.assertRaises(ValueError):
            self.system.set_max_system_load(1.5)   # Greater than 1.0
    
    def test_analysis_history_tracking(self):
        """Test that analysis history is properly tracked."""
        initial_count = len(self.system.load_history)
        
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        self.assertEqual(len(self.system.load_history), initial_count + 1,
                        "Analysis history should be updated")
        
        last_analysis = self.system.load_history[-1]
        self.assertEqual(last_analysis.process_id, analysis.process_id)
        self.assertEqual(last_analysis.decision, analysis.decision)
    
    def test_statistics_collection(self):
        """Test collection of system statistics."""
        # Perform some analyses
        for i in range(3):
            manifest = ResourceManifest(f"P{i}", [f"R{i}"], [f"R{i}"])
            process = Process(f"P{i}", manifest)
            self.system.analyze_process_load(process)
        
        stats = self.system.get_system_statistics()
        
        self.assertIn('total_analyses', stats)
        self.assertIn('decisions', stats)
        self.assertIn('average_analysis_time', stats)
        self.assertIn('rejection_rate', stats)
        self.assertIn('vaccination_rate', stats)
        
        self.assertEqual(stats['total_analyses'], 3)
        self.assertGreaterEqual(stats['average_analysis_time'], 0.0)
        self.assertGreaterEqual(stats['rejection_rate'], 0.0)
        self.assertLessEqual(stats['rejection_rate'], 1.0)
    
    def test_statistics_reset(self):
        """Test resetting of statistics."""
        # Perform some analyses
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        self.system.analyze_process_load(process)
        
        # Verify statistics exist
        self.assertGreater(len(self.system.load_history), 0)
        
        # Reset statistics
        self.system.reset_statistics()
        
        # Verify statistics are cleared
        self.assertEqual(len(self.system.load_history), 0)
        self.assertEqual(len(self.system.rejected_processes), 0)
        self.assertEqual(len(self.system.vaccinated_processes), 0)
    
    def test_error_handling_in_analysis(self):
        """Test error handling during analysis."""
        # Create a process that will cause validation error (excessive resources)
        many_resources = [f"R{i}" for i in range(25)]  # More than limit of 20
        manifest = ResourceManifest("P_error", many_resources, many_resources)
        process = Process("P_error", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        # Should handle error gracefully
        self.assertEqual(analysis.decision, LoadDecision.REJECT)
        self.assertIn("error", analysis.reasoning.lower())
        self.assertEqual(analysis.risk_assessment.risk_level, RiskLevel.CRITICAL)
    
    def test_analysis_timing(self):
        """Test that analysis timing is recorded."""
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        analysis = self.system.analyze_process_load(process)
        
        self.assertGreater(analysis.analysis_time, 0.0, "Analysis time should be positive")
        self.assertLess(analysis.analysis_time, 1.0, "Analysis should complete quickly")


class TestLoadAnalysis(unittest.TestCase):
    """Test cases for the LoadAnalysis class."""
    
    def test_load_analysis_creation(self):
        """Test creation of LoadAnalysis objects."""
        from deadlock_simulator.analyzer import DeadlockRisk
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.LOW,
            involved_processes=["P1"],
            involved_resources=["R1"],
            confidence=0.9
        )
        
        analysis = LoadAnalysis(
            process_id="P1",
            decision=LoadDecision.ACCEPT,
            risk_assessment=risk,
            reasoning="Safe to load",
            analysis_time=0.001
        )
        
        self.assertEqual(analysis.process_id, "P1")
        self.assertEqual(analysis.decision, LoadDecision.ACCEPT)
        self.assertEqual(analysis.risk_assessment.risk_level, RiskLevel.LOW)
        self.assertEqual(analysis.reasoning, "Safe to load")
        self.assertEqual(analysis.analysis_time, 0.001)
        self.assertIsInstance(analysis.timestamp, float)


class TestSystemState(unittest.TestCase):
    """Test cases for the SystemState class."""
    
    def test_system_state_creation(self):
        """Test creation of SystemState objects."""
        state = SystemState(
            active_processes=["P1", "P2"],
            resource_allocation={"R1": "P1", "R2": None},
            pending_requests={"P2": {"R1"}},
            system_load=0.5
        )
        
        self.assertEqual(len(state.active_processes), 2)
        self.assertIn("P1", state.active_processes)
        self.assertEqual(state.resource_allocation["R1"], "P1")
        self.assertIsNone(state.resource_allocation["R2"])
        self.assertIn("R1", state.pending_requests["P2"])
        self.assertEqual(state.system_load, 0.5)


if __name__ == '__main__':
    unittest.main()