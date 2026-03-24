#!/usr/bin/env python3
"""
Liberty Bot Web Launcher - Installation Verification
Run this to verify all components are installed correctly
"""

import os
from pathlib import Path

def check_installation():
    """Verify all required files are in place"""
    
    base_dir = Path(__file__).parent
    
    print("""
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║           LIBERTY BOT WEB LAUNCHER - INSTALLATION VERIFICATION            ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
    """)
    
    # Define required files
    required_files = {
        "Web Server": [
            ("web_launcher.py", "Flask web server application"),
            ("templates/index.html", "Web interface (HTML/CSS/JavaScript)"),
        ],
        "Launchers": [
            ("launch_web.py", "Master launcher with setup"),
            ("launch_bot.py", "Python launcher wrapper"),
            ("launch_bot.sh", "Bash launcher (Linux/Mac)"),
            ("launch_bot.bat", "Batch launcher (Windows)"),
            ("start_launcher.py", "Alternative Python entry point"),
        ],
        "Documentation": [
            ("QUICK_START.md", "Quick start guide (5 minutes)"),
            ("WEB_LAUNCHER_README.md", "Complete documentation"),
            ("LAUNCHER_SUMMARY.py", "Installation summary"),
            ("IMPLEMENTATION_GUIDE.md", "Technical implementation details"),
        ],
        "Configuration": [
            ("requirements.txt", "Updated with Flask dependency"),
            ("config.txt", "Bot configuration file"),
        ],
    }
    
    total_files = 0
    found_files = 0
    
    # Check each category
    for category, files in required_files.items():
        print(f"\n📦 {category}")
        print("─" * 76)
        
        for filename, description in files:
            filepath = base_dir / filename
            total_files += 1
            
            if filepath.exists():
                size = filepath.stat().st_size
                if size > 1024 * 1024:
                    size_str = f"{size / (1024*1024):.1f} MB"
                elif size > 1024:
                    size_str = f"{size / 1024:.1f} KB"
                else:
                    size_str = f"{size} bytes"
                
                print(f"  ✅ {filename:<40} ({size_str})")
                print(f"     {description}")
                found_files += 1
            else:
                print(f"  ❌ {filename:<40} MISSING!")
                print(f"     {description}")
    
    # Summary
    print(f"\n\n{'═' * 76}")
    print(f"Installation Status: {found_files}/{total_files} files")
    
    if found_files == total_files:
        print("✅ ALL COMPONENTS INSTALLED SUCCESSFULLY!")
    else:
        print(f"⚠️  {total_files - found_files} file(s) missing")
    
    print(f"{'═' * 76}\n")
    
    # Next steps
    print("🚀 NEXT STEPS:\n")
    print("   1. Run one of the launchers:")
    print("      • Windows: launch_bot.bat")
    print("      • Mac/Linux: bash launch_bot.sh")
    print("      • Python: python3 launch_bot.py\n")
    
    print("   2. Browser will open automatically at:")
    print("      • http://localhost:5000\n")
    
    print("   3. Configure and start the bot in the web interface\n")
    
    print("📖 DOCUMENTATION:\n")
    print("   • QUICK_START.md - Get started in 5 minutes")
    print("   • WEB_LAUNCHER_README.md - Complete reference")
    print("   • IMPLEMENTATION_GUIDE.md - Technical details")
    print("   • LAUNCHER_SUMMARY.py - Installation overview\n")
    
    return found_files == total_files

if __name__ == "__main__":
    success = check_installation()
    exit(0 if success else 1)
