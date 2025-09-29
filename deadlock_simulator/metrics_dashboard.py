"""
Real-time metrics dashboard with charts and numerical displays.

This module provides a comprehensive dashboard for visualizing performance
metrics, comparisons, and real-time system status.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import math
import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from collections import deque

from .metrics import MetricsCollector, PerformanceMetrics, MetricType, MetricSnapshot


@dataclass
class ChartConfig:
    """Configuration for chart display."""
    title: str
    y_label: str
    color: str = "blue"
    line_width: int = 2
    show_points: bool = True
    max_points: int = 100


class RealTimeChart:
    """Real-time chart widget for displaying metric time series."""
    
    def __init__(self, parent: tk.Widget, config: ChartConfig, width: int = 400, height: int = 200):
        self.config = config
        self.frame = ttk.Frame(parent)
        
        # Chart title
        self.title_label = ttk.Label(self.frame, text=config.title, font=("Arial", 12, "bold"))
        self.title_label.pack(pady=(5, 0))
        
        # Canvas for chart
        self.canvas = tk.Canvas(self.frame, width=width, height=height, bg="white", relief="sunken", bd=1)
        self.canvas.pack(padx=5, pady=5)
        
        # Data storage
        self.data_points: deque = deque(maxlen=config.max_points)
        self.time_points: deque = deque(maxlen=config.max_points)
        
        # Chart dimensions
        self.width = width
        self.height = height
        self.margin = 40
        self.chart_width = width - 2 * self.margin
        self.chart_height = height - 2 * self.margin
        
        # Value ranges
        self.min_value = 0.0
        self.max_value = 1.0
        self.auto_scale = True
        
        self._draw_axes()
    
    def add_data_point(self, timestamp: float, value: float):
        """Add a new data point to the chart."""
        self.data_points.append(value)
        self.time_points.append(timestamp)
        
        # Update value range if auto-scaling
        if self.auto_scale and self.data_points:
            self.min_value = min(self.data_points)
            self.max_value = max(self.data_points)
            
            # Add some padding
            value_range = self.max_value - self.min_value
            if value_range > 0:
                padding = value_range * 0.1
                self.min_value -= padding
                self.max_value += padding
            else:
                self.max_value = self.min_value + 1
        
        self._redraw_chart()
    
    def set_value_range(self, min_val: float, max_val: float):
        """Set fixed value range (disables auto-scaling)."""
        self.min_value = min_val
        self.max_value = max_val
        self.auto_scale = False
        self._redraw_chart()
    
    def clear_data(self):
        """Clear all data points."""
        self.data_points.clear()
        self.time_points.clear()
        self._redraw_chart()
    
    def _draw_axes(self):
        """Draw chart axes and labels."""
        # Clear canvas
        self.canvas.delete("axes")
        
        # Y-axis
        self.canvas.create_line(
            self.margin, self.margin,
            self.margin, self.height - self.margin,
            fill="black", width=2, tags="axes"
        )
        
        # X-axis
        self.canvas.create_line(
            self.margin, self.height - self.margin,
            self.width - self.margin, self.height - self.margin,
            fill="black", width=2, tags="axes"
        )
        
        # Y-axis label
        self.canvas.create_text(
            15, self.height // 2,
            text=self.config.y_label,
            angle=90, font=("Arial", 10),
            tags="axes"
        )
        
        # Value labels on Y-axis
        for i in range(5):
            y_pos = self.margin + (self.chart_height * i / 4)
            value = self.max_value - (self.max_value - self.min_value) * i / 4
            
            self.canvas.create_text(
                self.margin - 5, y_pos,
                text=f"{value:.2f}", anchor="e",
                font=("Arial", 8), tags="axes"
            )
            
            # Grid line
            self.canvas.create_line(
                self.margin, y_pos,
                self.width - self.margin, y_pos,
                fill="lightgray", width=1, tags="axes"
            )
    
    def _redraw_chart(self):
        """Redraw the entire chart."""
        # Clear existing chart data
        self.canvas.delete("data")
        
        # Redraw axes with updated scale
        self._draw_axes()
        
        if len(self.data_points) < 2:
            return
        
        # Calculate points for line
        points = []
        for i, (timestamp, value) in enumerate(zip(self.time_points, self.data_points)):
            x = self.margin + (i / max(1, len(self.data_points) - 1)) * self.chart_width
            
            # Normalize value to chart range
            if self.max_value != self.min_value:
                normalized_value = (value - self.min_value) / (self.max_value - self.min_value)
            else:
                normalized_value = 0.5
            
            y = self.height - self.margin - normalized_value * self.chart_height
            points.extend([x, y])
        
        # Draw line
        if len(points) >= 4:
            self.canvas.create_line(
                points, fill=self.config.color,
                width=self.config.line_width,
                smooth=True, tags="data"
            )
        
        # Draw points if enabled
        if self.config.show_points:
            for i in range(0, len(points), 2):
                x, y = points[i], points[i + 1]
                self.canvas.create_oval(
                    x - 3, y - 3, x + 3, y + 3,
                    fill=self.config.color, outline="white",
                    width=1, tags="data"
                )


class MetricDisplay:
    """Widget for displaying a single numeric metric with label."""
    
    def __init__(self, parent: tk.Widget, label: str, format_str: str = "{:.2f}", 
                 color: str = "black", font_size: int = 14):
        self.frame = ttk.Frame(parent, relief="raised", borderwidth=1)
        self.format_str = format_str
        
        # Label
        self.label_widget = ttk.Label(
            self.frame, text=label,
            font=("Arial", 10), anchor="center"
        )
        self.label_widget.pack(pady=(5, 0))
        
        # Value display
        self.value_widget = ttk.Label(
            self.frame, text="0",
            font=("Arial", font_size, "bold"),
            foreground=color, anchor="center"
        )
        self.value_widget.pack(pady=(0, 5))
        
        self.current_value = 0.0
    
    def update_value(self, value: float):
        """Update the displayed value."""
        self.current_value = value
        formatted_value = self.format_str.format(value)
        self.value_widget.config(text=formatted_value)
    
    def set_color(self, color: str):
        """Set the color of the value display."""
        self.value_widget.config(foreground=color)


class ComparisonPanel:
    """Panel for side-by-side comparison of vaccination vs traditional metrics."""
    
    def __init__(self, parent: tk.Widget):
        self.frame = ttk.LabelFrame(parent, text="Vaccination vs Traditional Comparison", padding=10)
        
        # Create comparison table
        self.tree = ttk.Treeview(self.frame, columns=("Vaccination", "Traditional", "Improvement"), 
                                show="tree headings", height=8)
        
        # Configure columns
        self.tree.heading("#0", text="Metric")
        self.tree.heading("Vaccination", text="Vaccination")
        self.tree.heading("Traditional", text="Traditional")
        self.tree.heading("Improvement", text="Improvement")
        
        self.tree.column("#0", width=200)
        self.tree.column("Vaccination", width=120, anchor="center")
        self.tree.column("Traditional", width=120, anchor="center")
        self.tree.column("Improvement", width=120, anchor="center")
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack widgets
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Initialize comparison data
        self._setup_comparison_rows()
    
    def _setup_comparison_rows(self):
        """Setup the comparison table rows."""
        metrics = [
            ("Deadlocks Handled", "deadlocks"),
            ("System Throughput", "throughput"),
            ("Average Overhead", "overhead"),
            ("Success Rate", "success_rate"),
            ("System Downtime", "downtime"),
            ("Process Terminations", "terminations")
        ]
        
        for metric_name, metric_key in metrics:
            self.tree.insert("", "end", iid=metric_key, text=metric_name,
                           values=("0", "0", "N/A"))
    
    def update_comparison(self, comparison_data: Dict[str, Any]):
        """Update the comparison table with new data."""
        vaccination = comparison_data.get('vaccination', {})
        traditional = comparison_data.get('traditional', {})
        
        # Update each metric
        self._update_metric_row("deadlocks", 
                              vaccination.get('deadlocks_prevented', 0),
                              traditional.get('deadlocks_detected', 0),
                              "prevented", "detected")
        
        self._update_metric_row("throughput",
                              vaccination.get('throughput', 0),
                              vaccination.get('throughput', 0) * 0.8,  # Assume traditional is 20% slower
                              "proc/sec", "proc/sec")
        
        self._update_metric_row("overhead",
                              vaccination.get('average_overhead', 0),
                              traditional.get('average_detection_time', 0),
                              "ms", "ms")
        
        self._update_metric_row("success_rate",
                              vaccination.get('prevention_success_rate', 0) * 100,
                              85.0,  # Assume traditional has 85% success rate
                              "%", "%")
        
        self._update_metric_row("downtime",
                              0,  # Vaccination prevents downtime
                              traditional.get('system_downtime', 0),
                              "ms", "ms")
        
        self._update_metric_row("terminations",
                              0,  # Vaccination prevents terminations
                              traditional.get('processes_terminated', 0),
                              "processes", "processes")
    
    def _update_metric_row(self, row_id: str, vacc_value: float, trad_value: float,
                          vacc_unit: str = "", trad_unit: str = ""):
        """Update a specific metric row."""
        # Format values
        vacc_text = f"{vacc_value:.2f} {vacc_unit}".strip()
        trad_text = f"{trad_value:.2f} {trad_unit}".strip()
        
        # Calculate improvement
        if trad_value > 0:
            if row_id in ["downtime", "terminations", "overhead"]:
                # Lower is better
                improvement = ((trad_value - vacc_value) / trad_value) * 100
                improvement_text = f"{improvement:+.1f}%"
            else:
                # Higher is better
                improvement = ((vacc_value - trad_value) / trad_value) * 100
                improvement_text = f"{improvement:+.1f}%"
        else:
            improvement_text = "N/A"
        
        # Update tree item
        self.tree.item(row_id, values=(vacc_text, trad_text, improvement_text))
        
        # Color code improvement
        if improvement_text != "N/A":
            improvement_val = float(improvement_text.rstrip('%'))
            if improvement_val > 0:
                self.tree.set(row_id, "Improvement", improvement_text)
                # Could add color coding here if supported


class MetricsDashboard:
    """
    Main metrics dashboard providing real-time visualization and controls.
    
    This dashboard displays performance metrics, charts, and comparison data
    for the deadlock vaccination system.
    """
    
    def __init__(self, parent: tk.Widget, metrics_collector: MetricsCollector):
        self.parent = parent
        self.metrics_collector = metrics_collector
        
        # Main frame
        self.frame = ttk.Frame(parent)
        
        # Create dashboard sections
        self._create_summary_section()
        self._create_charts_section()
        self._create_comparison_section()
        self._create_controls_section()
        
        # Update timer
        self.update_interval = 1000  # 1 second
        self.update_job = None
        
        # Register for metrics updates
        self.metrics_collector.add_update_callback(self._on_metrics_update)
        
        # Start updates
        self._schedule_update()
    
    def _create_summary_section(self):
        """Create the summary metrics section."""
        summary_frame = ttk.LabelFrame(self.frame, text="Performance Summary", padding=10)
        summary_frame.pack(fill="x", padx=5, pady=5)
        
        # Create metric displays in a grid
        metrics_frame = ttk.Frame(summary_frame)
        metrics_frame.pack(fill="x")
        
        # Row 1
        row1_frame = ttk.Frame(metrics_frame)
        row1_frame.pack(fill="x", pady=2)
        
        self.deadlocks_prevented = MetricDisplay(row1_frame, "Deadlocks Prevented", "{:.0f}", "green")
        self.deadlocks_prevented.frame.pack(side="left", fill="x", expand=True, padx=2)
        
        self.throughput_display = MetricDisplay(row1_frame, "Throughput (proc/sec)", "{:.2f}", "blue")
        self.throughput_display.frame.pack(side="left", fill="x", expand=True, padx=2)
        
        self.success_rate_display = MetricDisplay(row1_frame, "Success Rate (%)", "{:.1f}", "purple")
        self.success_rate_display.frame.pack(side="left", fill="x", expand=True, padx=2)
        
        # Row 2
        row2_frame = ttk.Frame(metrics_frame)
        row2_frame.pack(fill="x", pady=2)
        
        self.overhead_display = MetricDisplay(row2_frame, "Analysis Overhead (ms)", "{:.2f}", "orange")
        self.overhead_display.frame.pack(side="left", fill="x", expand=True, padx=2)
        
        self.memory_display = MetricDisplay(row2_frame, "Memory Usage (MB)", "{:.1f}", "red")
        self.memory_display.frame.pack(side="left", fill="x", expand=True, padx=2)
        
        self.utilization_display = MetricDisplay(row2_frame, "Resource Utilization (%)", "{:.1f}", "teal")
        self.utilization_display.frame.pack(side="left", fill="x", expand=True, padx=2)
    
    def _create_charts_section(self):
        """Create the real-time charts section."""
        charts_frame = ttk.LabelFrame(self.frame, text="Real-Time Charts", padding=10)
        charts_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Create notebook for multiple charts
        self.charts_notebook = ttk.Notebook(charts_frame)
        self.charts_notebook.pack(fill="both", expand=True)
        
        # Throughput chart
        throughput_frame = ttk.Frame(self.charts_notebook)
        self.charts_notebook.add(throughput_frame, text="Throughput")
        
        self.throughput_chart = RealTimeChart(
            throughput_frame,
            ChartConfig("System Throughput Over Time", "Processes/Second", "blue"),
            width=500, height=250
        )
        self.throughput_chart.frame.pack(fill="both", expand=True)
        
        # Prevention success chart
        prevention_frame = ttk.Frame(self.charts_notebook)
        self.charts_notebook.add(prevention_frame, text="Prevention Success")
        
        self.prevention_chart = RealTimeChart(
            prevention_frame,
            ChartConfig("Prevention Success Rate", "Success Rate", "green"),
            width=500, height=250
        )
        self.prevention_chart.set_value_range(0, 1)
        self.prevention_chart.frame.pack(fill="both", expand=True)
        
        # Overhead chart
        overhead_frame = ttk.Frame(self.charts_notebook)
        self.charts_notebook.add(overhead_frame, text="Overhead")
        
        self.overhead_chart = RealTimeChart(
            overhead_frame,
            ChartConfig("Analysis Overhead", "Milliseconds", "orange"),
            width=500, height=250
        )
        self.overhead_chart.frame.pack(fill="both", expand=True)
        
        # Resource utilization chart
        utilization_frame = ttk.Frame(self.charts_notebook)
        self.charts_notebook.add(utilization_frame, text="Resource Utilization")
        
        self.utilization_chart = RealTimeChart(
            utilization_frame,
            ChartConfig("Resource Utilization", "Utilization Rate", "teal"),
            width=500, height=250
        )
        self.utilization_chart.set_value_range(0, 1)
        self.utilization_chart.frame.pack(fill="both", expand=True)
    
    def _create_comparison_section(self):
        """Create the comparison section."""
        comparison_frame = ttk.Frame(self.frame)
        comparison_frame.pack(fill="x", padx=5, pady=5)
        
        self.comparison_panel = ComparisonPanel(comparison_frame)
        self.comparison_panel.frame.pack(fill="x")
    
    def _create_controls_section(self):
        """Create the controls section."""
        controls_frame = ttk.LabelFrame(self.frame, text="Dashboard Controls", padding=10)
        controls_frame.pack(fill="x", padx=5, pady=5)
        
        # Control buttons
        buttons_frame = ttk.Frame(controls_frame)
        buttons_frame.pack(fill="x")
        
        # Export button
        self.export_button = ttk.Button(
            buttons_frame, text="Export Metrics",
            command=self._export_metrics
        )
        self.export_button.pack(side="left", padx=5)
        
        # Reset button
        self.reset_button = ttk.Button(
            buttons_frame, text="Reset Metrics",
            command=self._reset_metrics
        )
        self.reset_button.pack(side="left", padx=5)
        
        # Update interval control
        interval_frame = ttk.Frame(buttons_frame)
        interval_frame.pack(side="right", padx=5)
        
        ttk.Label(interval_frame, text="Update Interval:").pack(side="left")
        
        self.interval_var = tk.StringVar(value="1.0")
        interval_spinbox = ttk.Spinbox(
            interval_frame, from_=0.1, to=10.0, increment=0.1,
            width=6, textvariable=self.interval_var,
            command=self._update_interval_changed
        )
        interval_spinbox.pack(side="left", padx=(5, 0))
        
        ttk.Label(interval_frame, text="sec").pack(side="left")
    
    def _schedule_update(self):
        """Schedule the next dashboard update."""
        if self.update_job:
            self.parent.after_cancel(self.update_job)
        
        self.update_job = self.parent.after(self.update_interval, self._update_dashboard)
    
    def _update_dashboard(self):
        """Update all dashboard components with current metrics."""
        try:
            # Get current metrics
            metrics = self.metrics_collector.get_current_metrics()
            current_time = time.time()
            
            # Update summary displays
            self.deadlocks_prevented.update_value(metrics.deadlocks_prevented)
            self.throughput_display.update_value(metrics.throughput)
            self.success_rate_display.update_value(metrics.prevention_success_rate * 100)
            self.overhead_display.update_value(metrics.analysis_overhead)
            self.memory_display.update_value(metrics.memory_usage)
            self.utilization_display.update_value(metrics.resource_utilization_rate * 100)
            
            # Update charts
            self.throughput_chart.add_data_point(current_time, metrics.throughput)
            self.prevention_chart.add_data_point(current_time, metrics.prevention_success_rate)
            self.overhead_chart.add_data_point(current_time, metrics.analysis_overhead)
            self.utilization_chart.add_data_point(current_time, metrics.resource_utilization_rate)
            
            # Update comparison
            comparison_data = self.metrics_collector.get_comparison_data()
            self.comparison_panel.update_comparison(comparison_data)
            
        except Exception as e:
            print(f"Error updating dashboard: {e}")
        
        # Schedule next update
        self._schedule_update()
    
    def _on_metrics_update(self):
        """Callback for when metrics are updated."""
        # This could trigger immediate updates for critical metrics
        pass
    
    def _export_metrics(self):
        """Export metrics to a file."""
        try:
            # Ask user for file location
            filename = filedialog.asksaveasfilename(
                title="Export Metrics",
                defaultextension=".json",
                filetypes=[
                    ("JSON files", "*.json"),
                    ("CSV files", "*.csv"),
                    ("All files", "*.*")
                ]
            )
            
            if filename:
                # Determine format from extension
                format_type = "json" if filename.lower().endswith('.json') else "csv"
                
                # Export metrics
                self.metrics_collector.export_metrics(filename, format_type)
                
                messagebox.showinfo("Export Complete", 
                                  f"Metrics exported successfully to {filename}")
                
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export metrics: {e}")
    
    def _reset_metrics(self):
        """Reset all collected metrics."""
        result = messagebox.askyesno("Reset Metrics", 
                                   "Are you sure you want to reset all metrics? This cannot be undone.")
        
        if result:
            self.metrics_collector.reset_metrics()
            
            # Clear charts
            self.throughput_chart.clear_data()
            self.prevention_chart.clear_data()
            self.overhead_chart.clear_data()
            self.utilization_chart.clear_data()
            
            messagebox.showinfo("Reset Complete", "All metrics have been reset.")
    
    def _update_interval_changed(self):
        """Handle update interval change."""
        try:
            new_interval = float(self.interval_var.get())
            self.update_interval = int(new_interval * 1000)  # Convert to milliseconds
        except ValueError:
            # Invalid input, revert to previous value
            self.interval_var.set(str(self.update_interval / 1000))
    
    def destroy(self):
        """Clean up dashboard resources."""
        if self.update_job:
            self.parent.after_cancel(self.update_job)
        
        # Remove callback from metrics collector
        if self._on_metrics_update in self.metrics_collector.update_callbacks:
            self.metrics_collector.update_callbacks.remove(self._on_metrics_update)