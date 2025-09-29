#!/usr/bin/env python3
"""
Launcher script for the Deadlock Vaccination Simulator GUI.
"""

import sys
import os

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_simulator.gui import main

if __name__ == "__main__":
    main()