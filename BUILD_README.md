# UptimeRobot Monitor v2.4.1 - Build Instructions

## Prerequisites

1. **Python 3.8+** with required packages:
   ```
   pip install -r requirements.txt
   ```

2. **PyInstaller** for creating executable:
   ```
   pip install pyinstaller
   ```

3. **NSIS** for creating installer:
   - Download from: https://nsis.sourceforge.io/
   - Install to default location (C:\Program Files (x86)\NSIS\)

## Build Process

### Option 1: Automated Build (Recommended)
```bash
python build_installer.py
```

This will:
1. Clean previous builds
2. Create executable with PyInstaller
3. Create installer with NSIS
4. Output: `UptimeRobotMonitor_v2.4.1_Setup.exe`

### Option 2: Manual Build
```bash
# Step 1: Create executable
pyinstaller --onefile --windowed --icon=icon.ico --name=UptimeRobotMonitor uptime_monitor.py

# Step 2: Create installer (requires NSIS)
"C:\Program Files (x86)\NSIS\makensis.exe" installer.nsi
```

## Required Files
- `uptime_monitor.py` - Main application
- `icon.ico` - Application icon
- `ISP-SITES.csv` - ISP data
- `ISP-EMAIL-SUPPORT.csv` - Email mappings
- `default-sound.mp3` - Alert sound
- `LICENSE.txt` - License agreement
- `installer.nsi` - NSIS installer script

## Output Files
- `dist/UptimeRobotMonitor.exe` - Standalone executable
- `UptimeRobotMonitor_v2.4.1_Setup.exe` - Windows installer

## Features
- ✅ Single installer file
- ✅ Icon included
- ✅ License agreement
- ✅ Desktop shortcut
- ✅ Start menu entry
- ✅ Uninstaller
- ✅ Add/Remove Programs integration