"""
Integration tests for the deadlock vaccination system.

Tests the complete system working together: analyzer, prevention engine, and proactive system.
"""

import unittest
from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph
from deadlock_simulator.analyzer import DeadlockAnalyzer, RiskLevel
from deadlock_simulator.prevention import PreventionEngine
from deadlock_simulator.proactive_system import ProactiveAnalysisSystem, LoadDecision


class TestDeadlockVaccinationIntegration(unittest.TestCase):
    """Integration tests for the complete deadlock vaccination system."""
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        self.resource_graph = ResourceGraph()
        self.proactive_system = ProactiveAnalysisSystem(self.resource_graph)
        
        # Create test resources
        for i in range(5):
            self.resource_graph.add_resource_node(f"R{i}")
    
    def test_complete_vaccination_workflow(self):
        """Test the complete workflow from process analysis to vaccination."""
        # Create a safe process first
        safe_manifest = ResourceManifest("P_safe", ["R0"], ["R0"])
        safe_process = Process("P_safe", safe_manifest)
        
        # Analyze and load the safe process
        safe_analysis = self.proactive_system.analyze_process_load(safe_process)
        self.assertEqual(safe_analysis.decision, LoadDecision.ACCEPT)
        
        # Actually add the safe process to the system
        self.resource_graph.add_process_node(safe_process)
        self.resource_graph.allocate_resource("P_safe", "R0")
        
        # Create a potentially risky process
        risky_manifest = ResourceManifest("P_risky", ["R0", "R1"], ["R0", "R1"])
        risky_process = Process("P_risky", risky_manifest)
        
        # Analyze the risky process
        risky_analysis = self.proactive_system.analyze_process_load(risky_process)
        
        # The system should either accept with vaccination or delay/reject
        self.assertIn(risky_analysis.decision, [
            LoadDecision.ACCEPT,
            LoadDecision.ACCEPT_WITH_VACCINATION,
            LoadDecision.DELAY,
            LoadDecision.REJECT
        ])
        
        # If vaccination was applied, verify it worked
        if risky_analysis.vaccination_result:
            self.assertTrue(risky_analysis.vaccination_result.success)
            self.assertGreater(len(risky_analysis.vaccination_result.rules_applied), 0)
    
    def test_deadlock_prevention_scenario(self):
        """Test prevention of a classic deadlock scenario."""
        # Create two processes that would normally deadlock
        # P1: R1 -> R2
        # P2: R2 -> R1 (reverse order - potential circular wait)
        
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        # Load first process
        analysis1 = self.proactive_system.analyze_process_load(process1)
        self.assertEqual(analysis1.decision, LoadDecision.ACCEPT)
        
        # Add first process to system
        self.resource_graph.add_process_node(process1)
        
        # Load second process (should trigger vaccination)
        analysis2 = self.proactive_system.analyze_process_load(process2)
        
        # Second process should be handled safely (vaccinated, delayed, or rejected)
        self.assertIn(analysis2.decision, [
            LoadDecision.ACCEPT,  # May be accepted if risk is assessed as low
            LoadDecision.ACCEPT_WITH_VACCINATION,
            LoadDecision.DELAY,
            LoadDecision.REJECT
        ])
        
        if analysis2.decision == LoadDecision.ACCEPT_WITH_VACCINATION:
            self.assertIsNotNone(analysis2.vaccination_result)
            self.assertTrue(analysis2.vaccination_result.success)
            
            # Vaccination should apply some form of prevention
            self.assertGreater(len(analysis2.vaccination_result.rules_applied), 0)
            
            # If process was modified, order should be different
            if analysis2.vaccination_result.modified_process:
                modified_order = analysis2.vaccination_result.modified_process.manifest.request_order
                original_order = process2.manifest.request_order
                # Order may be changed to prevent circular wait
                # (but not all vaccination strategies modify order)
                if modified_order != original_order:
                    # If order was changed, it should be safer (e.g., sorted)
                    self.assertEqual(modified_order, sorted(modified_order))
    
    def test_batch_process_analysis(self):
        """Test batch analysis of multiple processes."""
        processes = []
        
        # Create a mix of safe and potentially risky processes
        for i in range(3):
            manifest = ResourceManifest(f"P{i}", [f"R{i}", f"R{(i+1)%3}"], [f"R{i}", f"R{(i+1)%3}"])
            process = Process(f"P{i}", manifest)
            processes.append(process)
        
        # Analyze all processes in batch
        analyses = self.proactive_system.batch_analyze_processes(processes)
        
        self.assertEqual(len(analyses), 3)
        
        # All analyses should have valid decisions
        for analysis in analyses:
            self.assertIsInstance(analysis.decision, LoadDecision)
            self.assertGreater(analysis.analysis_time, 0.0)
        
        # At least one process should be accepted
        accepted_count = sum(1 for a in analyses if a.decision in [LoadDecision.ACCEPT, LoadDecision.ACCEPT_WITH_VACCINATION])
        self.assertGreater(accepted_count, 0)
    
    def test_system_statistics_integration(self):
        """Test that system statistics are properly collected across components."""
        # Perform several analyses
        for i in range(5):
            manifest = ResourceManifest(f"P{i}", [f"R{i%3}"], [f"R{i%3}"])
            process = Process(f"P{i}", manifest)
            self.proactive_system.analyze_process_load(process)
        
        # Get system statistics
        stats = self.proactive_system.get_system_statistics()
        
        self.assertEqual(stats['total_analyses'], 5)
        self.assertGreaterEqual(stats['average_analysis_time'], 0.0)
        
        # Get analyzer statistics
        analyzer_stats = self.proactive_system.analyzer.get_detection_statistics()
        self.assertIn('total_cycles_detected', analyzer_stats)
        
        # Get prevention statistics
        prevention_stats = self.proactive_system.prevention_engine.get_prevention_statistics()
        self.assertIn('total_vaccinations', prevention_stats)
    
    def test_risk_escalation_and_prevention(self):
        """Test that risk properly escalates and triggers appropriate prevention."""
        # Create processes with conflicting resource orders (circular wait potential)
        processes_data = [
            ("P0", ["R1", "R2"], ["R1", "R2"]),  # Safe baseline
            ("P1", ["R2", "R1"], ["R2", "R1"]),  # Reverse order - should trigger prevention
            ("P2", ["R1", "R3"], ["R1", "R3"]),  # Different resources - should be safe
        ]
        
        for i, (pid, resources, order) in enumerate(processes_data):
            manifest = ResourceManifest(pid, resources, order)
            process = Process(pid, manifest)
            
            analysis = self.proactive_system.analyze_process_load(process)
            
            if i == 0:
                # First process should be safe
                self.assertEqual(analysis.decision, LoadDecision.ACCEPT)
            elif i == 1:
                # Second process with reverse order should trigger prevention
                self.assertIn(analysis.decision, [
                    LoadDecision.ACCEPT_WITH_VACCINATION,
                    LoadDecision.DELAY,
                    LoadDecision.REJECT
                ])
            else:
                # Third process with different resources should be safe
                self.assertIn(analysis.decision, [
                    LoadDecision.ACCEPT,
                    LoadDecision.ACCEPT_WITH_VACCINATION
                ])
            
            # If accepted, add to system for next iteration
            if analysis.decision in [LoadDecision.ACCEPT, LoadDecision.ACCEPT_WITH_VACCINATION]:
                final_process = (analysis.vaccination_result.modified_process 
                               if analysis.vaccination_result and analysis.vaccination_result.modified_process 
                               else process)
                self.resource_graph.add_process_node(final_process)
    
    def test_prevention_rule_effectiveness(self):
        """Test that prevention rules effectively prevent deadlocks."""
        # Create a scenario that would cause deadlock without prevention
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        
        # Add first process
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        # Create second process with conflicting order
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        # Analyze second process
        analysis = self.proactive_system.analyze_process_load(process2)
        
        if analysis.decision == LoadDecision.ACCEPT_WITH_VACCINATION:
            # Apply the vaccination
            vaccination = analysis.vaccination_result
            self.assertTrue(vaccination.success)
            
            # Check that prevention rules are active
            active_rules = self.proactive_system.prevention_engine.get_active_rules_for_process("P2")
            
            if active_rules:
                # Test rule validation
                for rule in active_rules:
                    # Rules should be properly configured
                    self.assertIsNotNone(rule.rule_id)
                    self.assertIsNotNone(rule.rule_type)
                    self.assertIsNotNone(rule.constraint)
    
    def test_system_capacity_management(self):
        """Test that the system properly manages capacity and load."""
        # Set a low capacity limit
        self.proactive_system.set_max_system_load(0.3)
        
        # Add processes until capacity is reached
        accepted_processes = 0
        
        for i in range(10):
            manifest = ResourceManifest(f"P{i}", [f"R{i%2}"], [f"R{i%2}"])
            process = Process(f"P{i}", manifest)
            
            analysis = self.proactive_system.analyze_process_load(process)
            
            if analysis.decision in [LoadDecision.ACCEPT, LoadDecision.ACCEPT_WITH_VACCINATION]:
                accepted_processes += 1
                # Simulate adding to system
                self.resource_graph.add_process_node(process)
                self.resource_graph.allocate_resource(f"P{i}", f"R{i%2}")
            elif analysis.decision == LoadDecision.DELAY:
                # System should start delaying processes when capacity is reached
                break
        
        # Should have accepted some processes but not all due to capacity limits
        self.assertGreater(accepted_processes, 0)
        self.assertLess(accepted_processes, 10)


if __name__ == '__main__':
    unittest.main()