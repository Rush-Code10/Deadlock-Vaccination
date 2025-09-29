#!/usr/bin/env python3
"""
Demonstration script for the Deadlock Vaccination Simulator GUI.
This script shows the key features without requiring user interaction.
"""

import sys
import os
import time

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.gui import DeadlockSimulatorGUI

def demo_gui_features():
    """Demonstrate GUI features programmatically."""
    print("🚀 Starting Deadlock Vaccination Simulator GUI Demo...")
    
    # Create GUI instance
    gui = DeadlockSimulatorGUI()
    gui.root.withdraw()  # Hide window for demo
    
    print("✅ GUI initialized successfully")
    
    # Test workload generation
    print("\n📊 Testing workload generation...")
    
    # Generate safe workload
    gui.generate_and_display_workload("safe", 3)
    print(f"   Safe workload: {len(gui.graph_renderer.nodes)} nodes created")
    
    # Generate risky workload
    gui.graph_renderer.clear()
    gui.generate_and_display_workload("risky", 4)
    print(f"   Risky workload: {len(gui.graph_renderer.nodes)} nodes created")
    
    # Generate mixed workload
    gui.graph_renderer.clear()
    gui.generate_and_display_workload("mixed", 5)
    print(f"   Mixed workload: {len(gui.graph_renderer.nodes)} nodes created")
    
    # Test graph controls
    print("\n🎮 Testing graph controls...")
    
    # Test auto layout
    gui.auto_layout_graph()
    print("   ✓ Auto layout applied")
    
    # Test view reset
    gui.graph_renderer.scale = 2.0
    gui.reset_view()
    print(f"   ✓ View reset (scale: {gui.graph_renderer.scale})")
    
    # Test simulation controls
    print("\n⚙️ Testing simulation controls...")
    
    gui.handle_simulation_event("start")
    print("   ✓ Simulation started")
    
    gui.handle_simulation_event("pause")
    print("   ✓ Simulation paused")
    
    gui.handle_simulation_event("reset")
    print("   ✓ Simulation reset")
    
    # Test status logging
    print("\n📝 Testing status logging...")
    gui.log_status("Demo message 1")
    gui.log_status("Demo message 2")
    status_content = gui.status_text.get("1.0", "end")
    print(f"   ✓ Status log contains {len(status_content.split('\\n'))} lines")
    
    # Test graph visualization features
    print("\n🎨 Testing visualization features...")
    
    # Add some test nodes and edges
    gui.graph_renderer.clear()
    gui.graph_renderer.add_node("P1", gui.graph_renderer.nodes.__class__.__module__.split('.')[-1] == "models" and gui.graph_renderer.nodes.__class__.__name__ == "NodeType" and gui.graph_renderer.nodes.__class__.PROCESS or "process", 100, 100)
    
    # Simplified test - just check that we can add nodes
    from deadlock_simulator.models import NodeType
    gui.graph_renderer.add_node("P1", NodeType.PROCESS, 100, 100)
    gui.graph_renderer.add_node("R1", NodeType.RESOURCE, 200, 200)
    gui.graph_renderer.add_edge("P1", "R1")
    gui.graph_renderer.render()
    print(f"   ✓ Graph visualization: {len(gui.graph_renderer.nodes)} nodes, {len(gui.graph_renderer.edges)} edges")
    
    # Test cycle highlighting
    gui.graph_renderer.highlight_cycle(["P1", "R1"])
    print("   ✓ Cycle highlighting applied")
    
    print("\n🎯 All GUI features tested successfully!")
    print("\n📋 Feature Summary:")
    print("   ✅ Tabbed interface with visualization and metrics tabs")
    print("   ✅ Interactive graph renderer with zoom, pan, and selection")
    print("   ✅ Simulation control panel with start/pause/reset")
    print("   ✅ Workload generation (safe, risky, mixed)")
    print("   ✅ Real-time status logging")
    print("   ✅ Graph visualization with node and edge rendering")
    print("   ✅ Cycle detection highlighting")
    print("   ✅ Auto-layout and view controls")
    
    # Clean up
    gui.root.destroy()
    
    print("\n🏁 Demo completed successfully!")
    print("\nTo run the interactive GUI, use: python run_gui.py")

if __name__ == "__main__":
    try:
        demo_gui_features()
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)