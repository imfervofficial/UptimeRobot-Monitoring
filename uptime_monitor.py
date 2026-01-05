import customtkinter as ctk
from tkinter import ttk, messagebox
import tkinter as tk
import requests
import threading
import time
from datetime import datetime
import json
import webbrowser
import urllib.parse
import csv
import os
import sys
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

class UptimeMonitor:
    def __init__(self):
        self.api_key = "ur715476-32247b7e5d0af63a4bbc9f13"
        self.base_url = "https://api.uptimerobot.com/v2"
        self.stat_images = {}  # Store image references
        self.custom_sound_path = None  # Custom alert sound
        self.startup_check_done = False  # Track startup notification
        self.auto_refresh_enabled = True  # Auto refresh state
        self.refresh_interval = 30  # Default 30 seconds
        
        # Set CustomTkinter theme and color
        ctk.set_appearance_mode("dark")  # "dark" or "light"
        ctk.set_default_color_theme("blue")  # "blue", "green", "dark-blue"
        
        # Show loading screen first
        self.show_loading_screen()
        
        self.root = ctk.CTk()
        self.root.title("UptimeRobot Monitor")
        self.root.geometry("1100x650")
        self.root.withdraw()  # Hide main window initially
        
        # Set window icon - use icon.ico only
        try:
            self.root.iconbitmap('icon.ico')
        except:
            pass  # Ignore if icon file not found
        
        self.monitors = []
        self.filtered_monitors = []
        self.running = False
        self.dark_mode = True
        self.previous_down_monitors = set()  # Track previously down monitors
        
        self.isp_data = self.load_isp_data()
        self.isp_emails = self.load_isp_emails()
        self.it_emails = self.load_it_emails()  # Load IT emails per site
        
        self.custom_sound_path = self.load_sound_settings()  # Load saved sound
        self.setup_styles()
        self.create_menu()
        self.create_layout()
        self.start_monitoring()
    
    def create_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        settings_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Settings", menu=settings_menu)
        settings_menu.add_command(label="🌙 Toggle Theme", command=self.toggle_theme)
        settings_menu.add_command(label="🔊 Custom Alert Sound", command=self.select_custom_sound)
        settings_menu.add_separator()
        settings_menu.add_command(label="🔄 Check for Updates", command=self.check_for_updates)
        settings_menu.add_command(label="Exit", command=self.on_closing)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="ℹ️ About", command=self.show_app_info)
    
    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.setup_styles()
        # Force immediate update without destroying widgets
        if self.monitors:
            self.update_display()
    
    def check_for_updates(self):
        """Check for updates from GitHub releases"""
        def check_async():
            try:
                import json
                import urllib.request
                import tempfile
                import zipfile
                import shutil
                
                # GitHub API URL for latest release
                api_url = "https://api.github.com/repos/imfervofficial/UptimeRobot-Monitoring/releases/latest"
                
                with urllib.request.urlopen(api_url) as response:
                    data = json.loads(response.read().decode())
                
                latest_version = data['tag_name'].replace('v', '')
                current_version = "2.4.1"  # Current app version
                
                if latest_version != current_version:
                    # Show update dialog
                    self.root.after(0, lambda: self.show_update_dialog(data, latest_version))
                else:
                    self.root.after(0, lambda: messagebox.showinfo("Updates", "You have the latest version!"))
                    
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Update Error", f"Failed to check for updates: {str(e)}"))
        
        threading.Thread(target=check_async, daemon=True).start()
    
    def show_update_dialog(self, release_data, latest_version):
        """Show update confirmation dialog"""
        result = messagebox.askyesno(
            "Update Available",
            f"New version {latest_version} is available!\n\nCurrent: 2.4.1\nLatest: {latest_version}\n\nDo you want to download and install it?"
        )
        
        if result:
            self.download_and_install_update(release_data)
    
    def download_and_install_update(self, release_data):
        """Download and install the update"""
        def update_async():
            try:
                import urllib.request
                import tempfile
                import zipfile
                import shutil
                import subprocess
                
                # Find the installer asset
                installer_url = None
                for asset in release_data['assets']:
                    if asset['name'].endswith('.exe') and 'setup' in asset['name'].lower():
                        installer_url = asset['browser_download_url']
                        break
                
                if not installer_url:
                    self.root.after(0, lambda: messagebox.showerror("Update Error", "No installer found in release"))
                    return
                
                # Download installer
                temp_dir = tempfile.mkdtemp()
                installer_path = os.path.join(temp_dir, "UptimeMonitor_Setup.exe")
                
                self.root.after(0, lambda: messagebox.showinfo("Downloading", "Downloading update... Please wait."))
                
                urllib.request.urlretrieve(installer_url, installer_path)
                
                # Run installer and close current app
                self.root.after(0, lambda: messagebox.showinfo("Installing", "Starting installer. Current app will close."))
                
                subprocess.Popen([installer_path])
                self.root.after(1000, self.root.quit)
                
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Update Error", f"Failed to update: {str(e)}"))
        
        threading.Thread(target=update_async, daemon=True).start()
    
    def show_app_info(self):
        sound_info = "Default System Sound" if not self.custom_sound_path else f"Custom: {os.path.basename(self.custom_sound_path)}"
        messagebox.showinfo("About", f"UptimeRobot Monitoring\nVersion 2.4.1\n\nAlert Sound: {sound_info}\n\n© 2025")
    
    def refresh_ui(self):
        # Save current state before destroying widgets
        current_search = ''
        current_sort = 'Down First'
        
        if hasattr(self, 'search_entry') and self.search_entry.winfo_exists():
            current_search = self.search_entry.get()
        if hasattr(self, 'sort_var'):
            current_sort = self.sort_var.get()
        
        # Destroy all widgets except menu
        for widget in self.root.winfo_children():
            if not isinstance(widget, tk.Menu):
                widget.destroy()
        
        # Recreate UI
        self.create_menu()
        self.create_layout()
        
        # Restore state after widgets are created
        if hasattr(self, 'search_entry'):
            self.search_entry.delete(0, tk.END)
            if current_search and current_search != 'Search by name or url':
                self.search_entry.insert(0, current_search)
                self.search_entry.config(fg='black')
            else:
                self.search_entry.insert(0, 'Search by name or url')
                self.search_entry.config(fg='gray')
        
        if hasattr(self, 'sort_var') and current_sort:
            # Find the index of the current sort option
            sort_options = ["Down First", "Up First", "Paused First", "A->Z", "Newest First"]
            try:
                index = sort_options.index(current_sort)
                # Get the combobox widget and set its selection
                for widget in self.root.winfo_children():
                    if self._find_combobox(widget):
                        combobox = self._find_combobox(widget)
                        combobox.current(index)
                        break
            except (ValueError, AttributeError):
                pass
        
        # Redisplay monitors if they exist
        if self.monitors:
            self.update_display()
    
    def _find_combobox(self, widget):
        """Recursively find the combobox widget"""
        if isinstance(widget, ttk.Combobox):
            return widget
        for child in widget.winfo_children():
            result = self._find_combobox(child)
            if result:
                return result
        return None
    
    def setup_styles(self):
        if self.dark_mode:
            ctk.set_appearance_mode("dark")
            self.colors = {
                'bg': '#0d1117', 'card': '#161b22', 'accent': '#238636',
                'up_green': '#4ade80', 'down_red': '#da3633', 'paused_gray': '#656d76',
                'text': '#f0f6fc', 'text_light': '#7d8590', 'border': '#30363d',
                'hover': '#21262d', 'success': '#2ea043', 'warning': '#fb8500'
            }
        else:
            ctk.set_appearance_mode("light")
            self.colors = {
                'bg': '#ffffff', 'card': '#f6f8fa', 'accent': '#0969da',
                'up_green': '#22c55e', 'down_red': '#cf222e', 'paused_gray': '#656d76',
                'text': '#24292f', 'text_light': '#656d76', 'border': '#d0d7de',
                'hover': '#f3f4f6', 'success': '#1a7f37', 'warning': '#9a6700'
            }
    
    def create_layout(self):
        # Header
        header = ctk.CTkFrame(self.root, height=60, corner_radius=0)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        title_frame = ctk.CTkFrame(header, corner_radius=0, fg_color="transparent")
        title_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        ctk.CTkLabel(title_frame, text="UptimeRobot Monitoring - V2.4.1", 
                     font=ctk.CTkFont(size=16, weight="bold")).pack(side=tk.LEFT)
        
        self.status_label = ctk.CTkLabel(title_frame, text="🔄 Connecting...", 
                                         font=ctk.CTkFont(size=12))
        self.status_label.pack(side=tk.LEFT, padx=(20, 0))
        
        refresh_btn = ctk.CTkButton(title_frame, text="🔄", command=self.show_refresh_menu,
                                    width=40, height=30, font=ctk.CTkFont(size=12, weight="bold"))
        refresh_btn.pack(side=tk.RIGHT)
        
        # Main content
        content = ctk.CTkFrame(self.root, corner_radius=10)
        content.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # Split layout
        main_split = ctk.CTkFrame(content, fg_color="transparent")
        main_split.pack(fill=tk.BOTH, expand=True)
        
        # Monitors list with rounded corners - wider
        monitors_container = ctk.CTkFrame(main_split, corner_radius=10)
        monitors_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        monitors_header = ctk.CTkFrame(monitors_container, height=35, corner_radius=0)
        monitors_header.pack(fill=tk.X)
        monitors_header.pack_propagate(False)
        
        ctk.CTkLabel(monitors_header, text="📋 Monitors", 
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side=tk.LEFT, padx=10, pady=6)
        
        # Right side filters
        filter_frame = ctk.CTkFrame(monitors_header, fg_color="transparent")
        filter_frame.pack(side=tk.RIGHT, padx=10, pady=3)
        
        # Search input
        self.search_var = tk.StringVar()
        self.search_entry = ctk.CTkEntry(filter_frame, placeholder_text="Search by name or url",
                                         font=ctk.CTkFont(size=12), width=200)
        self.search_entry.pack(side=tk.RIGHT, padx=(5, 0))
        
        def on_search_change(*args):
            search_text = self.search_entry.get()
            print(f"Search changed: '{search_text}'")
            if search_text and search_text != 'Search by name or url':
                self.apply_filters()
            elif not search_text:
                self.apply_filters()
        
        self.search_entry.bind('<KeyRelease>', lambda e: on_search_change())
        
        # Sort dropdown
        self.sort_var = tk.StringVar(value="Down First")
        sort_options = ["Down First", "Up First", "Paused First", "A->Z", "Newest First"]
        
        sort_menu = ctk.CTkComboBox(filter_frame, values=sort_options, variable=self.sort_var,
                                    width=140, font=ctk.CTkFont(size=12),
                                    command=self.on_sort_change)
        sort_menu.pack(side=tk.RIGHT)
        sort_menu.set("Down First")
        
        # Scrollable monitors
        self.canvas = tk.Canvas(monitors_container, highlightthickness=0, bg=self.colors['bg'])
        scrollbar = ctk.CTkScrollbar(monitors_container, command=self.canvas.yview)
        self.monitors_frame = ctk.CTkFrame(self.canvas, fg_color=self.colors['bg'])
        
        self.monitors_frame.bind("<Configure>", 
                               lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        self.canvas_window = self.canvas.create_window((0, 0), window=self.monitors_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        def configure_scroll_region(event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            canvas_width = self.canvas.winfo_width()
            if canvas_width > 1:
                self.canvas.itemconfig(self.canvas_window, width=canvas_width)
        
        self.canvas.bind('<Configure>', lambda e: self.root.after_idle(configure_scroll_region))
        self.monitors_frame.bind('<Configure>', lambda e: self.root.after_idle(configure_scroll_region))
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Stats panel with rounded corners
        stats_container = ctk.CTkFrame(main_split, width=280, corner_radius=10)
        stats_container.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
        stats_container.pack_propagate(False)
        
        stats_header = ctk.CTkFrame(stats_container, height=35, corner_radius=0)
        stats_header.pack(fill=tk.X)
        stats_header.pack_propagate(False)
        
        ctk.CTkLabel(stats_header, text="Current Status", 
                     font=ctk.CTkFont(size=14, weight="bold")).pack(padx=10, pady=6)
        
        stats_content = ctk.CTkFrame(stats_container, fg_color="transparent")
        stats_content.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        # Compact stats box
        self.create_compact_stats(stats_content)
        
        # Enable scrolling
        self.bind_mousewheel(self.root)
        self.bind_mousewheel(content)
        self.bind_mousewheel(monitors_container)
        self.bind_mousewheel(self.canvas)
        self.bind_mousewheel(self.monitors_frame)
        
        # Footer
        footer = ctk.CTkFrame(self.root, height=25, corner_radius=0)
        footer.pack(fill=tk.X)
        footer.pack_propagate(False)
        
        self.last_update = ctk.CTkLabel(footer, text="Ready", font=ctk.CTkFont(size=10))
        self.last_update.pack(side=tk.LEFT, padx=10, pady=5)
        
        self.auto_refresh_label = ctk.CTkLabel(footer, text="⚡ Auto-refresh: ON (30s)", 
                     font=ctk.CTkFont(size=10))
        self.auto_refresh_label.pack(side=tk.RIGHT, padx=10, pady=5)
    
    def create_compact_stats(self, parent):
        box = ctk.CTkFrame(parent, corner_radius=10)
        box.pack(fill=tk.BOTH, expand=True)
        
        # Animated circle with arrow - BIGGER SIZE
        self.circle_canvas = tk.Canvas(box, width=130, height=130, 
                                      highlightthickness=0, 
                                      bg=self.colors['card'])
        self.circle_canvas.pack(pady=8)
        self.wave_angle = 0
        self.draw_animated_circle()
        
        # Stats row - BIGGER FONTS with MORE spacing
        stats_row = ctk.CTkFrame(box, fg_color="transparent")
        stats_row.pack(pady=10)
        
        # Down
        down_frame = ctk.CTkFrame(stats_row, fg_color="transparent")
        down_frame.pack(side=tk.LEFT, padx=20)
        self.down_stat = ctk.CTkLabel(down_frame, text="0", 
                                      font=ctk.CTkFont(size=24, weight="bold"))
        self.down_stat.pack()
        self.down_label = ctk.CTkLabel(down_frame, text="Down", 
                                       font=ctk.CTkFont(size=13))
        self.down_label.pack()
        
        # Up
        up_frame = ctk.CTkFrame(stats_row, fg_color="transparent")
        up_frame.pack(side=tk.LEFT, padx=20)
        self.up_stat = ctk.CTkLabel(up_frame, text="0", 
                                    font=ctk.CTkFont(size=24, weight="bold"),
                                    text_color=self.colors['up_green'])
        self.up_stat.pack()
        ctk.CTkLabel(up_frame, text="Up", font=ctk.CTkFont(size=13)).pack()
        
        # Paused
        paused_frame = ctk.CTkFrame(stats_row, fg_color="transparent")
        paused_frame.pack(side=tk.LEFT, padx=20)
        self.paused_stat = ctk.CTkLabel(paused_frame, text="0", 
                                        font=ctk.CTkFont(size=22, weight="bold"),
                                        text_color="#9e9e9e")
        self.paused_stat.pack()
        ctk.CTkLabel(paused_frame, text="Paused", font=ctk.CTkFont(size=13)).pack()
        
        # PH Time clock - bigger with more padding
        self.ph_time_label = ctk.CTkLabel(box, text="", 
                                          font=ctk.CTkFont(size=18, weight="bold"))
        self.ph_time_label.pack(pady=(8, 15))
        self.update_ph_time()
        
        # Separator line - more visible
        separator = ctk.CTkFrame(parent, height=3, corner_radius=1, fg_color=self.colors['border'])
        separator.pack(fill=tk.X, pady=3)
        
        # Last 24 hours section - FIXED LAYOUT
        hours_box = ctk.CTkFrame(parent, corner_radius=10)
        hours_box.pack(fill=tk.X, pady=(2, 0))
        
        # Title
        ctk.CTkLabel(hours_box, text="Last 24 hours", 
                     font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(5, 2))
        
        # Calculate dynamic stats
        stats_24h = self.calculate_24h_stats()
        
        # Create grid layout for proper alignment
        grid_frame = ctk.CTkFrame(hours_box, fg_color="transparent")
        grid_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Configure grid columns
        grid_frame.grid_columnconfigure(0, weight=1)
        grid_frame.grid_columnconfigure(1, weight=1)
        
        # Row 1: Overall uptime (left) and Incidents (right)
        uptime_frame = ctk.CTkFrame(grid_frame, fg_color="transparent")
        uptime_frame.grid(row=0, column=0, sticky="w", padx=(5, 0))
        self.uptime_24h_label = ctk.CTkLabel(uptime_frame, text=f"{stats_24h['overall_uptime']:.1f}%", 
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=self.colors['up_green'])
        self.uptime_24h_label.pack()
        ctk.CTkLabel(uptime_frame, text="Overall uptime", font=ctk.CTkFont(size=9)).pack()
        
        incidents_frame = ctk.CTkFrame(grid_frame, fg_color="transparent")
        incidents_frame.grid(row=0, column=1, sticky="e", padx=(0, 5))
        self.incidents_24h_label = ctk.CTkLabel(incidents_frame, text=str(stats_24h['incidents']), 
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=self.colors['down_red'])
        self.incidents_24h_label.pack()
        ctk.CTkLabel(incidents_frame, text="Incidents", font=ctk.CTkFont(size=9)).pack()
        
        # Row 2: Without incidents (left) and Affected monitors (right)
        without_frame = ctk.CTkFrame(grid_frame, fg_color="transparent")
        without_frame.grid(row=1, column=0, sticky="w", padx=(5, 0), pady=(5, 0))
        self.without_incidents_24h_label = ctk.CTkLabel(without_frame, text=f"{stats_24h['without_incidents']}m", 
                     font=ctk.CTkFont(size=16, weight="bold"))
        self.without_incidents_24h_label.pack()
        ctk.CTkLabel(without_frame, text="Without incid.", font=ctk.CTkFont(size=9)).pack()
        
        affected_frame = ctk.CTkFrame(grid_frame, fg_color="transparent")
        affected_frame.grid(row=1, column=1, sticky="e", padx=(0, 5), pady=(5, 0))
        self.affected_monitors_24h_label = ctk.CTkLabel(affected_frame, text=str(stats_24h['affected_monitors']), 
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=self.colors['warning'])
        self.affected_monitors_24h_label.pack()
        ctk.CTkLabel(affected_frame, text="Affected mon.", font=ctk.CTkFont(size=9)).pack()

    
    def draw_animated_circle(self):
        if not hasattr(self, 'circle_canvas'):
            return
        
        # Update canvas background to match theme - transparent
        try:
            self.circle_canvas.configure(bg=self.colors['card'], highlightthickness=0)
        except:
            pass
        
        self.circle_canvas.delete('all')
        
        # Determine circle color based on down monitors
        down_count = sum(1 for m in self.monitors if m["status"] in [8, 9]) if hasattr(self, 'monitors') else 0
        circle_color = self.colors['down_red'] if down_count > 0 else self.colors['up_green']
        
        # Smooth expanding echo waves - MUCH BIGGER
        import math
        for i in range(4):
            # Calculate smooth expanding radius using sine wave
            wave_offset = (self.wave_angle + i * 60) % 360
            expansion = math.sin(math.radians(wave_offset)) * 15 + 15
            radius = 40 + i * 12 + expansion
            
            # Fade out as waves expand
            alpha = max(10, 60 - i * 15 - int(expansion))
            
            # Use circle color for waves
            if circle_color == self.colors['down_red']:
                color = f'#{alpha+100:02x}{alpha:02x}{alpha:02x}'
            else:
                color = f'#{alpha:02x}{alpha+100:02x}{alpha:02x}'
            
            # Draw expanding circle - centered for bigger canvas
            center_x, center_y = 65, 65
            self.circle_canvas.create_oval(center_x-radius, center_y-radius, center_x+radius, center_y+radius,
                                          outline=color, width=2)
        
        # Main status circle - MUCH BIGGER
        center_x, center_y = 65, 65
        main_radius = 35
        self.circle_canvas.create_oval(center_x-main_radius, center_y-main_radius, 
                                      center_x+main_radius, center_y+main_radius,
                                      fill=circle_color, outline='')
        
        # Draw arrow based on status - BIGGER arrow for bigger circle
        if down_count > 0:
            # Down arrow (pointing down) - MUCH bigger
            self.circle_canvas.create_polygon(center_x, center_y+14, center_x-10, center_y-4, center_x+10, center_y-4, 
                                             fill='white', outline='')
            self.circle_canvas.create_rectangle(center_x-5, center_y-20, center_x+5, center_y, 
                                              fill='white', outline='')
        else:
            # Up arrow (pointing up) - MUCH bigger
            self.circle_canvas.create_polygon(center_x, center_y-14, center_x-10, center_y+4, center_x+10, center_y+4, 
                                             fill='white', outline='')
            self.circle_canvas.create_rectangle(center_x-5, center_y, center_x+5, center_y+20, 
                                              fill='white', outline='')
        
        # Smooth animation increment
        self.wave_angle = (self.wave_angle + 8) % 360
        
        if hasattr(self, 'root'):
            self.root.after(80, self.draw_animated_circle)
    
    def update_ph_time(self):
        from datetime import datetime
        import pytz
        
        try:
            ph_tz = pytz.timezone('Asia/Manila')
            ph_time = datetime.now(ph_tz).strftime('%I:%M:%S %p')
            self.ph_time_label.configure(text=f"🕐{ph_time}")
        except:
            ph_time = datetime.now().strftime('%I:%M:%S %p')
            self.ph_time_label.configure(text=f"🕐 Time: {ph_time}")
        
        if hasattr(self, 'root'):
            self.root.after(1000, self.update_ph_time)
    
    def apply_filters(self):
        """Apply search and sort filters - OPTIMIZED"""
        if not self.monitors:
            return
        
        search_text = self.search_entry.get() if hasattr(self, 'search_entry') else ''
        
        # Filter by search
        if search_text:
            filtered = [m for m in self.monitors if 
                       search_text.lower() in m['friendly_name'].lower() or 
                       search_text.lower() in m['url'].lower()]
        else:
            filtered = self.monitors
        
        # Sort - FIXED SORTING LOGIC
        sort_option = self.sort_var.get() if hasattr(self, 'sort_var') else 'Down First'
        
        if sort_option == "Down First":
            sorted_monitors = sorted(filtered, key=lambda m: (
                0 if m['status'] in [8, 9] else 1 if m['status'] == 2 else 2 if m['status'] == 0 else 3,
                m['friendly_name'].lower()
            ))
        elif sort_option == "Up First":
            sorted_monitors = sorted(filtered, key=lambda m: (
                0 if m['status'] == 2 else 1 if m['status'] in [8, 9] else 2 if m['status'] == 0 else 3,
                m['friendly_name'].lower()
            ))
        elif sort_option == "Paused First":
            sorted_monitors = sorted(filtered, key=lambda m: (
                0 if m['status'] == 0 else 1 if m['status'] in [8, 9] else 2 if m['status'] == 2 else 3,
                m['friendly_name'].lower()
            ))
        elif sort_option == "A->Z":
            sorted_monitors = sorted(filtered, key=lambda m: m['friendly_name'].lower())
        elif sort_option == "Newest First":
            sorted_monitors = sorted(filtered, key=lambda m: m.get('create_datetime', 0), reverse=True)
        else:
            sorted_monitors = filtered
        
        # Clear and recreate items - OPTIMIZED
        for widget in self.monitors_frame.winfo_children():
            widget.destroy()
        
        # DEBUG: Print sorting results
        print(f"SORT DEBUG: {sort_option} selected")
        print(f"Status breakdown before sort: UP={sum(1 for m in sorted_monitors if m['status']==2)}, DOWN={sum(1 for m in sorted_monitors if m['status'] in [8,9])}, PAUSED={sum(1 for m in sorted_monitors if m['status']==0)}")
        print(f"First 5 monitors after sort:")
        for i, m in enumerate(sorted_monitors[:5]):
            print(f"  {i}: {m['friendly_name']} - Status: {m['status']}")
        
        # Create monitor items
        for i, monitor in enumerate(sorted_monitors):
            self.create_monitor_item(monitor, i)
        
        print(f"FINAL CHECK: Created {len(sorted_monitors)} items, first 3 visible should be:")
        for i, m in enumerate(sorted_monitors[:3]):
            print(f"  Position {i}: {m['friendly_name']} (Status: {m['status']})")
        
        # Update canvas - OPTIMIZED
        self.root.after_idle(self.update_canvas_scroll)
    
    def update_canvas_scroll(self):
        """Update canvas scroll region - OPTIMIZED"""
        if hasattr(self, 'canvas'):
            self.canvas.update_idletasks()
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def bind_mousewheel(self, widget):
        def on_mousewheel(event):
            if hasattr(self, 'canvas'):
                self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        widget.bind("<MouseWheel>", on_mousewheel)
        widget.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        widget.bind("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))
    
    def update_display(self):
        """Update display - OPTIMIZED"""
        if not self.monitors:
            return
        
        up_count = sum(1 for m in self.monitors if m["status"] == 2)
        down_count = sum(1 for m in self.monitors if m["status"] in [8, 9])
        paused_count = sum(1 for m in self.monitors if m["status"] == 0)
        total_count = len(self.monitors)
        
        # Check for new down monitors and play sound
        current_down_monitors = {m['id'] for m in self.monitors if m['status'] in [8, 9]}
        new_down_monitors = current_down_monitors - self.previous_down_monitors
        
        if new_down_monitors and self.startup_check_done:
            down_names = [m['friendly_name'] for m in self.monitors if m['id'] in new_down_monitors]
            self.play_alert_sound()
            self.show_toast_notification(f"🚨 {len(down_names)} Site(s) DOWN!", f"Sites: {', '.join(down_names[:3])}{'...' if len(down_names) > 3 else ''}")
            self.root.after(500, lambda: self.show_notification(down_names, "⚠️ NEW DOWN SITES DETECTED"))
        
        # Check for recovered sites
        if self.startup_check_done and hasattr(self, 'previous_down_monitors'):
            recovered_monitors = self.previous_down_monitors - current_down_monitors
            if recovered_monitors:
                recovered_names = [m['friendly_name'] for m in self.monitors if m['id'] in recovered_monitors and m['status'] == 2]
                if recovered_names:
                    self.root.after(500, lambda: self.show_brief_notification(f"✅ {len(recovered_names)} site(s) recovered: {', '.join(recovered_names[:3])}{'...' if len(recovered_names) > 3 else ''}", "Sites Recovered"))
        
        self.previous_down_monitors = current_down_monitors
        
        # Update stats
        if hasattr(self, 'up_stat'):
            self.up_stat.configure(text=str(up_count))
        if hasattr(self, 'down_stat'):
            if down_count > 0:
                self.down_stat.configure(text=str(down_count), text_color=self.colors['down_red'])
            else:
                self.down_stat.configure(text=str(down_count), text_color=self.colors['text'])
        if hasattr(self, 'down_label'):
            if down_count > 0:
                self.down_label.configure(text_color=self.colors['down_red'])
            else:
                self.down_label.configure(text_color=self.colors['text'])
        if hasattr(self, 'paused_stat'):
            self.paused_stat.configure(text=str(paused_count))
        
        # Update 24h stats
        stats_24h = self.calculate_24h_stats()
        if hasattr(self, 'uptime_24h_label'):
            self.uptime_24h_label.configure(text=f"{stats_24h['overall_uptime']:.1f}%")
        if hasattr(self, 'incidents_24h_label'):
            self.incidents_24h_label.configure(text=str(stats_24h['incidents']))
        if hasattr(self, 'without_incidents_24h_label'):
            self.without_incidents_24h_label.configure(text=f"{stats_24h['without_incidents']}m")
        if hasattr(self, 'affected_monitors_24h_label'):
            self.affected_monitors_24h_label.configure(text=str(stats_24h['affected_monitors']))
        
        # Update window icon based on status
        self.update_window_icon(down_count, up_count, paused_count)
        
        # Apply filters to show monitors
        self.apply_filters()
        
        if hasattr(self, 'last_update'):
            self.last_update.configure(text=f"Updated: {datetime.now().strftime('%H:%M:%S')}")
        
        # Update status label
        if hasattr(self, 'status_label'):
            if total_count > 0:
                self.status_label.configure(text=f"✅ Connected - {total_count} monitors")
            else:
                self.status_label.configure(text="❌ No monitors found")
    
    def create_monitor_item(self, monitor, index):
        """Create a monitor item widget - OPTIMIZED"""
        try:
            # Create main container - REDUCED HEIGHT
            item_frame = tk.Frame(self.monitors_frame, bg=self.colors['card'], relief=tk.RAISED, bd=1, height=85)
            item_frame.pack(fill=tk.X, padx=10, pady=2)
            item_frame.pack_propagate(False)
            
            # Add hover effects
            def on_enter(event):
                item_frame.configure(bg=self.colors['hover'])
                content_frame.configure(bg=self.colors['hover'])
                right_frame.configure(bg=self.colors['hover'])
                right_container.configure(bg=self.colors['hover'])
                meter_row.configure(bg=self.colors['hover'])
                # Update all labels
                status_label.configure(bg=self.colors['hover'])
                name_label.configure(bg=self.colors['hover'])
                url_label.configure(bg=self.colors['hover'])
                if 'uptime_label_widget' in locals():
                    uptime_label_widget.configure(bg=self.colors['hover'])
                if 'timing_label' in locals():
                    timing_label.configure(bg=self.colors['hover'])
                meter_canvas.configure(bg=self.colors['hover'])
                uptime_label.configure(bg=self.colors['hover'])
                
            def on_leave(event):
                item_frame.configure(bg=self.colors['card'])
                content_frame.configure(bg=self.colors['card'])
                right_frame.configure(bg=self.colors['card'])
                right_container.configure(bg=self.colors['card'])
                meter_row.configure(bg=self.colors['card'])
                # Update all labels
                status_label.configure(bg=self.colors['card'])
                name_label.configure(bg=self.colors['card'])
                url_label.configure(bg=self.colors['card'])
                if 'uptime_label_widget' in locals():
                    uptime_label_widget.configure(bg=self.colors['card'])
                if 'timing_label' in locals():
                    timing_label.configure(bg=self.colors['card'])
                meter_canvas.configure(bg=self.colors['card'])
                uptime_label.configure(bg=self.colors['card'])
            
            item_frame.bind("<Enter>", on_enter)
            item_frame.bind("<Leave>", on_leave)
            
            # Create horizontal layout with reduced spacing
            content_frame = tk.Frame(item_frame, bg=self.colors['card'])
            content_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)
            content_frame.bind("<Enter>", on_enter)
            content_frame.bind("<Leave>", on_leave)
            
            right_frame = tk.Frame(item_frame, bg=self.colors['card'])
            right_frame.pack(side=tk.RIGHT, padx=8, pady=8)
            right_frame.bind("<Enter>", on_enter)
            right_frame.bind("<Leave>", on_leave)
            
            # Status indicator with emoji - positioned at top left
            status = monitor['status']
            if status == 2:  # Up
                dot_symbol = "🟢"
                status_color = self.colors['up_green']
                name_color = self.colors['text']
            elif status == 9:  # Down
                dot_symbol = "🔴"
                status_color = self.colors['down_red']
                name_color = self.colors['down_red']  # Red text for down sites
            else:  # Paused
                dot_symbol = "⏸️"
                status_color = self.colors['paused_gray']
                name_color = self.colors['text']
            
            # Create status label at top left - smaller
            status_label = tk.Label(content_frame, text=dot_symbol, fg=status_color, bg=self.colors['card'], font=('Arial', 12))
            status_label.grid(row=0, column=0, sticky='nw', padx=(0, 8), pady=(0, 3))
            status_label.bind("<Enter>", on_enter)
            status_label.bind("<Leave>", on_leave)
            
            # Monitor name - REDUCED FONT
            name_label = tk.Label(content_frame, text=monitor['friendly_name'], 
                                font=('Arial', 11, 'bold'), fg=name_color, bg=self.colors['card'], anchor='w')
            name_label.grid(row=0, column=1, sticky='ew', padx=0, pady=(0, 1))
            name_label.bind("<Enter>", on_enter)
            name_label.bind("<Leave>", on_leave)
            
            # IP Address from CSV or URL as fallback - below name, REDUCED FONT
            display_ip = self.get_display_ip(monitor)
            url_label = tk.Label(content_frame, text=display_ip, 
                               font=('Arial', 8), fg=self.colors['text_light'], bg=self.colors['card'], anchor='w')
            url_label.grid(row=1, column=1, sticky='w', padx=0, pady=(0, 1))
            url_label.bind("<Enter>", on_enter)
            url_label.bind("<Leave>", on_leave)
            
            # Uptime info for up monitors - below IP, REDUCED FONT
            uptime_label_widget = None
            timing_label = None
            if status == 2:  # Up monitors
                uptime_text = self.calculate_uptime_duration(monitor)
                uptime_label_widget = tk.Label(content_frame, text=uptime_text, 
                                       font=('Arial', 8), fg=self.colors['up_green'], bg=self.colors['card'], anchor='w')
                uptime_label_widget.grid(row=2, column=1, sticky='w', padx=0)
                uptime_label_widget.bind("<Enter>", on_enter)
                uptime_label_widget.bind("<Leave>", on_leave)
            # Downtime info for down monitors - below IP, REDUCED FONT
            elif status in [8, 9]:  # Down
                downtime = self.calculate_downtime(monitor)
                if downtime and downtime != "Unknown duration":
                    timing_text = f"Down {downtime} | No Response"
                else:
                    timing_text = "Down | No Response"
                # Light red color for downtime
                light_red = '#ff6b6b' if self.dark_mode else '#e57373'
                timing_label = tk.Label(content_frame, text=timing_text, 
                                       font=('Arial', 8), fg=light_red, bg=self.colors['card'], anchor='w')
                timing_label.grid(row=2, column=1, sticky='w', padx=0)
                timing_label.bind("<Enter>", on_enter)
                timing_label.bind("<Leave>", on_leave)
            
            # Configure grid weights
            content_frame.grid_columnconfigure(1, weight=1)
            
            # Right side container for meter and menu
            right_container = tk.Frame(right_frame, bg=self.colors['card'])
            right_container.pack(fill=tk.BOTH, expand=True)
            right_container.bind("<Enter>", on_enter)
            right_container.bind("<Leave>", on_leave)
            
            # Top row: meter and menu button - reduced spacing
            meter_row = tk.Frame(right_container, bg=self.colors['card'])
            meter_row.pack(fill=tk.X, pady=(0, 3))
            meter_row.bind("<Enter>", on_enter)
            meter_row.bind("<Leave>", on_leave)
            
            # Create uptime meter canvas - smaller
            meter_canvas = tk.Canvas(meter_row, width=120, height=10, 
                                   highlightthickness=0, bg=self.colors['card'])
            meter_canvas.pack(side=tk.LEFT)
            meter_canvas.bind("<Enter>", on_enter)
            meter_canvas.bind("<Leave>", on_leave)
            
            # Draw uptime bars based on current status
            uptime_data = self.calculate_dynamic_uptime(monitor)
            bar_width = 3
            bar_spacing = 2
            
            # Use current status for bar colors
            current_status = monitor.get('status', 2)
            
            for i in range(24):  # 24 hours
                x = i * (bar_width + bar_spacing)
                if current_status == 2:  # Up
                    color = '#3BD671'  # Green
                elif current_status in [8, 9]:  # Down
                    color = '#FF4444'  # Red
                else:  # Paused
                    color = '#FFA500'  # Orange
                meter_canvas.create_rectangle(x, 0, x + bar_width, 10, fill=color, outline='')
            
            # Menu button (burger icon - three lines)
            menu_btn = tk.Button(meter_row, text="≡", width=3, height=1,
                               command=lambda e=None, m=monitor: self.show_monitor_menu_at_button(menu_btn, m),
                               bg=self.colors['card'], fg=self.colors['text'], bd=0, font=('Arial', 12, 'bold'),
                               cursor='hand2', relief=tk.FLAT)
            menu_btn.pack(side=tk.RIGHT, padx=(5, 0))
            menu_btn.bind("<Enter>", on_enter)
            menu_btn.bind("<Leave>", on_leave)
            
            # Percentage based on API uptime ratio
            uptime_ratio = monitor.get('all_time_uptime_ratio', 100.0)
            percentage = float(uptime_ratio)
                
            uptime_label = tk.Label(right_container, text=f"{percentage:.1f}%", 
                                  font=('Arial', 9, 'bold'), fg=self.colors['text'], bg=self.colors['card'])
            uptime_label.pack()
            uptime_label.bind("<Enter>", on_enter)
            uptime_label.bind("<Leave>", on_leave)
            
            return item_frame
            
        except Exception as e:
            return None
    
    def show_monitor_menu_at_button(self, button, monitor):
        """Show context menu positioned at the button"""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="📧 Report to ISP", command=lambda: self.direct_outlook_report(monitor))
        menu.add_command(label="🌐 Visit URL", command=lambda: webbrowser.open(monitor['url']))
        
        try:
            # Get button position
            x = button.winfo_rootx()
            y = button.winfo_rooty() + button.winfo_height()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()
    
    def show_monitor_menu(self, event, monitor):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="📧 Report Issue", command=lambda: self.direct_outlook_report(monitor))
        menu.add_command(label="🌐 Open URL", command=lambda: webbrowser.open(monitor['url']))
        
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
    
    def load_isp_data(self):
        isp_data = {}
        try:
            with open('ISP-SITES.csv', 'r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    site_name = row.get('SITE', '').strip()
                    if site_name:
                        if site_name not in isp_data:
                            isp_data[site_name] = []
                        
                        isp_entry = {
                            'isp': row.get('ISP', '').strip(),
                            'account_number': row.get('ACCOUNT NUMBER', '').strip(),
                            'circuit_id': row.get('CIRCUIT ID', '').strip(),
                            'ip_address': row.get('WAN/IP ADDRESS', '').strip()
                        }
                        
                        if isp_entry['isp']:
                            isp_data[site_name].append(isp_entry)
        except Exception as e:
            print(f"Error loading ISP data: {e}")
            # Fallback to old file if new one doesn't exist
            try:
                with open('isp-list.csv', 'r', encoding='utf-8-sig') as file:
                    reader = csv.DictReader(file)
                    for row in reader:
                        site_name = row.get('Site', '').strip()
                        if site_name:
                            if site_name not in isp_data:
                                isp_data[site_name] = []
                            
                            isp_entry = {
                                'isp': row.get('ISP', '').strip(),
                                'account_number': row.get('Account Number', '').strip(),
                                'circuit_id': row.get('Circuit ID', '').strip(),
                                'ip_address': ''
                            }
                            
                            if isp_entry['isp']:
                                isp_data[site_name].append(isp_entry)
            except:
                pass
        return isp_data
    
    def load_isp_emails(self):
        isp_emails = {}
        try:
            with open('ISP-EMAIL-SUPPORT.csv', 'r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    isp_name = row.get('ISP', '').strip().upper()
                    noc_email = row.get('NOC', '').strip()
                    if isp_name and noc_email:
                        isp_emails[isp_name] = noc_email
        except Exception as e:
            print(f"Error loading ISP emails: {e}")
            # Fallback to hardcoded emails
            isp_emails = {
                'AIRLIVE': 'noc@airlivecom.com', 'CONVERGE': 'enterprisesupport@convergeict.com',
                'DCTECH': 'helpdesk@dctechmicro.com', 'ETPI': 'Linkgold@etpi.com.ph',
                'EASTERN': 'Linkgold@etpi.com.ph', 'GLOBE': 'enterprisesupport@globe.com.ph',
                'HTECH': 'noc@htechcorp.net', 'HTEC': 'noc@htechcorp.net', 'ITM': '',
                'NOW': 'customerservice@now-corp.com', 'PLDT': 'enterprisecare@pldt.com.ph',
                'PT&T': 'crm@ptt.com.ph', 'RADIUS': 'radiusOpsL1@radius.ph',
                'SOURCE': 'noc@sourcetelecoms.com.ph', 'SOURCE TELECOM': 'noc@sourcetelecoms.com.ph',
                'BLACK FIBER': 'r.campo@blackfiber.com.ph'
            }
        return isp_emails
    
    def load_it_emails(self):
        """Load IT responsible emails per site from CSV"""
        it_emails = {}
        try:
            with open('IT-Email-persites.csv', 'r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    site_name = row.get('SITE', '').strip()
                    it_email = row.get('IT Responsible Email', '').strip()
                    if site_name and it_email:
                        it_emails[site_name] = it_email
        except Exception as e:
            print(f"Error loading IT emails: {e}")
        return it_emails
    
    def get_display_ip(self, monitor):
        """Get the correct IP address to display from CSV data or monitor URL as fallback"""
        monitor_name = monitor['friendly_name']
        site_data_list = self.find_site_data(monitor_name)
        
        if site_data_list:
            # If multiple ISPs, try to find the one that matches the monitor URL
            if len(site_data_list) > 1:
                monitor_url = monitor['url']
                for site_data in site_data_list:
                    csv_ip = site_data.get('ip_address', '').strip()
                    if csv_ip and csv_ip in monitor_url:
                        return csv_ip
                # If no match found, return the first one with an IP
                for site_data in site_data_list:
                    csv_ip = site_data.get('ip_address', '').strip()
                    if csv_ip:
                        return csv_ip
            else:
                # Single ISP, use its IP if available
                csv_ip = site_data_list[0].get('ip_address', '').strip()
                if csv_ip:
                    return csv_ip
        
        # Fallback to monitor URL
        return monitor['url']
    
    def on_sort_change(self, choice):
        """Handle sort dropdown change"""
        print(f"Sort changed to: {choice}")
        self.sort_var.set(choice)
        self.apply_filters()
    
    def show_refresh_menu(self):
        """Show refresh menu with auto-refresh options"""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="🔄 Refresh Now", command=self.fetch_monitors)
        menu.add_separator()
        
        # Auto refresh toggle
        auto_text = "Auto Refresh Off" if self.auto_refresh_enabled else "Auto Refresh On"
        menu.add_command(label=auto_text, command=self.toggle_auto_refresh)
        
        # Refresh intervals
        menu.add_command(label="Refresh every 30 seconds", command=lambda: self.set_refresh_interval(30))
        menu.add_command(label="Refresh every 60 seconds", command=lambda: self.set_refresh_interval(60))
        menu.add_command(label="Refresh every 2 minutes", command=lambda: self.set_refresh_interval(120))
        
        try:
            # Get button position
            x = self.root.winfo_rootx() + self.root.winfo_width() - 100
            y = self.root.winfo_rooty() + 60
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()
    
    def toggle_auto_refresh(self):
        """Toggle auto refresh on/off"""
        self.auto_refresh_enabled = not self.auto_refresh_enabled
        self.update_refresh_label()
    
    def set_refresh_interval(self, seconds):
        """Set refresh interval and enable auto refresh"""
        self.refresh_interval = seconds
        self.auto_refresh_enabled = True
        self.update_refresh_label()
    
    def update_refresh_label(self):
        """Update the refresh label text"""
        if self.auto_refresh_enabled:
            if self.refresh_interval >= 60:
                minutes = self.refresh_interval // 60
                text = f"⚡ Auto-refresh: ON ({minutes}m)"
            else:
                text = f"⚡ Auto-refresh: ON ({self.refresh_interval}s)"
        else:
            text = "⚡ Auto-refresh: OFF"
        
        if hasattr(self, 'auto_refresh_label'):
            self.auto_refresh_label.configure(text=text)
    
    def get_status_text(self, status_code):
        return {0: "Paused", 1: "Pending", 2: "Up", 8: "Seems Down", 9: "Down"}.get(status_code, "Unknown")
    
    def get_timing_info(self, monitor):
        """Get timing and response information for a monitor"""
        if monitor['status'] in [8, 9]:  # Down monitors
            downtime = self.calculate_downtime(monitor)
            if downtime and downtime != "Unknown duration":
                return f"Down {downtime} | No Response"
            else:
                return "Down | No Response"
        else:
            return None
    
    def calculate_uptime_duration(self, monitor):
        """Calculate how long a monitor has been up"""
        try:
            if monitor.get('status') == 2:  # Up monitors
                logs = monitor.get('logs', [])
                
                if logs:
                    # Sort logs by datetime (most recent first)
                    sorted_logs = sorted(logs, key=lambda x: x.get('datetime', 0), reverse=True)
                    
                    current_time = datetime.now().timestamp()
                    
                    # Find the most recent down event to calculate uptime from
                    for log in sorted_logs:
                        if log.get('type') == 2:  # Down event
                            down_timestamp = log.get('datetime', 0)
                            if down_timestamp > 0:
                                up_duration = current_time - down_timestamp
                                
                                days = int(up_duration // 86400)
                                hours = int((up_duration % 86400) // 3600)
                                minutes = int((up_duration % 3600) // 60)
                                
                                if days >= 30:
                                    months = days // 30
                                    remaining_days = days % 30
                                    if remaining_days > 0:
                                        return f"Up {months}mo, {remaining_days} day{'s' if remaining_days != 1 else ''}"
                                    else:
                                        return f"Up {months}mo"
                                elif days > 0:
                                    if hours > 0:
                                        return f"Up {days} day{'s' if days != 1 else ''}, {hours} hr"
                                    else:
                                        return f"Up {days} day{'s' if days != 1 else ''}"
                                elif hours > 0:
                                    return f"Up {hours} hr, {minutes} min"
                                else:
                                    return f"Up {minutes} min"
                    
                    # If no down events found, show long uptime
                    return "Up 30+ days"
                else:
                    return "Up (no logs)"
            
            return ""
                    
        except Exception as e:
            return "Up (unknown)"
    
    def calculate_downtime(self, monitor):
        """Calculate how long a monitor has been down using v2 API logs"""
        try:
            if monitor.get('status') in [8, 9]:  # Down monitors
                logs = monitor.get('logs', [])
                
                if logs:
                    # Sort logs by datetime (most recent first)
                    sorted_logs = sorted(logs, key=lambda x: x.get('datetime', 0), reverse=True)
                    
                    current_time = datetime.now().timestamp()
                    
                    # The correct approach: If currently down and most recent log is UP,
                    # calculate from that UP timestamp (when it went down after being up)
                    most_recent_log = sorted_logs[0]
                    if most_recent_log.get('type') == 1:  # Most recent is UP event
                        up_timestamp = most_recent_log.get('datetime', 0)
                        if up_timestamp > 0:
                            down_duration = current_time - up_timestamp
                            
                            hours = int(down_duration // 3600)
                            minutes = int((down_duration % 3600) // 60)
                            
                            result = f"{hours} hr, {minutes} min" if hours > 0 else f"{minutes} min" if minutes > 0 else "Less than 1 min"
                            return result
                return "Currently down"
            
            return "Unknown duration"
                    
        except Exception as e:
            return "Error calculating"
    
    def find_site_data(self, monitor_name):
        print(f"\n--- SITE MATCHING DEBUG ---")
        print(f"Looking for monitor: '{monitor_name}'")
        print(f"Available sites in CSV: {list(self.isp_data.keys())[:5]}...")  # Show first 5
        
        if monitor_name in self.isp_data:
            print(f"Exact match found!")
            return self.isp_data[monitor_name]
        
        # Clean monitor name for better matching - handle HTML entities
        clean_monitor = monitor_name.replace(' - ', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ')
        print(f"Cleaned monitor name: '{clean_monitor}'")
        
        # Direct substring matching
        for site_name, data_list in self.isp_data.items():
            if site_name.lower() in clean_monitor.lower() or clean_monitor.lower() in site_name.lower():
                print(f"Substring match found: '{site_name}'")
                return data_list
        
        # Fuzzy matching for common typos and variations
        monitor_words = clean_monitor.lower().split()
        print(f"Monitor words: {monitor_words}")
        
        best_match = None
        best_score = 0
        
        for site_name, data_list in self.isp_data.items():
            site_words = site_name.lower().split()
            # Check if most words match (allowing for typos)
            matches = 0
            exact_matches = 0
            for word in monitor_words:
                for site_word in site_words:
                    if word == site_word:
                        matches += 1
                        exact_matches += 1
                        break
                    # Allow for single character differences (typos) only for words > 3 chars
                    elif (len(word) > 3 and abs(len(word) - len(site_word)) <= 1 and 
                          sum(c1 != c2 for c1, c2 in zip(word, site_word)) <= 1):
                        matches += 1
                        break
            
            # Calculate match score - prioritize exact matches
            score = (exact_matches * 2) + matches  # Exact matches worth double
            
            # Only consider if we match most words
            if matches >= len(monitor_words) - 1 and score > best_score:
                print(f"Potential match: '{site_name}' (exact: {exact_matches}, fuzzy: {matches}, score: {score})")
                best_match = data_list
                best_score = score
        
        if best_match:
            print(f"Best fuzzy match selected with score: {best_score}")
            return best_match
        
        # Specific mappings for common variations
        site_mappings = {
            'watsons pampanga': 'watsons san simon pampanga',
            'watsons san simon pampanga pt&t': 'watsons san simon pampanga',
            'watsons san simon pampanga pt&amp;t': 'watsons san simon pampanga',
            'dasma': 'dasmarinas', 
            'makiling': 'calamba', 
            'qc': 'quezon city',
            'makati': 'makati city', 
            'taguig': 'taguig city', 
            'paranaque': 'parañaque',
            'marikina': 'marikina city'
        }
        
        monitor_lower = clean_monitor.lower()
        for abbrev, full_name in site_mappings.items():
            if abbrev in monitor_lower:
                for site_name, data_list in self.isp_data.items():
                    if full_name in site_name.lower():
                        print(f"Mapping match found: '{site_name}' via '{abbrev}' -> '{full_name}'")
                        return data_list
        
        print(f"No match found for: '{monitor_name}'")
        print(f"--- END SITE MATCHING ---\n")
        return None
    
    def select_isp_dialog(self, site_data_list, monitor_name):
        print(f"\n--- ISP SELECTION DEBUG ---")
        print(f"Monitor: '{monitor_name}'")
        print(f"Available ISPs: {len(site_data_list)}")
        for i, data in enumerate(site_data_list):
            print(f"  Option {i+1}: ISP='{data['isp']}', Acc='{data['account_number']}', Circuit='{data['circuit_id']}'")
        
        if len(site_data_list) == 1:
            print(f"Auto-selecting single ISP: '{site_data_list[0]['isp']}'")
            return site_data_list[0]
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Select ISP")
        dialog.geometry("400x300")
        dialog.configure(bg=self.colors['card'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (400 // 2)
        y = (dialog.winfo_screenheight() // 2) - (300 // 2)
        dialog.geometry(f"400x300+{x}+{y}")
        
        selected_data = [None]
        
        tk.Label(dialog, text=f"Multiple ISPs found for {monitor_name}", 
                font=('Segoe UI', 12, 'bold'), bg=self.colors['card'], fg=self.colors['text']).pack(pady=15)
        
        tk.Label(dialog, text="Please select ISP:", 
                font=('Segoe UI', 10), bg=self.colors['card'], fg=self.colors['text']).pack(pady=5)
        
        for i, data in enumerate(site_data_list):
            btn_text = f"{data['isp']} - Acc: {data['account_number']} - Circuit: {data['circuit_id']}"
            btn = tk.Button(dialog, text=btn_text, font=('Segoe UI', 10),
                           bg=self.colors['accent'], fg='white', bd=0, pady=8,
                           command=lambda d=data: [selected_data.__setitem__(0, d), dialog.destroy(), print(f"User selected: ISP='{d['isp']}'")])
            btn.pack(fill=tk.X, padx=20, pady=5)
        
        tk.Button(dialog, text="Cancel", command=dialog.destroy,
                 bg=self.colors['paused_gray'], fg='white', bd=0, pady=5).pack(pady=10)
        
        dialog.wait_window()
        print(f"Final selection: {selected_data[0]}")
        print(f"--- END ISP SELECTION ---\n")
        return selected_data[0]
    
    def calculate_dynamic_uptime(self, monitor):
        """Calculate dynamic uptime data from monitor logs"""
        try:
            logs = monitor.get('logs', [])
            current_time = time.time()
            hours_24_ago = current_time - (24 * 3600)
            
            # Initialize 24 hours with 100% uptime
            hourly_bars = [100.0] * 24
            
            if logs:
                # Process logs to calculate hourly uptime
                for log in logs:
                    log_time = log.get('datetime', 0)
                    if log_time >= hours_24_ago:
                        # Calculate which hour this log belongs to
                        hours_ago = int((current_time - log_time) / 3600)
                        if 0 <= hours_ago < 24:
                            # If it's a down event, reduce that hour's uptime
                            if log.get('type') == 2:  # Down event
                                hourly_bars[23 - hours_ago] = max(0, hourly_bars[23 - hours_ago] - 20)
            
            # Calculate overall percentage
            overall_percentage = sum(hourly_bars) / len(hourly_bars)
            
            return {
                'hourly_bars': hourly_bars,
                'overall_percentage': overall_percentage
            }
            
        except Exception as e:
            print(f"Error calculating dynamic uptime: {e}")
            # Fallback to status-based calculation
            status = monitor.get('status', 2)
            percentage = 99.9 if status == 2 else 95.0 if status == 0 else 85.0
            return {
                'hourly_bars': [percentage] * 24,
                'overall_percentage': percentage
            }
    
    def calculate_24h_stats(self):
        """Calculate dynamic 24h stats from monitor logs"""
        if not self.monitors:
            return {
                'overall_uptime': 100.0,
                'incidents': 0,
                'without_incidents': 1440,  # 24 hours in minutes
                'affected_monitors': 0
            }
        
        try:
            current_time = time.time()
            hours_24_ago = current_time - (24 * 3600)
            
            total_uptime = 0
            incidents = 0
            affected_monitors = set()
            total_downtime_minutes = 0
            
            for monitor in self.monitors:
                logs = monitor.get('logs', [])
                monitor_uptime = 100.0  # Start with 100% uptime
                monitor_incidents = 0
                
                if logs:
                    # Filter logs to last 24 hours
                    recent_logs = [log for log in logs if log.get('datetime', 0) >= hours_24_ago]
                    
                    if recent_logs:
                        # Sort by datetime
                        recent_logs.sort(key=lambda x: x.get('datetime', 0))
                        
                        # Calculate downtime periods
                        down_periods = []
                        current_down_start = None
                        
                        for log in recent_logs:
                            log_type = log.get('type', 0)
                            log_time = log.get('datetime', 0)
                            
                            if log_type == 2:  # Down event
                                if current_down_start is None:
                                    current_down_start = log_time
                                    monitor_incidents += 1
                            elif log_type == 1:  # Up event
                                if current_down_start is not None:
                                    down_periods.append((current_down_start, log_time))
                                    current_down_start = None
                        
                        # If still down at end of period
                        if current_down_start is not None:
                            down_periods.append((current_down_start, current_time))
                        
                        # Calculate total downtime
                        total_down_seconds = sum(end - start for start, end in down_periods)
                        monitor_uptime = max(0, 100 - (total_down_seconds / (24 * 3600) * 100))
                        
                        if monitor_incidents > 0:
                            affected_monitors.add(monitor['id'])
                            total_downtime_minutes += total_down_seconds / 60
                
                total_uptime += monitor_uptime
                incidents += monitor_incidents
            
            # Calculate averages
            overall_uptime = total_uptime / len(self.monitors) if self.monitors else 100.0
            without_incidents = max(0, 1440 - int(total_downtime_minutes))  # 24h in minutes minus downtime
            
            return {
                'overall_uptime': overall_uptime,
                'incidents': incidents,
                'without_incidents': without_incidents,
                'affected_monitors': len(affected_monitors)
            }
            
        except Exception as e:
            print(f"Error calculating 24h stats: {e}")
            # Fallback to current status-based calculation
            up_count = sum(1 for m in self.monitors if m['status'] == 2)
            down_count = sum(1 for m in self.monitors if m['status'] in [8, 9])
            
            overall_uptime = (up_count / len(self.monitors) * 100) if self.monitors else 100.0
            
            return {
                'overall_uptime': overall_uptime,
                'incidents': down_count,
                'without_incidents': 1440 if down_count == 0 else 0,
                'affected_monitors': down_count
            }
    

    def get_it_email_for_site(self, monitor_name):
        """Get IT responsible email for a specific site with fuzzy matching"""
        print(f"  IT LOOKUP: Searching for '{monitor_name}'")
        try:
            with open('IT-Email-persites.csv', 'r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    site_name = row.get('SITE', '').strip()
                    it_email = row.get('IT Responsible Email', '').strip()
                    
                    if not site_name or not it_email:
                        continue
                    
                    # Extract base site name (before first dash)
                    site_base = site_name.split(' - ')[0].strip().lower()
                    monitor_base = monitor_name.split(' - ')[0].strip().lower()
                    
                    print(f"  Comparing: '{monitor_base}' vs '{site_base}'")
                    
                    # Direct match
                    if monitor_base == site_base:
                        print(f"  EXACT MATCH: {site_name} -> {it_email}")
                        return it_email
                    
                    # Fuzzy match for typos (like abbot/abott)
                    if (len(monitor_base) > 3 and len(site_base) > 3):
                        # Count character differences - handle different lengths
                        max_len = max(len(monitor_base), len(site_base))
                        min_len = min(len(monitor_base), len(site_base))
                        
                        # If length difference is more than 1, skip
                        if max_len - min_len > 1:
                            continue
                            
                        # Count character differences for the shorter length
                        diff_count = sum(c1 != c2 for c1, c2 in zip(monitor_base, site_base))
                        # Add length difference to diff count
                        diff_count += max_len - min_len
                        
                        if diff_count <= 1:  # Allow 1 character difference total
                            print(f"  FUZZY MATCH: {site_name} -> {it_email} (diff: {diff_count})")
                            return it_email
                    
                    # Partial match
                    if (monitor_base in site_base or site_base in monitor_base):
                        print(f"  PARTIAL MATCH: {site_name} -> {it_email}")
                        return it_email
            print(f"  NO MATCH FOUND for '{monitor_name}'")
            return ""
        except Exception as e:
            print(f"  ERROR: {e}")
            return ""
    
    def direct_outlook_report(self, monitor):
        monitor_name = monitor['friendly_name']
        print(f"\n=== EMAIL REPORT DEBUG ===")
        print(f"Monitor name: '{monitor_name}'")
        
        site_data_list = self.find_site_data(monitor_name)
        print(f"Site data found: {site_data_list is not None}")
        
        if site_data_list:
            print(f"Number of ISPs found: {len(site_data_list)}")
            for i, data in enumerate(site_data_list):
                print(f"  ISP {i+1}: '{data['isp']}'")
            
            site_data = self.select_isp_dialog(site_data_list, monitor_name)
            print(f"Selected ISP data: {site_data}")
            
            if site_data and site_data['isp']:
                # Get original ISP name for display
                isp_display = site_data['isp'].replace(' (eastern)', '').replace('(eastern)', '')
                
                # Create lookup key - handle all variations from CSV
                isp_raw = site_data['isp'].strip()
                print(f"Raw ISP from CSV: '{isp_raw}'")
                print(f"ISP for display: '{isp_display}'")
                
                # Map all ISP variations to email addresses
                email_map = {
                    'HTECH': 'noc@htechcorp.net',
                    'HTEC': 'noc@htechcorp.net', 
                    'GLOBE': 'enterprisesupport@globe.com.ph',
                    'NOW': 'customerservice@now-corp.com',
                    'Now': 'customerservice@now-corp.com',
                    'PLDT': 'enterprisecare@pldt.com.ph',
                    'Source': 'noc@sourcetelecoms.com.ph',
                    'PT&T': 'crm@ptt.com.ph',
                    'RADIUS': 'radiusOpsL1@radius.ph',
                    'CONVERGE': 'enterprisesupport@convergeict.com',
                    'AIRLIVE': 'noc@airlivecom.com',
                    'DCTECH': 'helpdesk@dctechmicro.com',
                    'BLACK FIBER': 'r.campo@blackfiber.com.ph',
                    'ETPI (eastern)': 'Linkgold@etpi.com.ph;LINKVIP@etpi.com.ph'
                }
                
                print(f"Available email mappings: {list(email_map.keys())}")
                
                # Direct lookup using exact ISP name from CSV
                to_email = email_map.get(isp_raw, '')
                
                print(f"Email lookup result: '{to_email}'")
                print(f"Email found: {to_email != ''}")
                
                subject = f"FAST SERVICES CORP - {monitor_name} - NO INTERNET CONNECTION"
                body = f"Good day, {isp_display} Team.\n\n"
                body += f"Please to check internet connection in {monitor_name}, already conducted initial troubleshooting. Thank you.\n\n"
                
                print(f"Email body preview: {body[:100]}...")
                print(f"=== END DEBUG ===\n")
                
                if site_data['account_number']:
                    body += f"Acc Number: {site_data['account_number']}\n"
                else:
                    body += "Acc Number: \n"
                    
                if site_data['circuit_id']:
                    body += f"Circuit ID#: {site_data['circuit_id']}\n"
                else:
                    body += "Circuit ID#: \n"
                    
                # Use IP address from CSV or monitor URL as fallback
                ip_address = site_data.get('ip_address', '') or monitor['url']
                if ip_address:
                    body += f"IP Address: {ip_address}\n"
            else:
                print(f"No site data selected or ISP field empty")
                return
        else:
            print(f"No site data found for monitor: {monitor_name}")
            print(f"Using fallback email generation...")
            # Fallback for monitors not in CSV
            to_email = ""
            isp_display = ""  # This will make "Good day, Team" in the body
            subject = f"FAST SERVICES CORP - {monitor_name} - NO INTERNET CONNECTION"
            body = f"Good day, Team.\n\n"
            body += f"Please to check internet connection in {monitor_name}, already conducted initial troubleshooting. Thank you.\n\n"
            body += "Acc Number: \n"
            body += "Circuit ID#: \n"
            body += f"IP Address: {monitor['url']}\n"
            print(f"Fallback email body preview: {body[:100]}...")
        
        # Standard CC emails + IT responsible for this site
        cc_emails = "jpvalguna@fast.com.ph;dteparafina@fast.com.ph;mjmuy@fast.com.ph;frgutang@fast.com.ph;iaryurong@fast.com.ph;mcdimaranan@fast.com.ph;jmmdoctora@fast.com.ph;thmbalanag@fast.com.ph"
        
        # Add IT email for this specific site with debug
        print(f"\n=== IT EMAIL DEBUG ===")
        print(f"Looking for IT email for monitor: '{monitor_name}'")
        it_email = self.get_it_email_for_site(monitor_name)
        print(f"IT email result: '{it_email}'")
        if it_email:
            cc_emails += f";{it_email}"
            print(f"Added IT email to CC: {it_email}")
        else:
            print(f"No IT email found for: {monitor_name}")
        print(f"Final CC: {cc_emails}")
        print(f"=== END IT EMAIL DEBUG ===\n")
        
        def open_outlook_async():
            try:
                import win32com.client
                import subprocess
                import pythoncom
                
                # Initialize COM for this thread
                pythoncom.CoInitialize()
                
                try:
                    # First try to connect to existing classic Outlook instance
                    try:
                        outlook = win32com.client.GetActiveObject("Outlook.Application")
                        # Verify it's classic Outlook by checking if it can create items
                        test_mail = outlook.CreateItem(0)
                        test_mail = None  # Clean up test
                    except:
                        # If no existing instance or it's new Outlook, force classic
                        try:
                            subprocess.run(['taskkill', '/f', '/im', 'olk.exe'], capture_output=True)
                        except:
                            pass
                        outlook = win32com.client.Dispatch("Outlook.Application.16")
                    
                    mail = outlook.CreateItem(0)
                    if to_email:
                        mail.To = to_email
                    mail.CC = cc_emails
                    mail.Subject = subject
                    mail.Body = body
                    mail.Display(True)
                    
                finally:
                    # Clean up COM
                    pythoncom.CoUninitialize()
                    
            except:
                try:
                    # Final fallback to mailto
                    mailto_url = f"mailto:{to_email}?cc={urllib.parse.quote(cc_emails)}&subject={urllib.parse.quote(subject)}&body={urllib.parse.quote(body)}"
                    webbrowser.open(mailto_url)
                except:
                    pass
        
        # Run Outlook operations in separate thread to prevent UI lag
        threading.Thread(target=open_outlook_async, daemon=True).start()
    
    def get_account_info(self):
        """Get account information including monitor limit"""
        try:
            response = requests.post(f"{self.base_url}/getAccountDetails",
                                   data={"api_key": self.api_key, "format": "json"})
            if response.status_code == 200:
                data = response.json()
                if data["stat"] == "ok":
                    return data["account"]
        except:
            pass
        return None
    
    def fetch_monitors_sync(self):
        """Synchronous version for initial load"""
        print("\n=== FETCH_MONITORS_SYNC START ===")
        try:
            all_monitors = []
            offset = 0
            limit = 50
            
            while True:
                print(f"Fetching monitors: offset={offset}, limit={limit}")
                response = requests.post(f"{self.base_url}/getMonitors", 
                                       data={"api_key": self.api_key, "format": "json",
                                            "limit": limit, "offset": offset,
                                            "logs": "1", "logs_limit": "50"})
                
                print(f"API Response status: {response.status_code}")
                
                if response.status_code == 200:
                    data = response.json()
                    print(f"API Response stat: {data.get('stat', 'unknown')}")
                    
                    if data["stat"] == "ok":
                        monitors = data["monitors"]
                        print(f"Received {len(monitors)} monitors in this batch")
                        
                        # Debug first few monitors
                        for i, monitor in enumerate(monitors[:3]):
                            print(f"  Monitor {i}: {monitor.get('friendly_name', 'NO_NAME')} - Status: {monitor.get('status', 'NO_STATUS')}")
                        
                        all_monitors.extend(monitors)
                        
                        if len(monitors) < limit:
                            break
                        offset += limit
                    else:
                        print(f"API Error: {data}")
                        return
                else:
                    print(f"HTTP Error: {response.status_code}")
                    print(f"Response text: {response.text[:200]}...")
                    return
            
            print(f"\nTOTAL MONITORS FETCHED: {len(all_monitors)}")
            
            # Debug status breakdown
            if all_monitors:
                status_counts = {}
                for monitor in all_monitors:
                    status = monitor.get('status', 'UNKNOWN')
                    status_counts[status] = status_counts.get(status, 0) + 1
                print(f"Status breakdown: {status_counts}")
                
                # Show first 5 monitors in detail
                print("\nFirst 5 monitors:")
                for i, monitor in enumerate(all_monitors[:5]):
                    print(f"  {i}: '{monitor.get('friendly_name', 'NO_NAME')}' - Status: {monitor.get('status', 'NO_STATUS')} - URL: {monitor.get('url', 'NO_URL')}")
            
            self.monitors = all_monitors
            print(f"Assigned {len(self.monitors)} monitors to self.monitors")
            print("=== FETCH_MONITORS_SYNC END ===\n")
            
        except Exception as e:
            print(f"EXCEPTION in fetch_monitors_sync: {e}")
            import traceback
            traceback.print_exc()
    
    def fetch_monitors(self):
        def fetch_thread():
            try:
                all_monitors = []
                offset = 0
                limit = 50
                
                while True:
                    response = requests.post(f"{self.base_url}/getMonitors", 
                                           data={"api_key": self.api_key, "format": "json",
                                                "limit": limit, "offset": offset,
                                                "logs": "1", "logs_limit": "50"})
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data["stat"] == "ok":
                            monitors = data["monitors"]
                            all_monitors.extend(monitors)
                            
                            if len(monitors) < limit:
                                break
                            offset += limit
                        else:
                            self.root.after(0, lambda: self.status_label.configure(text="❌ API Error"))
                            return
                    else:
                        self.root.after(0, lambda: self.status_label.configure(text="❌ Connection Error"))
                        return
                
                self.monitors = all_monitors
                self.root.after(0, self.update_display)
                
                # Update status on successful fetch
                self.root.after(0, lambda: self.status_label.configure(text=f"✅ Connected - {len(all_monitors)} monitors") if hasattr(self, 'status_label') else None)
                
            except Exception as e:
                self.root.after(0, lambda: self.status_label.configure(text="❌ Failed to connect"))
        
        threading.Thread(target=fetch_thread, daemon=True).start()
    
    def auto_refresh(self):
        while self.running:
            time.sleep(self.refresh_interval)
            if self.running and self.auto_refresh_enabled:
                self.root.after(0, self.fetch_monitors)
    
    def show_loading_screen(self):
        """Show loading screen while app initializes"""
        self.loading_root = tk.Tk()
        self.loading_root.title("Loading...")
        self.loading_root.geometry("400x200")
        self.loading_root.configure(bg='#1e1e1e')
        self.loading_root.resizable(False, False)
        
        # Center the loading window
        self.loading_root.update_idletasks()
        x = (self.loading_root.winfo_screenwidth() // 2) - 200
        y = (self.loading_root.winfo_screenheight() // 2) - 100
        self.loading_root.geometry(f"400x200+{x}+{y}")
        
        # Loading content
        tk.Label(self.loading_root, text="📊 UptimeRobot Monitor", 
                font=('Segoe UI', 16, 'bold'), bg='#1e1e1e', fg='white').pack(pady=20)
        
        tk.Label(self.loading_root, text="Loading monitors...", 
                font=('Segoe UI', 10), bg='#1e1e1e', fg='#cccccc').pack(pady=10)
        
        # Progress bar
        import tkinter.ttk as ttk
        self.progress = ttk.Progressbar(self.loading_root, mode='indeterminate')
        self.progress.pack(pady=20, padx=50, fill='x')
        self.progress.start()
        
        tk.Label(self.loading_root, text="Please wait...", 
                font=('Segoe UI', 8), bg='#1e1e1e', fg='#888888').pack()
        
        self.loading_root.update()
    
    def hide_loading_screen(self):
        """Hide loading screen and show main window"""
        if hasattr(self, 'loading_root'):
            if hasattr(self, 'progress'):
                self.progress.stop()
            self.loading_root.destroy()
        self.root.deiconify()  # Show main window
        self.root.lift()  # Bring to front
        
        # Load PNG images after window is fully displayed
        self.root.after(500, self.load_stat_icons)
        
        # Check for startup notifications after a delay
        self.root.after(3000, self.check_startup_notifications)
    
    def start_monitoring(self):
        self.running = True
        # Fetch monitors in background, then show main window
        def initial_load():
            print("Starting initial monitor fetch...")
            self.fetch_monitors_sync()  # Synchronous first load
            print(f"Fetched {len(self.monitors)} monitors")
            
            # Debug monitor statuses
            if self.monitors:
                status_counts = {}
                for monitor in self.monitors:
                    status = monitor['status']
                    status_counts[status] = status_counts.get(status, 0) + 1
                print(f"Monitor status breakdown: {status_counts}")
            
            self.root.after(0, self.hide_loading_screen)
            # Delay update_display to ensure UI is ready
            self.root.after(200, self.update_display)
            # Start auto-refresh after initial load
            threading.Thread(target=self.auto_refresh, daemon=True).start()
        
        threading.Thread(target=initial_load, daemon=True).start()
    
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
    
    def get_settings_path(self):
        """Get the path for settings file - use AppData for Program Files compatibility"""
        if getattr(sys, 'frozen', False):
            # Running as exe - use AppData instead of Program Files
            app_data = os.path.expandvars('%APPDATA%')
            app_dir = os.path.join(app_data, 'UptimeRobotMonitor')
            if not os.path.exists(app_dir):
                try:
                    os.makedirs(app_dir)
                except:
                    pass
        else:
            # Running as script
            app_dir = os.path.dirname(os.path.abspath(__file__))
        
        return os.path.join(app_dir, 'sound_settings.txt')
    
    def load_sound_settings(self):
        """Load saved custom sound path"""
        try:
            settings_file = self.get_settings_path()
            with open(settings_file, 'r') as f:
                path = f.read().strip()
                if path and os.path.exists(path):
                    return path
        except:
            pass
        return None
    
    def save_sound_settings(self, sound_path):
        """Save custom sound path"""
        try:
            settings_file = self.get_settings_path()
            with open(settings_file, 'w') as f:
                f.write(sound_path)
        except Exception as e:
            print(f"Error saving sound settings: {e}")
    
    def select_custom_sound(self):
        """Allow user to select custom alert sound"""
        from tkinter import filedialog
        
        current_sound = "Default System Sound" if not self.custom_sound_path else os.path.basename(self.custom_sound_path)
        
        result = messagebox.askyesno(
            "Custom Alert Sound",
            f"Current sound: {current_sound}\n\nDo you want to select a custom sound file?\n\n(Supported: MP3, WAV, OGG, M4A files)"
        )
        
        if result:
            filetypes = [
                ('Audio files', '*.mp3 *.wav *.ogg *.m4a *.flac *.aac'),
                ('MP3 files', '*.mp3'),
                ('WAV files', '*.wav'),
                ('OGG files', '*.ogg'),
                ('All files', '*.*')
            ]
            
            sound_file = filedialog.askopenfilename(
                title="Select Alert Sound",
                filetypes=filetypes
            )
            
            if sound_file:
                self.custom_sound_path = sound_file
                self.save_sound_settings(sound_file)
                messagebox.showinfo("Success", f"Custom sound saved:\n{os.path.basename(sound_file)}")
        
    def get_resource_path(self, filename):
        """Get correct path for resources in both script and exe modes"""
        if getattr(sys, 'frozen', False):
            # Running as exe - files are in exe directory (Program Files)
            base_path = os.path.dirname(sys.executable)
        else:
            # Running as script - files are in script directory
            base_path = os.path.dirname(os.path.abspath(__file__))
        
        resource_path = os.path.join(base_path, filename)
        if os.path.exists(resource_path):
            return resource_path
        
        # Fallback for Program Files x86 issues
        return resource_path
    
    def play_alert_sound(self):
        """Play alert sound when a monitor goes down"""
        def play_async():
            try:
                # Try custom sound first
                if self.custom_sound_path and os.path.exists(self.custom_sound_path):
                    try:
                        import winsound
                        winsound.PlaySound(self.custom_sound_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                        time.sleep(0.5)
                        return
                    except:
                        pass
                
                # Try default-sound.mp3
                default_sound = self.get_resource_path("default-sound.mp3")
                if os.path.exists(default_sound):
                    try:
                        import pygame
                        pygame.mixer.init()
                        pygame.mixer.music.load(default_sound)
                        pygame.mixer.music.play()
                        time.sleep(2)
                        return
                    except:
                        pass
                
                # System beep fallback
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except:
                pass
        
        threading.Thread(target=play_async, daemon=True).start()
    
    def show_summary_notification(self, count, down_names=None):
        def show_popup():
            popup = tk.Toplevel(self.root)
            popup.title("ALERT")
            popup.geometry("400x180")
            popup.configure(bg=self.colors['down_red'])
            popup.transient(self.root)
            popup.grab_set()
            popup.resizable(False, False)
            popup.update_idletasks()
            x = (popup.winfo_screenwidth() // 2) - 200
            y = (popup.winfo_screenheight() // 2) - 90
            popup.geometry(f"400x180+{x}+{y}")
            
            # Header with red background
            header = tk.Frame(popup, bg=self.colors['down_red'], height=60)
            header.pack(fill=tk.X)
            header.pack_propagate(False)
            
            tk.Label(header, text="🚨 ALERT", font=('Segoe UI', 12, 'bold'), 
                    bg=self.colors['down_red'], fg='white').pack(pady=(8, 0))
            tk.Label(header, text=f"{count} Site(s) DOWN!", font=('Segoe UI', 20, 'bold'), 
                    bg=self.colors['down_red'], fg='white').pack(pady=(5, 8))
            
            # Content area
            content = tk.Frame(popup, bg=self.colors['card'])
            content.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
            
            tk.Label(content, text="Immediate action required", font=('Segoe UI', 10), 
                    bg=self.colors['card'], fg=self.colors['text_light']).pack()
            
            # Button frame
            btn_frame = tk.Frame(popup, bg=self.colors['card'])
            btn_frame.pack(fill=tk.X, padx=15, pady=(0, 15))
            
            def on_ok():
                popup.destroy()
            
            ok_btn = tk.Button(btn_frame, text="OK", command=on_ok, 
                              bg=self.colors['down_red'], fg='white', bd=0, 
                              padx=30, pady=8, font=('Segoe UI', 10, 'bold'),
                              cursor='hand2', activebackground='#d32f2f')
            ok_btn.pack()
            
            def safe_close():
                if popup.winfo_exists():
                    popup.destroy()
            popup.after(5000, safe_close)
        self.root.after(0, show_popup)
    
    def show_notification(self, message, title="UptimeRobot Alert"):
        """Show scrollable notification popup with improved design"""
        print(f"🔔 Showing notification: {title} - {len(message) if isinstance(message, list) else 1} items")
        
        def show_popup():
            try:
                print(f"📱 Creating notification popup window...")
                popup = tk.Toplevel(self.root)
                popup.title(title)
                popup.geometry("500x400")
                popup.configure(bg=self.colors['card'])
                popup.transient(self.root)
                popup.resizable(False, False)
                
                # Force popup to be on top and visible
                popup.lift()
                popup.attributes('-topmost', True)
                popup.focus_force()
                
                popup.update_idletasks()
                x = (popup.winfo_screenwidth() // 2) - 250
                y = (popup.winfo_screenheight() // 2) - 200
                popup.geometry(f"500x400+{x}+{y}")
                
                # Header
                header = tk.Frame(popup, bg=self.colors['down_red'], height=50)
                header.pack(fill=tk.X)
                header.pack_propagate(False)
                
                tk.Label(header, text=title, font=('Segoe UI', 13, 'bold'),
                        bg=self.colors['down_red'], fg='white').pack(pady=12)
                
                # Content frame with border
                content_frame = tk.Frame(popup, bg=self.colors['card'], relief=tk.SOLID, bd=1, highlightbackground=self.colors['border'])
                content_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
                
                # Scrollable list
                canvas = tk.Canvas(content_frame, bg=self.colors['card'], highlightthickness=0, relief=tk.FLAT)
                scrollbar = ttk.Scrollbar(content_frame, orient="vertical", command=canvas.yview)
                scrollable_frame = tk.Frame(canvas, bg=self.colors['card'])
                
                scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
                canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
                canvas.configure(yscrollcommand=scrollbar.set)
                
                # Add sites to list
                if isinstance(message, list):
                    for i, site in enumerate(message):
                        item_bg = self.colors['card'] if i % 2 == 0 else self.colors['bg']
                        item_frame = tk.Frame(scrollable_frame, bg=item_bg, relief=tk.FLAT)
                        item_frame.pack(fill=tk.X, padx=0, pady=0)
                        
                        tk.Label(item_frame, text=f"🔴 {site}", font=('Segoe UI', 11),
                                bg=item_bg, fg=self.colors['down_red'], anchor='w', justify=tk.LEFT).pack(anchor="w", padx=15, pady=10, fill=tk.X)
                else:
                    tk.Label(scrollable_frame, text=f"🔴 {message}", font=('Segoe UI', 11),
                            bg=self.colors['card'], fg=self.colors['down_red'], anchor='w').pack(anchor="w", padx=15, pady=10)
                
                canvas.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")
                
                # Footer with button
                footer = tk.Frame(popup, bg=self.colors['card'])
                footer.pack(fill=tk.X, padx=12, pady=12)
                
                def on_ok():
                    popup.attributes('-topmost', False)
                    popup.destroy()
                
                ok_btn = tk.Button(footer, text="Close", command=on_ok,
                                  bg=self.colors['accent'], fg='white', bd=0, 
                                  padx=25, pady=8, font=('Segoe UI', 10, 'bold'),
                                  cursor='hand2', activebackground='#0056b3')
                ok_btn.pack()
                
                # Auto-close after 15 seconds instead of 10
                def auto_close():
                    try:
                        if popup.winfo_exists():
                            popup.attributes('-topmost', False)
                            popup.destroy()
                    except:
                        pass
                
                popup.after(15000, auto_close)
                
                # Grab focus after a short delay to ensure visibility
                popup.after(100, lambda: popup.grab_set())
                
                print(f"✅ Notification popup created and displayed successfully")
                
            except Exception as e:
                print(f"❌ Error showing notification: {e}")
                import traceback
                traceback.print_exc()
        
        self.root.after(0, show_popup)
    
    def show_brief_notification(self, message, title="UptimeRobot"):
        """Show a brief notification that auto-closes quickly"""
        def show_popup():
            try:
                popup = tk.Toplevel(self.root)
                popup.title(title)
                popup.geometry("350x150")
                popup.configure(bg=self.colors['card'])
                popup.transient(self.root)
                popup.resizable(False, False)
                
                # Force popup to be on top and visible
                popup.lift()
                popup.attributes('-topmost', True)
                popup.focus_force()
                
                popup.update_idletasks()
                x = (popup.winfo_screenwidth() // 2) - 175
                y = (popup.winfo_screenheight() // 2) - 75
                popup.geometry(f"350x150+{x}+{y}")
                
                # Header
                header = tk.Frame(popup, bg=self.colors['up_green'], height=40)
                header.pack(fill=tk.X)
                header.pack_propagate(False)
                
                tk.Label(header, text=title, font=('Segoe UI', 12, 'bold'),
                        bg=self.colors['up_green'], fg='white').pack(pady=10)
                
                # Content
                content = tk.Frame(popup, bg=self.colors['card'])
                content.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
                
                tk.Label(content, text=message, font=('Segoe UI', 11),
                        bg=self.colors['card'], fg=self.colors['text'], wraplength=300).pack(pady=10)
                
                # Auto-close after 3 seconds
                def auto_close():
                    try:
                        if popup.winfo_exists():
                            popup.attributes('-topmost', False)
                            popup.destroy()
                    except:
                        pass
                
                popup.after(3000, auto_close)
                
            except Exception as e:
                print(f"Error showing brief notification: {e}")
        
        self.root.after(0, show_popup)
    
    def show_toast_notification(self, title, message):
        """Show Windows toast notification"""
        def show_toast():
            try:
                from win10toast import ToastNotifier
                toaster = ToastNotifier()
                toaster.show_toast(
                    title,
                    message,
                    duration=10,
                    threaded=True
                )
            except ImportError:
                pass  # No toast notification available
        
        threading.Thread(target=show_toast, daemon=True).start()
    
    def update_window_icon(self, down_count, up_count, paused_count):
        """Keep icon.ico always"""
        pass
    
    def load_stat_icons(self):
        """PNG icons loaded during creation using Canvas approach"""
        pass
    
    def check_startup_notifications(self):
        """Check for down sites on startup and show notification"""
        print("🔍 Checking startup notifications...")
        if not self.startup_check_done and self.monitors:
            current_down_monitors = {m['id'] for m in self.monitors if m['status'] in [8, 9]}
            self.startup_check_done = True
            
            print(f"📊 Found {len(current_down_monitors)} down monitors on startup")
            
            if current_down_monitors:
                down_names = [m['friendly_name'] for m in self.monitors if m['status'] in [8, 9]]
                print(f"DOWN SITES ON STARTUP: {down_names}")
                
                # Play sound first
                self.play_alert_sound()
                
                # Show notification with delay to ensure main window is ready
                self.root.after(1000, lambda: self.show_notification(down_names, "⚠️ STARTUP - DOWN SITES DETECTED"))
                print(f"Startup notification: {len(down_names)} sites are DOWN")
            else:
                print("Startup check: All monitors are UP")
                # Show brief "All OK" notification on startup
                self.root.after(1000, lambda: self.show_brief_notification("✅ All monitors are UP", "System Status"))
    
    def on_closing(self):
        """Handle window closing with proper cleanup"""
        try:
            result = messagebox.askyesno(
                "Exit Confirmation",
                "Are you sure you want to close UptimeRobot Monitoring?",
                icon='question'
            )
            
            if result:
                print("Shutting down application...")
                self.running = False
                
                # Stop any running threads
                if hasattr(self, 'root'):
                    # Cancel any pending after() calls
                    try:
                        self.root.after_cancel('all')
                    except:
                        pass
                    
                    # Destroy the window
                    self.root.quit()
                    self.root.destroy()
                    
                print("Application closed successfully")
        except Exception as e:
            print(f"Error during shutdown: {e}")
            # Force close if there's an error
            try:
                self.root.quit()
                self.root.destroy()
            except:
                pass

if __name__ == "__main__":
    app = UptimeMonitor()
    app.run()