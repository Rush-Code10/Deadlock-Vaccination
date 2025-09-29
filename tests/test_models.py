"""
Unit tests for core data models.

Tests the Process, ResourceManifest, and ResourceGraph classes
for validation, functionality, and edge cases.
"""

import unittest
import time
from deadlock_simulator.models import (
    Process, ResourceManifest, ResourceGraph, GraphNode,
    ProcessState, NodeType, NodeState
)


class TestResourceManifest(unittest.TestCase):
    """Test cases for ResourceManifest class."""
    
    def test_valid_manifest_creation(self):
        """Test creating a valid resource manifest."""
        manifest = ResourceManifest(
            process_id="test_process",
            required_resources=["CPU", "Memory", "Disk"],
            request_order=["CPU", "Memory", "Disk"],
            hold_duration={"CPU": 1.0, "Memory": 2.0, "Disk": 1.5},
            priority=5
        )
        
        self.assertEqual(manifest.process_id, "test_process")
        self.assertEqual(manifest.required_resources, ["CPU", "Memory", "Disk"])
        self.assertEqual(manifest.request_order, ["CPU", "Memory", "Disk"])
        self.assertEqual(manifest.priority, 5)
        self.assertEqual(manifest.hold_duration["CPU"], 1.0)
    
    def test_manifest_validation_empty_process_id(self):
        """Test validation fails with empty process ID."""
        with self.assertRaises(ValueError) as context:
            ResourceManifest(
                process_id="",
                required_resources=["CPU"],
                request_order=["CPU"]
            )
        self.assertIn("Process ID cannot be empty", str(context.exception))
    
    def test_manifest_validation_empty_resources(self):
        """Test validation fails with empty required resources."""
        with self.assertRaises(ValueError) as context:
            ResourceManifest(
                process_id="test",
                required_resources=[],
                request_order=[]
            )
        self.assertIn("Required resources list cannot be empty", str(context.exception))
    
    def test_manifest_validation_missing_from_order(self):
        """Test validation fails when required resource missing from order."""
        with self.assertRaises(ValueError) as context:
            ResourceManifest(
                process_id="test",
                required_resources=["CPU", "Memory"],
                request_order=["CPU"]
            )
        self.assertIn("Required resources missing from request order", str(context.exception))
    
    def test_manifest_validation_extra_in_order(self):
        """Test validation fails when order contains extra resources."""
        with self.assertRaises(ValueError) as context:
            ResourceManifest(
                process_id="test",
                required_resources=["CPU"],
                request_order=["CPU", "Memory"]
            )
        self.assertIn("Request order contains resources not in required list", str(context.exception))
    
    def test_manifest_validation_negative_hold_duration(self):
        """Test validation fails with negative hold duration."""
        with self.assertRaises(ValueError) as context:
            ResourceManifest(
                process_id="test",
                required_resources=["CPU"],
                request_order=["CPU"],
                hold_duration={"CPU": -1.0}
            )
        self.assertIn("Hold duration cannot be negative", str(context.exception))
    
    def test_manifest_default_hold_durations(self):
        """Test default hold durations are set for unspecified resources."""
        manifest = ResourceManifest(
            process_id="test",
            required_resources=["CPU", "Memory"],
            request_order=["CPU", "Memory"],
            hold_duration={"CPU": 2.0}
        )
        
        self.assertEqual(manifest.hold_duration["CPU"], 2.0)
        self.assertEqual(manifest.hold_duration["Memory"], 1.0)  # Default
    
    def test_get_next_resource(self):
        """Test getting next resource in order."""
        manifest = ResourceManifest(
            process_id="test",
            required_resources=["CPU", "Memory", "Disk"],
            request_order=["CPU", "Memory", "Disk"]
        )
        
        self.assertEqual(manifest.get_next_resource(0), "CPU")
        self.assertEqual(manifest.get_next_resource(1), "Memory")
        self.assertEqual(manifest.get_next_resource(2), "Disk")
        self.assertIsNone(manifest.get_next_resource(3))
        self.assertIsNone(manifest.get_next_resource(-1))
    
    def test_get_hold_duration(self):
        """Test getting hold duration for resources."""
        manifest = ResourceManifest(
            process_id="test",
            required_resources=["CPU", "Memory"],
            request_order=["CPU", "Memory"],
            hold_duration={"CPU": 2.5}
        )
        
        self.assertEqual(manifest.get_hold_duration("CPU"), 2.5)
        self.assertEqual(manifest.get_hold_duration("Memory"), 1.0)  # Default
        self.assertEqual(manifest.get_hold_duration("Unknown"), 1.0)  # Default


class TestProcess(unittest.TestCase):
    """Test cases for Process class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.manifest = ResourceManifest(
            process_id="test_process",
            required_resources=["CPU", "Memory", "Disk"],
            request_order=["CPU", "Memory", "Disk"],
            hold_duration={"CPU": 1.0, "Memory": 2.0, "Disk": 1.5}
        )
    
    def test_valid_process_creation(self):
        """Test creating a valid process."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        self.assertEqual(process.pid, "test_process")
        self.assertEqual(process.manifest, self.manifest)
        self.assertEqual(process.state, ProcessState.READY)
        self.assertEqual(len(process.held_resources), 0)
        self.assertEqual(len(process.requested_resources), 0)
        self.assertEqual(process.current_request_index, 0)
        self.assertIsNotNone(process.start_time)
        self.assertIsNone(process.completion_time)
    
    def test_process_validation_empty_pid(self):
        """Test validation fails with empty process ID."""
        with self.assertRaises(ValueError) as context:
            Process(pid="", manifest=self.manifest)
        self.assertIn("Process ID cannot be empty", str(context.exception))
    
    def test_process_validation_mismatched_pid(self):
        """Test validation fails when PID doesn't match manifest."""
        with self.assertRaises(ValueError) as context:
            Process(pid="different_id", manifest=self.manifest)
        self.assertIn("Process ID must match manifest process ID", str(context.exception))
    
    def test_process_validation_invalid_manifest(self):
        """Test validation fails with invalid manifest type."""
        with self.assertRaises(ValueError) as context:
            Process(pid="test", manifest="not_a_manifest")
        self.assertIn("Manifest must be a ResourceManifest instance", str(context.exception))
    
    def test_get_next_resource_request(self):
        """Test getting next resource request."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        self.assertEqual(process.get_next_resource_request(), "CPU")
        
        process.current_request_index = 1
        self.assertEqual(process.get_next_resource_request(), "Memory")
        
        process.current_request_index = 3
        self.assertIsNone(process.get_next_resource_request())
    
    def test_request_resource_valid(self):
        """Test valid resource request."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        # Should succeed for next resource in order
        self.assertTrue(process.request_resource("CPU"))
        self.assertIn("CPU", process.requested_resources)
    
    def test_request_resource_invalid_order(self):
        """Test invalid resource request (wrong order)."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        # Should fail for resource not next in order
        self.assertFalse(process.request_resource("Memory"))
        self.assertNotIn("Memory", process.requested_resources)
    
    def test_request_resource_already_held(self):
        """Test requesting already held resource."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.held_resources.add("CPU")
        
        self.assertFalse(process.request_resource("CPU"))
    
    def test_request_resource_already_requested(self):
        """Test requesting already requested resource."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.requested_resources.add("CPU")
        
        self.assertFalse(process.request_resource("CPU"))
    
    def test_acquire_resource_valid(self):
        """Test valid resource acquisition."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.requested_resources.add("CPU")
        process.state = ProcessState.WAITING
        
        self.assertTrue(process.acquire_resource("CPU"))
        self.assertNotIn("CPU", process.requested_resources)
        self.assertIn("CPU", process.held_resources)
        self.assertEqual(process.current_request_index, 1)
        self.assertEqual(process.state, ProcessState.RUNNING)
    
    def test_acquire_resource_not_requested(self):
        """Test acquiring non-requested resource."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        self.assertFalse(process.acquire_resource("CPU"))
        self.assertNotIn("CPU", process.held_resources)
    
    def test_release_resource_valid(self):
        """Test valid resource release."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.held_resources.add("CPU")
        
        self.assertTrue(process.release_resource("CPU"))
        self.assertNotIn("CPU", process.held_resources)
    
    def test_release_resource_not_held(self):
        """Test releasing non-held resource."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        self.assertFalse(process.release_resource("CPU"))
    
    def test_is_complete(self):
        """Test process completion check."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        self.assertFalse(process.is_complete())
        
        process.current_request_index = 3  # Beyond all resources
        self.assertTrue(process.is_complete())
    
    def test_mark_completed(self):
        """Test marking process as completed."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.current_request_index = 3  # All resources processed
        
        process.mark_completed()
        self.assertEqual(process.state, ProcessState.COMPLETED)
        self.assertIsNotNone(process.completion_time)
    
    def test_mark_completed_with_held_resources(self):
        """Test marking completed fails with held resources."""
        process = Process(pid="test_process", manifest=self.manifest)
        process.current_request_index = 3
        process.held_resources.add("CPU")
        
        process.mark_completed()
        self.assertNotEqual(process.state, ProcessState.COMPLETED)
    
    def test_get_execution_time(self):
        """Test getting execution time."""
        process = Process(pid="test_process", manifest=self.manifest)
        
        # No completion time yet
        self.assertIsNone(process.get_execution_time())
        
        # Set completion time
        process.completion_time = process.start_time + 5.0
        self.assertAlmostEqual(process.get_execution_time(), 5.0, places=1)


class TestGraphNode(unittest.TestCase):
    """Test cases for GraphNode class."""
    
    def test_valid_node_creation(self):
        """Test creating a valid graph node."""
        node = GraphNode(
            node_id="test_node",
            node_type=NodeType.PROCESS,
            position=(10.0, 20.0),
            state=NodeState.AVAILABLE
        )
        
        self.assertEqual(node.node_id, "test_node")
        self.assertEqual(node.node_type, NodeType.PROCESS)
        self.assertEqual(node.position, (10.0, 20.0))
        self.assertEqual(node.state, NodeState.AVAILABLE)
        self.assertEqual(len(node.connections), 0)
    
    def test_node_validation_empty_id(self):
        """Test validation fails with empty node ID."""
        with self.assertRaises(ValueError) as context:
            GraphNode(node_id="", node_type=NodeType.PROCESS)
        self.assertIn("Node ID cannot be empty", str(context.exception))
    
    def test_node_validation_invalid_type(self):
        """Test validation fails with invalid node type."""
        with self.assertRaises(ValueError) as context:
            GraphNode(node_id="test", node_type="invalid")
        self.assertIn("Node type must be a NodeType enum value", str(context.exception))
    
    def test_node_validation_invalid_state(self):
        """Test validation fails with invalid node state."""
        with self.assertRaises(ValueError) as context:
            GraphNode(node_id="test", node_type=NodeType.PROCESS, state="invalid")
        self.assertIn("Node state must be a NodeState enum value", str(context.exception))
    
    def test_add_connection(self):
        """Test adding connections to node."""
        node = GraphNode(node_id="test", node_type=NodeType.PROCESS)
        
        node.add_connection("target1")
        self.assertIn("target1", node.connections)
        
        # Adding same connection again should not duplicate
        node.add_connection("target1")
        self.assertEqual(node.connections.count("target1"), 1)
    
    def test_remove_connection(self):
        """Test removing connections from node."""
        node = GraphNode(node_id="test", node_type=NodeType.PROCESS)
        node.connections = ["target1", "target2"]
        
        node.remove_connection("target1")
        self.assertNotIn("target1", node.connections)
        self.assertIn("target2", node.connections)
        
        # Removing non-existent connection should not error
        node.remove_connection("nonexistent")


class TestResourceGraph(unittest.TestCase):
    """Test cases for ResourceGraph class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.graph = ResourceGraph()
        self.manifest = ResourceManifest(
            process_id="test_process",
            required_resources=["CPU", "Memory"],
            request_order=["CPU", "Memory"]
        )
        self.process = Process(pid="test_process", manifest=self.manifest)
    
    def test_empty_graph_creation(self):
        """Test creating an empty resource graph."""
        graph = ResourceGraph()
        
        self.assertEqual(len(graph.nodes), 0)
        self.assertEqual(len(graph.edges), 0)
        self.assertEqual(len(graph.resource_owners), 0)
        self.assertEqual(len(graph.process_requests), 0)
    
    def test_add_process_node(self):
        """Test adding a process node to the graph."""
        node = self.graph.add_process_node(self.process)
        
        self.assertEqual(node.node_id, "test_process")
        self.assertEqual(node.node_type, NodeType.PROCESS)
        self.assertIn("test_process", self.graph.nodes)
        self.assertIn("test_process", self.graph.edges)
        self.assertIn("test_process", self.graph.process_requests)
    
    def test_add_duplicate_process_node(self):
        """Test adding duplicate process node fails."""
        self.graph.add_process_node(self.process)
        
        with self.assertRaises(ValueError) as context:
            self.graph.add_process_node(self.process)
        self.assertIn("already exists in graph", str(context.exception))
    
    def test_add_resource_node(self):
        """Test adding a resource node to the graph."""
        node = self.graph.add_resource_node("CPU")
        
        self.assertEqual(node.node_id, "CPU")
        self.assertEqual(node.node_type, NodeType.RESOURCE)
        self.assertIn("CPU", self.graph.nodes)
        self.assertIn("CPU", self.graph.edges)
        self.assertIn("CPU", self.graph.resource_owners)
        self.assertIsNone(self.graph.resource_owners["CPU"])
    
    def test_add_duplicate_resource_node(self):
        """Test adding duplicate resource node fails."""
        self.graph.add_resource_node("CPU")
        
        with self.assertRaises(ValueError) as context:
            self.graph.add_resource_node("CPU")
        self.assertIn("already exists in graph", str(context.exception))
    
    def test_add_edge(self):
        """Test adding edges between nodes."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        
        self.graph.add_edge("test_process", "CPU")
        
        self.assertIn("CPU", self.graph.edges["test_process"])
        self.assertIn("CPU", self.graph.nodes["test_process"].connections)
    
    def test_add_edge_nonexistent_nodes(self):
        """Test adding edge with nonexistent nodes fails."""
        with self.assertRaises(ValueError) as context:
            self.graph.add_edge("nonexistent1", "nonexistent2")
        self.assertIn("Both nodes must exist in the graph", str(context.exception))
    
    def test_remove_edge(self):
        """Test removing edges between nodes."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.add_edge("test_process", "CPU")
        
        self.graph.remove_edge("test_process", "CPU")
        
        self.assertNotIn("CPU", self.graph.edges["test_process"])
        self.assertNotIn("CPU", self.graph.nodes["test_process"].connections)
    
    def test_allocate_resource(self):
        """Test allocating resource to process."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        
        self.graph.allocate_resource("test_process", "CPU")
        
        self.assertEqual(self.graph.resource_owners["CPU"], "test_process")
        self.assertEqual(self.graph.nodes["CPU"].state, NodeState.HOLDING)
        self.assertIn("test_process", self.graph.edges["CPU"])
    
    def test_allocate_already_allocated_resource(self):
        """Test allocating already allocated resource fails."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.resource_owners["CPU"] = "other_process"
        
        with self.assertRaises(ValueError) as context:
            self.graph.allocate_resource("test_process", "CPU")
        self.assertIn("already allocated", str(context.exception))
    
    def test_request_resource_available(self):
        """Test requesting available resource."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        
        self.graph.request_resource("test_process", "CPU")
        
        # Should be allocated immediately
        self.assertEqual(self.graph.resource_owners["CPU"], "test_process")
    
    def test_request_resource_unavailable(self):
        """Test requesting unavailable resource."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.resource_owners["CPU"] = "other_process"
        
        self.graph.request_resource("test_process", "CPU")
        
        # Should create waiting edge
        self.assertIn("CPU", self.graph.edges["test_process"])
        self.assertEqual(self.graph.nodes["test_process"].state, NodeState.WAITING)
        self.assertIn("CPU", self.graph.process_requests["test_process"])
    
    def test_release_resource(self):
        """Test releasing resource."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.allocate_resource("test_process", "CPU")
        
        self.graph.release_resource("test_process", "CPU")
        
        self.assertIsNone(self.graph.resource_owners["CPU"])
        self.assertEqual(self.graph.nodes["CPU"].state, NodeState.AVAILABLE)
        self.assertNotIn("test_process", self.graph.edges["CPU"])
    
    def test_release_resource_not_owned(self):
        """Test releasing resource not owned by process fails."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        
        with self.assertRaises(ValueError) as context:
            self.graph.release_resource("test_process", "CPU")
        self.assertIn("does not own resource", str(context.exception))
    
    def test_detect_cycles_no_cycle(self):
        """Test cycle detection with no cycles."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.add_edge("test_process", "CPU")
        
        cycles = self.graph.detect_cycles()
        self.assertEqual(len(cycles), 0)
    
    def test_detect_cycles_with_cycle(self):
        """Test cycle detection with cycles."""
        # Create a simple cycle: P1 -> R1 -> P2 -> R2 -> P1
        manifest1 = ResourceManifest("P1", ["R1", "R2"], ["R1", "R2"])
        manifest2 = ResourceManifest("P2", ["R1", "R2"], ["R2", "R1"])
        process1 = Process("P1", manifest1)
        process2 = Process("P2", manifest2)
        
        self.graph.add_process_node(process1)
        self.graph.add_process_node(process2)
        self.graph.add_resource_node("R1")
        self.graph.add_resource_node("R2")
        
        # Create cycle
        self.graph.add_edge("P1", "R2")  # P1 waits for R2
        self.graph.add_edge("R2", "P2")  # R2 held by P2
        self.graph.add_edge("P2", "R1")  # P2 waits for R1
        self.graph.add_edge("R1", "P1")  # R1 held by P1
        
        cycles = self.graph.detect_cycles()
        self.assertGreater(len(cycles), 0)
    
    def test_get_waiting_processes(self):
        """Test getting waiting processes."""
        self.graph.add_process_node(self.process)
        self.graph.nodes["test_process"].state = NodeState.WAITING
        
        waiting = self.graph.get_waiting_processes()
        self.assertIn("test_process", waiting)
    
    def test_get_resource_allocation_state(self):
        """Test getting resource allocation state."""
        self.graph.add_resource_node("CPU")
        self.graph.resource_owners["CPU"] = "test_process"
        
        state = self.graph.get_resource_allocation_state()
        self.assertEqual(state["CPU"], "test_process")
    
    def test_remove_process(self):
        """Test removing process from graph."""
        self.graph.add_process_node(self.process)
        self.graph.add_resource_node("CPU")
        self.graph.allocate_resource("test_process", "CPU")
        
        self.graph.remove_process("test_process")
        
        self.assertNotIn("test_process", self.graph.nodes)
        self.assertNotIn("test_process", self.graph.edges)
        self.assertNotIn("test_process", self.graph.process_requests)
        self.assertIsNone(self.graph.resource_owners["CPU"])


if __name__ == '__main__':
    unittest.main()