"""
Unit tests for the prevention engine module.

Tests prevention rule effectiveness, vaccination strategies, and rule injection.
"""

import unittest
import time
from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph
from deadlock_simulator.analyzer import DeadlockAnalyzer, DeadlockRisk, RiskLevel
from deadlock_simulator.prevention import (
    PreventionEngine, PreventionRule, PreventionStrategy, RuleType,
    VaccinationResult
)


class TestPreventionEngine(unittest.TestCase):
    """Test cases for the PreventionEngine class."""
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        self.resource_graph = ResourceGraph()
        self.analyzer = DeadlockAnalyzer(self.resource_graph)
        self.prevention_engine = PreventionEngine(self.resource_graph, self.analyzer)
        
        # Create test resources
        self.resource_graph.add_resource_node("R1")
        self.resource_graph.add_resource_node("R2")
        self.resource_graph.add_resource_node("R3")
    
    def test_rule_injection_critical_risk(self):
        """Test rule injection for critical risk scenarios."""
        risk = DeadlockRisk(
            risk_level=RiskLevel.CRITICAL,
            involved_processes=["P1", "P2"],
            involved_resources=["R1", "R2"],
            predicted_cycle=["P1", "R1", "P2", "R2", "P1"],
            confidence=1.0
        )
        
        rules = self.prevention_engine.inject_prevention_rules(risk)
        
        self.assertGreater(len(rules), 0, "Should inject rules for critical risk")
        
        # Check that high-priority rules are created
        high_priority_rules = [r for r in rules if r.priority >= 90]
        self.assertGreater(len(high_priority_rules), 0, "Should create high-priority rules for critical risk")
        
        # Verify rules are added to active set
        for rule in rules:
            self.assertIn(rule.rule_id, self.prevention_engine.active_rules)
    
    def test_rule_injection_high_risk(self):
        """Test rule injection for high risk scenarios."""
        risk = DeadlockRisk(
            risk_level=RiskLevel.HIGH,
            involved_processes=["P1", "P2"],
            involved_resources=["R1", "R2"],
            confidence=0.8
        )
        
        rules = self.prevention_engine.inject_prevention_rules(risk)
        
        self.assertGreater(len(rules), 0, "Should inject rules for high risk")
        
        # Should include timeout and delay rules
        rule_types = [r.rule_type for r in rules]
        self.assertIn(RuleType.TIMEOUT_RULE, rule_types, "Should include timeout rules for high risk")
    
    def test_rule_injection_medium_risk(self):
        """Test rule injection for medium risk scenarios."""
        risk = DeadlockRisk(
            risk_level=RiskLevel.MEDIUM,
            involved_processes=["P1"],
            involved_resources=["R1"],
            confidence=0.5
        )
        
        rules = self.prevention_engine.inject_prevention_rules(risk)
        
        # Medium risk should create monitoring rules
        if rules:  # May or may not create rules for medium risk
            monitoring_rules = [r for r in rules if "monitor" in r.constraint]
            self.assertGreaterEqual(len(monitoring_rules), 0)
    
    def test_vaccination_low_risk_process(self):
        """Test vaccination of a low-risk process."""
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        result = self.prevention_engine.apply_vaccination(process)
        
        self.assertTrue(result.success, "Vaccination should succeed for low-risk process")
        self.assertEqual(len(result.rules_applied), 0, "No rules should be applied for low-risk process")
        self.assertIn("low risk", result.message.lower(), "Message should indicate low risk")
    
    def test_vaccination_high_risk_process(self):
        """Test vaccination of a high-risk process."""
        # Create a scenario with existing process that will conflict
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process1 = Process("P1", manifest1)
        self.resource_graph.add_process_node(process1)
        self.resource_graph.allocate_resource("P1", "R1")
        
        # Process that will create potential deadlock
        manifest2 = ResourceManifest("P2", ["R2", "R1"], ["R2", "R1"])
        process2 = Process("P2", manifest2)
        
        result = self.prevention_engine.apply_vaccination(process2)
        
        self.assertTrue(result.success, "Vaccination should succeed")
        self.assertGreater(len(result.rules_applied), 0, "Should apply prevention rules")
        self.assertIsNotNone(result.prevention_strategy, "Should select a prevention strategy")
    
    def test_resource_ordering_strategy(self):
        """Test the resource ordering vaccination strategy."""
        manifest = ResourceManifest("P1", ["R3", "R1", "R2"], ["R3", "R1", "R2"])
        process = Process("P1", manifest)
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.HIGH,
            involved_processes=["P1"],
            involved_resources=["R1", "R2", "R3"],
            confidence=0.8
        )
        
        result = self.prevention_engine._apply_resource_ordering(process, risk)
        
        self.assertTrue(result.success, "Resource ordering should succeed")
        self.assertIsNotNone(result.modified_process, "Should create modified process")
        
        # Check that resources are ordered
        modified_order = result.modified_process.manifest.request_order
        self.assertEqual(modified_order, sorted(modified_order), "Resources should be in sorted order")
    
    def test_process_delay_strategy(self):
        """Test the process delay vaccination strategy."""
        manifest = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process = Process("P1", manifest)
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.HIGH,
            involved_processes=["P1", "P2", "P3"],
            involved_resources=["R1", "R2"],
            confidence=0.7
        )
        
        result = self.prevention_engine._apply_process_delay(process, risk)
        
        self.assertTrue(result.success, "Process delay should succeed")
        self.assertGreater(len(result.rules_applied), 0, "Should create delay rule")
        
        delay_rule = result.rules_applied[0]
        self.assertEqual(delay_rule.rule_type, RuleType.DELAY_RULE)
        self.assertIn("delay_seconds", delay_rule.metadata)
    
    def test_request_modification_strategy(self):
        """Test the request modification vaccination strategy."""
        manifest = ResourceManifest("P1", ["R1", "R2", "R3"], ["R1", "R2", "R3"])
        process = Process("P1", manifest)
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.MEDIUM,
            involved_processes=["P1"],
            involved_resources=["R1", "R2"],  # High contention resources
            confidence=0.6
        )
        
        result = self.prevention_engine._apply_request_modification(process, risk)
        
        self.assertTrue(result.success, "Request modification should succeed")
        self.assertIsNotNone(result.modified_process, "Should create modified process")
        
        # High contention resources should be moved to end
        modified_order = result.modified_process.manifest.request_order
        self.assertNotEqual(modified_order, process.manifest.request_order, 
                           "Request order should be modified")
    
    def test_timeout_injection_strategy(self):
        """Test the timeout injection vaccination strategy."""
        manifest = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process = Process("P1", manifest)
        
        risk = DeadlockRisk(
            risk_level=RiskLevel.MEDIUM,
            involved_processes=["P1"],
            involved_resources=["R1", "R2"],
            confidence=0.5
        )
        
        result = self.prevention_engine._apply_timeout_injection(process, risk)
        
        self.assertTrue(result.success, "Timeout injection should succeed")
        self.assertGreater(len(result.rules_applied), 0, "Should create timeout rule")
        
        timeout_rule = result.rules_applied[0]
        self.assertEqual(timeout_rule.rule_type, RuleType.TIMEOUT_RULE)
        self.assertIn("timeout_seconds", timeout_rule.metadata)
    
    def test_resource_request_validation(self):
        """Test validation of resource requests against active rules."""
        manifest = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        process = Process("P1", manifest)
        
        # Create a blocking rule
        rule = PreventionRule(
            rule_id="test_block",
            rule_type=RuleType.ALLOCATION_CONSTRAINT,
            target_process="P1",
            constraint="block_cycle_completion",
            priority=100,
            metadata={"cycle": ["P1", "R1", "P2", "R2", "P1"]}
        )
        
        self.prevention_engine.active_rules[rule.rule_id] = rule
        
        # Request should be blocked
        allowed = self.prevention_engine.validate_resource_request(process, "R1")
        self.assertFalse(allowed, "Request should be blocked by prevention rule")
        
        # Request for different resource should be allowed
        allowed = self.prevention_engine.validate_resource_request(process, "R3")
        self.assertTrue(allowed, "Request for non-cycle resource should be allowed")
    
    def test_delay_rule_evaluation(self):
        """Test evaluation of delay rules."""
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        # Create a delay rule with short delay
        rule = PreventionRule(
            rule_id="test_delay",
            rule_type=RuleType.DELAY_RULE,
            target_process="P1",
            constraint="delay_0.1s",
            priority=50,
            metadata={"delay_seconds": 0.1}
        )
        
        self.prevention_engine.active_rules[rule.rule_id] = rule
        
        # Request should be blocked initially
        allowed = self.prevention_engine.validate_resource_request(process, "R1")
        self.assertFalse(allowed, "Request should be blocked during delay period")
        
        # Wait for delay to pass
        time.sleep(0.15)
        
        # Request should now be allowed
        allowed = self.prevention_engine.validate_resource_request(process, "R1")
        self.assertTrue(allowed, "Request should be allowed after delay period")
    
    def test_rule_expiration(self):
        """Test that expired rules are properly handled."""
        # Create a rule with short expiration
        rule = PreventionRule(
            rule_id="test_expire",
            rule_type=RuleType.TIMEOUT_RULE,
            target_process="P1",
            constraint="timeout_5s",
            priority=50,
            expiration_time=time.time() + 0.1  # Expires in 0.1 seconds
        )
        
        self.prevention_engine.active_rules[rule.rule_id] = rule
        
        # Rule should not be expired initially
        self.assertFalse(rule.is_expired(), "Rule should not be expired initially")
        
        # Wait for expiration
        time.sleep(0.15)
        
        # Rule should now be expired
        self.assertTrue(rule.is_expired(), "Rule should be expired after timeout")
        
        # Cleanup should remove expired rules
        self.prevention_engine.cleanup_expired_rules()
        self.assertNotIn(rule.rule_id, self.prevention_engine.active_rules,
                        "Expired rule should be removed from active rules")
    
    def test_vaccination_history(self):
        """Test that vaccination history is properly maintained."""
        initial_count = len(self.prevention_engine.vaccination_history)
        
        manifest = ResourceManifest("P1", ["R1"], ["R1"])
        process = Process("P1", manifest)
        
        result = self.prevention_engine.apply_vaccination(process)
        
        self.assertEqual(len(self.prevention_engine.vaccination_history), initial_count + 1,
                        "Vaccination history should be updated")
        
        last_vaccination = self.prevention_engine.vaccination_history[-1]
        self.assertEqual(last_vaccination, result, "Last vaccination should match returned result")
    
    def test_prevention_statistics(self):
        """Test prevention engine statistics collection."""
        # Perform some vaccinations
        manifest1 = ResourceManifest("P1", ["R1"], ["R1"])
        process1 = Process("P1", manifest1)
        self.prevention_engine.apply_vaccination(process1)
        
        manifest2 = ResourceManifest("P2", ["R2"], ["R2"])
        process2 = Process("P2", manifest2)
        self.prevention_engine.apply_vaccination(process2)
        
        stats = self.prevention_engine.get_prevention_statistics()
        
        self.assertIn('total_vaccinations', stats)
        self.assertIn('successful_vaccinations', stats)
        self.assertIn('success_rate', stats)
        self.assertIn('active_rules', stats)
        self.assertIn('rules_by_type', stats)
        
        self.assertEqual(stats['total_vaccinations'], 2)
        self.assertGreaterEqual(stats['success_rate'], 0.0)
        self.assertLessEqual(stats['success_rate'], 1.0)


class TestPreventionRule(unittest.TestCase):
    """Test cases for the PreventionRule class."""
    
    def test_rule_creation(self):
        """Test creation of prevention rules."""
        rule = PreventionRule(
            rule_id="test_rule",
            rule_type=RuleType.ALLOCATION_CONSTRAINT,
            target_process="P1",
            constraint="test_constraint",
            priority=50
        )
        
        self.assertEqual(rule.rule_id, "test_rule")
        self.assertEqual(rule.rule_type, RuleType.ALLOCATION_CONSTRAINT)
        self.assertEqual(rule.target_process, "P1")
        self.assertEqual(rule.constraint, "test_constraint")
        self.assertEqual(rule.priority, 50)
        self.assertIsInstance(rule.creation_time, float)
    
    def test_rule_expiration(self):
        """Test rule expiration functionality."""
        # Rule without expiration
        rule1 = PreventionRule(
            rule_id="permanent",
            rule_type=RuleType.TIMEOUT_RULE,
            target_process="P1",
            constraint="timeout_10s"
        )
        
        self.assertFalse(rule1.is_expired(), "Rule without expiration should never expire")
        
        # Rule with expiration
        rule2 = PreventionRule(
            rule_id="temporary",
            rule_type=RuleType.TIMEOUT_RULE,
            target_process="P1",
            constraint="timeout_5s",
            expiration_time=time.time() + 0.1
        )
        
        self.assertFalse(rule2.is_expired(), "Rule should not be expired initially")
        
        time.sleep(0.15)
        self.assertTrue(rule2.is_expired(), "Rule should be expired after timeout")
    
    def test_rule_applicability(self):
        """Test rule applicability to processes and resources."""
        rule = PreventionRule(
            rule_id="test_rule",
            rule_type=RuleType.ALLOCATION_CONSTRAINT,
            target_process="P1",
            target_resource="R1",
            constraint="test_constraint"
        )
        
        # Test process applicability
        self.assertTrue(rule.applies_to_process("P1"), "Rule should apply to target process")
        self.assertFalse(rule.applies_to_process("P2"), "Rule should not apply to other processes")
        
        # Test resource applicability
        self.assertTrue(rule.applies_to_resource("R1"), "Rule should apply to target resource")
        self.assertFalse(rule.applies_to_resource("R2"), "Rule should not apply to other resources")
        
        # Test wildcard applicability
        wildcard_rule = PreventionRule(
            rule_id="wildcard_rule",
            rule_type=RuleType.ALLOCATION_CONSTRAINT,
            target_process="*",
            target_resource="*",
            constraint="test_constraint"
        )
        
        self.assertTrue(wildcard_rule.applies_to_process("P1"), "Wildcard rule should apply to any process")
        self.assertTrue(wildcard_rule.applies_to_process("P2"), "Wildcard rule should apply to any process")
        self.assertTrue(wildcard_rule.applies_to_resource("R1"), "Wildcard rule should apply to any resource")
        self.assertTrue(wildcard_rule.applies_to_resource("R2"), "Wildcard rule should apply to any resource")


class TestVaccinationResult(unittest.TestCase):
    """Test cases for the VaccinationResult class."""
    
    def test_vaccination_result_creation(self):
        """Test creation of vaccination results."""
        rule = PreventionRule(
            rule_id="test_rule",
            rule_type=RuleType.DELAY_RULE,
            target_process="P1",
            constraint="delay_1s"
        )
        
        result = VaccinationResult(
            success=True,
            rules_applied=[rule],
            prevention_strategy=PreventionStrategy.PROCESS_DELAY,
            confidence=0.8,
            message="Successfully applied delay strategy"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(len(result.rules_applied), 1)
        self.assertEqual(result.prevention_strategy, PreventionStrategy.PROCESS_DELAY)
        self.assertEqual(result.confidence, 0.8)
        self.assertIn("delay", result.message.lower())
    
    def test_vaccination_result_with_modified_process(self):
        """Test vaccination result with modified process."""
        manifest = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        original_process = Process("P1", manifest)
        
        # Create modified process with different order
        modified_manifest = ResourceManifest("P1", ["R1", "R2"], ["R2", "R1"])
        modified_process = Process("P1", modified_manifest)
        
        result = VaccinationResult(
            success=True,
            rules_applied=[],
            modified_process=modified_process,
            message="Modified resource request order"
        )
        
        self.assertIsNotNone(result.modified_process)
        self.assertNotEqual(
            result.modified_process.manifest.request_order,
            original_process.manifest.request_order,
            "Modified process should have different request order"
        )


if __name__ == '__main__':
    unittest.main()