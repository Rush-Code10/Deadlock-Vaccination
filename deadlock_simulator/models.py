"""
Core data models for the Deadlock Vaccination Simulator.

This module contains the fundamental data structures for processes, resource manifests,
and resource graphs used throughout the simulation system.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from enum import Enum
import uuid
import time


class ProcessState(Enum):
    """Enumeration of possible process states."""
    READY = "ready"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    TERMINATED = "terminated"


class NodeType(Enum):
    """Enumeration of graph node types."""
    PROCESS = "process"
    RESOURCE = "resource"


class NodeState(Enum):
    """Enumeration of node states in the resource graph."""
    WAITING = "waiting"
    HOLDING = "holding"
    AVAILABLE = "available"


@dataclass
class ResourceManifest:
    """
    Defines resource requirements and request ordering for a process.
    
    Attributes:
        process_id: Unique identifier for the process
        required_resources: List of all resources needed by the process
        request_order: Order in which resources should be requested
        hold_duration: How long each resource is held (in seconds)
        priority: Process priority (higher number = higher priority)
    """
    process_id: str
    required_resources: List[str]
    request_order: List[str]
    hold_duration: Dict[str, float] = field(default_factory=dict)
    priority: int = 0
    
    def __post_init__(self):
        """Validate the resource manifest after initialization."""
        self._validate()
    
    def _validate(self):
        """Validate the resource manifest for consistency and completeness."""
        if not self.process_id:
            raise ValueError("Process ID cannot be empty")
        
        if not self.required_resources:
            raise ValueError("Required resources list cannot be empty")
        
        if not self.request_order:
            raise ValueError("Request order cannot be empty")
        
        # Ensure all resources in request_order are in required_resources
        required_set = set(self.required_resources)
        order_set = set(self.request_order)
        
        if not order_set.issubset(required_set):
            missing = order_set - required_set
            raise ValueError(f"Request order contains resources not in required list: {missing}")
        
        if not required_set.issubset(order_set):
            missing = required_set - order_set
            raise ValueError(f"Required resources missing from request order: {missing}")
        
        # Validate hold durations
        for resource, duration in self.hold_duration.items():
            if resource not in self.required_resources:
                raise ValueError(f"Hold duration specified for unknown resource: {resource}")
            if duration < 0:
                raise ValueError(f"Hold duration cannot be negative for resource: {resource}")
        
        # Set default hold durations for resources without specified durations
        for resource in self.required_resources:
            if resource not in self.hold_duration:
                self.hold_duration[resource] = 1.0  # Default 1 second hold
    
    def get_next_resource(self, current_index: int) -> Optional[str]:
        """Get the next resource to request based on current position in order."""
        if 0 <= current_index < len(self.request_order):
            return self.request_order[current_index]
        return None
    
    def get_hold_duration(self, resource: str) -> float:
        """Get the hold duration for a specific resource."""
        return self.hold_duration.get(resource, 1.0)


@dataclass
class Process:
    """
    Represents a process with resource requirements and execution state.
    
    Attributes:
        pid: Process identifier
        manifest: Resource manifest defining requirements
        state: Current process state
        held_resources: Set of currently held resources
        requested_resources: Set of currently requested resources
        current_request_index: Current position in request order
        start_time: When the process was created
        completion_time: When the process completed (if applicable)
    """
    pid: str
    manifest: ResourceManifest
    state: ProcessState = ProcessState.READY
    held_resources: Set[str] = field(default_factory=set)
    requested_resources: Set[str] = field(default_factory=set)
    current_request_index: int = 0
    start_time: float = field(default_factory=time.time)
    completion_time: Optional[float] = None
    
    def __post_init__(self):
        """Validate the process after initialization."""
        self._validate()
    
    def _validate(self):
        """Validate the process for consistency."""
        if not self.pid:
            raise ValueError("Process ID cannot be empty")
        
        if not isinstance(self.manifest, ResourceManifest):
            raise ValueError("Manifest must be a ResourceManifest instance")
        
        # Ensure process ID matches manifest
        if self.pid != self.manifest.process_id:
            raise ValueError("Process ID must match manifest process ID")
    
    def get_next_resource_request(self) -> Optional[str]:
        """Get the next resource that should be requested."""
        return self.manifest.get_next_resource(self.current_request_index)
    
    def request_resource(self, resource_id: str) -> bool:
        """
        Request a specific resource.
        
        Args:
            resource_id: The resource to request
            
        Returns:
            True if request is valid, False otherwise
        """
        next_resource = self.get_next_resource_request()
        if next_resource != resource_id:
            return False
        
        if resource_id in self.held_resources or resource_id in self.requested_resources:
            return False
        
        self.requested_resources.add(resource_id)
        return True
    
    def acquire_resource(self, resource_id: str) -> bool:
        """
        Acquire a previously requested resource.
        
        Args:
            resource_id: The resource to acquire
            
        Returns:
            True if acquisition is successful, False otherwise
        """
        if resource_id not in self.requested_resources:
            return False
        
        self.requested_resources.remove(resource_id)
        self.held_resources.add(resource_id)
        self.current_request_index += 1
        
        if self.state == ProcessState.WAITING:
            self.state = ProcessState.RUNNING
        
        return True
    
    def release_resource(self, resource_id: str) -> bool:
        """
        Release a held resource.
        
        Args:
            resource_id: The resource to release
            
        Returns:
            True if release is successful, False otherwise
        """
        if resource_id not in self.held_resources:
            return False
        
        self.held_resources.remove(resource_id)
        return True
    
    def is_complete(self) -> bool:
        """Check if the process has completed all its resource requests."""
        return self.current_request_index >= len(self.manifest.request_order)
    
    def mark_completed(self):
        """Mark the process as completed."""
        if self.is_complete() and not self.held_resources:
            self.state = ProcessState.COMPLETED
            self.completion_time = time.time()
    
    def get_execution_time(self) -> Optional[float]:
        """Get the total execution time if process is completed."""
        if self.completion_time:
            return self.completion_time - self.start_time
        return None


@dataclass
class GraphNode:
    """
    Represents a node in the resource allocation graph.
    
    Attributes:
        node_id: Unique identifier for the node
        node_type: Type of node (PROCESS or RESOURCE)
        position: Visual position for rendering (x, y)
        state: Current state of the node
        connections: List of connected node IDs
        metadata: Additional node-specific data
    """
    node_id: str
    node_type: NodeType
    position: Tuple[float, float] = (0.0, 0.0)
    state: NodeState = NodeState.AVAILABLE
    connections: List[str] = field(default_factory=list)
    metadata: Dict[str, any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate the graph node after initialization."""
        self._validate()
    
    def _validate(self):
        """Validate the graph node for consistency."""
        if not self.node_id:
            raise ValueError("Node ID cannot be empty")
        
        if not isinstance(self.node_type, NodeType):
            raise ValueError("Node type must be a NodeType enum value")
        
        if not isinstance(self.state, NodeState):
            raise ValueError("Node state must be a NodeState enum value")
    
    def add_connection(self, target_node_id: str):
        """Add a connection to another node."""
        if target_node_id not in self.connections:
            self.connections.append(target_node_id)
    
    def remove_connection(self, target_node_id: str):
        """Remove a connection to another node."""
        if target_node_id in self.connections:
            self.connections.remove(target_node_id)


class ResourceGraph:
    """
    Maintains the wait-for graph of processes and resources.
    
    This graph represents the current state of resource allocation and waiting
    relationships between processes and resources in the system.
    """
    
    def __init__(self):
        """Initialize an empty resource graph."""
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: Dict[str, List[str]] = {}  # adjacency list representation
        self.resource_owners: Dict[str, Optional[str]] = {}  # resource -> process mapping
        self.process_requests: Dict[str, Set[str]] = {}  # process -> requested resources
        
    def add_process_node(self, process: Process) -> GraphNode:
        """
        Add a process node to the graph.
        
        Args:
            process: The process to add
            
        Returns:
            The created graph node
        """
        if process.pid in self.nodes:
            raise ValueError(f"Process {process.pid} already exists in graph")
        
        node = GraphNode(
            node_id=process.pid,
            node_type=NodeType.PROCESS,
            state=NodeState.AVAILABLE,
            metadata={"process": process}
        )
        
        self.nodes[process.pid] = node
        self.edges[process.pid] = []
        self.process_requests[process.pid] = set()
        
        return node
    
    def add_resource_node(self, resource_id: str) -> GraphNode:
        """
        Add a resource node to the graph.
        
        Args:
            resource_id: Unique identifier for the resource
            
        Returns:
            The created graph node
        """
        if resource_id in self.nodes:
            raise ValueError(f"Resource {resource_id} already exists in graph")
        
        node = GraphNode(
            node_id=resource_id,
            node_type=NodeType.RESOURCE,
            state=NodeState.AVAILABLE
        )
        
        self.nodes[resource_id] = node
        self.edges[resource_id] = []
        self.resource_owners[resource_id] = None
        
        return node
    
    def add_edge(self, from_node: str, to_node: str):
        """
        Add a directed edge between two nodes.
        
        Args:
            from_node: Source node ID
            to_node: Target node ID
        """
        if from_node not in self.nodes or to_node not in self.nodes:
            raise ValueError("Both nodes must exist in the graph")
        
        if to_node not in self.edges[from_node]:
            self.edges[from_node].append(to_node)
            self.nodes[from_node].add_connection(to_node)
    
    def remove_edge(self, from_node: str, to_node: str):
        """
        Remove a directed edge between two nodes.
        
        Args:
            from_node: Source node ID
            to_node: Target node ID
        """
        if from_node in self.edges and to_node in self.edges[from_node]:
            self.edges[from_node].remove(to_node)
            self.nodes[from_node].remove_connection(to_node)
    
    def allocate_resource(self, process_id: str, resource_id: str):
        """
        Allocate a resource to a process.
        
        Args:
            process_id: The process requesting the resource
            resource_id: The resource to allocate
        """
        if process_id not in self.nodes or resource_id not in self.nodes:
            raise ValueError("Both process and resource must exist in graph")
        
        if self.resource_owners[resource_id] is not None:
            raise ValueError(f"Resource {resource_id} is already allocated")
        
        # Remove any waiting edge from process to resource
        self.remove_edge(process_id, resource_id)
        
        # Add allocation edge from resource to process
        self.add_edge(resource_id, process_id)
        
        # Update ownership and state
        self.resource_owners[resource_id] = process_id
        self.nodes[resource_id].state = NodeState.HOLDING
        
        # Remove from process requests
        if process_id in self.process_requests:
            self.process_requests[process_id].discard(resource_id)
    
    def request_resource(self, process_id: str, resource_id: str):
        """
        Record a resource request from a process.
        
        Args:
            process_id: The process making the request
            resource_id: The requested resource
        """
        if process_id not in self.nodes or resource_id not in self.nodes:
            raise ValueError("Both process and resource must exist in graph")
        
        if self.resource_owners[resource_id] is None:
            # Resource is available, can be allocated immediately
            self.allocate_resource(process_id, resource_id)
        else:
            # Resource is held, create waiting edge
            self.add_edge(process_id, resource_id)
            self.nodes[process_id].state = NodeState.WAITING
            self.process_requests[process_id].add(resource_id)
    
    def release_resource(self, process_id: str, resource_id: str):
        """
        Release a resource from a process.
        
        Args:
            process_id: The process releasing the resource
            resource_id: The resource to release
        """
        if self.resource_owners[resource_id] != process_id:
            raise ValueError(f"Process {process_id} does not own resource {resource_id}")
        
        # Remove allocation edge
        self.remove_edge(resource_id, process_id)
        
        # Update ownership and state
        self.resource_owners[resource_id] = None
        self.nodes[resource_id].state = NodeState.AVAILABLE
    
    def detect_cycles(self) -> List[List[str]]:
        """
        Detect cycles in the resource graph using DFS.
        
        Returns:
            List of cycles, where each cycle is a list of node IDs
        """
        visited = set()
        rec_stack = set()
        cycles = []
        
        def dfs(node: str, path: List[str]) -> bool:
            """DFS helper function for cycle detection."""
            if node in rec_stack:
                # Found a cycle
                cycle_start = path.index(node)
                cycle = path[cycle_start:] + [node]
                cycles.append(cycle)
                return True
            
            if node in visited:
                return False
            
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self.edges.get(node, []):
                dfs(neighbor, path.copy())
            
            rec_stack.remove(node)
            return False
        
        # Check all nodes for cycles
        for node_id in self.nodes:
            if node_id not in visited:
                dfs(node_id, [])
        
        return cycles
    
    def get_waiting_processes(self) -> List[str]:
        """Get all processes that are currently waiting for resources."""
        waiting = []
        for node_id, node in self.nodes.items():
            if node.node_type == NodeType.PROCESS and node.state == NodeState.WAITING:
                waiting.append(node_id)
        return waiting
    
    def get_resource_allocation_state(self) -> Dict[str, Optional[str]]:
        """Get the current resource allocation state."""
        return self.resource_owners.copy()
    
    def remove_process(self, process_id: str):
        """
        Remove a process and all its edges from the graph.
        
        Args:
            process_id: The process to remove
        """
        if process_id not in self.nodes:
            return
        
        # Release all resources held by this process
        resources_to_release = []
        for resource_id, owner in self.resource_owners.items():
            if owner == process_id:
                resources_to_release.append(resource_id)
        
        for resource_id in resources_to_release:
            self.release_resource(process_id, resource_id)
        
        # Remove all edges involving this process
        for node_id in list(self.edges.keys()):
            if process_id in self.edges[node_id]:
                self.edges[node_id].remove(process_id)
        
        # Remove the process node
        del self.nodes[process_id]
        del self.edges[process_id]
        if process_id in self.process_requests:
            del self.process_requests[process_id]