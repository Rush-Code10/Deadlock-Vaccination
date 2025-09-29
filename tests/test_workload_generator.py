"""
Unit tests for WorkloadGenerator class.

Tests workload generation functionality for safe, risky, and mixed scenarios.
"""

import unittest
from deadlock_simulator.workload_generator import WorkloadGenerator
from deadlock_simulator.models import Process, ResourceManifest


class TestWorkloadGenerator(unittest.TestCase):
    """Test cases for WorkloadGenerator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.generator = WorkloadGenerator(
            available_resources=["CPU1", "CPU2", "Memory1", "Memory2", "Disk1", "Disk2"],
            seed=42  # For reproducible tests
        )
    
    def test_generator_initialization(self):
        """Test workload generator initialization."""
        self.assertIsNotNone(self.generator.available_resources)
        self.assertGreater(len(self.generator.available_resources), 0)
        self.assertIsNotNone(self.generator.safe_patterns)
        self.assertIsNotNone(self.generator.risky_patterns)
    
    def test_generate_safe_workload(self):
        """Test generating safe workload."""
        processes = self.generator.generate_safe_workload(3)
        
        self.assertEqual(len(processes), 3)
        
        for process in processes:
            self.assertIsInstance(process, Process)
            self.assertIsInstance(process.manifest, ResourceManifest)
            self.assertTrue(process.pid.startswith("safe_process_"))
            
            # Verify manifest is valid
            self.assertGreater(len(process.manifest.required_resources), 0)
            self.assertEqual(
                len(process.manifest.required_resources),
                len(process.manifest.request_order)
            )
            
            # Safe processes should have consistent ordering
            self.assertEqual(
                process.manifest.required_resources,
                process.manifest.request_order
            )
    
    def test_generate_risky_workload(self):
        """Test generating risky workload."""
        processes = self.generator.generate_risky_workload(4)
        
        self.assertEqual(len(processes), 4)
        
        for process in processes:
            self.assertIsInstance(process, Process)
            self.assertIsInstance(process.manifest, ResourceManifest)
            self.assertTrue(process.pid.startswith("risky_process_"))
            
            # Verify manifest is valid
            self.assertGreater(len(process.manifest.required_resources), 0)
            self.assertEqual(
                len(process.manifest.required_resources),
                len(process.manifest.request_order)
            )
    
    def test_generate_mixed_workload(self):
        """Test generating mixed workload."""
        safe_count = 2
        risky_count = 3
        processes = self.generator.generate_mixed_workload(safe_count, risky_count)
        
        self.assertEqual(len(processes), safe_count + risky_count)
        
        safe_processes = [p for p in processes if "safe_process" in p.pid]
        risky_processes = [p for p in processes if "risky_process" in p.pid]
        
        self.assertEqual(len(safe_processes), safe_count)
        self.assertEqual(len(risky_processes), risky_count)
    
    def test_generate_custom_workload(self):
        """Test generating custom workload."""
        configs = [
            {
                'resources': ['CPU1', 'Memory1'],
                'order': ['CPU1', 'Memory1'],
                'priority': 5
            },
            {
                'resources': ['CPU2', 'Disk1'],
                'order': ['Disk1', 'CPU2'],  # Different order
                'priority': 3
            }
        ]
        
        processes = self.generator.generate_custom_workload(configs)
        
        self.assertEqual(len(processes), 2)
        
        # Check first process
        process1 = processes[0]
        self.assertEqual(process1.manifest.required_resources, ['CPU1', 'Memory1'])
        self.assertEqual(process1.manifest.request_order, ['CPU1', 'Memory1'])
        self.assertEqual(process1.manifest.priority, 5)
        
        # Check second process
        process2 = processes[1]
        self.assertEqual(process2.manifest.required_resources, ['CPU2', 'Disk1'])
        self.assertEqual(process2.manifest.request_order, ['Disk1', 'CPU2'])
        self.assertEqual(process2.manifest.priority, 3)
    
    def test_generate_deadlock_scenario(self):
        """Test generating guaranteed deadlock scenario."""
        processes = self.generator.generate_deadlock_scenario()
        
        self.assertEqual(len(processes), 2)
        
        process1, process2 = processes
        
        # Both should require the same resources
        self.assertEqual(
            set(process1.manifest.required_resources),
            set(process2.manifest.required_resources)
        )
        
        # But in opposite order (creating deadlock potential)
        self.assertNotEqual(
            process1.manifest.request_order,
            process2.manifest.request_order
        )
        
        # Should be reverse of each other
        self.assertEqual(
            process1.manifest.request_order,
            list(reversed(process2.manifest.request_order))
        )
    
    def test_generate_complex_deadlock_scenario(self):
        """Test generating complex multi-process deadlock scenario."""
        num_processes = 4
        processes = self.generator.generate_complex_deadlock_scenario(num_processes)
        
        self.assertEqual(len(processes), num_processes)
        
        # Each process should require exactly 2 resources
        for process in processes:
            self.assertEqual(len(process.manifest.required_resources), 2)
            self.assertEqual(len(process.manifest.request_order), 2)
        
        # Verify circular dependency pattern
        all_resources = set()
        for process in processes:
            all_resources.update(process.manifest.required_resources)
        
        self.assertEqual(len(all_resources), num_processes)
    
    def test_generate_complex_deadlock_invalid_count(self):
        """Test complex deadlock generation with invalid process count."""
        with self.assertRaises(ValueError) as context:
            self.generator.generate_complex_deadlock_scenario(2)
        self.assertIn("at least 3 processes", str(context.exception))
    
    def test_validate_workload_empty(self):
        """Test validating empty workload."""
        result = self.generator.validate_workload([])
        
        self.assertFalse(result["valid"])
        self.assertIn("Empty workload", result["error"])
    
    def test_validate_workload_duplicate_ids(self):
        """Test validating workload with duplicate process IDs."""
        manifest = ResourceManifest("duplicate", ["CPU"], ["CPU"])
        process1 = Process("duplicate", manifest)
        process2 = Process("duplicate", manifest)
        
        result = self.generator.validate_workload([process1, process2])
        
        self.assertFalse(result["valid"])
        self.assertIn("Duplicate process IDs", result["error"])
    
    def test_validate_workload_valid(self):
        """Test validating valid workload."""
        processes = self.generator.generate_safe_workload(2)
        
        result = self.generator.validate_workload(processes)
        
        self.assertTrue(result["valid"])
        self.assertEqual(result["process_count"], 2)
        self.assertIn("unique_resources", result)
        self.assertIn("resources", result)
        self.assertIn("potential_conflicts", result)
        self.assertIn("deadlock_risk", result)
    
    def test_validate_workload_with_conflicts(self):
        """Test validating workload with ordering conflicts."""
        # Create conflicting processes
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        manifest2 = ResourceManifest("P2", ["R1", "R2"], ["R2", "R1"])
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        
        result = self.generator.validate_workload([process1, process2])
        
        self.assertTrue(result["valid"])
        self.assertGreater(len(result["potential_conflicts"]), 0)
        self.assertEqual(result["deadlock_risk"], "HIGH")
        
        # Check conflict details
        conflict = result["potential_conflicts"][0]
        self.assertEqual(conflict["type"], "ordering_conflict")
        self.assertIn("P1", conflict["processes"])
        self.assertIn("P2", conflict["processes"])
    
    def test_workload_generator_deterministic(self):
        """Test that workload generation is deterministic with seed."""
        generator1 = WorkloadGenerator(seed=123)
        generator2 = WorkloadGenerator(seed=123)
        
        processes1 = generator1.generate_safe_workload(3)
        processes2 = generator2.generate_safe_workload(3)
        
        # Should generate identical workloads
        for p1, p2 in zip(processes1, processes2):
            self.assertEqual(p1.manifest.required_resources, p2.manifest.required_resources)
            self.assertEqual(p1.manifest.request_order, p2.manifest.request_order)
    
    def test_workload_resource_constraints(self):
        """Test that generated workloads respect available resources."""
        limited_generator = WorkloadGenerator(
            available_resources=["R1", "R2", "R3"],
            seed=42
        )
        
        processes = limited_generator.generate_safe_workload(5)
        
        for process in processes:
            for resource in process.manifest.required_resources:
                self.assertIn(resource, limited_generator.available_resources)
    
    def test_hold_duration_validation(self):
        """Test that generated processes have valid hold durations."""
        processes = self.generator.generate_mixed_workload(2, 2)
        
        for process in processes:
            for resource in process.manifest.required_resources:
                duration = process.manifest.get_hold_duration(resource)
                self.assertGreater(duration, 0)
                self.assertIsInstance(duration, float)
    
    def test_priority_assignment(self):
        """Test that processes are assigned valid priorities."""
        processes = self.generator.generate_mixed_workload(3, 3)
        
        for process in processes:
            self.assertGreaterEqual(process.manifest.priority, 1)
            self.assertLessEqual(process.manifest.priority, 5)
            self.assertIsInstance(process.manifest.priority, int)


if __name__ == '__main__':
    unittest.main()