import socket
import threading
import tkinter as tk
from tkinter import scrolledtext
from tkinter import messagebox

class TCPClientGUI:
    def __init__(self, master):
        self.master = master
        self.master.title("TCP Client")
        self.master.geometry("600x500")

        self.client_socket = None
        self.connected = False

        # Connection frame
        connection_frame = tk.Frame(master)
        connection_frame.pack(pady=10)

        tk.Label(connection_frame, text="Host:").grid(row=0, column=0, padx=5)
        self.host_entry = tk.Entry(connection_frame, width=20)
        self.host_entry.insert(0, "10.217.84.96")
        self.host_entry.grid(row=0, column=1, padx=5)

        tk.Label(connection_frame, text="Port:").grid(row=0, column=2, padx=5)
        self.port_entry = tk.Entry(connection_frame, width=10)
        self.port_entry.insert(0, "8071")
        self.port_entry.grid(row=0, column=3, padx=5)

        self.connect_button = tk.Button(connection_frame, text="Connect", command=self.toggle_connection)
        self.connect_button.grid(row=0, column=4, padx=10)

        # Status label
        self.status_label = tk.Label(master, text="Disconnected", fg="red")
        self.status_label.pack()

        # Received data area
        tk.Label(master, text="Received Data:").pack(pady=(10, 0))
        self.received_text = scrolledtext.ScrolledText(master, height=15, width=70, state=tk.DISABLED)
        self.received_text.pack(padx=10, pady=5)

        # Send data frame
        send_frame = tk.Frame(master)
        send_frame.pack(pady=10, fill=tk.X, padx=10)

        tk.Label(send_frame, text="Send:").pack(side=tk.LEFT, padx=(0, 5))
        self.send_entry = tk.Entry(send_frame, width=50)
        self.send_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.send_entry.bind('<Return>', lambda e: self.send_data())

        self.send_button = tk.Button(send_frame, text="Send", command=self.send_data, state=tk.DISABLED)
        self.send_button.pack(side=tk.LEFT, padx=(5, 0))

        # Clear button
        tk.Button(master, text="Clear", command=self.clear_received).pack(pady=5)

        # Handle window closing
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)

    def toggle_connection(self):
        if not self.connected:
            self.connect()
        else:
            self.disconnect()

    def connect(self):
        try:
            host = self.host_entry.get()
            port = int(self.port_entry.get())

            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.settimeout(5)
            self.client_socket.connect((host, port))
            self.client_socket.settimeout(10)

            self.connected = True
            self.status_label.config(text=f"Connected to {host}:{port}", fg="green")
            self.connect_button.config(text="Disconnect")
            self.send_button.config(state=tk.NORMAL)
            self.host_entry.config(state=tk.DISABLED)
            self.port_entry.config(state=tk.DISABLED)

            # Start receiving thread
            receive_thread = threading.Thread(target=self.receive_data, daemon=True)
            receive_thread.start()

            self.append_received(f"Connected to {host}:{port}\n", "system")

        except socket.timeout:
            messagebox.showerror("Connection Error", "Connection timed out")
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed to connect: {str(e)}")

    def disconnect(self):
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass

        self.connected = False
        self.status_label.config(text="Disconnected", fg="red")
        self.connect_button.config(text="Connect")
        self.send_button.config(state=tk.DISABLED)
        self.host_entry.config(state=tk.NORMAL)
        self.port_entry.config(state=tk.NORMAL)

        self.append_received("Disconnected\n", "system")

    def receive_data(self):
        while self.connected:
            try:
                data = self.client_socket.recv(1024)
                if not data:
                    self.master.after(0, self.disconnect)
                    break

                received_msg = data.decode('utf-8', errors='ignore')
                self.append_received(f"< {received_msg}", "received")

            except socket.timeout:
                continue
            except Exception as e:
                if self.connected:
                    self.append_received(f"Receive error: {str(e)}\n", "error")
                    self.master.after(0, self.disconnect)
                break

    def send_data(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect to server first")
            return

        message = self.send_entry.get()
        if not message:
            return

        try:
            self.client_socket.send(message.encode('utf-8'))
            self.append_received(f"> {message}", "sent")
            self.send_entry.delete(0, tk.END)
        except Exception as e:
            messagebox.showerror("Send Error", f"Failed to send: {str(e)}")
            self.disconnect()

    def append_received(self, text, msg_type="received"):
        self.received_text.config(state=tk.NORMAL)

        if msg_type == "system":
            self.received_text.tag_config("system", foreground="blue")
            self.received_text.insert(tk.END, text, "system")
        elif msg_type == "error":
            self.received_text.tag_config("error", foreground="red")
            self.received_text.insert(tk.END, text, "error")
        elif msg_type == "sent":
            self.received_text.tag_config("sent", foreground="green")
            self.received_text.insert(tk.END, text + "\n", "sent")
        else:
            self.received_text.insert(tk.END, text + "\n")

        self.received_text.config(state=tk.DISABLED)
        self.received_text.see(tk.END)

    def clear_received(self):
        self.received_text.config(state=tk.NORMAL)
        self.received_text.delete(1.0, tk.END)
        self.received_text.config(state=tk.DISABLED)

    def on_closing(self):
        if self.connected:
            self.disconnect()
        self.master.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = TCPClientGUI(root)
    root.mainloop()