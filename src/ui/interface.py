import datetime
import customtkinter as ctk
import keyboard
from core.state import state

class FlashApp(ctk.CTk):
    """Modern dashboard for training orchestration."""
    
    def __init__(self):
        super().__init__()

        self.title("FLASH // Aim Performance Suite")
        self.geometry("960x620")
        
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._init_sidebar()
        self._init_main_panel()
        
        # Global Hotkey
        keyboard.add_hotkey('F5', self.toggle_session)

    def _init_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=300, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        ctk.CTkLabel(self.sidebar, text="FLASH CORE", font=ctk.CTkFont(size=24, weight="bold", family="Orbitron")).pack(pady=30)

        # Hardware Inputs
        self._create_field("MOUSE DPI", "dpi", str(state.dpi))
        self._create_field("POLLING RATE", "polling_rate", str(state.polling_rate))
        self._create_field("SENSITIVITY", "sensibilidade", str(state.sensibilidade))
        
        # BPM Control
        ctk.CTkLabel(self.sidebar, text="TARGET BPM", font=ctk.CTkFont(size=11)).pack(padx=25, pady=(15, 0), anchor="w")
        self.bpm_entry = ctk.CTkEntry(self.sidebar, height=35)
        self.bpm_entry.insert(0, str(state.bpm))
        self.bpm_entry.pack(padx=25, pady=(5, 15), fill="x")
        self.bpm_entry.bind("<FocusOut>", self._sync_bpm)
        self.bpm_entry.bind("<Return>", self._sync_bpm)

        # Volume
        self.vol_label = ctk.CTkLabel(self.sidebar, text=f"VOLUME: {int(state.volume * 100)}%", font=ctk.CTkFont(size=11))
        self.vol_label.pack(padx=25, anchor="w")
        self.vol_slider = ctk.CTkSlider(self.sidebar, from_=0, to=1, command=self._sync_volume)
        self.vol_slider.set(state.volume)
        self.vol_slider.pack(padx=20, pady=(5, 20), fill="x")

        # Action Button
        self.toggle_btn = ctk.CTkButton(self.sidebar, text="START SESSION (F5)", fg_color="#10b981", hover_color="#059669", 
                                       command=self.toggle_session, font=ctk.CTkFont(size=13, weight="bold"), height=45)
        self.toggle_btn.pack(padx=25, pady=30, side="bottom")

    def _init_main_panel(self):
        self.main_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.main_panel.grid(row=0, column=1, sticky="nsew", padx=20, pady=10)
        
        ctk.CTkLabel(self.main_panel, text="LIVE TELEMETRY", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=20)

        # Metrics Row
        self.metrics_row = ctk.CTkFrame(self.main_panel, fg_color="transparent")
        self.metrics_row.pack(fill="x", pady=10)

        self.bpm_card = self._create_card("BPM", str(state.bpm), "#1e293b")
        self.acc_card = self._create_card("ACCURACY", "0.0%", "#064e3b")
        self.score_card = self._create_card("SCORE", "0", "#450a0a")

        # Console
        self.console = ctk.CTkTextbox(self.main_panel, font=ctk.CTkFont(family="Consolas", size=12))
        self.console.pack(fill="both", padx=10, pady=20, expand=True)
        self.log("Flash Engine initialized. Ready for deployment.")

    def _create_field(self, label, attr, default):
        ctk.CTkLabel(self.sidebar, text=label, font=ctk.CTkFont(size=11)).pack(padx=25, pady=(10, 0), anchor="w")
        entry = ctk.CTkEntry(self.sidebar, height=35)
        entry.insert(0, default)
        entry.pack(padx=25, pady=(5, 10), fill="x")
        entry.bind("<FocusOut>", lambda e: self._sync_state(attr, entry))
        entry.bind("<Return>", lambda e: self._sync_state(attr, entry))

    def _create_card(self, title, value, bg):
        card = ctk.CTkFrame(self.metrics_row, fg_color=bg, corner_radius=12)
        card.pack(side="left", padx=10, expand=True, fill="both")
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=10, weight="bold")).pack(pady=(15, 0))
        val_label = ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=38, weight="bold"))
        val_label.pack(pady=(0, 20))
        return val_label

    def _sync_bpm(self, _=None):
        try:
            val = int(self.bpm_entry.get())
            state.bpm = val
            self.bpm_card.configure(text=str(val))
            self.log(f"BPM Target set to {val}")
        except ValueError:
            self.log("Invalid BPM value.")

    def _sync_volume(self, val):
        state.volume = float(val)
        self.vol_label.configure(text=f"VOLUME: {int(state.volume * 100)}%")

    def _sync_state(self, attr, entry):
        try:
            val = entry.get()
            setattr(state, attr, float(val) if attr == "sensibilidade" else int(val))
            self.log(f"Configuration {attr} updated to {val}")
        except ValueError:
            self.log(f"Update failed: {attr}")

    def toggle_session(self):
        """Toggles the metronome and vision threads."""
        state.running = not state.running
        self.sync_ui()

    def sync_ui(self):
        """Ensures UI reflects current internal state."""
        if state.running:
            self.toggle_btn.configure(text="STOP SESSION (F5)", fg_color="#ef4444", hover_color="#b91c1c")
            self.log("Session ACTIVE.")
        else:
            self.toggle_btn.configure(text="START SESSION (F5)", fg_color="#10b981", hover_color="#059669")
            self.log("Session PAUSED.")

    def update_metrics(self):
        """Refreshes cards with latest OCR data."""
        self.bpm_card.configure(text=str(state.bpm))
        self.acc_card.configure(text=f"{state.last_accuracy}%")
        self.score_card.configure(text=str(state.last_score))
        self.bpm_entry.delete(0, "end")
        self.bpm_entry.insert(0, str(state.bpm))

    def log(self, msg):
        time_str = datetime.datetime.now().strftime("%H:%M:%S")
        self.console.insert("end", f"[{time_str}] {msg}\n")
        self.console.see("end")
