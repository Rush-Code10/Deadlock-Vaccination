#!/usr/bin/env python3
"""
Test script to verify the GUI works without duplicate process errors.
This script launches the GUI and provides instructions for testing.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.gui import DeadlockSimulatorGUI

def main():
    print("=== Deadlock Vaccination Simulator - GUI Test ===")
    print()
    print("Starting GUI application...")
    print()
    print("TESTING INSTRUCTIONS:")
    print("1. Click 'Generate Workload' to create processes")
    print("2. Try different workload types: Safe, Risky, Mixed")
    print("3. Click 'Start Simulation' to begin process execution")
    print("4. Watch for cycle detection messages in the status log")
    print("5. When cycles are detected, the 'Animate Cycle Detection' button will be enabled")
    print("6. Switch to the 'Metrics' tab to see performance data")
    print("7. Use 'Reset Simulation' to clear and start over")
    print()
    print("The duplicate process errors should now be fixed!")
    print("=" * 60)
    
    # Create and run the GUI
    app = DeadlockSimulatorGUI()
    app.run()

if __name__ == "__main__":
    main()