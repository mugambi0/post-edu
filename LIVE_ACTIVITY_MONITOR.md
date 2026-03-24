# Live Activity Monitor - User Guide

## Overview

The **Live Activity Monitor** is a new real-time dashboard feature that shows what your Liberty Bot is doing while it's running applications. Instead of switching between tabs to see logs, everything you need is visible on the main Dashboard.

## Features

### What You Can See

The Live Activity Monitor displays five key metrics updated in real-time:

1. **📍 Current Row** - Which row number is being processed
2. **👤 Student Name** - The student's name from the current application
3. **🎯 Current Stage** - Which stage of the Liberty application process (e.g., "Stage 2/7: Personal Information")
4. **📊 Progress** - Visual progress bar showing completion percentage (0-100%)
5. **⏱️ Processing Time** - How long the current row has been processing

### How It Works

- **Automatic Parsing**: The Monitor automatically extracts activity data from the bot's logs
- **Real-Time Updates**: Refreshes every 2 seconds while the bot is running
- **Dashboard Location**: Located on the main Dashboard tab (no need to switch tabs)
- **Idle Display**: Shows "Waiting for bot to start..." when the bot is not running

## User Experience

### Starting a Bot Run

1. Go to the **Dashboard** tab
2. Set your row range and options in the "Quick Start" card
3. Click **Start Bot**
4. Watch the "Live Activity" card automatically populate with real-time data

### During Bot Execution

The Live Activity Monitor updates continuously as the bot processes rows:

```
Live Activity
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📍 Current Row                           Row 71
👤 Student Name                  Carl Georges
🎯 Current Stage        Stage 3/7: Education
📊 Progress            ██████░░ 43%
⏱️ Processing Time              2m 34s
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Understanding the Progress Bar

The progress bar shows what stage (1-7) the bot is in:
- **0-14%**: Stage 1 (Program Selection)
- **15-28%**: Stage 2 (Personal Information)
- **29-42%**: Stage 3 (Education)
- **43-57%**: Stage 4 (Work Experience / Military)
- **58-71%**: Stage 5 (References)
- **72-85%**: Stage 6 (Review & Submit)
- **86-100%**: Stage 7 (Completion)

### Processing Time

The **⏱️ Processing Time** shows elapsed time for the current row in the format:
- `45s` - 45 seconds
- `2m 30s` - 2 minutes and 30 seconds
- `1h 5m` - 1 hour and 5 minutes

## Technical Details

### Data Extraction

The Monitor parses bot logs looking for these patterns:

```
PROCESSING ROW 71              → Current Row: 71
Name: Carl Georges             → Student Name: Carl Georges
STAGE 3: EDUCATION             → Current Stage: Stage 3
ELAPSED: 2m 34s                → Processing Time: 2m 34s
```

### Update Frequency

- **Polling Interval**: Every 2 seconds
- **Log Fetch Limit**: Last 200 log lines analyzed
- **CPU Impact**: Minimal (lightweight text parsing)

### Graceful Degradation

If the bot output format changes or logs are unavailable:
- Monitor displays "—" (dash) for missing data
- Page continues to function normally
- Dashboard remains responsive

## Integration with Other Features

### Dashboard Statistics

The Live Activity Monitor works alongside:
- **Status**: Overall running/idle status (top right of page)
- **Bot Statistics**: Elapsed time, log line count
- **Quick Start**: Row configuration and bot control

### Logs Tab

You can still access the full raw logs by switching to the **Logs** tab for:
- Detailed error messages
- API responses
- Verbose debugging information

## Troubleshooting

### Monitor Shows "—" for All Fields

**Cause**: Bot hasn't started logging yet or logs format is unexpected

**Solution**: 
- Wait 10-15 seconds for bot to fully initialize
- Check the Logs tab to see if bot is actually running
- Verify config is set correctly in the Settings tab

### Progress Bar Stuck at 0%

**Cause**: Bot may be on Stage 1 or just starting

**Solution**:
- Wait a few moments for bot to proceed to next stage
- Check Logs tab for detailed status
- Monitor updates every 2 seconds - wait for next refresh

### Activity Shows Wrong Student Name

**Cause**: Previous log entries still cached

**Solution**:
- This usually corrects itself as bot progresses to new row
- Clear Logs and restart bot if issue persists
- Logs are fetched fresh every 2 seconds

## Performance Considerations

- **Browser Memory**: Light (polling-based, not WebSocket)
- **Network**: ~1KB per update (2-second intervals)
- **Responsiveness**: No lag on modern computers
- **Mobile Friendly**: Responsive design adapts to smaller screens

## Feature Evolution

Future enhancements planned:
- Stage-specific progress substeps (e.g., "Stage 2/7: Education - Step 3/5")
- Historical statistics (rows completed, errors, time per stage)
- Export activity logs as CSV
- Application status badges (Success/Retry/Error)

## Questions & Support

For issues or feature requests related to the Live Activity Monitor:
1. Check the **Logs** tab for detailed diagnostic information
2. Review bot output in `bot_output.txt`
3. Verify configuration in the **Settings** tab

---

**Version**: 1.0  
**Last Updated**: February 2026  
**Status**: Production Ready ✓
