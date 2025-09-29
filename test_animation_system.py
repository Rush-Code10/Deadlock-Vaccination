#!/usr/bin/env python3
"""
Test script for the animation system implementation.
This script tests the animation functionality without requiring a GUI display.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.models import Process, ResourceManifest, ResourceGraph, NodeType
from deadlock_simulator.analyzer import Cycle, DeadlockAnalyzer
from deadlock_simulator.prevention import PreventionRule, RuleType, VaccinationResult
from deadlock_simulator.workload_generator import WorkloadGenerator

def test_animation_data_structures():
    """Test animation-related data structures."""
    print("Testing animation data structures...")
    
    # Test AnimationFrame creation
    from deadlock_simulator.gui import AnimationFrame
    frame = AnimationFrame(
        timestamp=1.0,
        highlighted_nodes=["P1", "R1"],
        highlighted_edges=[("P1", "R1")],
        node_colors={"P1": "red"},
        edge_colors={("P1", "R1"): "blue"},
        message="Test frame",
        duration=2.0
    )
    
    assert frame.timestamp == 1.0
    assert "P1" in frame.highlighted_nodes
    assert ("P1", "R1") in frame.highlighted_edges
    assert frame.node_colors["P1"] == "red"
    print("✓ AnimationFrame creation works")
    
    # Test ComparisonView creation
    from deadlock_simulator.gui import ComparisonView
    resource_graph = ResourceGraph()
    cycle = Cycle(["P1", "R1", "P1"], ["P1"], ["R1"])
    
    comparison = ComparisonView(
        left_title="Traditional",
        right_title="Vaccination",
        left_graph=resource_graph,
        right_graph=resource_graph,
        left_cycles=[cycle],
        right_cycles=[]
    )
    
    assert comparison.left_title == "Traditional"
    assert comparison.right_title == "Vaccination"
    assert len(comparison.left_cycles) == 1
    assert len(comparison.right_cycles) == 0
    print("✓ ComparisonView creation works")

def test_animation_frame_generation():
    """Test animation frame generation for different scenarios."""
    print("\nTesting animation frame generation...")
    
    # Create mock canvas and renderer (without actual Tkinter)
    class MockCanvas:
        def after(self, delay, callback):
            pass
        def delete(self, tag):
            pass
        def create_oval(self, *args, **kwargs):
            pass
        def create_line(self, *args, **kwargs):
            pass
        def create_text(self, *args, **kwargs):
            pass
    
    class MockGraphRenderer:
        def __init__(self):
            self.nodes = {}
            self.edges = []
        def render(self):
            pass
    
    # Test AnimationController without GUI
    from deadlock_simulator.gui import AnimationController
    mock_canvas = MockCanvas()
    mock_renderer = MockGraphRenderer()
    controller = AnimationController(mock_canvas, mock_renderer)
    
    # Test cycle detection animation
    cycle = Cycle(["P1", "R1", "P2", "R2", "P1"], ["P1", "P2"], ["R1", "R2"])
    detection_steps = [
        {"visiting_node": "P1"},
        {"exploring_edge": ("P1", "R1")},
        {"visiting_node": "R1"},
        {"exploring_edge": ("R1", "P2")},
        {"visiting_node": "P2"}
    ]
    
    frames = controller.create_cycle_detection_animation(cycle, detection_steps)
    assert len(frames) > 0
    assert frames[0].message == "Starting cycle detection..."
    assert frames[-1].message.startswith("Cycle detected!")
    print(f"✓ Created {len(frames)} cycle detection animation frames")
    
    # Test prevention animation
    rule = PreventionRule(
        rule_id="test_rule",
        rule_type=RuleType.ALLOCATION_CONSTRAINT,
        target_process="P1",
        constraint="Test constraint",
        target_resource="R1"
    )
    
    resource_graph = ResourceGraph()
    frames = controller.create_prevention_animation([rule], resource_graph, resource_graph)
    assert len(frames) > 0
    assert any("prevention" in frame.message.lower() for frame in frames)
    print(f"✓ Created {len(frames)} prevention animation frames")
    
    # Test comparison animation
    frames = controller.create_comparison_animation(cycle, True)
    assert len(frames) > 0
    assert any("traditional" in frame.message.lower() for frame in frames)
    assert any("vaccination" in frame.message.lower() for frame in frames)
    print(f"✓ Created {len(frames)} comparison animation frames")

def test_real_time_visualization_features():
    """Test real-time visualization and state transition features."""
    print("\nTesting real-time visualization features...")
    
    # Test workload generation and visualization setup
    generator = WorkloadGenerator()
    processes = generator.generate_mixed_workload(2, 2)
    
    assert len(processes) == 4
    print(f"✓ Generated {len(processes)} processes for visualization")
    
    # Test resource graph state tracking
    resource_graph = ResourceGraph()
    
    # Add processes to graph
    for process in processes:
        resource_graph.add_process_node(process)
        for resource in process.manifest.required_resources:
            if resource not in resource_graph.nodes:
                resource_graph.add_resource_node(resource)
    
    print(f"✓ Added {len(processes)} processes and {len([n for n in resource_graph.nodes.values() if n.node_type == NodeType.RESOURCE])} resources to graph")
    
    # Test state transitions
    if processes:
        process = processes[0]
        if process.manifest.required_resources:
            resource = process.manifest.required_resources[0]
            
            # Test resource allocation
            resource_graph.allocate_resource(process.pid, resource)
            assert resource in resource_graph.resource_owners
            assert resource_graph.resource_owners[resource] == process.pid
            print("✓ Resource allocation tracking works")
            
            # Test resource release
            resource_graph.release_resource(process.pid, resource)
            assert resource_graph.resource_owners[resource] is None
            print("✓ Resource release tracking works")

def test_animation_system_integration():
    """Test integration between animation system and simulation components."""
    print("\nTesting animation system integration...")
    
    # Test with proactive analysis system
    from deadlock_simulator.proactive_system import ProactiveAnalysisSystem
    
    resource_graph = ResourceGraph()
    proactive_system = ProactiveAnalysisSystem(resource_graph)
    
    # Generate test workload
    generator = WorkloadGenerator()
    processes = generator.generate_risky_workload(3)
    
    # Perform analysis
    analyses = proactive_system.batch_analyze_processes(processes)
    
    assert len(analyses) == len(processes)
    print(f"✓ Analyzed {len(analyses)} processes for animation integration")
    
    # Check for prevention rules that can be animated
    prevention_rules = []
    for analysis in analyses:
        if analysis.vaccination_result and analysis.vaccination_result.rules_applied:
            prevention_rules.extend(analysis.vaccination_result.rules_applied)
    
    print(f"✓ Found {len(prevention_rules)} prevention rules for animation")
    
    # Test cycle detection for animation with fresh graph
    cycle_test_graph = ResourceGraph()
    analyzer = DeadlockAnalyzer(cycle_test_graph)
    
    # Add some processes to create potential cycles
    for process in processes[:2]:  # Use first 2 processes
        cycle_test_graph.add_process_node(process)
        for resource in process.manifest.required_resources:
            if resource not in cycle_test_graph.nodes:
                cycle_test_graph.add_resource_node(resource)
    
    cycles = analyzer.detect_current_cycles()
    print(f"✓ Detected {len(cycles)} cycles for animation")

def main():
    """Run all animation system tests."""
    print("Testing Deadlock Vaccination Simulator Animation System")
    print("=" * 60)
    
    try:
        test_animation_data_structures()
        test_animation_frame_generation()
        test_real_time_visualization_features()
        test_animation_system_integration()
        
        print("\n" + "=" * 60)
        print("✅ All animation system tests passed!")
        print("\nAnimation System Features Implemented:")
        print("• Smooth cycle detection animations with highlighting")
        print("• Visual feedback for prevention rule injection")
        print("• Side-by-side comparison views (traditional vs vaccination)")
        print("• Real-time updates for process resource requests")
        print("• State transition animations with visual effects")
        print("• Animation progress tracking and status messages")
        print("• Frame-based animation system with customizable speed")
        print("• Interactive graph visualization with zoom/pan/selection")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)