# 🚀 Liberty Bot - Easy Launchers

Two simple ways to run your Liberty Bot!

## Option 1: Simple Bash Launcher (Recommended for Quick Runs)

The bash launcher reads your `config.txt` and runs the bot instantly.

### Usage:
```bash
./launch.sh
```

**Features:**
- ✅ Reads all settings from `config.txt`
- ✅ Shows current configuration before running
- ✅ One-click execution
- ✅ Color-coded output
- ✅ Error checking

---

## Option 2: Interactive Python Launcher (Best for Configuration)

The Python launcher provides a menu-driven interface to configure and run the bot.

### Usage:
```bash
./launcher.py
```
or
```bash
python3 launcher.py
```

**Features:**
- ✅ Interactive menu system
- ✅ View and edit configuration
- ✅ Change settings without editing files
- ✅ Full configuration preview
- ✅ Run bot with custom settings
- ✅ User-friendly interface

### Menu Options:
- **[R]** - Run bot with current settings
- **[C]** - Configure settings (rows, typing speed, etc.)
- **[V]** - View full configuration file
- **[Q]** - Quit launcher

---

## Quick Start Guide

### First Time Setup:

1. **Edit your config.txt** with your desired settings:
   ```bash
   nano config.txt
   ```
   Set your `START_ROW` and `END_ROW` values.

2. **Run the launcher:**
   ```bash
   ./launch.sh
   ```

### For Custom Runs:

Want to run rows 254-301 from this conversation?

**Method 1: Edit config.txt**
```bash
# Edit config.txt and set:
START_ROW=254
END_ROW=301

# Then run:
./launch.sh
```

**Method 2: Use Interactive Launcher**
```bash
./launcher.py

# In the menu:
# Press 'C' to configure
# Select option 2 (Start Row) and enter: 254
# Select option 3 (End Row) and enter: 301
# Press 0 to go back
# Press 'R' to run
```

---

## Configuration Settings

All settings are stored in `config.txt`:

| Setting | Description | Default |
|---------|-------------|---------|
| `START_ROW` | First row to process | 2 |
| `END_ROW` | Last row to process | 100 |
| `SHEET_NAME` | Google Sheet name | apply_liberty |
| `STEALTH_ENABLED` | Enable stealth mode | true |
| `HUMANIZATION_ENABLED` | Human-like interactions | true |
| `HUMANIZATION_FAST` | Fast mode for testing | false |
| `TYPING_CPM` | Characters per minute | 400 |
| `SKIP_PROGRAMS` | Programs to skip | Military History, ... |

---

## Examples

### Run rows 254-301 (Quick)
```bash
# Edit config.txt:
START_ROW=254
END_ROW=301

# Run:
./launch.sh
```

### Retry ALL rows with missing Liberty IDs
```bash
# Using launch script:
./launch.sh retry-all

# Or direct:
./retry_all.sh

# Or using Python directly:
python3 apply_liberty_playwright_v2.py retry-all
```

### Retry missing Liberty IDs in configured range only
```bash
# Edit config.txt to set your range:
START_ROW=254
END_ROW=301

# Then run:
./launch.sh retry-range

# Or using Python directly:
python3 apply_liberty_playwright_v2.py retry-range
```

### Run with different typing speed
```bash
# Using interactive launcher:
./launcher.py
# Press 'C', select '7', enter '600'
# Press 'R' to run
```

### Run in fast mode for testing
```bash
# Edit config.txt:
HUMANIZATION_FAST=true

# Run:
./launch.sh
```

---

## Auto-Retry Feature

The bot can automatically retry rows with missing Liberty IDs after completing the main queue.

**Enable in config.txt:**
```bash
AUTO_RETRY_MISSING_IDS=true
```

When enabled:
- After processing START_ROW to END_ROW, the bot scans for missing IDs
- Automatically retries those rows with different programs
- Continues until all rows have Liberty IDs or max retries reached

**Rows are considered "missing Liberty ID" if column A contains:**
- Empty cell
- "Liberty ID not found"
- "🔄 Liberty Application In Progress"
- "❌ Liberty Application Failed"

---

## Manual Retry Modes

### Mode 1: Retry ALL Missing IDs (Entire Sheet)
Scans the entire Google Sheet and retries every row missing a Liberty ID:
```bash
./launch.sh retry-all
# or
./retry_all.sh
```

### Mode 2: Retry Missing IDs in Range
Only retries missing IDs within your configured START_ROW to END_ROW:
```bash
./launch.sh retry-range
```

### Mode 3: Normal Run with Auto-Retry
Processes configured range, then auto-retries any missing IDs in that range:
```bash
# Make sure AUTO_RETRY_MISSING_IDS=true in config.txt
./launch.sh
```

---

## Troubleshooting

### "Permission denied" error
```bash
chmod +x launch.sh launcher.py
```

### "config.txt not found"
Make sure you're in the Liberty-bot directory:
```bash
cd /home/mugambi/Liberty-bot
```

### Bot doesn't start
Check that Python dependencies are installed:
```bash
pip3 install playwright gspread oauth2client
playwright install chromium
```

---

## Tips

- 💡 The bash launcher (`launch.sh`) is faster for repeated runs
- 💡 The Python launcher (`launcher.py`) is better when experimenting with settings
- 💡 Always check `config.txt` values before running
- 💡 Press Ctrl+C to stop the bot at any time

---

Happy automating! 🎓
