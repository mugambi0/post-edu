#!/usr/bin/env python3
"""
Quick Launcher for Liberty Bot Web Interface
Simply run: python launch_bot.py
"""

import subprocess
import sys
import os

def main():
    script = os.path.join(os.path.dirname(__file__), 'launch_web.py')
    
    try:
        subprocess.run([sys.executable, script])
    except KeyboardInterrupt:
        print("\n\nLauncher stopped.")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
