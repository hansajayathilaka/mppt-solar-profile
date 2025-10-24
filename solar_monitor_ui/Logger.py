import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import socket
import threading
import time
from datetime import datetime

class TCPServerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Arduino Data Receiver - TCP Client")
        self.root.geometry("900x700")
        
        self.server_socket = None
        self.client_socket = None
        self.is_connected = False
        self.is_listening = False
        self.receive_thread = None
        
        self.create_widgets()
        
    def create_widgets(self):
        # Connection Frame
        conn_frame = ttk.LabelFrame(self.root, text="Connection Settings", padding=10)
        conn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # IP Address
        ttk.Label(conn_frame, text="Modem IP:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.ip_entry = ttk.Entry(conn_frame, width=20)
        self.ip_entry.insert(0, "10.217.85.87")
        self.ip_entry.grid(row=0, column=1, padx=5)
        
        # Port
        ttk.Label(conn_frame, text="Port:").grid(row=0, column=2, sticky=tk.W, padx=5)
        self.port_entry = ttk.Entry(conn_frame, width=10)
        self.port_entry.insert(0, "8071")
        self.port_entry.grid(row=0, column=3, padx=5)
        
        # Connect Button
        self.connect_btn = ttk.Button(conn_frame, text="Connect to Modem", 
                                       command=self.toggle_connection)
        self.connect_btn.grid(row=0, column=4, padx=10)
        
        # Status
        self.status_label = ttk.Label(conn_frame, text="Status: Disconnected", 
                                       foreground="red")
        self.status_label.grid(row=1, column=0, columnspan=5, pady=5)
        
        # Control Frame
        control_frame = ttk.LabelFrame(self.root, text="Controls", padding=10)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        self.request_btn = ttk.Button(control_frame, text="📥 Request Flash Data", 
                                       command=self.request_data, state=tk.DISABLED)
        self.request_btn.pack(side=tk.LEFT, padx=5)
        
        self.memory_btn = ttk.Button(control_frame, text="💾 Memory Status", 
                                      command=self.request_memory_status, state=tk.DISABLED)
        self.memory_btn.pack(side=tk.LEFT, padx=5)
        
        self.verify_btn = ttk.Button(control_frame, text="🔍 Verify Data", 
                                      command=self.verify_data, state=tk.DISABLED)
        self.verify_btn.pack(side=tk.LEFT, padx=5)
        
        self.delete_btn = ttk.Button(control_frame, text="🗑️ Delete Flash Data", 
                                      command=self.delete_flash, state=tk.DISABLED)
        self.delete_btn.pack(side=tk.LEFT, padx=5)
        
        self.clear_btn = ttk.Button(control_frame, text="Clear Display", 
                                     command=self.clear_display)
        self.clear_btn.pack(side=tk.LEFT, padx=5)
        
        self.save_btn = ttk.Button(control_frame, text="💾 Save to File", 
                                    command=self.save_to_file)
        self.save_btn.pack(side=tk.LEFT, padx=5)
        
        # Statistics Frame
        stats_frame = ttk.LabelFrame(self.root, text="Statistics", padding=10)
        stats_frame.pack(fill=tk.X, padx=10, pady=10)
        
        self.msg_count_label = ttk.Label(stats_frame, text="Messages Received: 0")
        self.msg_count_label.pack(side=tk.LEFT, padx=20)
        
        self.flash_count_label = ttk.Label(stats_frame, text="Flash Records: 0")
        self.flash_count_label.pack(side=tk.LEFT, padx=20)
        
        self.last_msg_label = ttk.Label(stats_frame, text="Last Message: None")
        self.last_msg_label.pack(side=tk.LEFT, padx=20)
        
        # Data Display Frame
        display_frame = ttk.LabelFrame(self.root, text="Received Data", padding=10)
        display_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Scrolled Text
        self.data_display = scrolledtext.ScrolledText(display_frame, 
                                                       wrap=tk.WORD, 
                                                       width=100, 
                                                       height=25,
                                                       font=("Consolas", 9))
        self.data_display.pack(fill=tk.BOTH, expand=True)
        
        # Configure text tags for different message types
        self.data_display.tag_config("log", foreground="#0066CC")
        self.data_display.tag_config("command", foreground="#009900", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("flash_marker", foreground="#CC0000", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("memory_info", foreground="#FF6600", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("verify_info", foreground="#9900CC", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("data", foreground="#000000")
        
        self.message_count = 0
        self.flash_record_count = 0
        self.is_receiving_flash = False
        self.is_receiving_memory = False
        self.is_receiving_verify = False
        
    def toggle_connection(self):
        if not self.is_connected:
            self.connect_to_modem()
        else:
            self.disconnect()
            
    def connect_to_modem(self):
        try:
            ip = self.ip_entry.get()
            port = int(self.port_entry.get())
            
            # Create client socket and connect to modem
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.settimeout(10.0)
            
            self.log_message(f"Connecting to {ip}:{port}...")
            
            try:
                self.client_socket.connect((ip, port))
                self.is_connected = True
                
                # Update UI
                self.status_label.config(text=f"Status: Connected to {ip}:{port}", 
                                         foreground="green")
                self.connect_btn.config(text="Disconnect")
                self.delete_btn.config(state=tk.NORMAL)
                self.request_btn.config(state=tk.NORMAL)
                self.memory_btn.config(state=tk.NORMAL)
                self.verify_btn.config(state=tk.NORMAL)
                self.ip_entry.config(state=tk.DISABLED)
                self.port_entry.config(state=tk.DISABLED)
                
                self.log_message(f"✓ Successfully connected to {ip}:{port}")
                
                # Start receiving thread
                self.is_listening = True
                self.receive_thread = threading.Thread(target=self.receive_data, daemon=True)
                self.receive_thread.start()
                
                # Auto-request data on connect (after a short delay)
                self.root.after(1500, self.auto_request_flash_data)
                
            except socket.timeout:
                messagebox.showerror("Connection Error", 
                                   "Connection timeout. Make sure the modem TCP server is running.")
                self.disconnect()
            except ConnectionRefusedError:
                messagebox.showerror("Connection Error", 
                                   "Connection refused. The modem may not be listening on this port.")
                self.disconnect()
            except Exception as e:
                messagebox.showerror("Connection Error", f"Failed to connect: {str(e)}")
                self.disconnect()
                
        except ValueError:
            messagebox.showerror("Invalid Input", "Port must be a valid number")
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed to initialize: {str(e)}")
            self.disconnect()
    
    def auto_request_flash_data(self):
        """Automatically request flash data after connection"""
        if self.is_connected:
            self.log_message("Auto-requesting flash data...")
            self.request_data()
            
    def receive_data(self):
        buffer = ""
        while self.is_listening and self.client_socket:
            try:
                data = self.client_socket.recv(4096)
                
                if not data:
                    self.log_message("Connection closed by remote host")
                    break
                    
                # Decode and process data
                buffer += data.decode('utf-8', errors='ignore')
                
                # Process complete lines
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip()
                    if line:
                        self.root.after(0, self.process_message, line)
                        
            except socket.timeout:
                continue
            except Exception as e:
                if self.is_listening:
                    self.log_message(f"Receive error: {str(e)}")
                break
                
        # Connection lost
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
            self.client_socket = None
            self.root.after(0, self.update_disconnected_status)
            
    def process_message(self, message):
        timestamp = time.strftime("%H:%M:%S")
        
        # Check for verification report markers
        if "VERIFICATION REPORT" in message:
            self.is_receiving_verify = True
            formatted_msg = f"\n{'='*80}\n[{timestamp}] 🔍 {message}\n{'='*80}\n"
            self.data_display.insert(tk.END, formatted_msg, "verify_info")
            self.data_display.see(tk.END)
            return
            
        elif "END VERIFICATION" in message:
            self.is_receiving_verify = False
            formatted_msg = f"{'='*80}\n[{timestamp}] ✓ {message}\n{'='*80}\n\n"
            self.data_display.insert(tk.END, formatted_msg, "verify_info")
            self.data_display.see(tk.END)
            return
        
        # Display verification info in highlighted format
        if self.is_receiving_verify:
            formatted_msg = f"[{timestamp}] 🔍 {message}\n"
            self.data_display.insert(tk.END, formatted_msg, "verify_info")
            self.data_display.see(tk.END)
            return
        
        # Check for memory status markers
        if "MEMORY STATUS" in message:
            self.is_receiving_memory = True
            formatted_msg = f"\n{'='*80}\n[{timestamp}] 💾 {message}\n{'='*80}\n"
            self.data_display.insert(tk.END, formatted_msg, "memory_info")
            self.data_display.see(tk.END)
            return
            
        elif "END STATUS" in message:
            self.is_receiving_memory = False
            formatted_msg = f"{'='*80}\n[{timestamp}] ✓ {message}\n{'='*80}\n\n"
            self.data_display.insert(tk.END, formatted_msg, "memory_info")
            self.data_display.see(tk.END)
            return
        
        # Display memory info in highlighted format
        if self.is_receiving_memory:
            formatted_msg = f"[{timestamp}] 📊 {message}\n"
            self.data_display.insert(tk.END, formatted_msg, "memory_info")
            self.data_display.see(tk.END)
            return
        
        # Check for flash data markers
        if "START OF FLASH DATA" in message:
            self.is_receiving_flash = True
            self.flash_record_count = 0
            formatted_msg = f"\n{'='*80}\n[{timestamp}] 📦 {message}\n{'='*80}\n"
            self.data_display.insert(tk.END, formatted_msg, "flash_marker")
            self.data_display.see(tk.END)
            return
            
        elif "END OF FLASH DATA" in message:
            self.is_receiving_flash = False
            formatted_msg = f"{'='*80}\n[{timestamp}] ✓ {message}\n{'='*80}\n\n"
            self.data_display.insert(tk.END, formatted_msg, "flash_marker")
            self.data_display.see(tk.END)
            self.flash_count_label.config(text=f"Flash Records: {self.flash_record_count}")
            return
        
        # Count flash records
        if self.is_receiving_flash:
            self.flash_record_count += 1
        
        # Regular message processing
        self.message_count += 1
        
        # Format and display message
        formatted_msg = f"[{timestamp}] {message}\n"
        self.data_display.insert(tk.END, formatted_msg, "data")
        self.data_display.see(tk.END)
        
        # Update statistics
        self.msg_count_label.config(text=f"Messages Received: {self.message_count}")
        self.last_msg_label.config(text=f"Last Message: {timestamp}")
        
    def log_message(self, message):
        timestamp = time.strftime("%H:%M:%S")
        formatted_msg = f"[{timestamp}] ℹ️ {message}\n"
        self.data_display.insert(tk.END, formatted_msg, "log")
        self.data_display.see(tk.END)
    
    def log_command(self, command):
        timestamp = time.strftime("%H:%M:%S")
        formatted_msg = f"[{timestamp}] ➤ COMMAND SENT: {command}\n"
        self.data_display.insert(tk.END, formatted_msg, "command")
        self.data_display.see(tk.END)
        
    def delete_flash(self):
        if not self.client_socket:
            messagebox.showwarning("Not Connected", 
                                   "No active connection to send delete command")
            return
            
        result = messagebox.askyesno("Confirm Delete", 
                                     "Are you sure you want to delete all flash data on Arduino?\n\n"
                                     "This action cannot be undone!")
        if result:
            try:
                # Send delete command (Arduino accepts both formats)
                self.client_socket.sendall(b"DELETE\n")
                self.log_command("DELETE")
                self.log_message("Delete command sent to Arduino")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send delete command: {str(e)}")
                
    def request_data(self):
        if not self.client_socket:
            messagebox.showwarning("Not Connected", 
                                   "No active connection to request data")
            return
            
        try:
            # Send request command (Arduino accepts both formats)
            self.client_socket.sendall(b"SEND\n")
            self.log_command("SEND (Request Flash Data)")
            self.log_message("Requesting all flash data from Arduino...")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send request: {str(e)}")
    
    def request_memory_status(self):
        """Request memory/flash usage status from Arduino"""
        if not self.client_socket:
            messagebox.showwarning("Not Connected", 
                                   "No active connection to request memory status")
            return
            
        try:
            # Send memory status command
            self.client_socket.sendall(b"MEMORY\n")
            self.log_command("MEMORY (Request Memory Status)")
            self.log_message("Requesting flash memory status from Arduino...")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send memory request: {str(e)}")
    
    def verify_data(self):
        """Request data integrity verification from Arduino"""
        if not self.client_socket:
            messagebox.showwarning("Not Connected", 
                                   "No active connection to verify data")
            return
            
        try:
            # Send verify command
            self.client_socket.sendall(b"VERIFY\n")
            self.log_command("VERIFY (Check Data Integrity)")
            self.log_message("Requesting data integrity verification from Arduino...")
            self.log_message("This may take a moment for large datasets...")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to send verify request: {str(e)}")
    
    def save_to_file(self):
        """Save all displayed data to a text file"""
        content = self.data_display.get(1.0, tk.END)
        
        if not content.strip():
            messagebox.showinfo("No Data", "No data to save")
            return
        
        # Open file dialog
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"arduino_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(content)
                messagebox.showinfo("Success", f"Data saved to:\n{filename}")
                self.log_message(f"Data saved to file: {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {str(e)}")
                
    def clear_display(self):
        self.data_display.delete(1.0, tk.END)
        self.message_count = 0
        self.flash_record_count = 0
        self.msg_count_label.config(text="Messages Received: 0")
        self.flash_count_label.config(text="Flash Records: 0")
        self.last_msg_label.config(text="Last Message: None")
        
    def disconnect(self):
        self.is_listening = False
        self.is_connected = False
        
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
            self.client_socket = None
            
        # Update UI
        self.status_label.config(text="Status: Disconnected", foreground="red")
        self.connect_btn.config(text="Connect to Modem")
        self.delete_btn.config(state=tk.DISABLED)
        self.request_btn.config(state=tk.DISABLED)
        self.memory_btn.config(state=tk.DISABLED)
        self.verify_btn.config(state=tk.DISABLED)
        self.ip_entry.config(state=tk.NORMAL)
        self.port_entry.config(state=tk.NORMAL)
        
        self.log_message("Disconnected from modem")
    
    def update_disconnected_status(self):
        self.status_label.config(text="Status: Connection lost", 
                                 foreground="orange")
        
    def on_closing(self):
        if self.is_connected:
            if messagebox.askokcancel("Quit", "Disconnect and close application?"):
                self.disconnect()
                self.root.destroy()
        else:
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = TCPServerGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()