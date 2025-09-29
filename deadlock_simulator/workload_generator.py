"""
Workload generator for creating different types of process workloads.

This module provides functionality to generate safe, risky, and mixed workloads
for testing the deadlock vaccination system under various scenarios.
"""

import random
from typing import List, Dict, Set
from .models import Process, ResourceManifest


class WorkloadGenerator:
    """
    Generates different types of workloads for deadlock simulation testing.
    
    This class can create:
    - Safe workloads: Processes that follow consistent resource ordering
    - Risky workloads: Processes with conflicting resource orders (high deadlock potential)
    - Mixed workloads: Combination of safe and risky processes
    """
    
    def __init__(self, available_resources: List[str] = None, seed: int = None):
        """
        Initialize the workload generator.
        
        Args:
            available_resources: List of available resource IDs
            seed: Random seed for reproducible workload generation
        """
        if seed is not None:
            random.seed(seed)
        
        self.available_resources = available_resources or [
            "CPU1", "CPU2", "Memory1", "Memory2", "Disk1", "Disk2",
            "Network1", "Network2", "Printer1", "Scanner1"
        ]
        
        # Predefined safe ordering patterns
        self.safe_patterns = [
            ["CPU1", "Memory1", "Disk1"],
            ["CPU2", "Memory2", "Disk2"],
            ["Network1", "Printer1"],
            ["Network2", "Scanner1"],
            ["CPU1", "Network1", "Disk1"],
            ["CPU2", "Network2", "Disk2"]
        ]
        
        # Predefined risky patterns (circular dependencies)
        self.risky_patterns = [
            (["CPU1", "Memory1", "Disk1"], ["Disk1", "CPU1", "Memory1"]),
            (["CPU2", "Memory2", "Network1"], ["Network1", "CPU2", "Memory2"]),
            (["Memory1", "Disk2", "Printer1"], ["Printer1", "Memory1", "Disk2"]),
            (["CPU1", "Network2", "Scanner1"], ["Scanner1", "CPU1", "Network2"])
        ]
    
    def generate_safe_workload(self, count: int) -> List[Process]:
        """
        Generate a workload of processes that will not cause deadlocks.
        
        Safe processes follow consistent resource ordering patterns that
        prevent circular wait conditions.
        
        Args:
            count: Number of processes to generate
            
        Returns:
            List of safe processes
        """
        processes = []
        
        for i in range(count):
            # Select a safe pattern or create a new one
            if i < len(self.safe_patterns):
                pattern = self.safe_patterns[i % len(self.safe_patterns)]
                # Filter pattern to only include available resources
                resources = [res for res in pattern if res in self.available_resources]
                if not resources:
                    # If no resources from pattern are available, create new pattern
                    num_resources = min(random.randint(2, 4), len(self.available_resources))
                    resources = sorted(random.sample(self.available_resources, num_resources))
            else:
                # Create new safe pattern by sorting resources alphabetically
                num_resources = min(random.randint(2, 4), len(self.available_resources))
                resources = sorted(random.sample(self.available_resources, num_resources))
            
            # Ensure we have at least one resource
            if not resources:
                resources = [self.available_resources[0]]
            
            # Create resource manifest
            process_id = f"safe_process_{i+1}"
            hold_durations = {res: random.uniform(0.5, 2.0) for res in resources}
            
            manifest = ResourceManifest(
                process_id=process_id,
                required_resources=resources,
                request_order=resources,  # Same order as required
                hold_duration=hold_durations,
                priority=random.randint(1, 5)
            )
            
            process = Process(pid=process_id, manifest=manifest)
            processes.append(process)
        
        return processes
    
    def generate_risky_workload(self, count: int) -> List[Process]:
        """
        Generate a workload of processes with high deadlock potential.
        
        Risky processes have conflicting resource ordering that can lead
        to circular wait conditions and deadlocks.
        
        Args:
            count: Number of processes to generate
            
        Returns:
            List of risky processes
        """
        processes = []
        
        for i in range(count):
            if i < len(self.risky_patterns) * 2:
                # Use predefined risky patterns
                pattern_idx = i // 2
                order_idx = i % 2
                pattern = self.risky_patterns[pattern_idx]
                # Filter pattern to only include available resources
                resources = [res for res in pattern[order_idx] if res in self.available_resources]
                if not resources:
                    # If no resources from pattern are available, create new pattern
                    num_resources = min(random.randint(3, 5), len(self.available_resources))
                    resources = random.sample(self.available_resources, num_resources)
                    random.shuffle(resources)
            else:
                # Create new risky pattern
                num_resources = min(random.randint(3, 5), len(self.available_resources))
                resources = random.sample(self.available_resources, num_resources)
                
                # Randomly shuffle to create potential conflicts
                random.shuffle(resources)
            
            # Ensure we have at least one resource
            if not resources:
                resources = [self.available_resources[0]]
            
            # Create resource manifest
            process_id = f"risky_process_{i+1}"
            hold_durations = {res: random.uniform(1.0, 3.0) for res in resources}
            
            manifest = ResourceManifest(
                process_id=process_id,
                required_resources=resources,
                request_order=resources,
                hold_duration=hold_durations,
                priority=random.randint(1, 5)
            )
            
            process = Process(pid=process_id, manifest=manifest)
            processes.append(process)
        
        return processes
    
    def generate_mixed_workload(self, safe_count: int, risky_count: int) -> List[Process]:
        """
        Generate a mixed workload combining safe and risky processes.
        
        Args:
            safe_count: Number of safe processes to generate
            risky_count: Number of risky processes to generate
            
        Returns:
            List of mixed processes (safe + risky)
        """
        safe_processes = self.generate_safe_workload(safe_count)
        risky_processes = self.generate_risky_workload(risky_count)
        
        # Combine and shuffle to mix safe and risky processes
        all_processes = safe_processes + risky_processes
        random.shuffle(all_processes)
        
        return all_processes
    
    def generate_custom_workload(self, 
                                process_configs: List[Dict]) -> List[Process]:
        """
        Generate a custom workload based on specific configurations.
        
        Args:
            process_configs: List of dictionaries containing process specifications
                Each dict should have: 'resources', 'order', 'priority' (optional)
                
        Returns:
            List of custom processes
        """
        processes = []
        
        for i, config in enumerate(process_configs):
            resources = config['resources']
            order = config.get('order', resources)
            priority = config.get('priority', random.randint(1, 5))
            
            process_id = f"custom_process_{i+1}"
            hold_durations = {res: random.uniform(0.5, 2.5) for res in resources}
            
            manifest = ResourceManifest(
                process_id=process_id,
                required_resources=resources,
                request_order=order,
                hold_duration=hold_durations,
                priority=priority
            )
            
            process = Process(pid=process_id, manifest=manifest)
            processes.append(process)
        
        return processes
    
    def generate_deadlock_scenario(self) -> List[Process]:
        """
        Generate a specific scenario guaranteed to create a deadlock
        without vaccination intervention.
        
        Returns:
            List of processes that will deadlock
        """
        # Classic two-process deadlock scenario
        process1_manifest = ResourceManifest(
            process_id="deadlock_process_1",
            required_resources=["ResourceA", "ResourceB"],
            request_order=["ResourceA", "ResourceB"],
            hold_duration={"ResourceA": 2.0, "ResourceB": 2.0},
            priority=1
        )
        
        process2_manifest = ResourceManifest(
            process_id="deadlock_process_2",
            required_resources=["ResourceA", "ResourceB"],
            request_order=["ResourceB", "ResourceA"],  # Opposite order!
            hold_duration={"ResourceA": 2.0, "ResourceB": 2.0},
            priority=1
        )
        
        process1 = Process(pid="deadlock_process_1", manifest=process1_manifest)
        process2 = Process(pid="deadlock_process_2", manifest=process2_manifest)
        
        return [process1, process2]
    
    def generate_complex_deadlock_scenario(self, num_processes: int = 4) -> List[Process]:
        """
        Generate a complex multi-process deadlock scenario.
        
        Args:
            num_processes: Number of processes in the deadlock cycle
            
        Returns:
            List of processes that will create a complex deadlock
        """
        if num_processes < 3:
            raise ValueError("Complex deadlock requires at least 3 processes")
        
        processes = []
        resources = [f"Resource{chr(65+i)}" for i in range(num_processes)]
        
        for i in range(num_processes):
            # Each process requests resources in a way that creates a cycle
            # Process i requests Resource i, then Resource (i+1) % num_processes
            current_resource = resources[i]
            next_resource = resources[(i + 1) % num_processes]
            
            manifest = ResourceManifest(
                process_id=f"complex_deadlock_process_{i+1}",
                required_resources=[current_resource, next_resource],
                request_order=[current_resource, next_resource],
                hold_duration={current_resource: 2.0, next_resource: 2.0},
                priority=1
            )
            
            process = Process(pid=f"complex_deadlock_process_{i+1}", manifest=manifest)
            processes.append(process)
        
        return processes
    
    def validate_workload(self, processes: List[Process]) -> Dict[str, any]:
        """
        Validate a workload and provide analysis.
        
        Args:
            processes: List of processes to validate
            
        Returns:
            Dictionary containing validation results and analysis
        """
        if not processes:
            return {"valid": False, "error": "Empty workload"}
        
        # Check for duplicate process IDs
        process_ids = [p.pid for p in processes]
        if len(process_ids) != len(set(process_ids)):
            return {"valid": False, "error": "Duplicate process IDs found"}
        
        # Analyze resource usage patterns
        all_resources = set()
        resource_orders = {}
        
        for process in processes:
            all_resources.update(process.manifest.required_resources)
            
            # Track resource ordering patterns
            for i, resource in enumerate(process.manifest.request_order):
                if resource not in resource_orders:
                    resource_orders[resource] = []
                resource_orders[resource].append((process.pid, i))
        
        # Detect potential ordering conflicts
        conflicts = []
        resource_list = list(all_resources)
        
        for i in range(len(resource_list)):
            for j in range(i + 1, len(resource_list)):
                res1, res2 = resource_list[i], resource_list[j]
                
                # Find processes that use both resources
                processes_with_both = []
                for process in processes:
                    if res1 in process.manifest.request_order and res2 in process.manifest.request_order:
                        order1 = process.manifest.request_order.index(res1)
                        order2 = process.manifest.request_order.index(res2)
                        processes_with_both.append((process.pid, order1 < order2))
                
                # Check for conflicting orders
                if len(processes_with_both) >= 2:
                    orders = [order for _, order in processes_with_both]
                    if not all(orders) and any(orders):  # Mixed True/False
                        conflict_processes = [pid for pid, _ in processes_with_both]
                        conflicts.append({
                            "resources": [res1, res2],
                            "processes": conflict_processes,
                            "type": "ordering_conflict"
                        })
        
        return {
            "valid": True,
            "process_count": len(processes),
            "unique_resources": len(all_resources),
            "resources": sorted(all_resources),
            "potential_conflicts": conflicts,
            "deadlock_risk": "HIGH" if conflicts else "LOW"
        }