# Liberty University Application Bot

🤖 Automated bot for completing Liberty University online applications using Selenium, Kameleo, and Google Sheets integration.

## 🚀 Quick Start

### Prerequisites
1. **AdsPower Browser** - Download and install from [adspower.com](https://www.adspower.com/)
2. **Google Sheets Credentials** - Service account JSON file (`sele2025-94518f19ee42.json`)
3. **Proxy Access** - iProxy.pro with IP rotation enabled

📖 **Detailed Setup Guide**: See [ADSPOWER_SETUP.md](ADSPOWER_SETUP.md)

### Running the Bot

```bash
# Auto-select random profiles (recommended)
./run_liberty.sh "Bot - Liberty" 2 10

# Interactive mode
./run_liberty.sh

# Use specific profile
ADSPOWER_PROFILE_ID="j1xd7q8" ./run_liberty.sh "Bot - Liberty" 2 10

# Use same profile for all applications
ROTATE_PROFILES=0 ADSPOWER_PROFILE_ID="j1xd7q8" ./run_liberty.sh "Bot - Liberty" 2 10
```

**Parameters:**
- First: Sheet/worksheet name (e.g., "Bot - Liberty", "raw")
- Second: Start row number
- Third: End row number

**The script automatically:**
- ✅ Sets up virtual environment
- ✅ Installs dependencies (selenium, gspread, requests)
- ✅ Verifies credentials and AdsPower profile
- ✅ **Rotates IP before each application**
- ✅ **Records unique IP per application**
- ✅ Never uses machine IP (proxy only)

### 🔒 IP & Profile Management

**Critical Features:**
- 🎲 **Auto Profile Selection**: Randomly picks AdsPower profile for each application
- 🔄 **IP Rotation**: New IP for every application via iProxy.pro API
- ✅ **Verification**: Confirms proxy IP before proceeding
- 📝 **Tracking**: Records IP in Google Sheets Column V
- 🚫 **Safety**: Aborts if machine IP detected
- 🎯 **One IP = One Application**: No duplicates

**Profile Rotation:**
- Default: New random profile for each application
- Set `ROTATE_PROFILES=0` to use same profile for all
- No manual profile ID needed (auto-selects from AdsPower)

## 📋 What This Bot Does

This bot automates the entire Liberty University online application process from start to finish:

### **Stage 1: Program Selection**
- Selects "Online" education mode
- Chooses "Bachelor" degree level
- Filters by "Business" area
- Expands "Business Administration & Data Analysis" program
- Selects specific concentration (Human Resource Management, Entrepreneurship, Digital Marketing, etc.)

### **Stage 2: Previous Education**
- Selects "High School" diploma type
- **Smart High School Search:**
  - Types school name character-by-character (human-like behavior)
  - Monitors dropdown every 4-6 characters
  - Verifies city and state match before selecting
  - Uses mouse movement simulation to click school
  - Stops typing immediately when correct school found
- Fills graduation date (Month/Year)
- Auto-detects pre-filled Country/State/City fields
- Enters diploma name (First/Last)
- Answers 5 certification questions (GPA, college history, etc.)

### **Stage 3: Personal Information**
- Email address
- Phone number (10 digits, auto-formats)
- Cell phone verification (Yes/No)
- Legal name (First/Last)
- Name change status
- US resident status
- Complete address (Street, City, State, Zip)
- **State Combobox:** Converts abbreviations (CA→California) and selects exact match
- **Country Combobox:** Types and selects "United States"
- Gender selection (M/F)
- Date of birth (Month/Day/Year)
- **Race Combobox:** Opens dropdown, finds "White" option specifically, clicks with mouse events
- US Citizen status
- FAFSA interest
- SSN (9 digits, auto-formats to XXX-XX-XXXX)
- Military service status
- Exam credits status

### **Stage 4: Final Submission**
- **"How did you hear about us?"** dropdown → Selects "Referral" (handles invisible options with JS)
- Institutional agreement checkbox
- TCPA agreement radio (Yes)
- **Submit Application button** → Uses multiple click strategies (regular, JS, force-enable)

## 🎯 Key Features

### Human-Like Behavior
- Character-by-character typing with random delays (0.12-0.22s)
- Mouse movement simulation using ActionChains
- Incremental dropdown monitoring (checks after 4, 6, 8... characters)
- Stops typing when target found (realistic search behavior)

### Robust Selection Logic
- **Combobox Fields:** Opens dropdown, finds exact text match, clicks option
- **State Field:** Converts "CA" → "California", prevents "American Samoa" selection
- **Race Field:** Finds all 12 options, clicks "White" specifically (not first item)
- **Multiple Fallback Strategies:** ActionChains → Regular Click → JS Click → Keyboard

### Integration & Automation
- **Kameleo:** Browser fingerprinting + SOCKS5 proxy rotation
- **Google Sheets:** Reads student data from "Bot - Liberty" worksheet
- **Auto-retry:** 3 attempts for browser/profile creation
- **Status Updates:** Updates Google Sheet with success/failure

## 🔧 Version History

### v1.0.0 - Initial Release
- ✅ All 4 stages fully automated
- ✅ High school search with city/state verification
- ✅ Race combobox: finds and clicks "White" option specifically
- ✅ State combobox: converts abbreviations to full names and selects exact match
- ✅ Stage 4 submission with invisible option handling
- ✅ Multiple fallback strategies for all interactive elements
- ✅ Kameleo integration with Chrome fingerprinting and SOCKS5 proxy
- ✅ Google Sheets integration for data input/output

## Installation

```bash
# Create virtual environment
python -m venv venv_liberty

# Activate virtual environment
.\venv_liberty\Scripts\activate  # Windows
source venv_liberty/bin/activate  # Linux/Mac

# Install dependencies
pip install selenium gspread oauth2client kameleo-local-api-client
```

## Usage

```bash
# Run single row
python apply_liberty.py --auto-start --sheet-id YOUR_SHEET_ID --rows 78-78

# Run batch
python apply_liberty.py --auto-start --sheet-id YOUR_SHEET_ID --rows 78-85
```

## Configuration

- Google Sheets service account: `sele-470712-d06641883f22.json`
- Worksheet: "Bot - Liberty"
- Kameleo Local API: localhost:5050
- Proxy: SOCKS5 (configured in Kameleo)

## Requirements

- Python 3.8+
- Kameleo Local API running
- Valid Google Sheets service account credentials
