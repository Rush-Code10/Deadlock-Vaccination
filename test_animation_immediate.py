#!/usr/bin/env python3
"""
Quick test script to immediately trigger cycle detection animation.
This bypasses the normal simulation and creates a guaranteed deadlock scenario.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.gui import DeadlockSimulatorGUI
from deadlock_simulator.models import Process, ResourceManifest
from deadlock_simulator.analyzer import Cycle
import tkinter as tk

def create_test_gui_with_cycles():
    """Create GUI with pre-loaded cycles for immediate animation testing."""
    
    # Create GUI
    app = DeadlockSimulatorGUI()
    
    # Create mock processes for visualization
    manifest1 = ResourceManifest(
        process_id="P1",
        required_resources=["R1", "R2"],
        request_order=["R1", "R2"]
    )
    
    manifest2 = ResourceManifest(
        process_id="P2", 
        required_resources=["R2", "R1"],
        request_order=["R2", "R1"]
    )
    
    process1 = Process(pid="P1", manifest=manifest1)
    process2 = Process(pid="P2", manifest=manifest2)
    
    # Add processes to current processes list
    app.current_processes = [process1, process2]
    
    # Create a mock cycle
    mock_cycle = Cycle(
        nodes=["P1", "R1", "P2", "R2", "P1"],
        processes=["P1", "P2"],
        resources=["R1", "R2"]
    )
    
    # Add cycle to detected cycles
    app.detected_cycles = [mock_cycle]
    
    # Set up the graph visualization
    app.graph_renderer.clear()
    
    # Add nodes to visualization
    app.graph_renderer.add_node("P1", app.resource_graph.nodes.get("P1", type("obj", (), {"node_type": type("NodeType", (), {"value": "process"})()}))().node_type if "P1" in app.resource_graph.nodes else type("NodeType", (), {"PROCESS": "process"})().PROCESS, 100, 100)
    app.graph_renderer.add_node("P2", type("NodeType", (), {"PROCESS": "process"})().PROCESS, 300, 100)
    app.graph_renderer.add_node("R1", type("NodeType", (), {"RESOURCE": "resource"})().RESOURCE, 100, 200)
    app.graph_renderer.add_node("R2", type("NodeType", (), {"RESOURCE": "resource"})().RESOURCE, 300, 200)
    
    # Add edges
    app.graph_renderer.add_edge("P1", "R1")
    app.graph_renderer.add_edge("R1", "P2") 
    app.graph_renderer.add_edge("P2", "R2")
    app.graph_renderer.add_edge("R2", "P1")
    
    # Render the graph
    app.graph_renderer.render()
    
    # Enable the animation button
    app.control_panel.animate_cycle_button.config(state=tk.NORMAL)
    
    # Log status
    app.log_status("Test scenario loaded with guaranteed deadlock cycle")
    app.log_status("Deadlock cycle detected: P1 -> R1 -> P2 -> R2 -> P1")
    app.log_status("Animation button is now enabled - click to see the animation!")
    
    return app

if __name__ == "__main__":
    print("Creating GUI with pre-loaded deadlock cycle for immediate animation testing...")
    app = create_test_gui_with_cycles()
    app.run()