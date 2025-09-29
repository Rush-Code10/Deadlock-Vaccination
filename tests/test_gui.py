"""
Unit tests for the GUI components of the Deadlock Vaccination Simulator.
"""

import unittest
import tkinter as tk
from unittest.mock import Mock, patch
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deadlock_simulator.gui import (
    GraphRenderer, SimulationControlPanel, DeadlockSimulatorGUI,
    GraphNode, GraphEdge, ViewMode
)
from deadlock_simulator.models import NodeType, NodeState


class TestGraphRenderer(unittest.TestCase):
    """Test cases for the GraphRenderer class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.root = tk.Tk()
        self.root.withdraw()  # Hide window during tests
        self.canvas = tk.Canvas(self.root, width=400, height=400)
        self.renderer = GraphRenderer(self.canvas)
    
    def tearDown(self):
        """Clean up after tests."""
        self.root.destroy()
    
    def test_initialization(self):
        """Test GraphRenderer initialization."""
        self.assertIsInstance(self.renderer.nodes, dict)
        self.assertIsInstance(self.renderer.edges, list)
        self.assertEqual(self.renderer.scale, 1.0)
        self.assertEqual(self.renderer.offset_x, 0)
        self.assertEqual(self.renderer.offset_y, 0)
    
    def test_add_node(self):
        """Test adding nodes to the renderer."""
        self.renderer.add_node("P1", NodeType.PROCESS, 100, 100)
        self.renderer.add_node("R1", NodeType.RESOURCE, 200, 200)
        
        self.assertIn("P1", self.renderer.nodes)
        self.assertIn("R1", self.renderer.nodes)
        
        p1_node = self.renderer.nodes["P1"]
        self.assertEqual(p1_node.node_id, "P1")
        self.assertEqual(p1_node.node_type, NodeType.PROCESS)
        self.assertEqual(p1_node.x, 100)
        self.assertEqual(p1_node.y, 100)
    
    def test_add_edge(self):
        """Test adding edges to the renderer."""
        self.renderer.add_node("P1", NodeType.PROCESS, 100, 100)
        self.renderer.add_node("R1", NodeType.RESOURCE, 200, 200)
        
        self.renderer.add_edge("P1", "R1", color="blue")
        
        self.assertEqual(len(self.renderer.edges), 1)
        edge = self.renderer.edges[0]
        self.assertEqual(edge.from_node, "P1")
        self.assertEqual(edge.to_node, "R1")
        self.assertEqual(edge.color, "blue")
    
    def test_clear(self):
        """Test clearing the renderer."""
        self.renderer.add_node("P1", NodeType.PROCESS, 100, 100)
        self.renderer.add_edge("P1", "R1")
        
        self.renderer.clear()
        
        self.assertEqual(len(self.renderer.nodes), 0)
        self.assertEqual(len(self.renderer.edges), 0)
        self.assertEqual(len(self.renderer.selected_nodes), 0)
    
    def test_update_node_state(self):
        """Test updating node visual state."""
        self.renderer.add_node("P1", NodeType.PROCESS, 100, 100)
        
        self.renderer.update_node_state("P1", NodeState.WAITING)
        self.assertEqual(self.renderer.nodes["P1"].color, "yellow")
        
        self.renderer.update_node_state("P1", NodeState.HOLDING)
        self.assertEqual(self.renderer.nodes["P1"].color, "orange")
        
        self.renderer.update_node_state("P1", NodeState.AVAILABLE)
        self.assertEqual(self.renderer.nodes["P1"].color, "lightgreen")
    
    def test_coordinate_transformation(self):
        """Test coordinate transformation methods."""
        # Test with default scale and offset
        canvas_x, canvas_y = self.renderer._transform_coordinates(100, 200)
        self.assertEqual(canvas_x, 100)
        self.assertEqual(canvas_y, 200)
        
        # Test with scale
        self.renderer.scale = 2.0
        canvas_x, canvas_y = self.renderer._transform_coordinates(100, 200)
        self.assertEqual(canvas_x, 200)
        self.assertEqual(canvas_y, 400)
        
        # Test inverse transformation
        world_x, world_y = self.renderer._inverse_transform_coordinates(200, 400)
        self.assertEqual(world_x, 100)
        self.assertEqual(world_y, 200)
    
    def test_highlight_cycle(self):
        """Test cycle highlighting functionality."""
        self.renderer.add_node("P1", NodeType.PROCESS, 100, 100)
        self.renderer.add_node("P2", NodeType.PROCESS, 200, 100)
        self.renderer.add_node("R1", NodeType.RESOURCE, 150, 200)
        
        self.renderer.add_edge("P1", "R1")
        self.renderer.add_edge("R1", "P2")
        self.renderer.add_edge("P2", "P1")
        
        cycle_nodes = ["P1", "R1", "P2"]
        self.renderer.highlight_cycle(cycle_nodes)
        
        # Check that cycle nodes are highlighted
        for node_id in cycle_nodes:
            if node_id in self.renderer.nodes:
                self.assertEqual(self.renderer.nodes[node_id].color, "red")
    
    def test_auto_layout(self):
        """Test automatic layout functionality."""
        # Add some nodes
        self.renderer.add_node("P1", NodeType.PROCESS, 0, 0)
        self.renderer.add_node("P2", NodeType.PROCESS, 0, 0)
        self.renderer.add_node("R1", NodeType.RESOURCE, 0, 0)
        self.renderer.add_node("R2", NodeType.RESOURCE, 0, 0)
        
        # Apply auto layout
        self.renderer.auto_layout()
        
        # Check that nodes have been repositioned
        for node in self.renderer.nodes.values():
            self.assertNotEqual((node.x, node.y), (0, 0))


class TestSimulationControlPanel(unittest.TestCase):
    """Test cases for the SimulationControlPanel class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.root = tk.Tk()
        self.root.withdraw()  # Hide window during tests
        self.callback_calls = []
        
        def mock_callback(*args):
            self.callback_calls.append(args)
        
        self.panel = SimulationControlPanel(self.root, mock_callback)
    
    def tearDown(self):
        """Clean up after tests."""
        self.root.destroy()
    
    def test_initialization(self):
        """Test control panel initialization."""
        self.assertIsNotNone(self.panel.frame)
        self.assertIsNotNone(self.panel.start_button)
        self.assertIsNotNone(self.panel.pause_button)
        self.assertIsNotNone(self.panel.reset_button)
        self.assertIsNotNone(self.panel.workload_var)
        self.assertIsNotNone(self.panel.process_count)
    
    def test_start_simulation(self):
        """Test starting simulation."""
        self.panel.start_simulation()
        
        self.assertTrue(self.panel.is_running)
        self.assertEqual(self.panel.start_button['state'], 'disabled')
        self.assertEqual(self.panel.pause_button['state'], 'normal')
        self.assertIn(("start",), self.callback_calls)
    
    def test_pause_simulation(self):
        """Test pausing simulation."""
        # First start the simulation
        self.panel.start_simulation()
        self.callback_calls.clear()
        
        # Then pause it
        self.panel.pause_simulation()
        
        self.assertFalse(self.panel.is_running)
        self.assertEqual(self.panel.start_button['state'], 'normal')
        self.assertEqual(self.panel.pause_button['state'], 'disabled')
        self.assertIn(("pause",), self.callback_calls)
    
    def test_reset_simulation(self):
        """Test resetting simulation."""
        self.panel.reset_simulation()
        
        self.assertFalse(self.panel.is_running)
        self.assertEqual(self.panel.start_button['state'], 'normal')
        self.assertEqual(self.panel.pause_button['state'], 'disabled')
        self.assertIn(("reset",), self.callback_calls)
    
    def test_generate_workload(self):
        """Test workload generation."""
        self.panel.workload_var.set("risky")
        self.panel.process_count.set(10)
        
        self.panel.generate_workload()
        
        self.assertIn(("generate_workload", "risky", 10), self.callback_calls)


class TestDeadlockSimulatorGUI(unittest.TestCase):
    """Test cases for the main DeadlockSimulatorGUI class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.gui = DeadlockSimulatorGUI()
        self.gui.root.withdraw()  # Hide window during tests
    
    def tearDown(self):
        """Clean up after tests."""
        self.gui.root.destroy()
    
    def test_initialization(self):
        """Test GUI initialization."""
        self.assertIsNotNone(self.gui.root)
        self.assertIsNotNone(self.gui.notebook)
        self.assertIsNotNone(self.gui.graph_renderer)
        self.assertIsNotNone(self.gui.control_panel)
        self.assertIsNotNone(self.gui.proactive_system)
        self.assertIsNotNone(self.gui.workload_generator)
    
    def test_handle_simulation_events(self):
        """Test simulation event handling."""
        # Test start event
        self.gui.handle_simulation_event("start")
        # Should not raise any exceptions
        
        # Test pause event
        self.gui.handle_simulation_event("pause")
        # Should not raise any exceptions
        
        # Test reset event
        self.gui.handle_simulation_event("reset")
        # Should not raise any exceptions
    
    def test_generate_workload(self):
        """Test workload generation and display."""
        # Test safe workload
        self.gui.generate_and_display_workload("safe", 3)
        self.assertGreater(len(self.gui.graph_renderer.nodes), 0)
        
        # Test risky workload
        self.gui.graph_renderer.clear()
        self.gui.generate_and_display_workload("risky", 2)
        self.assertGreater(len(self.gui.graph_renderer.nodes), 0)
        
        # Test mixed workload
        self.gui.graph_renderer.clear()
        self.gui.generate_and_display_workload("mixed", 4)
        self.assertGreater(len(self.gui.graph_renderer.nodes), 0)
    
    def test_graph_controls(self):
        """Test graph control functions."""
        # Add some nodes first
        self.gui.generate_and_display_workload("safe", 2)
        
        # Test auto layout
        self.gui.auto_layout_graph()
        # Should not raise exceptions
        
        # Test clear selection
        self.gui.graph_renderer.selected_nodes.add("test")
        self.gui.clear_selection()
        self.assertEqual(len(self.gui.graph_renderer.selected_nodes), 0)
        
        # Test reset view
        self.gui.graph_renderer.scale = 2.0
        self.gui.reset_view()
        self.assertEqual(self.gui.graph_renderer.scale, 1.0)
    
    def test_status_logging(self):
        """Test status message logging."""
        initial_content = self.gui.status_text.get("1.0", tk.END)
        
        self.gui.log_status("Test message")
        
        new_content = self.gui.status_text.get("1.0", tk.END)
        self.assertIn("Test message", new_content)
        self.assertNotEqual(initial_content, new_content)


class TestGraphDataStructures(unittest.TestCase):
    """Test cases for graph data structures."""
    
    def test_graph_node(self):
        """Test GraphNode dataclass."""
        node = GraphNode("P1", NodeType.PROCESS, 100, 200)
        
        self.assertEqual(node.node_id, "P1")
        self.assertEqual(node.node_type, NodeType.PROCESS)
        self.assertEqual(node.x, 100)
        self.assertEqual(node.y, 200)
        self.assertEqual(node.radius, 20)  # default value
        self.assertFalse(node.selected)  # default value
    
    def test_graph_edge(self):
        """Test GraphEdge dataclass."""
        edge = GraphEdge("P1", "R1", color="red", width=3)
        
        self.assertEqual(edge.from_node, "P1")
        self.assertEqual(edge.to_node, "R1")
        self.assertEqual(edge.color, "red")
        self.assertEqual(edge.width, 3)
        self.assertFalse(edge.animated)  # default value


if __name__ == '__main__':
    # Run tests with minimal output
    unittest.main(verbosity=2, buffer=True)