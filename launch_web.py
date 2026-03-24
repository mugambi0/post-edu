#!/usr/bin/env python3
"""
Liberty Bot Master Launcher
Complete setup and launcher for the Liberty Bot web interface
"""

import os
import sys
import subprocess
import time
import webbrowser
import platform
import socket
from pathlib import Path

class LibertyLauncher:
    """Master launcher for Liberty Bot"""
    
    def __init__(self):
        self.project_dir = Path(__file__).parent
        self.port = 5000
        self.host = '127.0.0.1'
        self.server_url = f'http://{self.host}:{self.port}'
        
    def print_header(self):
        """Print welcome banner"""
        banner = """
╔══════════════════════════════════════════════════════════════════════════╗
║                                                                          ║
║                    🚀 LIBERTY BOT WEB LAUNCHER 🚀                       ║
║                                                                          ║
║                   Modern Browser Interface for Bot Control              ║
║                                                                          ║
╚══════════════════════════════════════════════════════════════════════════╝
        """
        print(banner)
    
    def print_section(self, title):
        """Print section header"""
        print(f"\n{'='*70}")
        print(f"  ▶  {title}")
        print(f"{'='*70}\n")
    
    def print_status(self, status, message):
        """Print status message"""
        symbols = {
            'info': 'ℹ️',
            'success': '✅',
            'warning': '⚠️',
            'error': '❌',
            'loading': '⏳'
        }
        print(f"{symbols.get(status, '▶')}  {message}")
    
    def check_python_version(self):
        """Check Python version"""
        self.print_section("Python Environment Check")
        
        version = sys.version_info
        version_str = f"{version.major}.{version.minor}.{version.micro}"
        
        self.print_status('info', f"Python Version: {version_str}")
        self.print_status('info', f"Python Executable: {sys.executable}")
        
        if version.major < 3 or (version.major == 3 and version.minor < 8):
            self.print_status('error', "Python 3.8+ is required")
            sys.exit(1)
        
        self.print_status('success', "Python version check passed")
    
    def is_port_available(self, port):
        """Check if port is available"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = sock.connect_ex(('127.0.0.1', port))
        sock.close()
        return result != 0
    
    def find_available_port(self):
        """Find available port"""
        port = self.port
        while port < self.port + 100:
            if self.is_port_available(port):
                self.port = port
                return port
            port += 1
        
        self.print_status('error', f"No available ports found starting from {self.port}")
        sys.exit(1)
    
    def check_requirements(self):
        """Check and install requirements"""
        self.print_section("Dependency Manager")
        
        requirements_file = self.project_dir / 'requirements.txt'
        
        if not requirements_file.exists():
            self.print_status('warning', "requirements.txt not found")
            self.print_status('info', "Creating minimal requirements.txt...")
            await_url = self.project_dir / 'requirements.txt'
            with open(requirements_file, 'w') as f:
                f.write("""flask==3.0.0
gspread==5.12.0
oauth2client==4.1.3
playwright==1.40.0
humanization==1.1.0
proxies==0.3.0
requests==2.31.0
python-dotenv==1.0.0
""")
            self.print_status('success', "requirements.txt created")
        
        # Check installed packages
        self.print_status('info', "Checking installed packages...")
        
        try:
            import flask
            self.print_status('success', "Flask installed")
        except ImportError:
            self.print_status('warning', "Flask not found, installing...")
            self.install_requirements()
            return
        
        try:
            import gspread
            self.print_status('success', "gspread installed")
        except ImportError:
            self.print_status('warning', "gspread not found, installing...")
            self.install_requirements()
            return
        
        self.print_status('success', "All core dependencies available")
    
    def install_requirements(self):
        """Install Python packages"""
        self.print_section("Installing Python Packages")
        
        requirements_file = self.project_dir / 'requirements.txt'
        
        if not requirements_file.exists():
            self.print_status('info', "No requirements.txt found, skipping installation")
            return
        
        try:
            self.print_status('loading', "Installing packages (this may take a minute)...")
            
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '--upgrade', 'pip'],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0:
                self.print_status('success', "pip upgraded")
            
            # Install from requirements
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)],
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                self.print_status('success', "All packages installed successfully")
            else:
                self.print_status('warning', "Some packages couldn't be installed")
                self.print_status('info', "You can manually install missing packages using:")
                print(f"\n  python -m pip install -r {requirements_file}\n")
        
        except subprocess.TimeoutExpired:
            self.print_status('error', "Installation timeout")
            sys.exit(1)
        except Exception as e:
            self.print_status('error', f"Installation error: {e}")
    
    def check_templates(self):
        """Check if templates exist"""
        self.print_section("Template Files Check")
        
        templates_dir = self.project_dir / 'templates'
        index_file = templates_dir / 'index.html'
        
        if not templates_dir.exists():
            self.print_status('warning', "templates directory not found")
            templates_dir.mkdir()
            self.print_status('success', "Created templates directory")
        
        if not index_file.exists():
            self.print_status('error', "index.html template not found")
            self.print_status('info', "Please ensure index.html exists in templates/")
            sys.exit(1)
        
        self.print_status('success', "Template files present")
    
    def check_config(self):
        """Check config.txt"""
        self.print_section("Configuration Check")
        
        config_file = self.project_dir / 'config.txt'
        
        if not config_file.exists():
            self.print_status('error', "config.txt not found")
            sys.exit(1)
        
        self.print_status('success', "config.txt found")
    
    def start_web_server(self):
        """Start Flask web server"""
        self.print_section("Starting Web Server")
        
        # Find available port
        self.find_available_port()
        self.server_url = f'http://{self.host}:{self.port}'
        self.print_status('info', f"Using port: {self.port}")
        
        # Start the web launcher
        self.print_status('loading', f"Starting Flask server at {self.server_url}...")
        
        try:
            # Change to project directory
            os.chdir(self.project_dir)
            
            # Start server
            env = os.environ.copy()
            env["LIBERTY_BOT_PORT"] = str(self.port)
            env["LIBERTY_BOT_HOST"] = self.host
            subprocess.Popen(
                [sys.executable, 'web_launcher.py'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env
            )
            
            # Wait for server to start
            time.sleep(3)
            
            self.print_status('success', f"Server started at {self.server_url}")
            return True
        
        except Exception as e:
            self.print_status('error', f"Failed to start server: {e}")
            return False
    
    def open_browser(self):
        """Open browser at server URL"""
        self.print_section("Opening Browser")
        
        self.print_status('info', f"Opening {self.server_url} in default browser...")
        
        try:
            # Small delay to ensure server is ready
            time.sleep(1)
            
            # Open browser
            webbrowser.open(self.server_url)
            self.print_status('success', "Browser opened")
            return True
        
        except Exception as e:
            self.print_status('warning', f"Could not open browser: {e}")
            return False
    
    def print_final_instructions(self):
        """Print final instructions"""
        self.print_section("Setup Complete!")
        
        print(f"""
  🎉 Liberty Bot is ready to use!

  📍 Web Interface URL: {self.server_url}

  If browser didn't open automatically, visit the URL above in your browser.

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  📋 Features Available:

     • Dashboard - Start/Stop bot and configure row range
     • Settings - View bot configuration
     • Logs - Monitor live bot output
     • Missing IDs - Find and retry rows without Liberty IDs

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  💡 Tips:

     1. Use the Dashboard to configure row ranges
     2. Enable auto-retry for automatic retries of failed rows
     3. Check the Missing IDs tab to find problematic rows
     4. Monitor Logs for detailed bot activity

  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  ⚠️  Press Ctrl+C in this terminal to stop the server

        """)
    
    def run(self):
        """Run the launcher"""
        self.print_header()
        
        try:
            self.check_python_version()
            self.check_requirements()
            self.check_templates()
            self.check_config()
            
            if not self.start_web_server():
                sys.exit(1)
            
            self.open_browser()
            self.print_final_instructions()
            
            # Keep the launcher process running
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\n\n✅ Server stopped. Goodbye!\n")
        
        except Exception as e:
            self.print_status('error', f"Launcher error: {e}")
            sys.exit(1)

if __name__ == "__main__":
    launcher = LibertyLauncher()
    launcher.run()
