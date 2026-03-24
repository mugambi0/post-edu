#!/usr/bin/env python3
"""
Modern Web Launcher for Liberty Bot
Beautiful browser interface with black theme for starting the bot
"""

import os
import sys
import subprocess
import json
import time
import threading
import logging
import re
from collections import defaultdict
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory
from datetime import datetime

import gspread
from oauth2client.service_account import ServiceAccountCredentials
try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Flask app setup
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Global state
bot_process = None
bot_running = False
bot_output = []
bot_scroll_position = 0

SHEET_ID_DEFAULT = "1nnyR-gNVr620PY77CV3eVIkEafLD9vwK1L4HufQJYdg"
SERVICE_ACCOUNT_FILE = "sele2025-94518f19ee42.json"

class BotManager:
    """Manages bot execution and monitoring"""
    
    def __init__(self):
        self.process = None
        self.running = False
        self.output = []
        self.start_time = None
    
    def run_bot_claim_only(self, start_row, end_row, race_preference=None, degree_filter=None, proxy_enabled=None):
        """Start the bot in claim-only mode (no application processing)"""
        global bot_process, bot_running, bot_output
        
        if self.running:
            return {"error": "Bot is already running"}
        
        try:
            # Update config.txt
            self.update_config(
                start_row,
                end_row,
                race_preference=race_preference,
                degree_filter=degree_filter,
                proxy_enabled=proxy_enabled,
            )
            
            # Start bot process in claim-only mode
            cmd = [sys.executable, '-u', 'apply_liberty_playwright_v2.py', 'claim-only']
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["PYTHONUNBUFFERED"] = "1"
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                universal_newlines=True,
                cwd=os.getcwd(),
                env=env
            )
            
            self.running = True
            bot_running = True
            bot_process = self.process
            self.start_time = datetime.now()
            self.output = []
            bot_output = []
            
            # Start thread to read output
            threading.Thread(target=self.read_output, daemon=True).start()
            threading.Thread(target=self.read_error, daemon=True).start()
            
            logger.info(f"Bot started in CLAIM-ONLY mode for rows {start_row}-{end_row}")
            return {"success": True, "message": "Bot started in CLAIM-ONLY mode"}
            
        except Exception as e:
            logger.error(f"Failed to start bot in claim-only mode: {e}")
            return {"error": str(e)}
        
    def run_bot(self, start_row, end_row, auto_retry=False, race_preference=None, degree_filter=None):
        """Start the bot with given parameters"""
        global bot_process, bot_running, bot_output
        
        if self.running:
            return {"error": "Bot is already running"}
        
        try:
            # Update config.txt
            self.update_config(start_row, end_row, auto_retry, race_preference=race_preference, degree_filter=degree_filter)
            
            # Start bot process
            cmd = [sys.executable, '-u', 'apply_liberty_playwright_v2.py']
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["PYTHONUNBUFFERED"] = "1"
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                universal_newlines=True,
                cwd=os.getcwd(),
                env=env
            )
            
            self.running = True
            bot_running = True
            bot_process = self.process
            self.start_time = datetime.now()
            self.output = []
            bot_output = []
            
            # Start thread to read output
            threading.Thread(target=self.read_output, daemon=True).start()
            threading.Thread(target=self.read_error, daemon=True).start()
            
            logger.info(f"Bot started for rows {start_row}-{end_row}")
            return {"success": True, "message": "Bot started successfully"}
            
        except Exception as e:
            logger.error(f"Failed to start bot: {e}")
            return {"error": str(e)}
    
    def update_config(self, start_row=None, end_row=None, auto_retry=None, claim_account_immediately=None, race_preference=None, degree_filter=None, proxy_enabled=None):
        """Update config.txt with new parameters"""
        config_path = Path("config.txt")
        
        if not config_path.exists():
            logger.warning("config.txt not found")
            return
        
        with open(config_path, 'r') as f:
            lines = f.readlines()
        
        updated_lines = []
        for line in lines:
            stripped = line.strip()
            
            if start_row is not None and stripped.startswith('START_ROW='):
                updated_lines.append(f"START_ROW={start_row}\n")
            elif end_row is not None and stripped.startswith('END_ROW='):
                updated_lines.append(f"END_ROW={end_row}\n")
            elif auto_retry is not None and stripped.startswith('AUTO_RETRY_MISSING_IDS='):
                updated_lines.append(f"AUTO_RETRY_MISSING_IDS={'true' if auto_retry else 'false'}\n")
            elif claim_account_immediately is not None and stripped.startswith('CLAIM_ACCOUNT_IMMEDIATELY='):
                updated_lines.append(f"CLAIM_ACCOUNT_IMMEDIATELY={'true' if claim_account_immediately else 'false'}\n")
            elif race_preference is not None and stripped.startswith('RACE_PREFERENCE='):
                updated_lines.append(f"RACE_PREFERENCE={race_preference}\n")
            elif degree_filter is not None and stripped.startswith('DEGREE_FILTER='):
                updated_lines.append(f"DEGREE_FILTER={degree_filter}\n")
            elif proxy_enabled is not None and stripped.startswith('PROXY_ENABLED='):
                updated_lines.append(f"PROXY_ENABLED={'true' if proxy_enabled else 'false'}\n")
            else:
                updated_lines.append(line)
        
        with open(config_path, 'w') as f:
            f.writelines(updated_lines)
        
        logger.info(
            "Config updated: rows %s-%s, auto_retry=%s, claim_immediately=%s, race=%s, degree_filter=%s, proxy_enabled=%s",
            start_row,
            end_row,
            auto_retry,
            claim_account_immediately,
            race_preference,
            degree_filter,
            proxy_enabled,
        )
    
    def _read_stream(self, stream, prefix=None):
        """Read a stream and append to shared output."""
        global bot_output
        
        while self.running and self.process and stream:
            line = stream.readline()
            if not line:
                break
            
            text = line.rstrip()
            if prefix:
                text = f"{prefix}{text}"
            
            self.output.append(text)
            bot_output.append(text)
            
            # Keep only last 1000 lines to save memory
            if len(self.output) > 1000:
                self.output = self.output[-1000:]
            if len(bot_output) > 1000:
                bot_output = bot_output[-1000:]

    def read_output(self):
        """Read bot stdout in real-time"""
        global bot_output
        
        try:
            self._read_stream(self.process.stdout)
        except Exception as e:
            logger.error(f"Error reading output: {e}")
        finally:
            if self.process:
                try:
                    self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            self.running = bool(self.process and self.process.poll() is None)
            bot_running = self.running

    def read_error(self):
        """Read bot stderr in real-time"""
        try:
            self._read_stream(self.process.stderr, prefix="STDERR: ")
        except Exception as e:
            logger.error(f"Error reading stderr: {e}")
    
    def stop_bot(self):
        """Stop the running bot"""
        if self.process and self.running:
            try:
                self.process.terminate()
                self.process.wait(timeout=5)
                self.running = False
                return {"success": True, "message": "Bot stopped"}
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.running = False
                return {"success": True, "message": "Bot force stopped"}
        return {"error": "Bot is not running"}
    
    def get_status(self):
        """Get current bot status"""
        if self.process:
            self.running = self.process.poll() is None
        return {
            "running": self.running,
            "output_lines": len(self.output),
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "elapsed_seconds": int((datetime.now() - self.start_time).total_seconds()) if self.start_time else 0
        }

# Global bot manager
bot_manager = BotManager()

def _read_config_dict():
    config = {}
    config_path = Path("config.txt")
    if not config_path.exists():
        return config
    with open(config_path, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config

def _update_config_key(key: str, value: str) -> None:
    config_path = Path("config.txt")
    lines = []
    if config_path.exists():
        with open(config_path, "r") as f:
            lines = f.readlines()

    updated = False
    updated_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(f"{key}="):
            updated_lines.append(f"{key}={value}\n")
            updated = True
        else:
            updated_lines.append(line)

    if not updated:
        updated_lines.append(f"{key}={value}\n")

    with open(config_path, "w") as f:
        f.writelines(updated_lines)

def _normalize_timezone(tz_value: str):
    if not tz_value:
        return None
    cleaned = tz_value.strip().replace("_", " ").lower()
    if cleaned in {"america chicago", "america/chicago", "us central", "central"}:
        return "America/Chicago"
    return tz_value.strip()

def _parse_timestamp(text: str, tz_value: str):
    match = re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", text or "")
    if not match:
        return None
    try:
        dt = datetime.strptime(match.group(0), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None
    tz_name = _normalize_timezone(tz_value)
    if tz_name and ZoneInfo:
        try:
            return dt.replace(tzinfo=ZoneInfo(tz_name))
        except Exception:
            return dt
    return dt

def _is_admitted(col_a: str, col_t: str):
    col_a = (col_a or "").lower()
    col_t = (col_t or "").lower()
    if "success" in col_t and "failed" not in col_t:
        return True
    if not col_a:
        return False
    if any(token in col_a for token in ["failed", "not found", "could not", "submitted"]):
        return False
    return True

def _parse_program(col_u: str):
    value = (col_u or "").strip()
    if not value:
        return ""
    if "Program:" in value:
        value = value.split("Program:", 1)[1].strip()
    for prefix in ("BA ", "AA "):
        if value.startswith(prefix):
            value = value[len(prefix):].strip()
    return value

def _has_liberty_id(col_a: str) -> bool:
    if not col_a:
        return False
    return re.search(r"\bL\d{8}\b", col_a) is not None

def _get_sheet_rows():
    config = _read_config_dict()
    sheet_id = config.get("SHEET_ID", SHEET_ID_DEFAULT)
    sheet_name = config.get("SHEET_NAME", "apply_liberty")
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name(SERVICE_ACCOUNT_FILE, scope)
    gc = gspread.authorize(creds)
    sheet = gc.open_by_key(sheet_id).worksheet(sheet_name)
    return sheet.get_all_values(), config

# Flask Routes
@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/test')
def test_page():
    """Simple JavaScript test page"""
    return send_from_directory('.', 'test_js.html')

@app.route('/api/config/current', methods=['GET'])
def get_current_config():
    """Get current configuration"""
    try:
        config = {}
        config_path = Path("config.txt")
        
        if config_path.exists():
            with open(config_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip()
        
        return jsonify({
            "success": True,
            "config": config,
            "start_row": int(config.get('START_ROW', 254)),
            "end_row": int(config.get('END_ROW', 301)),
            "auto_retry": config.get('AUTO_RETRY_MISSING_IDS', 'true').lower() == 'true',
            "claim_account_immediately": config.get('CLAIM_ACCOUNT_IMMEDIATELY', 'true').lower() == 'true',
            "proxy_enabled": config.get('PROXY_ENABLED', 'true').lower() == 'true',
            "race_preference": config.get('RACE_PREFERENCE', ''),
            "degree_filter": config.get('DEGREE_FILTER', 'Both')
        })
    except Exception as e:
        logger.error(f"Error reading config: {e}")
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/bot/start', methods=['POST'])
def start_bot():
    """Start the bot with parameters"""
    try:
        data = request.json
        start_row = int(data.get('start_row', 254))
        end_row = int(data.get('end_row', 301))
        auto_retry = data.get('auto_retry', True)
        claim_account_immediately = data.get('claim_account_immediately', True)
        proxy_enabled = data.get('proxy_enabled', True)
        race_preference = (data.get('race_preference') or '').strip()
        degree_filter = (data.get('degree_filter') or 'Both').strip()
        
        result = bot_manager.run_bot(start_row, end_row, auto_retry, race_preference, degree_filter)
        
        # Update config with claim setting if bot started successfully
        if result.get("success"):
            bot_manager.update_config(
                start_row,
                end_row,
                auto_retry,
                claim_account_immediately,
                race_preference=race_preference,
                degree_filter=degree_filter,
                proxy_enabled=proxy_enabled,
            )
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error starting bot: {e}")
        return jsonify({"error": str(e)})

@app.route('/api/bot/claim-only', methods=['POST'])
def claim_only():
    """Start bot in claim-only mode (claim accounts only, no application processing)"""
    try:
        data = request.json
        start_row = int(data.get('start_row', 254))
        end_row = int(data.get('end_row', 301))
        race_preference = (data.get('race_preference') or '').strip()
        degree_filter = (data.get('degree_filter') or 'Both').strip()
        proxy_enabled = data.get('proxy_enabled', True)
        
        result = bot_manager.run_bot_claim_only(start_row, end_row, race_preference, degree_filter, proxy_enabled)
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error starting claim-only mode: {e}")
        return jsonify({"error": str(e)})

@app.route('/api/bot/reset', methods=['POST'])
def reset_bot():
    """Reset bot status (useful when processes are killed externally)"""
    global bot_running, bot_process
    bot_running = False
    bot_process = None
    bot_manager.running = False
    bot_manager.process = None
    return jsonify({"success": True, "message": "Bot status reset"})

@app.route('/api/bot/stop', methods=['POST'])
def stop_bot():
    """Stop the running bot"""
    return jsonify(bot_manager.stop_bot())

@app.route('/api/bot/status', methods=['GET'])
def get_bot_status():
    """Get bot status - also checks if process is actually alive"""
    status = bot_manager.get_status()
    
    # Verify process is actually running
    if status.get("running") and bot_manager.process:
        if bot_manager.process.poll() is not None:
            # Process has ended
            bot_manager.running = False
            status["running"] = False
    
    return jsonify(status)

@app.route('/api/bot/logs', methods=['GET'])
def get_bot_logs():
    """Get bot output logs"""
    try:
        limit = request.args.get('limit', 100, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        total = len(bot_output)
        start = max(0, total - offset - limit)
        end = total - offset
        
        logs = bot_output[start:end]
        
        return jsonify({
            "success": True,
            "total": total,
            "logs": logs,
            "has_more": start > 0
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/bot/logs/since', methods=['GET'])
def get_bot_logs_since():
    """Get bot logs since a cursor index for live tailing"""
    try:
        cursor = request.args.get('cursor', 0, type=int)
        if cursor < 0:
            cursor = 0

        total = len(bot_output)
        logs = bot_output[cursor:total]

        return jsonify({
            "success": True,
            "total": total,
            "cursor": total,
            "logs": logs
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/bot/clear-logs', methods=['POST'])
def clear_logs():
    """Clear bot logs"""
    global bot_output
    bot_output = []
    return jsonify({"success": True, "message": "Logs cleared"})

@app.route('/api/missing-ids/get', methods=['GET'])
def get_missing_ids():
    """Get rows with missing Liberty IDs from sheet"""
    try:
        # Try to run fetch_liberty_id_not_found.py and parse output
        result = subprocess.run(
            [sys.executable, 'fetch_liberty_id_not_found.py'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # Parse the output to extract row numbers
        missing_rows = []
        for line in result.stdout.split('\n'):
            if 'Row' in line and ':' in line:
                try:
                    row_num = int(line.split('Row')[1].split(':')[0].strip())
                    missing_rows.append(row_num)
                except:
                    pass
        
        return jsonify({
            "success": True,
            "missing_rows": missing_rows,
            "count": len(missing_rows)
        })
    except Exception as e:
        logger.error(f"Error fetching missing IDs: {e}")
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/config/claim-toggle', methods=['POST'])
def toggle_claim_setting():
    """Toggle the claim account immediately setting"""
    try:
        data = request.json
        claim_enabled = data.get('claim_account_immediately', True)
        
        bot_manager.update_config(
            start_row=None,
            end_row=None,
            auto_retry=None,
            claim_account_immediately=claim_enabled
        )
        
        return jsonify({
            "success": True,
            "message": f"Claim account setting updated: {claim_enabled}",
            "claim_account_immediately": claim_enabled
        })
    except Exception as e:
        logger.error(f"Error toggling claim setting: {e}")
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/config/proxy-toggle', methods=['POST'])
def toggle_proxy_setting():
    """Toggle the proxy enabled setting"""
    try:
        data = request.json
        proxy_enabled = data.get('proxy_enabled', True)

        bot_manager.update_config(
            start_row=None,
            end_row=None,
            auto_retry=None,
            claim_account_immediately=None,
            proxy_enabled=proxy_enabled,
        )

        return jsonify({
            "success": True,
            "message": f"Proxy setting updated: {proxy_enabled}",
            "proxy_enabled": proxy_enabled
        })
    except Exception as e:
        logger.error(f"Error toggling proxy setting: {e}")
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})

@app.route('/api/analytics/summary', methods=['GET'])
def analytics_summary():
    """Build admissions analytics from the sheet (with log fallback if needed)."""
    try:
        start_row = request.args.get('start_row', type=int)
        end_row = request.args.get('end_row', type=int)
        rows, config = _get_sheet_rows()
        if not rows or len(rows) < 2:
            return jsonify({"success": True, "data": {}, "message": "No sheet data"})

        tz_value = config.get("TIMEZONE", "America/Chicago")
        program_stats = defaultdict(lambda: {"total": 0, "success": 0})
        hour_counts = defaultdict(int)
        total_rows = 0
        total_success = 0
        excluded_no_id = 0

        for sheet_row_num, row in enumerate(rows[1:], start=2):
            if start_row and sheet_row_num < start_row:
                continue
            if end_row and sheet_row_num > end_row:
                continue
            col_a = row[0] if len(row) > 0 else ""
            col_t = row[19] if len(row) > 19 else ""
            col_u = row[20] if len(row) > 20 else ""

            program = _parse_program(col_u)
            if not program:
                continue

            total_rows += 1
            has_luid = _has_liberty_id(col_a)
            if not has_luid:
                excluded_no_id += 1

            program_stats[program]["total"] += 1
            if has_luid:
                program_stats[program]["success"] += 1
                total_success += 1

                ts = _parse_timestamp(col_t or col_a, tz_value)
                if ts:
                    hour_counts[ts.hour] += 1

        if total_rows == 0:
            return jsonify({"success": True, "data": {}, "message": "No program data"})

        program_rows = []
        for program, stats in program_stats.items():
            total = stats["total"]
            success = stats["success"]
            rate = (success / total) if total else 0
            program_rows.append({
                "program": program,
                "total": total,
                "success": success,
                "rate": round(rate * 100, 2)
            })

        program_rows.sort(key=lambda x: (x["rate"], x["success"], x["total"]), reverse=True)
        top_programs = program_rows[:8]
        least_programs = list(reversed(program_rows[-8:]))

        least_program_names = [item["program"] for item in least_programs if item.get("program")]
        _update_config_key("LEAST_ADMISSIBLE_PROGRAMS", ", ".join(least_program_names))

        top_by_success = sorted(program_rows, key=lambda x: x["success"], reverse=True)
        pie_limit = 12
        pie_labels = [p["program"] for p in top_by_success[:pie_limit]]
        pie_values = [p["success"] for p in top_by_success[:pie_limit]]
        other_programs = max(len(top_by_success) - pie_limit, 0)

        hours = [str(h).zfill(2) for h in range(24)]
        hour_values = [hour_counts.get(h, 0) for h in range(24)]

        range_label = None
        if start_row and end_row:
            range_label = f"Row {start_row} - {end_row}"
        elif start_row:
            range_label = f"Row {start_row}+"
        elif end_row:
            range_label = f"Up to Row {end_row}"

        return jsonify({
            "success": True,
            "data": {
                "totals": {
                    "rows": total_rows,
                    "success": total_success,
                    "rate": round((total_success / total_rows) * 100, 2)
                },
                "top_programs": top_programs,
                "least_programs": least_programs,
                "pie": {
                    "labels": pie_labels,
                    "values": pie_values,
                    "other_programs": other_programs,
                    "total_programs": len(program_rows),
                    "top_limit": pie_limit
                },
                "hours": {"labels": hours, "values": hour_values},
                "excluded_no_id": excluded_no_id,
                "range_label": range_label
            }
        })
    except Exception as e:
        logger.error(f"Analytics error: {e}")
        return jsonify({"success": False, "error": str(e)})

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    templates_dir = Path('templates')
    templates_dir.mkdir(exist_ok=True)
    
    port = int(os.environ.get('LIBERTY_BOT_PORT', 5000))
    host = os.environ.get('LIBERTY_BOT_HOST', '127.0.0.1')
    
    logger.info("Starting Liberty Bot Web Launcher...")
    logger.info(f"Access the bot at: http://{host}:{port}")
    
    # Run Flask app
    app.run(
        host=host,
        port=port,
        debug=False,
        use_reloader=False,
        threaded=True
    )
