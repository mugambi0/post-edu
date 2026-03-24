# 🚀 Liberty Bot Web Launcher - Quick Start Guide

## What's New?

Your Liberty Bot now has a **modern, sleek web interface** for easy control and monitoring!

## 🎯 Getting Started (5 minutes)

### Step 1: Run the Launcher

#### On Windows:
Double-click **`launch_bot.bat`** 

Or open Command Prompt and type:
```
launch_bot.bat
```

#### On Mac/Linux:
Open Terminal and type:
```bash
bash launch_bot.sh
```

Or:
```bash
python3 launch_bot.py
```

### Step 2: Wait for Browser to Open
The web interface will automatically open in your default browser at:
```
http://localhost:5000
```

If it doesn't open, manually visit the URL above.

### Step 3: Configure and Run

1. **Set Row Range**
   - Start Row: Enter first row to process
   - End Row: Enter last row to process

2. **Enable Auto-Retry** (Optional)
   - Check the box to automatically retry rows without Liberty IDs

3. **Click "Start Bot"**
   - The bot will begin processing
   - Watch live logs in the Logs tab

## 📊 Interface Tour

### Dashboard
- **Quick Start** - Configure and launch
- **Bot Statistics** - Real-time metrics
- Status indicator

### Settings
- View all bot configuration
- Sheet name, profile ID, humanization settings, etc.

### Logs
- Real-time bot output
- Color-coded messages
- Auto-scroll to latest

### Missing IDs
- Find rows without Liberty IDs
- One-click retry
- Batch operations

## ⚡ Key Features

✅ **Modern Dark Theme** - Easy on the eyes  
✅ **Real-time Monitoring** - See bot activity live  
✅ **Auto-Retry** - Automatically retry failed rows  
✅ **Zero Setup** - Automatic dependency installation  
✅ **Beautiful Stats** - Track bot progress  
✅ **Easy Control** - Start/Stop with one click  

## 🎨 Interface Highlights

- **Professional Design** - Modern gradient colors
- **Responsive Layout** - Works on desktop and tablet
- **Intuitive Navigation** - Clear tab-based interface
- **Status Badges** - Know what's happening at a glance
- **Live Logs** - Follow bot activity in real-time
- **Smart Alerts** - Success, error, and info messages

## ⚙️ Common Tasks

### Retry Specific Rows

**Method 1: Manual Range**
1. Go to Dashboard
2. Enter Start Row and End Row
3. Click "Start Bot"

**Method 2: Find Missing IDs**
1. Go to Missing IDs tab
2. Click "Fetch Missing IDs"
3. Click "Retry All Missing Rows"

### Monitor Progress
1. Go to Logs tab
2. Watch real-time output
3. Look for ✅, ❌, ⚠️ symbols

### Check Configuration
1. Go to Settings tab
2. View all current settings
3. Click "Reload Configuration" if needed

## 🔍 Understanding the Logs

### Color Coding
- **🔵 Blue** - Information messages
- **🟢 Green** - Success (✅)
- **🟠 Orange** - Warnings (⚠️)
- **🔴 Red** - Errors (❌)

### Common Messages
```
✅ Row 288 already has Liberty ID - SKIPPING
⚠️ Row 289 needs retry - RETRYING
❌ Stage 1 failed: No area filters found
```

## 🆘 Troubleshooting

### Port Already in Use
The launcher automatically finds an available port. If you see:
```
ERROR: Port 5000 in use
```

Try starting on a different port:
```bash
LIBERTY_BOT_PORT=8080 python3 launch_web.py
```

### Python Not Found
Install Python 3.8+:
- **Windows**: https://www.python.org/downloads/
- **Mac**: `brew install python3`
- **Linux**: `sudo apt-get install python3`

### Flask Missing
```bash
pip install flask
```

### Can't Find Missing IDs
1. Make sure bot has run at least once
2. Check config.txt has correct API credentials
3. Try clicking "Fetch Missing IDs" again

## 💡 Tips & Tricks

1. **Keep Terminal Open** - The web interface needs the terminal to be running
2. **Monitor Logs** - Always check logs if something seems wrong
3. **Auto-Retry Enabled** - The bot will automatically retry missing rows
4. **Click Row Numbers** - In Missing IDs tab, click a row to set that range
5. **Reload Config** - Use Settings tab to reload config.txt changes

## 📁 Files Explained

```
launch_bot.py       - Python launcher (use this)
launch_bot.sh       - Bash script for Mac/Linux
launch_bot.bat      - Batch script for Windows
web_launcher.py     - Flask web server
templates/          - Web interface files
  └─ index.html     - Main web page
config.txt          - Bot configuration
requirements.txt    - Python dependencies
```

## 🎓 Advanced Usage

### Command Line Alternatives
If you prefer not to use the web interface:

```bash
# Run the bot manually
python3 apply_liberty_playwright_v2.py

# Retry all missing IDs
python3 apply_liberty_playwright_v2.py retry-all

# Retry missing IDs in range
python3 apply_liberty_playwright_v2.py retry-range
```

### Custom Port
```bash
LIBERTY_BOT_PORT=9000 python3 launch_web.py
```

### View Logs File
```bash
tail -f bot_output.txt
```

## 📞 Quick Fixes

**Problem**: Bot won't start
- ✅ Check internet connection
- ✅ Verify config.txt has API keys
- ✅ Check AdsPower is running
- ✅ Review logs tab for errors

**Problem**: Missing Liberty IDs
- ✅ Use Missing IDs tab to find them
- ✅ Enable auto-retry checkbox
- ✅ Try manual retry from Missing IDs

**Problem**: Logs not updating
- ✅ Refresh browser (F5)
- ✅ Check server is still running
- ✅ Look at terminal for errors

**Problem**: Browser won't open
- ✅ Visit http://localhost:5000 manually
- ✅ Try different browser
- ✅ Check logs for port conflicts

## 🚀 Ready to Go!

Your Liberty Bot is now ready with a beautiful web interface. 

**Just run the launcher and you're good to go!**

For questions or issues, check the full `WEB_LAUNCHER_README.md` documentation.

---

**Happy automating! 🎉**
