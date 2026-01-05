#!/usr/bin/env python3
"""
Build script for UptimeRobot Monitor
Creates executable and installer
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run command and return success status"""
    try:
        print(f"Running: {cmd}")
        result = subprocess.run(cmd, shell=True, cwd=cwd, check=True, 
                              capture_output=True, text=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error: {e}")
        print(f"Output: {e.stdout}")
        print(f"Error: {e.stderr}")
        return False

def clean_build():
    """Clean previous build artifacts"""
    print("Cleaning previous builds...")
    dirs_to_clean = ['build', 'dist', '__pycache__']
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)
            print(f"Removed {dir_name}")

def build_executable():
    """Build executable with PyInstaller"""
    print("Building executable...")
    
    # PyInstaller command
    cmd = [
        'pyinstaller',
        '--onefile',
        '--windowed',
        '--icon=icon.ico',
        '--name=UptimeRobotMonitor',
        '--add-data=icon.ico;.',
        '--add-data=ISP-SITES.csv;.',
        '--add-data=IT-Email-persites.csv;.',
        '--add-data=default-sound.mp3;.',
        '--distpath=dist',
        '--workpath=build',
        'uptime_monitor.py'
    ]
    
    return run_command(' '.join(cmd))

def create_installer():
    """Create NSIS installer"""
    print("Creating installer...")
    
    # Check if NSIS is available
    nsis_paths = [
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
        "makensis.exe"  # If in PATH
    ]
    
    nsis_exe = None
    for path in nsis_paths:
        if shutil.which(path) or os.path.exists(path):
            nsis_exe = path
            break
    
    if not nsis_exe:
        print("NSIS not found. Please install NSIS to create installer.")
        print("Download from: https://nsis.sourceforge.io/")
        return False
    
    # Run NSIS
    cmd = f'"{nsis_exe}" installer.nsi'
    return run_command(cmd)

def main():
    """Main build process"""
    print("=== UptimeRobot Monitor Build Script ===")
    print("Version: 2.4.1")
    print()
    
    # Check if required files exist
    required_files = ['uptime_monitor.py', 'icon.ico', 'ISP-SITES.csv', 'IT-Email-persites.csv']
    missing_files = [f for f in required_files if not os.path.exists(f)]
    
    if missing_files:
        print(f"Missing required files: {missing_files}")
        return False
    
    # Clean previous builds
    clean_build()
    
    # Build executable
    if not build_executable():
        print("Failed to build executable")
        return False
    
    print("Executable built successfully!")
    
    # Create installer if NSIS script exists
    if os.path.exists('installer.nsi'):
        if create_installer():
            print("Installer created successfully!")
        else:
            print("Failed to create installer")
    else:
        print("installer.nsi not found. Skipping installer creation.")
    
    print("\nBuild completed!")
    print(f"Executable: dist/UptimeRobotMonitor.exe")
    if os.path.exists('UptimeRobotMonitor_v2.4.1_Setup.exe'):
        print(f"Installer: UptimeRobotMonitor_v2.4.1_Setup.exe")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)