#!/usr/bin/env python3
"""
Accounting Print and Archive Tool
Processes PDF invoices from source folder to target folder
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import sys
import shutil
import yaml
from pathlib import Path
import threading


class InvoiceProcessor:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Accounting Print and Archive")
        self.root.geometry("800x600")
        
        # Load configuration
        self.config = self.load_config()
        
        # Initialize variables
        self.files = []
        self.filtered_files = []
        self.processing = set()
        
        # Setup GUI
        self.setup_gui()
        
        # Load initial files
        self.refresh_files()
    
    def _resolve_path(self, p: str) -> Path:
        """Resolve path with environment variables and user home"""
        return Path(os.path.expandvars(os.path.expanduser(p))).resolve()

    def _unique_path(self, folder: Path, name: str) -> Path:
        """Generate unique path to avoid conflicts"""
        base = Path(name).stem
        ext = Path(name).suffix
        candidate = folder / f"{base}{ext}"
        counter = 1
        while candidate.exists():
            candidate = folder / f"{base}_{counter}{ext}"
            counter += 1
        return candidate
    
    def _safe_move(self, src_path: Path, dst_folder: Path) -> Path:
        """Atomically move file to destination folder"""
        dst_folder.mkdir(parents=True, exist_ok=True)
        final_path = self._unique_path(dst_folder, src_path.name)
        tmp_path = final_path.with_suffix(final_path.suffix + ".partial")
        try:
            shutil.copy2(src_path, tmp_path)
            os.replace(tmp_path, final_path)  # atomic within the destination filesystem
            os.unlink(src_path)               # remove source only after successful replace
            return final_path
        except Exception:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            finally:
                # Source is left intact if copy failed, preventing data loss
                pass
            raise
    
    def get_resource_path(self, relative_path):
        """Get absolute path to resource, works for dev and for PyInstaller"""
        try:
            # PyInstaller creates a temp folder and stores path in _MEIPASS
            base_path = sys._MEIPASS
        except Exception:
            base_path = os.path.abspath(".")
        
        return os.path.join(base_path, relative_path)
    
    def get_config_path(self):
        """Get path to config.yaml - alongside exe when compiled, in dev folder when developing"""
        if getattr(sys, 'frozen', False):
            # Running as compiled exe - config should be alongside the exe
            exe_dir = os.path.dirname(sys.executable)
            return os.path.join(exe_dir, "config.yaml")
        else:
            # Running as script - config in same folder as script
            return os.path.join(os.path.abspath("."), "config.yaml")
    
    def load_config(self):
        """Load configuration from YAML file"""
        config_path = self.get_config_path()  # <-- Fixed: use get_config_path() instead
        
        # Default configuration
        default_config = {
            'source_folder': './offen',
            'target_folder': './archived'
        }
        
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as file:
                    config = yaml.safe_load(file)
                    # Merge with defaults
                    for key, value in default_config.items():
                        if key not in config:
                            config[key] = value
                    return config
            else:
                # Create default config file
                self.create_default_config(config_path, default_config)
                return default_config
        except Exception as e:
            messagebox.showerror("Config Error", f"Error loading config: {str(e)}")
            return default_config
    
    def create_default_config(self, config_path, config):
        """Create default config file"""
        try:
            with open(config_path, 'w', encoding='utf-8') as file:
                yaml.dump(config, file, default_flow_style=False)
        except Exception as e:
            print(f"Could not create config file: {e}")
    
    def setup_gui(self):
        """Setup the GUI components"""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(5, weight=1)
        
        # Title
        title_label = ttk.Label(main_frame, text="Print & Archive Invoices", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 10))
        
        # Info subtitle
        info_label = ttk.Label(main_frame, text="Use 'Open' to preview files, then 'Print & Archive' to process them. Configure folders in config.yaml", 
                              foreground='gray')
        info_label.grid(row=1, column=0, columnspan=3, pady=(0, 15))
        
        # Source folder info
        source_info = ttk.Label(main_frame, 
                               text=f"Source: {self._resolve_path(self.config['source_folder'])}")
        source_info.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=(0, 5))
        
        # Target folder info
        target_info = ttk.Label(main_frame, 
                               text=f"Target: {self._resolve_path(self.config['target_folder'])}")
        target_info.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))
        
        # Search frame
        search_frame = ttk.Frame(main_frame)
        search_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)
        
        ttk.Label(search_frame, text="Search:").grid(row=0, column=0, padx=(0, 5))
        
        self.search_var = tk.StringVar()
        self.search_timer = None
        self.search_var.trace('w', self.on_search_change_debounced)
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        search_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # Auto-select text when clicking in search box
        search_entry.bind("<FocusIn>", lambda e: search_entry.select_range(0, tk.END))
        search_entry.bind("<Button-1>", lambda e: search_entry.after(50, lambda: search_entry.select_range(0, tk.END)))
        search_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # Auto-select text when clicking in search box
        search_entry.bind("<FocusIn>", lambda e: search_entry.select_range(0, tk.END))
        search_entry.bind("<Button-1>", lambda e: search_entry.after(50, lambda: search_entry.select_range(0, tk.END)))
        
        # Refresh button
        refresh_btn = ttk.Button(search_frame, text="Refresh", command=self.refresh_files)
        refresh_btn.grid(row=0, column=2)
        
        # Files frame with scrollbar
        files_frame = ttk.Frame(main_frame)
        files_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))
        files_frame.columnconfigure(0, weight=1)
        files_frame.rowconfigure(0, weight=1)
        
        # Canvas and scrollbar for file list
        self.canvas = tk.Canvas(files_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(files_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas)
        
        # Configure the scrollable frame to expand
        self.scrollable_frame.columnconfigure(0, weight=1)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        # Bind canvas resize to update scrollable frame width
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        
        self.canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Bind mousewheel to canvas and scrollable frame
        self._bind_mousewheel(self.canvas)
        self._bind_mousewheel(self.scrollable_frame)
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
    
    def _bind_mousewheel(self, widget):
        """Bind mousewheel events to a widget"""
        widget.bind("<MouseWheel>", self._on_mousewheel)
        widget.bind("<Button-4>", self._on_mousewheel)  # Linux
        widget.bind("<Button-5>", self._on_mousewheel)  # Linux
    
    def _on_canvas_configure(self, event):
        """Update scrollable frame width when canvas is resized"""
        canvas_width = event.width
        self.canvas.itemconfig(self.canvas_window, width=canvas_width)
    
    def _on_mousewheel(self, event):
        """Handle mouse wheel scrolling"""
        # Check if we're on Windows/Mac or Linux
        if event.delta:
            # Windows and Mac
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        elif event.num == 4:
            # Linux scroll up
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            # Linux scroll down
            self.canvas.yview_scroll(1, "units")
    
    def _bind_mousewheel_recursive(self, widget):
        """Recursively bind mousewheel to widget and all its children"""
        self._bind_mousewheel(widget)
        for child in widget.winfo_children():
            self._bind_mousewheel_recursive(child)
    
    def refresh_files(self):
        """Refresh the list of files from source folder"""
        try:
            source_path = self._resolve_path(self.config['source_folder'])
            
            if not source_path.exists():
                source_path.mkdir(parents=True, exist_ok=True)
                self.status_var.set(f"Created source folder: {source_path}")
            
            self.files = []
            
            for file_path in source_path.iterdir():
                if file_path.is_file() and file_path.suffix.lower() == '.pdf':
                    self.files.append(file_path)
            
            self.files.sort(key=lambda x: x.name.lower())
            self.apply_filter()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error reading source folder: {str(e)}")
            self.status_var.set("Error reading files")
    
    def on_search_change_debounced(self, *args):
        """Handle search text change with debouncing"""
        # Cancel previous timer
        if self.search_timer:
            self.root.after_cancel(self.search_timer)
        
        # Set new timer for 300ms delay
        self.search_timer = self.root.after(300, self.apply_filter)
    
    def on_search_change(self, *args):
        """Handle search text change"""
        self.apply_filter()
    
    def apply_filter(self):
        """Apply search filter and update file list display"""
        search_text = self.search_var.get().lower().strip()
        
        if search_text:
            self.filtered_files = [f for f in self.files if search_text in f.name.lower()]
        else:
            self.filtered_files = self.files.copy()
        
        # Limit initial display for performance (show first 50, add scroll-to-load later if needed)
        display_limit = 100
        if len(self.filtered_files) > display_limit:
            display_files = self.filtered_files[:display_limit]
            self.status_var.set(f"Showing {display_limit} of {len(self.filtered_files)} files (use search to narrow results)")
        else:
            display_files = self.filtered_files
            self.status_var.set(f"Found {len(self.filtered_files)} files")
        
        self.update_file_list(display_files)
    
    def update_file_list(self, files_to_display=None):
        """Update the file list display"""
        if files_to_display is None:
            files_to_display = self.filtered_files
            
        # Clear existing widgets
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        if not files_to_display:
            no_files_label = ttk.Label(self.scrollable_frame, text="No files found")
            no_files_label.grid(row=0, column=0, pady=20, sticky=(tk.W, tk.E))
            return
        
        # Create file entries
        for i, file_path in enumerate(files_to_display):
            self.create_file_entry(file_path, i, len(files_to_display))
        
        # Bind mousewheel to all child widgets
        self._bind_mousewheel_recursive(self.scrollable_frame)
        
        # Update canvas scroll region
        self.scrollable_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def create_file_entry(self, file_path, index, total_displayed):
        """Create a single file entry widget"""
        # Main frame for this file
        file_frame = ttk.Frame(self.scrollable_frame)
        file_frame.grid(row=index*2, column=0, sticky=(tk.W, tk.E), padx=5, pady=2)
        
        # Configure grid weights for full width expansion
        file_frame.columnconfigure(0, weight=1)
        self.scrollable_frame.columnconfigure(0, weight=1)
        
        # File info frame (left side)
        info_frame = ttk.Frame(file_frame)
        info_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(5, 10))
        info_frame.columnconfigure(0, weight=1)
        
        # File name (bold, larger)
        name_label = ttk.Label(info_frame, text=file_path.name, font=('Arial', 10, 'bold'))
        name_label.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        # File details (smaller, gray)
        file_size = file_path.stat().st_size
        size_text = f"{file_size / 1024:.1f} KB" if file_size < 1024*1024 else f"{file_size / (1024*1024):.1f} MB"
        details_label = ttk.Label(info_frame, text=f"Size: {size_text}", foreground='gray', font=('Arial', 9))
        details_label.grid(row=1, column=0, sticky=tk.W)
        
        # Open button (left side of Print & Archive)
        open_btn = ttk.Button(file_frame, text="Open", 
                             command=lambda fp=file_path: self.open_file(fp),
                             width=8)
        open_btn.grid(row=0, column=1, padx=(5, 5), sticky=tk.E)
        
        # Print & Archive button (right side)
        process_btn = ttk.Button(file_frame, text="Print & Archive", 
                                command=lambda fp=file_path: self.print_and_archive_file(fp),
                                width=15)
        process_btn.grid(row=0, column=2, padx=(5, 5), sticky=tk.E)
        
        # Separator (if not last item)
        if index < total_displayed - 1:
            separator = ttk.Separator(self.scrollable_frame, orient='horizontal')
            separator.grid(row=index*2+1, column=0, sticky=(tk.W, tk.E), padx=5, pady=2)
    
    def print_file(self, file_path):
        """Print a PDF file using the default printer"""
        try:
            if sys.platform.startswith('win'):
                # Windows - use default printer
                os.startfile(str(file_path), "print")
                return True
            else:
                # Linux/Mac - try common print commands
                try:
                    import subprocess
                    subprocess.run(['lpr', str(file_path)], check=True)
                    return True
                except (subprocess.CalledProcessError, FileNotFoundError):
                    try:
                        subprocess.run(['lp', str(file_path)], check=True)
                        return True
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        return False
        except Exception as e:
            print(f"Print error: {e}")
            return False

    def open_file(self, file_path):
        """Open a PDF file with the system's default viewer"""
        try:
            if sys.platform.startswith('win'):
                # Windows - use default application
                os.startfile(str(file_path))
            elif sys.platform.startswith('darwin'):
                # macOS
                import subprocess
                subprocess.run(['open', str(file_path)], check=True)
            else:
                # Linux and other Unix-like systems
                import subprocess
                subprocess.run(['xdg-open', str(file_path)], check=True)
            
            self.status_var.set(f"✓ Opened: {file_path.name}")
            
            # Clear success message after 2 seconds
            self.root.after(2000, lambda: self.status_var.set("Ready") if self.status_var.get().startswith("✓") else None)
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not open file: {str(e)}")
            self.status_var.set(f"Failed to open: {file_path.name}")

    def print_and_archive_file(self, file_path):
        """Archive and then print a single file"""
        key = str(Path(file_path).resolve())
        if key in self.processing:
            self.status_var.set(f"Already processing: {Path(file_path).name}")
            return
        self.processing.add(key)
        
        def process_thread():
            try:
                # First, move the file to archive folder
                self.root.after(0, lambda: self.status_var.set(f"Archiving: {file_path.name}..."))
                
                target_folder = self._resolve_path(self.config['target_folder'])
                target_path = self._safe_move(file_path, target_folder)
                
                # Then print from the new location
                self.root.after(0, lambda: self.status_var.set(f"Printing: {target_path.name}..."))
                
                print_success = self.print_file(target_path)
                
                if not print_success:
                    self.root.after(0, lambda: messagebox.showwarning(
                        "Print Warning", 
                        f"Could not print {target_path.name}. File has been archived successfully.\n\n"
                        "Make sure you have a default printer configured."
                    ))
                
                # Update UI in main thread
                status_msg = f"✓ Archived & Printed: {file_path.name}"
                if not print_success:
                    status_msg = f"⚠ Archived (print failed): {file_path.name}"
                
                self.root.after(0, lambda: self.on_file_processed(file_path, target_path, status_msg))
                
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", f"Error processing file: {str(e)}"))
            finally:
                self.processing.discard(key)
        
        # Run in separate thread to prevent UI freezing
        threading.Thread(target=process_thread, daemon=True).start()

    def archive_file(self, file_path):
        """Archive a single file"""
        def archive_thread():
            try:
                target_folder = Path(self.config['target_folder'])
                target_folder.mkdir(parents=True, exist_ok=True)
                
                target_path = target_folder / file_path.name
                
                # Handle file name conflicts
                if target_path.exists():
                    base_name = file_path.stem
                    extension = file_path.suffix
                    counter = 1
                    
                    while target_path.exists():
                        new_name = f"{base_name}_{counter}{extension}"
                        target_path = target_folder / new_name
                        counter += 1
                
                # Move the file
                shutil.move(str(file_path), str(target_path))
                
                # Update UI in main thread
                self.root.after(0, lambda: self.on_file_processed(file_path, target_path, f"✓ Archived: {file_path.name} → {target_path.name}"))
                
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", f"Error archiving file: {str(e)}"))
        
        # Run in separate thread to prevent UI freezing
        threading.Thread(target=archive_thread, daemon=True).start()
    
    def on_file_processed(self, source_path, target_path, status_message):
        """Handle successful file processing (print/archive)"""
        self.status_var.set(f"✓ {status_message}")
        self.refresh_files()
        
        # Show success message briefly
        self.root.after(3000, lambda: self.status_var.set("Ready") if self.status_var.get().startswith("✓") else None)
    
    
    def run(self):
        """Start the application"""
        self.root.mainloop()


if __name__ == "__main__":
    app = InvoiceProcessor()
    app.run()