"""
GUI module for the Deadlock Vaccination Simulator.
Provides tkinter-based interface with resource graph visualization.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import math
import time
import threading
from typing import Dict, List, Tuple, Optional, Set, Callable
from dataclasses import dataclass
from enum import Enum

from .models import Process, ResourceGraph, NodeType, NodeState
from .workload_generator import WorkloadGenerator
from .proactive_system import ProactiveAnalysisSystem
from .analyzer import Cycle, DeadlockAnalyzer
from .prevention import PreventionRule
from .metrics import MetricsCollector, TraditionalDeadlockSimulator
from .metrics_dashboard import MetricsDashboard


class ViewMode(Enum):
    """Visualization view modes."""
    NORMAL = "normal"
    CYCLE_DETECTION = "cycle_detection"
    PREVENTION = "prevention"
    COMPARISON = "comparison"


class AnimationState(Enum):
    """Animation states."""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"


@dataclass
class AnimationFrame:
    """Represents a single frame in an animation sequence."""
    timestamp: float
    highlighted_nodes: List[str]
    highlighted_edges: List[Tuple[str, str]]
    node_colors: Dict[str, str]
    edge_colors: Dict[Tuple[str, str], str]
    message: str = ""
    duration: float = 1.0  # Duration to display this frame


@dataclass
class ComparisonView:
    """Configuration for side-by-side comparison visualization."""
    left_title: str
    right_title: str
    left_graph: ResourceGraph
    right_graph: ResourceGraph
    left_cycles: List[Cycle]
    right_cycles: List[Cycle]


@dataclass
class GraphNode:
    """Visual representation of a graph node."""
    node_id: str
    node_type: NodeType
    x: float
    y: float
    radius: float = 20
    color: str = "lightblue"
    selected: bool = False


@dataclass
class GraphEdge:
    """Visual representation of a graph edge."""
    from_node: str
    to_node: str
    color: str = "black"
    width: int = 2
    animated: bool = False


class AnimationController:
    """Controls smooth cycle detection animations with highlighting."""
    
    def __init__(self, canvas: tk.Canvas, graph_renderer: 'GraphRenderer'):
        self.canvas = canvas
        self.graph_renderer = graph_renderer
        self.animation_state = AnimationState.IDLE
        self.current_animation: Optional[List[AnimationFrame]] = None
        self.current_frame_index = 0
        self.animation_speed = 1.0  # Speed multiplier
        self.frame_callbacks: List[Callable[[AnimationFrame], None]] = []
        self.completion_callbacks: List[Callable[[], None]] = []
        
        # Animation timing
        self.last_frame_time = 0.0
        self.animation_thread: Optional[threading.Thread] = None
        self.stop_animation_flag = False
        
    def create_cycle_detection_animation(self, cycle: Cycle, detection_steps: List[Dict]) -> List[AnimationFrame]:
        """
        Create animation frames for cycle detection visualization.
        
        Args:
            cycle: The detected cycle
            detection_steps: List of detection steps with node/edge information
            
        Returns:
            List of animation frames
        """
        frames = []
        
        # Frame 1: Initial state
        frames.append(AnimationFrame(
            timestamp=0.0,
            highlighted_nodes=[],
            highlighted_edges=[],
            node_colors={},
            edge_colors={},
            message="Starting cycle detection...",
            duration=1.0
        ))
        
        # Frame 2: Highlight starting node
        if cycle.nodes:
            start_node = cycle.nodes[0]
            frames.append(AnimationFrame(
                timestamp=1.0,
                highlighted_nodes=[start_node],
                highlighted_edges=[],
                node_colors={start_node: "yellow"},
                edge_colors={},
                message=f"Starting DFS from node {start_node}",
                duration=1.5
            ))
        
        # Frames 3-N: Step through cycle detection
        highlighted_nodes = []
        highlighted_edges = []
        
        for i, step in enumerate(detection_steps):
            timestamp = 2.5 + i * 1.0
            
            # Initialize default colors
            node_colors = {n: "orange" for n in highlighted_nodes}
            edge_colors = {e: "blue" for e in highlighted_edges}
            
            if 'visiting_node' in step:
                node = step['visiting_node']
                highlighted_nodes.append(node)
                node_colors = {n: "orange" for n in highlighted_nodes}
                node_colors[node] = "red"  # Current node
                
                message = f"Visiting node {node}"
                
            elif 'exploring_edge' in step:
                edge = step['exploring_edge']
                highlighted_edges.append(edge)
                edge_colors = {e: "blue" for e in highlighted_edges}
                edge_colors[edge] = "red"  # Current edge
                
                message = f"Exploring edge {edge[0]} -> {edge[1]}"
                
            else:
                message = "Continuing search..."
            
            frames.append(AnimationFrame(
                timestamp=timestamp,
                highlighted_nodes=highlighted_nodes.copy(),
                highlighted_edges=highlighted_edges.copy(),
                node_colors=node_colors.copy(),
                edge_colors=edge_colors.copy(),
                message=message,
                duration=1.0
            ))
        
        # Final frame: Highlight complete cycle
        cycle_edges = []
        for i in range(len(cycle.nodes) - 1):
            cycle_edges.append((cycle.nodes[i], cycle.nodes[i + 1]))
        
        frames.append(AnimationFrame(
            timestamp=len(frames) * 1.0,
            highlighted_nodes=cycle.nodes[:-1],  # Exclude duplicate last node
            highlighted_edges=cycle_edges,
            node_colors={n: "red" for n in cycle.nodes[:-1]},
            edge_colors={e: "red" for e in cycle_edges},
            message=f"Cycle detected! Nodes: {' -> '.join(cycle.nodes)}",
            duration=3.0
        ))
        
        return frames
    
    def create_prevention_animation(self, prevention_rules: List[PreventionRule], 
                                  before_graph: ResourceGraph, after_graph: ResourceGraph) -> List[AnimationFrame]:
        """
        Create animation frames for prevention rule injection visualization.
        
        Args:
            prevention_rules: List of prevention rules applied
            before_graph: Graph state before prevention
            after_graph: Graph state after prevention
            
        Returns:
            List of animation frames
        """
        frames = []
        
        # Frame 1: Show original state
        frames.append(AnimationFrame(
            timestamp=0.0,
            highlighted_nodes=[],
            highlighted_edges=[],
            node_colors={},
            edge_colors={},
            message="Original system state - analyzing for potential deadlocks",
            duration=2.0
        ))
        
        # Frame 2: Highlight problematic areas
        problematic_nodes = []
        problematic_edges = []
        
        for rule in prevention_rules:
            # Add target process
            if hasattr(rule, 'target_process') and rule.target_process:
                problematic_nodes.append(rule.target_process)
            
            # Add target resource
            if hasattr(rule, 'target_resource') and rule.target_resource:
                problematic_nodes.append(rule.target_resource)
                
                # Add edge if both process and resource are specified
                if hasattr(rule, 'target_process') and rule.target_process:
                    problematic_edges.append((rule.target_process, rule.target_resource))
        
        frames.append(AnimationFrame(
            timestamp=2.0,
            highlighted_nodes=problematic_nodes,
            highlighted_edges=problematic_edges,
            node_colors={n: "orange" for n in problematic_nodes},
            edge_colors={e: "orange" for e in problematic_edges},
            message="Identifying potential deadlock patterns",
            duration=2.0
        ))
        
        # Frame 3-N: Apply each prevention rule with detailed visualization
        for i, rule in enumerate(prevention_rules):
            timestamp = 4.0 + i * 3.0
            
            affected_nodes = []
            affected_edges = []
            
            # Get affected elements from rule
            if hasattr(rule, 'target_process') and rule.target_process:
                affected_nodes.append(rule.target_process)
            if hasattr(rule, 'target_resource') and rule.target_resource:
                affected_nodes.append(rule.target_resource)
                
                # Show the constraint being applied
                if hasattr(rule, 'target_process') and rule.target_process:
                    affected_edges.append((rule.target_process, rule.target_resource))
            
            # Frame for rule identification
            frames.append(AnimationFrame(
                timestamp=timestamp,
                highlighted_nodes=affected_nodes,
                highlighted_edges=affected_edges,
                node_colors={n: "yellow" for n in affected_nodes},
                edge_colors={e: "yellow" for e in affected_edges},
                message=f"Applying {rule.rule_type.value if hasattr(rule, 'rule_type') else 'prevention'} rule",
                duration=1.5
            ))
            
            # Frame for rule application effect
            frames.append(AnimationFrame(
                timestamp=timestamp + 1.5,
                highlighted_nodes=affected_nodes,
                highlighted_edges=affected_edges,
                node_colors={n: "lightgreen" for n in affected_nodes},
                edge_colors={e: "lightgreen" for e in affected_edges},
                message=f"Rule applied: {rule.constraint if hasattr(rule, 'constraint') else 'Constraint injected'}",
                duration=1.5
            ))
        
        # Frame: Show graph structure changes
        total_rule_time = 4.0 + len(prevention_rules) * 3.0
        frames.append(AnimationFrame(
            timestamp=total_rule_time,
            highlighted_nodes=[],
            highlighted_edges=[],
            node_colors={},
            edge_colors={},
            message="Analyzing modified graph structure...",
            duration=2.0
        ))
        
        # Final frame: Show vaccinated state with success indication
        all_protected_nodes = []
        for rule in prevention_rules:
            if hasattr(rule, 'target_process') and rule.target_process:
                all_protected_nodes.append(rule.target_process)
            if hasattr(rule, 'target_resource') and rule.target_resource:
                all_protected_nodes.append(rule.target_resource)
        
        frames.append(AnimationFrame(
            timestamp=total_rule_time + 2.0,
            highlighted_nodes=all_protected_nodes,
            highlighted_edges=[],
            node_colors={n: "lightblue" for n in all_protected_nodes},
            edge_colors={},
            message=f"System vaccinated! {len(prevention_rules)} prevention rules active - deadlock prevented!",
            duration=3.0
        ))
        
        return frames
    
    def create_comparison_animation(self, traditional_cycle: Optional[Cycle], 
                                  vaccination_prevented: bool) -> List[AnimationFrame]:
        """
        Create animation for side-by-side comparison of traditional vs vaccination approach.
        
        Args:
            traditional_cycle: Cycle that would occur with traditional detection
            vaccination_prevented: Whether vaccination prevented the deadlock
            
        Returns:
            List of animation frames
        """
        frames = []
        
        # Frame 1: Initial state - setup comparison
        frames.append(AnimationFrame(
            timestamp=0.0,
            highlighted_nodes=[],
            highlighted_edges=[],
            node_colors={},
            edge_colors={},
            message="Setting up comparison: Traditional Detection vs Vaccination Prevention",
            duration=2.0
        ))
        
        # Frame 2: Explain traditional approach
        frames.append(AnimationFrame(
            timestamp=2.0,
            highlighted_nodes=[],
            highlighted_edges=[],
            node_colors={},
            edge_colors={},
            message="Traditional Approach: Reactive - detects deadlocks after they occur",
            duration=2.5
        ))
        
        if traditional_cycle and vaccination_prevented:
            # Frame 3: Show traditional detection process
            frames.append(AnimationFrame(
                timestamp=4.5,
                highlighted_nodes=[traditional_cycle.nodes[0]] if traditional_cycle.nodes else [],
                highlighted_edges=[],
                node_colors={traditional_cycle.nodes[0]: "yellow"} if traditional_cycle.nodes else {},
                edge_colors={},
                message="Traditional: Starting deadlock detection scan...",
                duration=1.5
            ))
            
            # Frame 4: Show cycle discovery
            cycle_edges = []
            for i in range(len(traditional_cycle.nodes) - 1):
                cycle_edges.append((traditional_cycle.nodes[i], traditional_cycle.nodes[i + 1]))
            
            frames.append(AnimationFrame(
                timestamp=6.0,
                highlighted_nodes=traditional_cycle.nodes[:-1],
                highlighted_edges=cycle_edges,
                node_colors={n: "red" for n in traditional_cycle.nodes[:-1]},
                edge_colors={e: "red" for e in cycle_edges},
                message=f"Traditional: DEADLOCK DETECTED! Cycle: {' → '.join(traditional_cycle.nodes[:3])}",
                duration=3.0
            ))
            
            # Frame 5: Show traditional recovery
            frames.append(AnimationFrame(
                timestamp=9.0,
                highlighted_nodes=traditional_cycle.nodes[:-1],
                highlighted_edges=[],
                node_colors={n: "orange" for n in traditional_cycle.nodes[:-1]},
                edge_colors={},
                message="Traditional: Initiating deadlock recovery (process termination/rollback)",
                duration=2.5
            ))
            
            # Frame 6: Transition to vaccination approach
            frames.append(AnimationFrame(
                timestamp=11.5,
                highlighted_nodes=[],
                highlighted_edges=[],
                node_colors={},
                edge_colors={},
                message="Vaccination Approach: Proactive - prevents deadlocks before they occur",
                duration=2.5
            ))
            
            # Frame 7: Show vaccination analysis
            frames.append(AnimationFrame(
                timestamp=14.0,
                highlighted_nodes=traditional_cycle.nodes[:-1],
                highlighted_edges=[],
                node_colors={n: "lightblue" for n in traditional_cycle.nodes[:-1]},
                edge_colors={},
                message="Vaccination: Analyzing process manifests at load time...",
                duration=2.0
            ))
            
            # Frame 8: Show prevention injection
            frames.append(AnimationFrame(
                timestamp=16.0,
                highlighted_nodes=traditional_cycle.nodes[:-1],
                highlighted_edges=[],
                node_colors={n: "lightgreen" for n in traditional_cycle.nodes[:-1]},
                edge_colors={},
                message="Vaccination: Injecting prevention rules - deadlock cycle eliminated!",
                duration=2.5
            ))
            
            # Frame 9: Final comparison
            frames.append(AnimationFrame(
                timestamp=18.5,
                highlighted_nodes=[],
                highlighted_edges=[],
                node_colors={},
                edge_colors={},
                message="Result: Vaccination prevents deadlock proactively vs Traditional reactive detection",
                duration=3.0
            ))
            
        else:
            # No cycle to compare - show general comparison
            frames.append(AnimationFrame(
                timestamp=4.5,
                highlighted_nodes=[],
                highlighted_edges=[],
                node_colors={},
                edge_colors={},
                message="Vaccination Approach: Proactive prevention vs Traditional reactive detection",
                duration=3.0
            ))
            
            frames.append(AnimationFrame(
                timestamp=7.5,
                highlighted_nodes=[],
                highlighted_edges=[],
                node_colors={},
                edge_colors={},
                message="No deadlocks detected - both approaches allow normal execution",
                duration=2.5
            ))
        
        return frames
    
    def start_animation(self, frames: List[AnimationFrame]):
        """
        Start playing an animation sequence.
        
        Args:
            frames: List of animation frames to play
        """
        if self.animation_state == AnimationState.RUNNING:
            self.stop_animation()
        
        self.current_animation = frames
        self.current_frame_index = 0
        self.animation_state = AnimationState.RUNNING
        self.stop_animation_flag = False
        self.last_frame_time = time.time()
        
        # Start animation in separate thread
        self.animation_thread = threading.Thread(target=self._animation_loop, daemon=True)
        self.animation_thread.start()
    
    def pause_animation(self):
        """Pause the current animation."""
        if self.animation_state == AnimationState.RUNNING:
            self.animation_state = AnimationState.PAUSED
    
    def resume_animation(self):
        """Resume a paused animation."""
        if self.animation_state == AnimationState.PAUSED:
            self.animation_state = AnimationState.RUNNING
            self.last_frame_time = time.time()
    
    def stop_animation(self):
        """Stop the current animation."""
        self.stop_animation_flag = True
        self.animation_state = AnimationState.IDLE
        
        if self.animation_thread and self.animation_thread.is_alive():
            self.animation_thread.join(timeout=1.0)
    
    def set_animation_speed(self, speed: float):
        """
        Set the animation playback speed.
        
        Args:
            speed: Speed multiplier (1.0 = normal, 2.0 = double speed, 0.5 = half speed)
        """
        self.animation_speed = max(0.1, min(5.0, speed))
    
    def add_frame_callback(self, callback: Callable[[AnimationFrame], None]):
        """Add a callback to be called for each animation frame."""
        self.frame_callbacks.append(callback)
    
    def add_completion_callback(self, callback: Callable[[], None]):
        """Add a callback to be called when animation completes."""
        self.completion_callbacks.append(callback)
    
    def _animation_loop(self):
        """Main animation loop running in separate thread."""
        while (not self.stop_animation_flag and 
               self.current_animation and 
               self.current_frame_index < len(self.current_animation)):
            
            if self.animation_state == AnimationState.PAUSED:
                time.sleep(0.1)
                continue
            
            current_time = time.time()
            frame = self.current_animation[self.current_frame_index]
            
            # Check if it's time for the next frame
            frame_duration = frame.duration / self.animation_speed
            if current_time - self.last_frame_time >= frame_duration:
                # Schedule frame update on main thread
                self.canvas.after(0, self._update_frame, frame)
                
                # Call frame callbacks
                for callback in self.frame_callbacks:
                    try:
                        callback(frame)
                    except Exception as e:
                        print(f"Frame callback error: {e}")
                
                self.current_frame_index += 1
                self.last_frame_time = current_time
            
            time.sleep(0.05)  # Small sleep to prevent busy waiting
        
        # Animation completed
        self.animation_state = AnimationState.COMPLETED
        
        # Call completion callbacks on main thread
        self.canvas.after(0, self._call_completion_callbacks)
    
    def _update_frame(self, frame: AnimationFrame):
        """Update the visualization for a single frame (called on main thread)."""
        # Update node colors
        for node_id, color in frame.node_colors.items():
            if node_id in self.graph_renderer.nodes:
                self.graph_renderer.nodes[node_id].color = color
        
        # Update edge colors
        for (from_node, to_node), color in frame.edge_colors.items():
            for edge in self.graph_renderer.edges:
                if edge.from_node == from_node and edge.to_node == to_node:
                    edge.color = color
                    edge.animated = True
        
        # Update animation message if available
        if hasattr(self.graph_renderer, 'animation_message_callback') and frame.message:
            self.graph_renderer.animation_message_callback(frame.message)
        
        # Re-render the graph
        self.graph_renderer.render()
        
        # Add frame-specific visual effects
        self._add_frame_effects(frame)
    
    def _add_frame_effects(self, frame: AnimationFrame):
        """
        Add visual effects specific to the current frame.
        
        Args:
            frame: Current animation frame
        """
        # Add highlighting effects for important nodes
        for node_id in frame.highlighted_nodes:
            if node_id in self.graph_renderer.nodes:
                self.graph_renderer._add_pulsing_effect(node_id, "yellow", 0.5)
        
        # Add flow effects for highlighted edges
        for from_node, to_node in frame.highlighted_edges:
            self._add_edge_flow_effect(from_node, to_node)
    
    def _add_edge_flow_effect(self, from_node: str, to_node: str):
        """
        Add a flowing animation effect to an edge.
        
        Args:
            from_node: Source node ID
            to_node: Target node ID
        """
        if (from_node in self.graph_renderer.nodes and 
            to_node in self.graph_renderer.nodes):
            
            from_pos = self.graph_renderer.nodes[from_node]
            to_pos = self.graph_renderer.nodes[to_node]
            
            # Create flowing dots along the edge
            def animate_flow(step: int):
                if step < 10:
                    # Calculate position along edge
                    progress = step / 10.0
                    x = from_pos.x + (to_pos.x - from_pos.x) * progress
                    y = from_pos.y + (to_pos.y - from_pos.y) * progress
                    
                    # Transform to canvas coordinates
                    canvas_x, canvas_y = self.graph_renderer._transform_coordinates(x, y)
                    
                    # Create flowing dot
                    dot_id = f"flow_dot_{from_node}_{to_node}_{step}"
                    self.canvas.create_oval(
                        canvas_x - 3, canvas_y - 3, canvas_x + 3, canvas_y + 3,
                        fill="blue", outline="darkblue", tags=dot_id
                    )
                    
                    # Schedule next step and cleanup
                    self.canvas.after(100, lambda: animate_flow(step + 1))
                    if step > 0:
                        prev_dot_id = f"flow_dot_{from_node}_{to_node}_{step-1}"
                        self.canvas.delete(prev_dot_id)
                else:
                    # Clean up last dot
                    last_dot_id = f"flow_dot_{from_node}_{to_node}_9"
                    self.canvas.delete(last_dot_id)
            
            animate_flow(0)
    
    def _call_completion_callbacks(self):
        """Call all completion callbacks (called on main thread)."""
        for callback in self.completion_callbacks:
            try:
                callback()
            except Exception as e:
                print(f"Completion callback error: {e}")
    
    def get_animation_progress(self) -> float:
        """
        Get the current animation progress.
        
        Returns:
            Progress as a float between 0.0 and 1.0
        """
        if not self.current_animation:
            return 0.0
        
        return self.current_frame_index / len(self.current_animation)


class GraphRenderer:
    """Renders resource allocation graphs using tkinter Canvas."""
    
    def __init__(self, canvas: tk.Canvas, comparison_mode: bool = False):
        self.canvas = canvas
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: List[GraphEdge] = []
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.selected_nodes: Set[str] = set()
        self.comparison_mode = comparison_mode
        self.view_mode = ViewMode.NORMAL
        
        # Animation support
        self.animation_controller = AnimationController(canvas, self)
        
        # Comparison view support
        self.comparison_view: Optional[ComparisonView] = None
        self.left_renderer: Optional['GraphRenderer'] = None
        self.right_renderer: Optional['GraphRenderer'] = None
        
        # Real-time update tracking
        self.last_update_time = time.time()
        self.update_callbacks: List[Callable[[], None]] = []
        
        # Bind mouse events for interaction
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<Button-3>", self.on_right_click)
        
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.dragging = False
    
    def clear(self):
        """Clear the canvas and reset all nodes/edges."""
        self.canvas.delete("all")
        self.nodes.clear()
        self.edges.clear()
        self.selected_nodes.clear()
    
    def add_node(self, node_id: str, node_type: NodeType, x: float, y: float):
        """Add a node to the graph visualization."""
        color = "lightblue" if node_type == NodeType.PROCESS else "lightgreen"
        self.nodes[node_id] = GraphNode(node_id, node_type, x, y, color=color)
    
    def add_edge(self, from_node: str, to_node: str, color: str = "black"):
        """Add an edge to the graph visualization."""
        edge = GraphEdge(from_node, to_node, color=color)
        self.edges.append(edge)
    
    def update_node_state(self, node_id: str, state: NodeState):
        """Update the visual state of a node."""
        if node_id in self.nodes:
            node = self.nodes[node_id]
            if state == NodeState.WAITING:
                node.color = "yellow"
            elif state == NodeState.HOLDING:
                node.color = "orange"
            elif state == NodeState.AVAILABLE:
                node.color = "lightgreen"
    
    def render(self):
        """Render the complete graph on the canvas."""
        self.canvas.delete("all")
        
        # Draw edges first (so they appear behind nodes)
        for edge in self.edges:
            self._draw_edge(edge)
        
        # Draw nodes
        for node in self.nodes.values():
            self._draw_node(node)
    
    def _draw_node(self, node: GraphNode):
        """Draw a single node on the canvas."""
        x, y = self._transform_coordinates(node.x, node.y)
        radius = node.radius * self.scale
        
        # Draw node circle
        color = "red" if node.selected else node.color
        outline = "black" if not node.selected else "darkred"
        
        self.canvas.create_oval(
            x - radius, y - radius, x + radius, y + radius,
            fill=color, outline=outline, width=2,
            tags=f"node_{node.node_id}"
        )
        
        # Draw node label
        self.canvas.create_text(
            x, y, text=node.node_id, font=("Arial", int(10 * self.scale)),
            tags=f"label_{node.node_id}"
        )
    
    def _draw_edge(self, edge: GraphEdge):
        """Draw a single edge on the canvas."""
        if edge.from_node not in self.nodes or edge.to_node not in self.nodes:
            return
        
        from_node = self.nodes[edge.from_node]
        to_node = self.nodes[edge.to_node]
        
        x1, y1 = self._transform_coordinates(from_node.x, from_node.y)
        x2, y2 = self._transform_coordinates(to_node.x, to_node.y)
        
        # Calculate arrow position (edge of target node)
        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx*dx + dy*dy)
        
        if length > 0:
            # Normalize and scale by node radius
            dx_norm = dx / length
            dy_norm = dy / length
            radius = to_node.radius * self.scale
            
            x2 -= dx_norm * radius
            y2 -= dy_norm * radius
        
        width = edge.width if not edge.animated else edge.width * 2
        
        self.canvas.create_line(
            x1, y1, x2, y2,
            fill=edge.color, width=width, arrow=tk.LAST,
            tags=f"edge_{edge.from_node}_{edge.to_node}"
        )
    
    def _transform_coordinates(self, x: float, y: float) -> Tuple[float, float]:
        """Transform world coordinates to canvas coordinates."""
        canvas_x = (x + self.offset_x) * self.scale
        canvas_y = (y + self.offset_y) * self.scale
        return canvas_x, canvas_y
    
    def _inverse_transform_coordinates(self, canvas_x: float, canvas_y: float) -> Tuple[float, float]:
        """Transform canvas coordinates to world coordinates."""
        x = canvas_x / self.scale - self.offset_x
        y = canvas_y / self.scale - self.offset_y
        return x, y
    
    def on_click(self, event):
        """Handle mouse click events."""
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        
        # Check if clicking on a node
        clicked_node = self._get_node_at_position(event.x, event.y)
        if clicked_node:
            if clicked_node in self.selected_nodes:
                self.selected_nodes.remove(clicked_node)
                self.nodes[clicked_node].selected = False
            else:
                self.selected_nodes.add(clicked_node)
                self.nodes[clicked_node].selected = True
            self.render()
        else:
            # Clear selection if clicking on empty space
            for node_id in self.selected_nodes:
                self.nodes[node_id].selected = False
            self.selected_nodes.clear()
            self.render()
    
    def on_drag(self, event):
        """Handle mouse drag events for panning."""
        if not self.dragging:
            self.dragging = True
        
        dx = event.x - self.drag_start_x
        dy = event.y - self.drag_start_y
        
        self.offset_x += dx / self.scale
        self.offset_y += dy / self.scale
        
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        
        self.render()
    
    def on_zoom(self, event):
        """Handle mouse wheel zoom events."""
        zoom_factor = 1.1 if event.delta > 0 else 0.9
        self.scale *= zoom_factor
        self.scale = max(0.1, min(5.0, self.scale))  # Limit zoom range
        self.render()
    
    def on_right_click(self, event):
        """Handle right-click events."""
        clicked_node = self._get_node_at_position(event.x, event.y)
        if clicked_node:
            # Show node context menu or info
            messagebox.showinfo("Node Info", f"Node: {clicked_node}\nType: {self.nodes[clicked_node].node_type.value}")
    
    def _get_node_at_position(self, canvas_x: float, canvas_y: float) -> Optional[str]:
        """Get the node at the given canvas position."""
        world_x, world_y = self._inverse_transform_coordinates(canvas_x, canvas_y)
        
        for node_id, node in self.nodes.items():
            dx = world_x - node.x
            dy = world_y - node.y
            distance = math.sqrt(dx*dx + dy*dy)
            
            if distance <= node.radius:
                return node_id
        
        return None
    
    def highlight_cycle(self, cycle_nodes: List[str]):
        """Highlight nodes and edges involved in a cycle."""
        # Reset all colors first
        for node in self.nodes.values():
            if node.node_type == NodeType.PROCESS:
                node.color = "lightblue"
            else:
                node.color = "lightgreen"
        
        for edge in self.edges:
            edge.color = "black"
            edge.animated = False
        
        # Highlight cycle nodes
        for node_id in cycle_nodes:
            if node_id in self.nodes:
                self.nodes[node_id].color = "red"
        
        # Highlight cycle edges
        for i in range(len(cycle_nodes)):
            from_node = cycle_nodes[i]
            to_node = cycle_nodes[(i + 1) % len(cycle_nodes)]
            
            for edge in self.edges:
                if edge.from_node == from_node and edge.to_node == to_node:
                    edge.color = "red"
                    edge.animated = True
        
        self.render()
    
    def auto_layout(self):
        """Automatically arrange nodes in a circular layout."""
        if not self.nodes:
            return
        
        center_x, center_y = 200, 200
        radius = 150
        
        process_nodes = [n for n in self.nodes.values() if n.node_type == NodeType.PROCESS]
        resource_nodes = [n for n in self.nodes.values() if n.node_type == NodeType.RESOURCE]
        
        # Arrange processes in outer circle
        for i, node in enumerate(process_nodes):
            angle = 2 * math.pi * i / len(process_nodes)
            node.x = center_x + radius * math.cos(angle)
            node.y = center_y + radius * math.sin(angle)
        
        # Arrange resources in inner circle
        inner_radius = radius * 0.6
        for i, node in enumerate(resource_nodes):
            angle = 2 * math.pi * i / len(resource_nodes)
            node.x = center_x + inner_radius * math.cos(angle)
            node.y = center_y + inner_radius * math.sin(angle)
        
        self.render()
    
    def setup_comparison_view(self, comparison_view: ComparisonView):
        """
        Setup side-by-side comparison visualization.
        
        Args:
            comparison_view: Configuration for comparison view
        """
        self.comparison_view = comparison_view
        self.view_mode = ViewMode.COMPARISON
        
        # Clear current canvas
        self.canvas.delete("all")
        
        # Get canvas dimensions
        canvas_width = self.canvas.winfo_width() or 800
        canvas_height = self.canvas.winfo_height() or 600
        
        # Create left and right renderers
        left_canvas_width = canvas_width // 2 - 10
        right_canvas_width = canvas_width // 2 - 10
        
        # Draw dividing line
        self.canvas.create_line(
            canvas_width // 2, 0, canvas_width // 2, canvas_height,
            fill="gray", width=2
        )
        
        # Draw titles
        self.canvas.create_text(
            left_canvas_width // 2, 20,
            text=comparison_view.left_title,
            font=("Arial", 14, "bold")
        )
        
        self.canvas.create_text(
            canvas_width // 2 + right_canvas_width // 2, 20,
            text=comparison_view.right_title,
            font=("Arial", 14, "bold")
        )
        
        # Render left graph
        self._render_comparison_graph(
            comparison_view.left_graph, comparison_view.left_cycles,
            0, 40, left_canvas_width, canvas_height - 40
        )
        
        # Render right graph
        self._render_comparison_graph(
            comparison_view.right_graph, comparison_view.right_cycles,
            canvas_width // 2 + 10, 40, right_canvas_width, canvas_height - 40
        )
    
    def _render_comparison_graph(self, graph: ResourceGraph, cycles: List[Cycle],
                               x_offset: int, y_offset: int, width: int, height: int):
        """
        Render a graph within a specific area for comparison view.
        
        Args:
            graph: The resource graph to render
            cycles: Detected cycles to highlight
            x_offset: X offset for rendering area
            y_offset: Y offset for rendering area
            width: Width of rendering area
            height: Height of rendering area
        """
        # Create temporary nodes and edges for this graph
        temp_nodes = {}
        temp_edges = []
        
        # Position nodes within the specified area
        center_x = x_offset + width // 2
        center_y = y_offset + height // 2
        radius = min(width, height) // 3
        
        process_nodes = [node_id for node_id, node in graph.nodes.items() 
                        if node.node_type == NodeType.PROCESS]
        resource_nodes = [node_id for node_id, node in graph.nodes.items() 
                         if node.node_type == NodeType.RESOURCE]
        
        # Position process nodes
        for i, node_id in enumerate(process_nodes):
            angle = 2 * math.pi * i / len(process_nodes) if process_nodes else 0
            x = center_x + radius * math.cos(angle)
            y = center_y + radius * math.sin(angle)
            
            color = "lightblue"
            # Highlight if part of a cycle
            for cycle in cycles:
                if node_id in cycle.processes:
                    color = "red"
                    break
            
            temp_nodes[node_id] = GraphNode(node_id, NodeType.PROCESS, x, y, color=color)
        
        # Position resource nodes
        inner_radius = radius * 0.6
        for i, node_id in enumerate(resource_nodes):
            angle = 2 * math.pi * i / len(resource_nodes) if resource_nodes else 0
            x = center_x + inner_radius * math.cos(angle)
            y = center_y + inner_radius * math.sin(angle)
            
            color = "lightgreen"
            # Highlight if part of a cycle
            for cycle in cycles:
                if node_id in cycle.resources:
                    color = "red"
                    break
            
            temp_nodes[node_id] = GraphNode(node_id, NodeType.RESOURCE, x, y, color=color)
        
        # Create edges
        for from_node, neighbors in graph.edges.items():
            for to_node in neighbors:
                color = "black"
                # Highlight if part of a cycle
                for cycle in cycles:
                    cycle_edges = [(cycle.nodes[i], cycle.nodes[i + 1]) 
                                  for i in range(len(cycle.nodes) - 1)]
                    if (from_node, to_node) in cycle_edges:
                        color = "red"
                        break
                
                temp_edges.append(GraphEdge(from_node, to_node, color=color))
        
        # Render nodes and edges
        for edge in temp_edges:
            self._draw_comparison_edge(edge, temp_nodes)
        
        for node in temp_nodes.values():
            self._draw_comparison_node(node)
    
    def _draw_comparison_node(self, node: GraphNode):
        """Draw a node in comparison view."""
        radius = 15  # Smaller radius for comparison view
        
        self.canvas.create_oval(
            node.x - radius, node.y - radius, 
            node.x + radius, node.y + radius,
            fill=node.color, outline="black", width=1
        )
        
        self.canvas.create_text(
            node.x, node.y, text=node.node_id, 
            font=("Arial", 8), fill="black"
        )
    
    def _draw_comparison_edge(self, edge: GraphEdge, nodes: Dict[str, GraphNode]):
        """Draw an edge in comparison view."""
        if edge.from_node not in nodes or edge.to_node not in nodes:
            return
        
        from_node = nodes[edge.from_node]
        to_node = nodes[edge.to_node]
        
        # Calculate arrow position
        dx = to_node.x - from_node.x
        dy = to_node.y - from_node.y
        length = math.sqrt(dx*dx + dy*dy)
        
        if length > 0:
            dx_norm = dx / length
            dy_norm = dy / length
            radius = 15  # Node radius
            
            x2 = to_node.x - dx_norm * radius
            y2 = to_node.y - dy_norm * radius
        else:
            x2, y2 = to_node.x, to_node.y
        
        self.canvas.create_line(
            from_node.x, from_node.y, x2, y2,
            fill=edge.color, width=2, arrow=tk.LAST
        )
    
    def update_real_time(self, resource_graph: ResourceGraph):
        """
        Update the visualization with real-time changes.
        
        Args:
            resource_graph: Current state of the resource graph
        """
        current_time = time.time()
        
        # Throttle updates to avoid overwhelming the UI
        if current_time - self.last_update_time < 0.1:  # Max 10 FPS
            return
        
        self.last_update_time = current_time
        
        # Update node states based on current graph
        for node_id, node in self.nodes.items():
            if node_id in resource_graph.nodes:
                graph_node = resource_graph.nodes[node_id]
                self.update_node_state(node_id, graph_node.state)
        
        # Update edges based on current requests
        self._update_request_edges(resource_graph)
        
        # Animate resource state transitions
        self._animate_state_transitions(resource_graph)
        
        # Re-render
        self.render()
        
        # Call update callbacks
        for callback in self.update_callbacks:
            try:
                callback()
            except Exception as e:
                print(f"Update callback error: {e}")
    
    def _animate_state_transitions(self, resource_graph: ResourceGraph):
        """
        Animate visual feedback for resource state transitions.
        
        Args:
            resource_graph: Current state of the resource graph
        """
        # Highlight nodes that changed state recently
        for node_id, node in self.nodes.items():
            if node_id in resource_graph.nodes:
                graph_node = resource_graph.nodes[node_id]
                
                # Add pulsing effect for active nodes
                if graph_node.state == NodeState.WAITING:
                    # Add yellow pulsing for waiting processes
                    self._add_pulsing_effect(node_id, "yellow", 2.0)
                elif graph_node.state == NodeState.HOLDING:
                    # Add green glow for holding processes
                    self._add_glow_effect(node_id, "lightgreen", 1.0)
    
    def _add_pulsing_effect(self, node_id: str, color: str, duration: float):
        """
        Add a pulsing visual effect to a node.
        
        Args:
            node_id: ID of the node to animate
            color: Color for the pulsing effect
            duration: Duration of the effect in seconds
        """
        if node_id in self.nodes:
            original_color = self.nodes[node_id].color
            
            def pulse_step(step: int):
                if step < 10 and node_id in self.nodes:
                    # Alternate between original and highlight color
                    self.nodes[node_id].color = color if step % 2 == 0 else original_color
                    self.render()
                    self.canvas.after(int(duration * 100), lambda: pulse_step(step + 1))
                elif node_id in self.nodes:
                    # Restore original color
                    self.nodes[node_id].color = original_color
                    self.render()
            
            pulse_step(0)
    
    def _add_glow_effect(self, node_id: str, color: str, duration: float):
        """
        Add a glowing visual effect to a node.
        
        Args:
            node_id: ID of the node to animate
            color: Color for the glow effect
            duration: Duration of the effect in seconds
        """
        if node_id in self.nodes:
            node = self.nodes[node_id]
            x, y = self._transform_coordinates(node.x, node.y)
            radius = node.radius * self.scale
            
            # Create glow rings
            def create_glow_ring(ring_radius: float, alpha: float):
                self.canvas.create_oval(
                    x - ring_radius, y - ring_radius,
                    x + ring_radius, y + ring_radius,
                    outline=color, width=2, tags=f"glow_{node_id}"
                )
            
            # Animate expanding glow rings
            def animate_glow(step: int):
                if step < 20:
                    # Remove previous glow
                    self.canvas.delete(f"glow_{node_id}")
                    
                    # Create new glow ring
                    ring_radius = radius + step * 2
                    create_glow_ring(ring_radius, 1.0 - step / 20.0)
                    
                    self.canvas.after(int(duration * 50), lambda: animate_glow(step + 1))
                else:
                    # Clean up
                    self.canvas.delete(f"glow_{node_id}")
            
            animate_glow(0)
    
    def _update_request_edges(self, resource_graph: ResourceGraph):
        """Update edges to show current resource requests."""
        # Clear existing request edges
        self.edges = [e for e in self.edges if not hasattr(e, 'is_request_edge')]
        
        # Add new request edges
        for process_id, requested_resources in resource_graph.process_requests.items():
            for resource_id in requested_resources:
                edge = GraphEdge(process_id, resource_id, color="blue", width=1)
                edge.is_request_edge = True
                self.edges.append(edge)
    
    def add_update_callback(self, callback: Callable[[], None]):
        """Add a callback to be called on real-time updates."""
        self.update_callbacks.append(callback)
    
    def animate_cycle_detection(self, cycle: Cycle, detection_steps: List[Dict] = None):
        """
        Animate the cycle detection process.
        
        Args:
            cycle: The detected cycle
            detection_steps: Optional list of detection steps for detailed animation
        """
        if detection_steps is None:
            # Create simple detection steps
            detection_steps = []
            for i, node in enumerate(cycle.nodes[:-1]):
                detection_steps.append({'visiting_node': node})
                if i < len(cycle.nodes) - 2:
                    detection_steps.append({'exploring_edge': (node, cycle.nodes[i + 1])})
        
        frames = self.animation_controller.create_cycle_detection_animation(cycle, detection_steps)
        self.animation_controller.start_animation(frames)
    
    def animate_prevention_injection(self, prevention_rules: List[PreventionRule], 
                                   before_graph: ResourceGraph, after_graph: ResourceGraph):
        """
        Animate the prevention rule injection process.
        
        Args:
            prevention_rules: List of prevention rules applied
            before_graph: Graph state before prevention
            after_graph: Graph state after prevention
        """
        frames = self.animation_controller.create_prevention_animation(
            prevention_rules, before_graph, after_graph
        )
        self.animation_controller.start_animation(frames)
    
    def show_comparison_animation(self, traditional_cycle: Optional[Cycle], 
                                vaccination_prevented: bool):
        """
        Show side-by-side comparison animation.
        
        Args:
            traditional_cycle: Cycle that would occur with traditional detection
            vaccination_prevented: Whether vaccination prevented the deadlock
        """
        frames = self.animation_controller.create_comparison_animation(
            traditional_cycle, vaccination_prevented
        )
        self.animation_controller.start_animation(frames)


class SimulationControlPanel:
    """Control panel for simulation management."""
    
    def __init__(self, parent: tk.Widget, simulation_callback):
        self.frame = ttk.LabelFrame(parent, text="Simulation Controls", padding=10)
        self.simulation_callback = simulation_callback
        self.is_running = False
        
        self._create_widgets()
    
    def _create_widgets(self):
        """Create control panel widgets."""
        # Simulation control buttons
        button_frame = ttk.Frame(self.frame)
        button_frame.pack(fill=tk.X, pady=5)
        
        self.start_button = ttk.Button(
            button_frame, text="Start", command=self.start_simulation
        )
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.pause_button = ttk.Button(
            button_frame, text="Pause", command=self.pause_simulation, state=tk.DISABLED
        )
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.reset_button = ttk.Button(
            button_frame, text="Reset", command=self.reset_simulation
        )
        self.reset_button.pack(side=tk.LEFT, padx=5)
        
        # Workload selection
        workload_frame = ttk.LabelFrame(self.frame, text="Workload Generation", padding=5)
        workload_frame.pack(fill=tk.X, pady=10)
        
        self.workload_var = tk.StringVar(value="mixed")
        
        ttk.Radiobutton(
            workload_frame, text="Safe Workload", variable=self.workload_var, value="safe"
        ).pack(anchor=tk.W)
        
        ttk.Radiobutton(
            workload_frame, text="Risky Workload", variable=self.workload_var, value="risky"
        ).pack(anchor=tk.W)
        
        ttk.Radiobutton(
            workload_frame, text="Mixed Workload", variable=self.workload_var, value="mixed"
        ).pack(anchor=tk.W)
        
        # Process count
        count_frame = ttk.Frame(workload_frame)
        count_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(count_frame, text="Process Count:").pack(side=tk.LEFT)
        self.process_count = tk.IntVar(value=5)
        ttk.Spinbox(
            count_frame, from_=1, to=20, textvariable=self.process_count, width=5
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            workload_frame, text="Generate Workload", command=self.generate_workload
        ).pack(pady=5)
        
        # Animation controls
        animation_frame = ttk.LabelFrame(self.frame, text="Animation Controls", padding=5)
        animation_frame.pack(fill=tk.X, pady=10)
        
        # Animation buttons
        anim_button_frame = ttk.Frame(animation_frame)
        anim_button_frame.pack(fill=tk.X, pady=5)
        
        self.animate_cycle_button = ttk.Button(
            anim_button_frame, text="Animate Cycle Detection", 
            command=self.animate_cycle_detection, state=tk.DISABLED
        )
        self.animate_cycle_button.pack(side=tk.LEFT, padx=2)
        
        self.animate_prevention_button = ttk.Button(
            anim_button_frame, text="Animate Prevention", 
            command=self.animate_prevention, state=tk.DISABLED
        )
        self.animate_prevention_button.pack(side=tk.LEFT, padx=2)
        
        self.show_comparison_button = ttk.Button(
            anim_button_frame, text="Show Comparison", 
            command=self.show_comparison
        )
        self.show_comparison_button.pack(side=tk.LEFT, padx=2)
        
        # Animation speed control
        speed_frame = ttk.Frame(animation_frame)
        speed_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(speed_frame, text="Speed:").pack(side=tk.LEFT)
        self.animation_speed = tk.DoubleVar(value=1.0)
        speed_scale = ttk.Scale(
            speed_frame, from_=0.1, to=3.0, variable=self.animation_speed,
            orient=tk.HORIZONTAL, command=self.on_speed_change
        )
        speed_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        ttk.Label(speed_frame, text="3x").pack(side=tk.RIGHT)
    
    def start_simulation(self):
        """Start the simulation."""
        self.is_running = True
        self.start_button.config(state=tk.DISABLED)
        self.pause_button.config(state=tk.NORMAL)
        
        if self.simulation_callback:
            self.simulation_callback("start")
    
    def pause_simulation(self):
        """Pause the simulation."""
        self.is_running = False
        self.start_button.config(state=tk.NORMAL)
        self.pause_button.config(state=tk.DISABLED)
        
        if self.simulation_callback:
            self.simulation_callback("pause")
    
    def reset_simulation(self):
        """Reset the simulation."""
        self.is_running = False
        self.start_button.config(state=tk.NORMAL)
        self.pause_button.config(state=tk.DISABLED)
        
        if self.simulation_callback:
            self.simulation_callback("reset")
    
    def generate_workload(self):
        """Generate a new workload based on current settings."""
        workload_type = self.workload_var.get()
        count = self.process_count.get()
        
        if self.simulation_callback:
            self.simulation_callback("generate_workload", workload_type, count)
    
    def animate_cycle_detection(self):
        """Trigger cycle detection animation."""
        if self.simulation_callback:
            self.simulation_callback("animate_cycle_detection")
    
    def animate_prevention(self):
        """Trigger prevention animation."""
        if self.simulation_callback:
            self.simulation_callback("animate_prevention")
    
    def show_comparison(self):
        """Show comparison view."""
        if self.simulation_callback:
            self.simulation_callback("show_comparison")
    
    def on_speed_change(self, value):
        """Handle animation speed change."""
        speed = float(value)
        if self.simulation_callback:
            self.simulation_callback("set_animation_speed", speed)


class DeadlockSimulatorGUI:
    """Main GUI application for the Deadlock Vaccination Simulator."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Deadlock Vaccination Simulator")
        self.root.geometry("1200x800")
        
        # Initialize simulation system
        from .models import ResourceGraph
        self.resource_graph = ResourceGraph()
        self.proactive_system = ProactiveAnalysisSystem(self.resource_graph)
        self.workload_generator = WorkloadGenerator()
        
        # Initialize metrics system
        self.metrics_collector = MetricsCollector(collection_interval=1.0)
        self.traditional_simulator = TraditionalDeadlockSimulator(self.metrics_collector)
        
        # Animation and simulation state
        self.current_processes: List[Process] = []
        self.detected_cycles: List[Cycle] = []
        self.prevention_rules: List[PreventionRule] = []
        self.simulation_running = False
        self.simulation_thread: Optional[threading.Thread] = None
        
        self._create_widgets()
        self._setup_layout()
        
        # Setup real-time updates
        self._setup_real_time_updates()
    
    def _create_widgets(self):
        """Create all GUI widgets."""
        # Create main notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        
        # Visualization tab
        self.viz_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.viz_frame, text="Visualization")
        
        # Metrics tab
        self.metrics_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.metrics_frame, text="Metrics")
        
        # Create visualization components
        self._create_visualization_tab()
        self._create_metrics_tab()
    
    def _create_visualization_tab(self):
        """Create the visualization tab components."""
        # Left panel for controls
        left_panel = ttk.Frame(self.viz_frame, width=300)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)
        left_panel.pack_propagate(False)
        
        # Control panel
        self.control_panel = SimulationControlPanel(left_panel, self.handle_simulation_event)
        self.control_panel.frame.pack(fill=tk.X, pady=5)
        
        # Graph controls
        graph_controls = ttk.LabelFrame(left_panel, text="Graph Controls", padding=10)
        graph_controls.pack(fill=tk.X, pady=5)
        
        ttk.Button(
            graph_controls, text="Auto Layout", command=self.auto_layout_graph
        ).pack(fill=tk.X, pady=2)
        
        ttk.Button(
            graph_controls, text="Clear Selection", command=self.clear_selection
        ).pack(fill=tk.X, pady=2)
        
        ttk.Button(
            graph_controls, text="Reset View", command=self.reset_view
        ).pack(fill=tk.X, pady=2)
        
        # Animation status display
        animation_status_frame = ttk.LabelFrame(left_panel, text="Animation Status", padding=5)
        animation_status_frame.pack(fill=tk.X, pady=5)
        
        self.animation_message_label = ttk.Label(
            animation_status_frame, text="Ready for animation", 
            font=("Arial", 9), foreground="blue"
        )
        self.animation_message_label.pack(fill=tk.X, pady=2)
        
        # Animation progress bar
        self.animation_progress = ttk.Progressbar(
            animation_status_frame, mode='determinate', length=200
        )
        self.animation_progress.pack(fill=tk.X, pady=2)
        
        # Status display
        status_frame = ttk.LabelFrame(left_panel, text="System Status", padding=10)
        status_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.status_text = tk.Text(status_frame, height=8, wrap=tk.WORD)
        status_scrollbar = ttk.Scrollbar(status_frame, orient=tk.VERTICAL, command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=status_scrollbar.set)
        
        self.status_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        status_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Right panel for graph visualization
        right_panel = ttk.Frame(self.viz_frame)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Canvas for graph rendering
        canvas_frame = ttk.LabelFrame(right_panel, text="Resource Graph", padding=5)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        
        self.canvas = tk.Canvas(canvas_frame, bg="white")
        canvas_scrollbar_v = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        canvas_scrollbar_h = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=canvas_scrollbar_v.set, xscrollcommand=canvas_scrollbar_h.set)
        
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        canvas_scrollbar_v.pack(side=tk.RIGHT, fill=tk.Y)
        canvas_scrollbar_h.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Initialize graph renderer
        self.graph_renderer = GraphRenderer(self.canvas)
        
        # Connect animation callbacks
        self.graph_renderer.animation_message_callback = self.update_animation_message
        self.graph_renderer.animation_controller.add_frame_callback(self.on_animation_frame)
        self.graph_renderer.animation_controller.add_completion_callback(self.on_animation_complete)
    
    def _create_metrics_tab(self):
        """Create the metrics tab components."""
        # Create metrics dashboard
        self.metrics_dashboard = MetricsDashboard(self.metrics_frame, self.metrics_collector)
        self.metrics_dashboard.frame.pack(fill=tk.BOTH, expand=True)
    
    def _setup_layout(self):
        """Setup the overall layout."""
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Add status bar
        self.status_bar = ttk.Label(
            self.root, text="Ready", relief=tk.SUNKEN, anchor=tk.W
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def handle_simulation_event(self, event_type: str, *args):
        """Handle simulation control events."""
        try:
            if event_type == "start":
                self.start_real_time_simulation()
                
            elif event_type == "pause":
                self.pause_real_time_simulation()
                
            elif event_type == "reset":
                self.reset_simulation()
                
            elif event_type == "generate_workload":
                workload_type, count = args
                self.generate_and_display_workload(workload_type, count)
                
            elif event_type == "animate_cycle_detection":
                self.trigger_cycle_detection_animation()
                
            elif event_type == "animate_prevention":
                self.trigger_prevention_animation()
                
            elif event_type == "show_comparison":
                self.show_comparison_view()
                
            elif event_type == "set_animation_speed":
                speed = args[0]
                self.graph_renderer.animation_controller.set_animation_speed(speed)
                
        except Exception as e:
            self.log_status(f"Error: {str(e)}")
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def generate_and_display_workload(self, workload_type: str, count: int):
        """Generate and display a workload in the graph."""
        try:
            self.log_status(f"Generating {workload_type} workload with {count} processes...")
            
            # Generate processes based on type
            if workload_type == "safe":
                processes = self.workload_generator.generate_safe_workload(count)
            elif workload_type == "risky":
                processes = self.workload_generator.generate_risky_workload(count)
            else:  # mixed
                safe_count = count // 2
                risky_count = count - safe_count
                processes = self.workload_generator.generate_mixed_workload(safe_count, risky_count)
            
            # Store processes for simulation
            self.current_processes = processes
            
            # Reset simulation state
            self.detected_cycles.clear()
            self.prevention_rules.clear()
            
            # Record processes in metrics
            for process in processes:
                self.metrics_collector.record_process_start(process)
                # Also simulate traditional approach
                self.traditional_simulator.simulate_process_execution(process)
            
            # Clear existing graph
            self.graph_renderer.clear()
            
            # Reset resource graph and systems
            self.resource_graph = ResourceGraph()
            self.proactive_system = ProactiveAnalysisSystem(self.resource_graph)
            self.traditional_simulator.reset_simulation()
            
            # Add processes to both visualization and resource graph
            for i, process in enumerate(processes):
                # Add to resource graph
                self.resource_graph.add_process_node(process)
                
                # Add process node to visualization
                angle = 2 * math.pi * i / len(processes)
                x = 200 + 150 * math.cos(angle)
                y = 200 + 150 * math.sin(angle)
                self.graph_renderer.add_node(process.pid, NodeType.PROCESS, x, y)
                
                # Add resource nodes
                for j, resource in enumerate(process.manifest.required_resources):
                    # Add to resource graph if not exists
                    if resource not in self.resource_graph.nodes:
                        self.resource_graph.add_resource_node(resource)
                    
                    # Add to visualization if not exists
                    if resource not in [n.node_id for n in self.graph_renderer.nodes.values()]:
                        resource_angle = angle + (j - len(process.manifest.required_resources)/2) * 0.3
                        res_x = 200 + 80 * math.cos(resource_angle)
                        res_y = 200 + 80 * math.sin(resource_angle)
                        self.graph_renderer.add_node(resource, NodeType.RESOURCE, res_x, res_y)
                    
                    # Add edge from process to resource (potential request)
                    self.graph_renderer.add_edge(process.pid, resource, color="lightblue")
            
            # Perform proactive analysis on all processes
            self.log_status("Performing proactive analysis...")
            start_time = time.time()
            analyses = self.proactive_system.batch_analyze_processes(processes)
            analysis_time = (time.time() - start_time) * 1000  # Convert to milliseconds
            
            # Record analysis overhead
            self.metrics_collector.record_analysis_overhead(analysis_time)
            
            # Log analysis results
            for analysis in analyses:
                self.log_status(f"Process {analysis.process_id}: {analysis.decision.value} - {analysis.reasoning}")
                
                # Record vaccination attempts
                if analysis.vaccination_result:
                    self.metrics_collector.record_vaccination_attempt(analysis.vaccination_result)
                
                # Store prevention rules if any
                if analysis.vaccination_result and analysis.vaccination_result.rules_applied:
                    self.prevention_rules.extend(analysis.vaccination_result.rules_applied)
            
            # Auto-layout and render
            self.graph_renderer.auto_layout()
            
            # Update button states
            self.control_panel.animate_prevention_button.config(
                state=tk.NORMAL if self.prevention_rules else tk.DISABLED
            )
            
            self.log_status(f"Generated {len(processes)} processes with {len(set().union(*[p.manifest.required_resources for p in processes]))} resources")
            self.status_bar.config(text=f"Workload generated: {len(processes)} processes")
            
        except Exception as e:
            self.log_status(f"Error generating workload: {str(e)}")
            raise
    
    def auto_layout_graph(self):
        """Apply automatic layout to the graph."""
        self.graph_renderer.auto_layout()
        self.log_status("Applied automatic layout")
    
    def clear_selection(self):
        """Clear all selected nodes."""
        for node_id in list(self.graph_renderer.selected_nodes):
            if node_id in self.graph_renderer.nodes:
                self.graph_renderer.nodes[node_id].selected = False
        self.graph_renderer.selected_nodes.clear()
        self.graph_renderer.render()
        self.log_status("Cleared selection")
    
    def reset_view(self):
        """Reset the graph view to default zoom and position."""
        self.graph_renderer.scale = 1.0
        self.graph_renderer.offset_x = 0
        self.graph_renderer.offset_y = 0
        self.graph_renderer.render()
        self.log_status("Reset view")
    
    def log_status(self, message: str):
        """Log a status message to the status display."""
        timestamp = time.strftime("%H:%M:%S")
        self.status_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.status_text.see(tk.END)
    
    def update_animation_message(self, message: str):
        """Update the animation status message."""
        self.animation_message_label.config(text=message)
    
    def on_animation_frame(self, frame: AnimationFrame):
        """Callback for animation frame updates."""
        # Update progress bar
        progress = self.graph_renderer.animation_controller.get_animation_progress()
        self.animation_progress['value'] = progress * 100
        
        # Update message
        if frame.message:
            self.update_animation_message(frame.message)
    
    def on_animation_complete(self):
        """Callback for animation completion."""
        self.animation_progress['value'] = 100
        self.update_animation_message("Animation completed")
        
        # Reset progress bar after a delay
        self.root.after(2000, lambda: self.animation_progress.config(value=0))
        self.root.after(2000, lambda: self.update_animation_message("Ready for animation"))
    
    def _setup_real_time_updates(self):
        """Setup real-time update system."""
        # Add update callback to graph renderer
        self.graph_renderer.add_update_callback(self._on_graph_update)
        
        # Schedule periodic updates
        self.root.after(100, self._periodic_update)
    
    def _periodic_update(self):
        """Periodic update for real-time visualization."""
        if self.simulation_running:
            # Update graph visualization with current state
            self.graph_renderer.update_real_time(self.resource_graph)
        
        # Schedule next update
        self.root.after(100, self._periodic_update)
    
    def _on_graph_update(self):
        """Callback for graph updates."""
        # Update animation control button states
        has_cycles = len(self.detected_cycles) > 0
        has_prevention = len(self.prevention_rules) > 0
        
        self.control_panel.animate_cycle_button.config(
            state=tk.NORMAL if has_cycles else tk.DISABLED
        )
        self.control_panel.animate_prevention_button.config(
            state=tk.NORMAL if has_prevention else tk.DISABLED
        )
    
    def start_real_time_simulation(self):
        """Start real-time simulation with process execution."""
        if self.simulation_running:
            return
        
        self.simulation_running = True
        self.log_status("Real-time simulation started")
        self.status_bar.config(text="Running simulation...")
        
        # Start metrics collection
        self.metrics_collector.start_collection()
        
        # Start simulation thread
        self.simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
        self.simulation_thread.start()
    
    def pause_real_time_simulation(self):
        """Pause the real-time simulation."""
        self.simulation_running = False
        self.log_status("Simulation paused")
        self.status_bar.config(text="Paused")
    
    def reset_simulation(self):
        """Reset the simulation to initial state."""
        self.simulation_running = False
        self.log_status("Simulation reset")
        self.status_bar.config(text="Ready")
        
        # Stop metrics collection
        self.metrics_collector.stop_collection()
        
        # Clear all state
        self.graph_renderer.clear()
        self.current_processes.clear()
        self.detected_cycles.clear()
        self.prevention_rules.clear()
        
        # Reset resource graph
        self.resource_graph = ResourceGraph()
        self.proactive_system = ProactiveAnalysisSystem(self.resource_graph)
        
        # Reset traditional simulator
        self.traditional_simulator.reset_simulation()
        
        # Reset metrics collector
        self.metrics_collector.reset_metrics()
    
    def _simulation_loop(self):
        """Main simulation loop running in separate thread."""
        while self.simulation_running and self.current_processes:
            try:
                # Simulate process resource requests
                completed_processes = []
                for process in self.current_processes[:]:  # Copy to avoid modification during iteration
                    if not process.is_complete():
                        self._simulate_process_step(process)
                    else:
                        completed_processes.append(process)
                
                # Handle completed processes
                for process in completed_processes:
                    self.current_processes.remove(process)
                    self.metrics_collector.record_process_completion(process)
                    self.root.after(0, self.log_status, f"Process {process.pid} completed")
                
                # Update resource utilization metrics
                self.metrics_collector.update_resource_utilization(self.resource_graph)
                
                # Check for deadlocks
                cycles = self.proactive_system.analyzer.detect_current_cycles()
                if cycles and cycles != self.detected_cycles:
                    self.detected_cycles = cycles
                    # Record prevented cycles
                    for cycle in cycles:
                        self.metrics_collector.record_prevented_cycle(cycle)
                    self.root.after(0, self._handle_cycle_detection, cycles)
                
                time.sleep(0.5)  # Simulation step delay
                
            except Exception as e:
                self.root.after(0, self.log_status, f"Simulation error: {e}")
                break
    
    def _simulate_process_step(self, process: Process):
        """Simulate a single step of process execution."""
        next_resource = process.get_next_resource_request()
        if next_resource:
            # Check if resource is available
            current_owner = self.resource_graph.resource_owners.get(next_resource)
            
            if current_owner is None:
                # Resource available - allocate it
                self.resource_graph.allocate_resource(process.pid, next_resource)
                self.root.after(0, self.log_status, f"✓ Process {process.pid} acquired resource {next_resource}")
                
                # Visual feedback for successful allocation
                self.root.after(0, self._animate_resource_allocation, process.pid, next_resource, True)
            else:
                # Resource busy - add to waiting queue
                self.resource_graph.request_resource(process.pid, next_resource)
                self.root.after(0, self.log_status, f"⏳ Process {process.pid} waiting for resource {next_resource}")
                
                # Visual feedback for waiting
                self.root.after(0, self._animate_resource_allocation, process.pid, next_resource, False)
        else:
            # Process might be releasing resources
            if hasattr(process, 'held_resources') and process.held_resources:
                # Simulate resource release
                for resource in list(process.held_resources):
                    if self._should_release_resource(process, resource):
                        self.resource_graph.release_resource(process.pid, resource)
                        self.root.after(0, self.log_status, f"🔓 Process {process.pid} released resource {resource}")
                        
                        # Visual feedback for release
                        self.root.after(0, self._animate_resource_release, process.pid, resource)
    
    def _should_release_resource(self, process: Process, resource: str) -> bool:
        """Determine if a process should release a resource (simple heuristic)."""
        import random
        # Simple probability-based release (in real system, this would be based on process logic)
        return random.random() < 0.3  # 30% chance to release each step
    
    def _animate_resource_allocation(self, process_id: str, resource_id: str, success: bool):
        """
        Animate resource allocation attempt.
        
        Args:
            process_id: ID of the requesting process
            resource_id: ID of the requested resource
            success: Whether the allocation was successful
        """
        # Update node colors to show the interaction
        if process_id in self.graph_renderer.nodes:
            if success:
                self.graph_renderer.nodes[process_id].color = "lightgreen"
                if resource_id in self.graph_renderer.nodes:
                    self.graph_renderer.nodes[resource_id].color = "orange"  # Allocated
            else:
                self.graph_renderer.nodes[process_id].color = "yellow"  # Waiting
                if resource_id in self.graph_renderer.nodes:
                    self.graph_renderer.nodes[resource_id].color = "red"  # Busy
        
        # Add temporary edge animation
        self._animate_request_edge(process_id, resource_id, success)
        
        # Schedule color reset
        self.root.after(2000, self._reset_node_colors, process_id, resource_id)
    
    def _animate_resource_release(self, process_id: str, resource_id: str):
        """
        Animate resource release.
        
        Args:
            process_id: ID of the releasing process
            resource_id: ID of the released resource
        """
        # Update colors to show release
        if process_id in self.graph_renderer.nodes:
            self.graph_renderer.nodes[process_id].color = "lightblue"
        if resource_id in self.graph_renderer.nodes:
            self.graph_renderer.nodes[resource_id].color = "lightgreen"  # Available
        
        # Add release animation effect
        self._animate_release_effect(resource_id)
        
        # Schedule color reset
        self.root.after(1500, self._reset_node_colors, process_id, resource_id)
    
    def _animate_request_edge(self, from_node: str, to_node: str, success: bool):
        """
        Animate an edge to show resource request.
        
        Args:
            from_node: Source node (process)
            to_node: Target node (resource)
            success: Whether the request was successful
        """
        if from_node in self.graph_renderer.nodes and to_node in self.graph_renderer.nodes:
            from_pos = self.graph_renderer.nodes[from_node]
            to_pos = self.graph_renderer.nodes[to_node]
            
            # Create animated edge
            edge_color = "green" if success else "red"
            edge = GraphEdge(from_node, to_node, color=edge_color, width=3)
            edge.animated = True
            
            # Add to renderer temporarily
            self.graph_renderer.edges.append(edge)
            self.graph_renderer.render()
            
            # Remove after animation
            self.root.after(1000, lambda: self._remove_animated_edge(edge))
    
    def _animate_release_effect(self, resource_id: str):
        """
        Create a visual effect for resource release.
        
        Args:
            resource_id: ID of the released resource
        """
        if resource_id in self.graph_renderer.nodes:
            # Add expanding circle effect
            self.graph_renderer._add_glow_effect(resource_id, "lightgreen", 1.0)
    
    def _reset_node_colors(self, process_id: str, resource_id: str):
        """
        Reset node colors to default after animation.
        
        Args:
            process_id: Process node to reset
            resource_id: Resource node to reset
        """
        if process_id in self.graph_renderer.nodes:
            self.graph_renderer.nodes[process_id].color = "lightblue"
        if resource_id in self.graph_renderer.nodes:
            self.graph_renderer.nodes[resource_id].color = "lightgreen"
        
        self.graph_renderer.render()
    
    def _remove_animated_edge(self, edge: GraphEdge):
        """
        Remove an animated edge from the renderer.
        
        Args:
            edge: Edge to remove
        """
        if edge in self.graph_renderer.edges:
            self.graph_renderer.edges.remove(edge)
            self.graph_renderer.render()
    
    def _handle_cycle_detection(self, cycles: List[Cycle]):
        """Handle detection of deadlock cycles."""
        for cycle in cycles:
            self.log_status(f"Deadlock cycle detected: {' -> '.join(cycle.nodes)}")
        
        # Enable animation button
        self.control_panel.animate_cycle_button.config(state=tk.NORMAL)
    
    def trigger_cycle_detection_animation(self):
        """Trigger animation of cycle detection process."""
        if not self.detected_cycles:
            messagebox.showinfo("No Cycles", "No deadlock cycles detected to animate.")
            return
        
        # Use the first detected cycle for animation
        cycle = self.detected_cycles[0]
        self.log_status(f"Animating cycle detection for: {' -> '.join(cycle.nodes)}")
        
        # Create detection steps for animation
        detection_steps = []
        for i, node in enumerate(cycle.nodes[:-1]):
            detection_steps.append({'visiting_node': node})
            if i < len(cycle.nodes) - 2:
                detection_steps.append({'exploring_edge': (node, cycle.nodes[i + 1])})
        
        self.graph_renderer.animate_cycle_detection(cycle, detection_steps)
    
    def trigger_prevention_animation(self):
        """Trigger animation of prevention rule injection."""
        if not self.prevention_rules:
            # Simulate prevention for demonstration
            self.log_status("Simulating prevention rule injection...")
            
            # Create mock prevention rules
            mock_rules = []
            if self.current_processes:
                from .prevention import PreventionRule, RuleType
                rule = PreventionRule(
                    rule_type=RuleType.RESOURCE_ORDERING if hasattr(RuleType, 'RESOURCE_ORDERING') else 'ordering',
                    affected_processes=[p.pid for p in self.current_processes[:2]],
                    affected_resources=list(set().union(*[p.manifest.required_resources for p in self.current_processes[:2]])),
                    description="Reorder resource requests to prevent circular wait"
                )
                mock_rules.append(rule)
            
            # Create before/after graph states
            before_graph = self.resource_graph
            after_graph = self.resource_graph  # In real implementation, this would be modified
            
            self.graph_renderer.animate_prevention_injection(mock_rules, before_graph, after_graph)
        else:
            self.log_status("Animating prevention rule injection...")
            before_graph = self.resource_graph
            after_graph = self.resource_graph
            self.graph_renderer.animate_prevention_injection(self.prevention_rules, before_graph, after_graph)
    
    def show_comparison_view(self):
        """Show side-by-side comparison of traditional vs vaccination approach."""
        self.log_status("Showing comparison view: Traditional Detection vs Vaccination")
        
        # Create comparison view
        traditional_graph = self.resource_graph  # Simulate traditional approach
        vaccination_graph = self.resource_graph  # Simulate vaccination approach
        
        # Simulate traditional cycle detection
        traditional_cycles = self.detected_cycles if self.detected_cycles else []
        vaccination_cycles = []  # Vaccination prevents cycles
        
        comparison_view = ComparisonView(
            left_title="Traditional Detection",
            right_title="Vaccination Prevention",
            left_graph=traditional_graph,
            right_graph=vaccination_graph,
            left_cycles=traditional_cycles,
            right_cycles=vaccination_cycles
        )
        
        self.graph_renderer.setup_comparison_view(comparison_view)
        
        # Show comparison animation
        traditional_cycle = traditional_cycles[0] if traditional_cycles else None
        self.graph_renderer.show_comparison_animation(traditional_cycle, True)
    
    def run(self):
        """Start the GUI application."""
        self.log_status("Deadlock Vaccination Simulator started")
        self.log_status("Use the controls to generate workloads and start simulations")
        self.root.mainloop()


def main():
    """Main entry point for the GUI application."""
    app = DeadlockSimulatorGUI()
    app.run()


if __name__ == "__main__":
    main()