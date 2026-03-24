#!/usr/bin/env python3
"""
Interactive Launcher for Liberty Bot
Provides a user-friendly menu to configure and run the bot
"""

import os
import sys
import subprocess
from pathlib import Path

def clear_screen():
    """Clear the terminal screen"""
    os.system('clear' if os.name != 'nt' else 'cls')

def read_config():
    """Read current configuration from config.txt"""
    config = {}
    config_file = Path("config.txt")
    
    if not config_file.exists():
        return None
    
    with open(config_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                config[key.strip()] = value.strip()
    
    return config

def write_config(config):
    """Write configuration to config.txt"""
    config_file = Path("config.txt")
    
    # Read existing file to preserve comments and structure
    lines = []
    if config_file.exists():
        with open(config_file, 'r') as f:
            lines = f.readlines()
    
    # Update values
    updated_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            key = stripped.split('=', 1)[0].strip()
            if key in config:
                updated_lines.append(f"{key}={config[key]}\n")
            else:
                updated_lines.append(line)
        else:
            updated_lines.append(line)
    
    with open(config_file, 'w') as f:
        f.writelines(updated_lines)

def print_header():
    """Print the launcher header"""
    clear_screen()
    print("╔════════════════════════════════════════════════════════╗")
    print("║        Liberty University Application Bot            ║")
    print("║           Interactive Launcher v1.0                   ║")
    print("╚════════════════════════════════════════════════════════╝")
    print()

def print_menu(config):
    """Print the main menu"""
    print_header()
    
    if config:
        print("📄 Current Configuration:")
        print(f"  1. Sheet Name:      {config.get('SHEET_NAME', 'apply_liberty')}")
        print(f"  2. Start Row:       {config.get('START_ROW', '2')}")
        print(f"  3. End Row:         {config.get('END_ROW', '100')}")
        print(f"  4. Stealth:         {config.get('STEALTH_ENABLED', 'true')}")
        print(f"  5. Humanization:    {config.get('HUMANIZATION_ENABLED', 'true')}")
        print(f"  6. Fast Mode:       {config.get('HUMANIZATION_FAST', 'false')}")
        print(f"  7. Typing Speed:    {config.get('TYPING_CPM', '400')} CPM")
        print(f"  8. Skip Programs:   {config.get('SKIP_PROGRAMS', 'None')[:40]}...")
        print(f"  9. Proxy Enabled:   {config.get('PROXY_ENABLED', 'true')}")
    else:
        print("⚠️  No configuration found. Please create config.txt first.")
    
    print()
    print("═" * 56)
    print()
    print("Options:")
    print("  [R] Run Bot with current settings")
    print("  [C] Configure settings")
    print("  [V] View full configuration")
    print("  [Q] Quit")
    print()

def configure_setting(config):
    """Configure a specific setting"""
    print_header()
    print("Configure Settings:")
    print("  1. Sheet Name")
    print("  2. Start Row")
    print("  3. End Row")
    print("  4. Stealth Enabled (true/false)")
    print("  5. Humanization Enabled (true/false)")
    print("  6. Fast Mode (true/false)")
    print("  7. Typing Speed (CPM)")
    print("  8. Skip Programs (comma-separated)")
    print("  9. Proxy Enabled (true/false)")
    print("  0. Back to main menu")
    print()
    
    choice = input("Select setting to change (0-9): ").strip()
    
    if choice == '0':
        return config
    elif choice == '1':
        value = input(f"Enter Sheet Name [{config.get('SHEET_NAME', 'apply_liberty')}]: ").strip()
        if value:
            config['SHEET_NAME'] = value
    elif choice == '2':
        value = input(f"Enter Start Row [{config.get('START_ROW', '2')}]: ").strip()
        if value:
            config['START_ROW'] = value
    elif choice == '3':
        value = input(f"Enter End Row [{config.get('END_ROW', '100')}]: ").strip()
        if value:
            config['END_ROW'] = value
    elif choice == '4':
        value = input(f"Stealth Enabled (true/false) [{config.get('STEALTH_ENABLED', 'true')}]: ").strip().lower()
        if value in ['true', 'false']:
            config['STEALTH_ENABLED'] = value
    elif choice == '5':
        value = input(f"Humanization Enabled (true/false) [{config.get('HUMANIZATION_ENABLED', 'true')}]: ").strip().lower()
        if value in ['true', 'false']:
            config['HUMANIZATION_ENABLED'] = value
    elif choice == '6':
        value = input(f"Fast Mode (true/false) [{config.get('HUMANIZATION_FAST', 'false')}]: ").strip().lower()
        if value in ['true', 'false']:
            config['HUMANIZATION_FAST'] = value
    elif choice == '7':
        value = input(f"Typing Speed CPM [{config.get('TYPING_CPM', '400')}]: ").strip()
        if value:
            config['TYPING_CPM'] = value
    elif choice == '8':
        value = input(f"Skip Programs (comma-separated) [{config.get('SKIP_PROGRAMS', '')}]: ").strip()
        if value:
            config['SKIP_PROGRAMS'] = value
    elif choice == '9':
        value = input(f"Proxy Enabled (true/false) [{config.get('PROXY_ENABLED', 'true')}]: ").strip().lower()
        if value in ['true', 'false']:
            config['PROXY_ENABLED'] = value
    else:
        print("Invalid choice!")
        input("Press Enter to continue...")
        return config
    
    write_config(config)
    print("\n✓ Configuration updated!")
    input("Press Enter to continue...")
    return config

def view_full_config():
    """Display the full config.txt file"""
    print_header()
    print("Full Configuration (config.txt):")
    print("═" * 56)
    if Path("config.txt").exists():
        with open("config.txt", 'r') as f:
            print(f.read())
    else:
        print("❌ config.txt not found!")
    print("═" * 56)
    input("\nPress Enter to continue...")

def run_bot(config):
    """Run the bot with current configuration"""
    print_header()
    print(f"🚀 Starting Liberty Bot...")
    print(f"   Processing rows {config.get('START_ROW', '2')} to {config.get('END_ROW', '100')}")
    print()
    
    # Check if bot script exists
    if not Path("apply_liberty_playwright_v2.py").exists():
        print("❌ Error: apply_liberty_playwright_v2.py not found!")
        input("Press Enter to continue...")
        return
    
    # Export environment variables
    for key, value in config.items():
        os.environ[key] = str(value)
    
    # Confirm
    confirm = input("Press Enter to start or 'q' to cancel: ").strip().lower()
    if confirm == 'q':
        return
    
    print()
    print("═" * 56)
    print()
    
    try:
        # Run the bot
        result = subprocess.run(['python3', 'apply_liberty_playwright_v2.py'])
        
        print()
        print("═" * 56)
        if result.returncode == 0:
            print("✓ Bot completed successfully!")
        else:
            print(f"❌ Bot exited with code {result.returncode}")
    except KeyboardInterrupt:
        print("\n\n⚠️  Bot interrupted by user")
    except Exception as e:
        print(f"\n❌ Error running bot: {e}")
    
    input("\nPress Enter to continue...")

def main():
    """Main launcher loop"""
    while True:
        config = read_config()
        
        if config is None:
            print_header()
            print("❌ Error: config.txt not found!")
            print("\nPlease create config.txt with your settings first.")
            print("You can copy from the template or use the example in README.md")
            input("\nPress Enter to exit...")
            sys.exit(1)
        
        print_menu(config)
        
        choice = input("Your choice: ").strip().upper()
        
        if choice == 'R':
            run_bot(config)
        elif choice == 'C':
            config = configure_setting(config)
        elif choice == 'V':
            view_full_config()
        elif choice == 'Q':
            print("\nGoodbye! 👋")
            sys.exit(0)
        else:
            print("\n❌ Invalid choice. Please try again.")
            input("Press Enter to continue...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋")
        sys.exit(0)
