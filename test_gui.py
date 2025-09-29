#!/usr/bin/env python3
"""
Test script for GUI components without launching the full interface.
"""

import sys
import os
import tkinter as tk

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.gui import GraphRenderer, SimulationControlPanel, DeadlockSimulatorGUI
from deadlock_simulator.models import NodeType

def test_graph_renderer():
    """Test the GraphRenderer component."""
    print("Testing GraphRenderer...")
    
    root = tk.Tk()
    root.withdraw()  # Hide the window
    
    canvas = tk.Canvas(root, width=400, height=400)
    renderer = GraphRenderer(canvas)
    
    # Test adding nodes
    renderer.add_node("P1", NodeType.PROCESS, 100, 100)
    renderer.add_node("R1", NodeType.RESOURCE, 200, 200)
    renderer.add_node("P2", NodeType.PROCESS, 300, 100)
    
    # Test adding edges
    renderer.add_edge("P1", "R1")
    renderer.add_edge("P2", "R1")
    
    # Test rendering
    renderer.render()
    
    # Test auto layout
    renderer.auto_layout()
    
    print("✓ GraphRenderer tests passed")
    root.destroy()

def test_control_panel():
    """Test the SimulationControlPanel component."""
    print("Testing SimulationControlPanel...")
    
    root = tk.Tk()
    root.withdraw()  # Hide the window
    
    def dummy_callback(*args):
        pass
    
    panel = SimulationControlPanel(root, dummy_callback)
    
    # Test that all widgets are created
    assert hasattr(panel, 'start_button')
    assert hasattr(panel, 'pause_button')
    assert hasattr(panel, 'reset_button')
    assert hasattr(panel, 'workload_var')
    assert hasattr(panel, 'process_count')
    
    print("✓ SimulationControlPanel tests passed")
    root.destroy()

def test_gui_initialization():
    """Test GUI initialization without showing the window."""
    print("Testing GUI initialization...")
    
    # Create GUI instance but don't run mainloop
    gui = DeadlockSimulatorGUI()
    gui.root.withdraw()  # Hide the window
    
    # Test that main components are initialized
    assert hasattr(gui, 'notebook')
    assert hasattr(gui, 'graph_renderer')
    assert hasattr(gui, 'control_panel')
    assert hasattr(gui, 'canvas')
    assert hasattr(gui, 'status_text')
    
    # Test workload generation
    gui.generate_and_display_workload("safe", 3)
    
    print("✓ GUI initialization tests passed")
    gui.root.destroy()

def main():
    """Run all GUI tests."""
    print("Running GUI component tests...\n")
    
    try:
        test_graph_renderer()
        test_control_panel()
        test_gui_initialization()
        
        print("\n✅ All GUI tests passed successfully!")
        print("\nTo run the full GUI application, use: python run_gui.py")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())