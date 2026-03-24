# 🚀 Liberty Bot Web Launcher

A modern, sleek browser-based interface for managing and controlling the Liberty Bot application automation system.

## ✨ Features

- **Beautiful Modern Dashboard** - Dark theme with intuitive controls
- **Real-time Monitoring** - Live bot output and status tracking
- **Easy Configuration** - Simple input fields for row ranges
- **Auto-Retry** - Automatic retry of rows with missing Liberty IDs
- **Logs Viewer** - Real-time bot output logs
- **Missing IDs Finder** - Identify and retry problematic rows
- **Zero Configuration** - Automatic setup of Python environment and dependencies

## 🎯 System Requirements

- **Python 3.8+**
- **Modern Web Browser** (Chrome, Firefox, Safari, Edge)
- All required Python packages (automatically installed)

## 🚀 Quick Start

### Option 1: Windows
Double-click `launch_bot.bat` to start the web interface

Or run from Command Prompt:
```cmd
launch_bot.bat
```

### Option 2: Linux/Mac
Make the script executable and run:
```bash
chmod +x launch_bot.sh
./launch_bot.sh
```

Or run the Python launcher directly:
```bash
python3 launch_bot.py
```

### Option 3: Manual Python
```bash
python3 launch_web.py
```

## 📖 How to Use

### 1. Start the Launcher
Run one of the launcher scripts above. The browser will automatically open at:
```
http://localhost:5000
```

### 2. Dashboard Tab
The main control center for the bot:

- **Start Row Number** - First row to process (default: 254)
- **End Row Number** - Last row to process (default: 301)
- **Enable Auto-Retry** - Automatically retry rows without Liberty IDs
- **Start Bot Button** - Begin processing
- **Statistics** - Real-time stats (Status, Elapsed Time, Log Lines)

### 3. Settings Tab
View current bot configuration:
- Sheet Name
- AdsPower Profile ID
- Humanization Settings
- Typing Speed (CPM)

### 4. Logs Tab
Monitor live bot output in real-time:
- Color-coded log messages
- Error, Success, Warning indicators
- Clear logs button

### 5. Missing IDs Tab
Find and manage rows without Liberty IDs:
- Click "Fetch Missing IDs" to scan
- View all problematic rows
- Click individual row numbers to set range
- "Retry All Missing Rows" button for batch retry

## ⚙️ Configuration

The bot reads settings from `config.txt`. You can modify these values directly in the config file:

```ini
# Row Range Settings
START_ROW=254
END_ROW=301

# Auto-retry Settings
AUTO_RETRY_MISSING_IDS=true

# Other Configuration
SHEET_NAME=apply_liberty
ADSPOWER_PROFILE_ID=k19e79ux
HUMANIZATION_ENABLED=true
TYPING_CPM=400
```

## 📊 Interface Overview

### Sidebar Navigation
- **Dashboard** - Main control center
- **Settings** - View configuration
- **Logs** - Monitor output
- **Missing IDs** - Find problem rows
- **Status Indicator** - Current bot state

### Color Scheme
- **Primary (Indigo)** - Controls and highlights
- **Success (Green)** - Successful operations
- **Warning (Orange)** - Cautionary messages
- **Error (Red)** - Failed operations
- **Dark Background** - Easy on the eyes

## 🔧 Technical Details

### Architecture
- **Backend** - Flask (Python)
- **Frontend** - HTML5, CSS3, Vanilla JavaScript
- **Communication** - REST API (JSON)

### API Endpoints
```
GET  /api/config/current        - Get current configuration
POST /api/bot/start             - Start the bot
POST /api/bot/stop              - Stop the bot
GET  /api/bot/status            - Get bot status
GET  /api/bot/logs              - Get bot output logs
POST /api/bot/clear-logs        - Clear all logs
GET  /api/missing-ids/get       - Fetch rows with missing IDs
```

### Files
- `launch_bot.py` - Python launcher wrapper
- `launch_bot.sh` - Linux/Mac launcher script
- `launch_bot.bat` - Windows launcher script
- `web_launcher.py` - Flask server application
- `templates/index.html` - Web interface

## 🐛 Troubleshooting

### "Port already in use"
The launcher automatically finds an available port. If you need to specify a port:
```bash
export LIBERTY_BOT_PORT=8080  # Linux/Mac
python3 launch_web.py
```

Or on Windows:
```cmd
set LIBERTY_BOT_PORT=8080
python launch_web.py
```

### "Flask not found"
Install dependencies manually:
```bash
pip install -r requirements.txt
```

### Browser doesn't open automatically
Manually visit: `http://localhost:5000`

### Bot taking too long
- Check the Logs tab for errors
- Verify internet connection and proxy settings
- Check if AdsPower is running
- Review config.txt for correct API keys

### Missing Liberty IDs not being found
1. Go to the Missing IDs tab
2. Click "Fetch Missing IDs"
3. Review the list of problematic rows
4. Click "Retry All Missing Rows" to start retry

## 📝 Keyboard Shortcuts
- `Ctrl+C` in terminal - Stop the web server
- `Ctrl+R` in browser - Refresh the interface
- `F12` in browser - Developer tools for debugging

## 🎨 Customization

### Changing Port
Edit `launch_web.py` and change:
```python
self.port = 5000  # Change to desired port
```

### Changing Theme Colors
Edit `templates/index.html` CSS variables:
```css
:root {
    --primary: #6366f1;        /* Main color */
    --bg-dark: #0f172a;        /* Background */
    --text-primary: #f1f5f9;   /* Text color */
    /* ... more colors */
}
```

## 📊 Status Messages

### Bot Status Indicators
- **🟢 Running** - Bot is currently processing
- **⚫ Stopped** - Bot is idle
- **⏳ Loading** - Starting up

### Log Level Colors
- **🔵 Info** - General information
- **🟢 Success** - Successful operations
- **🟠 Warning** - Warnings
- **🔴 Error** - Errors

## 🔐 Security Notes

- The web interface only runs on localhost (127.0.0.1)
- No authentication required (for local use only)
- Logs are kept in memory and cleared on server restart
- Do not expose this interface to the internet

## 📞 Support

If you encounter issues:

1. Check the Logs tab for error messages
2. Verify Python version: `python --version`
3. Check dependencies: `pip list`
4. Review config.txt settings
5. Try running the bot manually to see detailed errors

## 📄 License

Part of Liberty Bot Project

---

**Enjoy your modern Liberty Bot experience! 🚀**
