#!/usr/bin/env python3
"""
Liberty Bot - Complete Launcher Setup
This script prepares and launches the Liberty Bot web interface

Run this from the project directory:
    python3 this_script.py
    
Or make it executable:
    chmod +x this_script.py
    ./this_script.py
"""

import sys
import os
import subprocess
import platform
from pathlib import Path

def main():
    """Main launcher"""
    
    # Determine which launcher to use based on platform
    current_dir = Path(__file__).parent
    
    if platform.system() == "Windows":
        # Windows - use batch file
        launcher = current_dir / "launch_bot.py"
    else:
        # Mac/Linux - use bash script or Python
        launcher = current_dir / "launch_bot.py"
    
    # Run the launcher
    try:
        subprocess.run([sys.executable, str(launcher)], check=True)
    except subprocess.CalledProcessError:
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nLauncher stopped.")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
