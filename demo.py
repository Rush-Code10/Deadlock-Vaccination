#!/usr/bin/env python3
"""
Demo script for the Deadlock Vaccination Simulator core models.

This script demonstrates the functionality of the core data models
and process management system.
"""

from deadlock_simulator import Process, ResourceManifest, ResourceGraph, WorkloadGenerator


def demo_basic_functionality():
    """Demonstrate basic functionality of core models."""
    print("=== Deadlock Vaccination Simulator Demo ===\n")
    
    # 1. Create resource manifests
    print("1. Creating Resource Manifests:")
    manifest1 = ResourceManifest(
        process_id="Process_A",
        required_resources=["CPU", "Memory", "Disk"],
        request_order=["CPU", "Memory", "Disk"],
        hold_duration={"CPU": 2.0, "Memory": 1.5, "Disk": 1.0},
        priority=3
    )
    
    manifest2 = ResourceManifest(
        process_id="Process_B", 
        required_resources=["CPU", "Memory", "Disk"],
        request_order=["Disk", "CPU", "Memory"],  # Different order - potential deadlock!
        hold_duration={"CPU": 1.0, "Memory": 2.0, "Disk": 1.5},
        priority=2
    )
    
    print(f"   Process A: {manifest1.request_order}")
    print(f"   Process B: {manifest2.request_order}")
    print("   Note: Different ordering could lead to deadlock!\n")
    
    # 2. Create processes
    print("2. Creating Processes:")
    process_a = Process(pid="Process_A", manifest=manifest1)
    process_b = Process(pid="Process_B", manifest=manifest2)
    
    print(f"   {process_a.pid}: State = {process_a.state.value}")
    print(f"   {process_b.pid}: State = {process_b.state.value}\n")
    
    # 3. Create resource graph
    print("3. Setting up Resource Graph:")
    graph = ResourceGraph()
    
    # Add nodes
    graph.add_process_node(process_a)
    graph.add_process_node(process_b)
    graph.add_resource_node("CPU")
    graph.add_resource_node("Memory")
    graph.add_resource_node("Disk")
    
    print(f"   Added {len([n for n in graph.nodes.values() if n.node_type.value == 'process'])} processes")
    print(f"   Added {len([n for n in graph.nodes.values() if n.node_type.value == 'resource'])} resources\n")
    
    # 4. Simulate resource requests
    print("4. Simulating Resource Requests:")
    
    # Process A requests CPU (first in its order)
    next_resource_a = process_a.get_next_resource_request()
    print(f"   Process A requests: {next_resource_a}")
    process_a.request_resource(next_resource_a)
    graph.request_resource("Process_A", next_resource_a)
    
    # Process B requests Disk (first in its order)
    next_resource_b = process_b.get_next_resource_request()
    print(f"   Process B requests: {next_resource_b}")
    process_b.request_resource(next_resource_b)
    graph.request_resource("Process_B", next_resource_b)
    
    print(f"   Resource allocation: {graph.get_resource_allocation_state()}\n")
    
    # 5. Check for cycles
    print("5. Checking for Deadlock Cycles:")
    cycles = graph.detect_cycles()
    if cycles:
        print(f"   WARNING: {len(cycles)} cycle(s) detected!")
        for i, cycle in enumerate(cycles):
            print(f"   Cycle {i+1}: {' -> '.join(cycle)}")
    else:
        print("   No cycles detected (yet)")
    
    print()


def demo_workload_generator():
    """Demonstrate workload generation capabilities."""
    print("=== Workload Generator Demo ===\n")
    
    generator = WorkloadGenerator(seed=42)  # Reproducible results
    
    # Generate different types of workloads
    print("1. Safe Workload (consistent ordering):")
    safe_processes = generator.generate_safe_workload(3)
    for process in safe_processes:
        print(f"   {process.pid}: {process.manifest.request_order}")
    
    print("\n2. Risky Workload (conflicting ordering):")
    risky_processes = generator.generate_risky_workload(3)
    for process in risky_processes:
        print(f"   {process.pid}: {process.manifest.request_order}")
    
    print("\n3. Guaranteed Deadlock Scenario:")
    deadlock_processes = generator.generate_deadlock_scenario()
    for process in deadlock_processes:
        print(f"   {process.pid}: {process.manifest.request_order}")
    
    print("\n4. Workload Validation:")
    validation = generator.validate_workload(deadlock_processes)
    print(f"   Valid: {validation['valid']}")
    print(f"   Deadlock Risk: {validation['deadlock_risk']}")
    print(f"   Conflicts: {len(validation['potential_conflicts'])}")
    
    if validation['potential_conflicts']:
        for conflict in validation['potential_conflicts']:
            print(f"   - {conflict['resources']} conflict between {conflict['processes']}")


def demo_process_lifecycle():
    """Demonstrate complete process lifecycle."""
    print("\n=== Process Lifecycle Demo ===\n")
    
    # Create a simple process
    manifest = ResourceManifest(
        process_id="Demo_Process",
        required_resources=["Resource1", "Resource2"],
        request_order=["Resource1", "Resource2"],
        hold_duration={"Resource1": 1.0, "Resource2": 2.0}
    )
    
    process = Process(pid="Demo_Process", manifest=manifest)
    graph = ResourceGraph()
    
    # Set up graph
    graph.add_process_node(process)
    graph.add_resource_node("Resource1")
    graph.add_resource_node("Resource2")
    
    print("Process Lifecycle Simulation:")
    print(f"1. Initial state: {process.state.value}")
    
    # Request first resource
    resource1 = process.get_next_resource_request()
    print(f"2. Requesting {resource1}")
    process.request_resource(resource1)
    graph.request_resource(process.pid, resource1)
    process.acquire_resource(resource1)
    print(f"   State: {process.state.value}, Held: {list(process.held_resources)}")
    
    # Request second resource
    resource2 = process.get_next_resource_request()
    print(f"3. Requesting {resource2}")
    process.request_resource(resource2)
    graph.request_resource(process.pid, resource2)
    process.acquire_resource(resource2)
    print(f"   State: {process.state.value}, Held: {list(process.held_resources)}")
    
    # Release resources
    print("4. Releasing resources")
    for resource in list(process.held_resources):
        process.release_resource(resource)
        graph.release_resource(process.pid, resource)
    
    # Mark complete
    process.mark_completed()
    print(f"5. Final state: {process.state.value}")
    print(f"   Execution time: {process.get_execution_time():.3f} seconds")


if __name__ == "__main__":
    demo_basic_functionality()
    demo_workload_generator()
    demo_process_lifecycle()
    
    print("\n=== Demo Complete ===")
    print("Core data models and process management system are working correctly!")
    print("Ready for deadlock analysis and vaccination implementation.")