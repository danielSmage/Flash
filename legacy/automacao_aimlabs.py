import time
import threading
import os
import datetime
import re
import numpy as np
import cv2
import mss
import pytesseract
import pygame
import customtkinter as ctk
import keyboard
from PIL import Image

# --- Configurações ---
pytesseract.pytesseract.tesseract_cmd = r'E:\Arquivos e Programas\TesseractOCR\tesseract.exe'
OBSIDIAN_FILE = r'E:\ProgramasJogos\BPMValorant\Treinos_Aimlabs\treino_diario.md'

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# --- Estado Global ---
class State:
    def __init__(self):
        self.bpm = 250
        self.running = False
        self.dpi = 800
        self.polling_rate = 1000
        self.sensibilidade = 0.42
        self.volume = 0.5
        self.last_accuracy = 0.0
        self.last_score = 0
        self.app = None

state = State()

# --- 1. Audio Engine (Geração de Sons) ---
def generate_sine_wave(frequency, duration, volume=1.0):
    sample_rate = 44100
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    wave = np.sin(frequency * t * 2 * np.pi)
    fadeout = np.linspace(1.0, 0.0, int(sample_rate * 0.01))
    wave[-len(fadeout):] *= fadeout
    audio = np.int16(wave * 32767 * volume)
    stereo_audio = np.empty((audio.size, 2), dtype=np.int16)
    stereo_audio[:, 0] = audio
    stereo_audio[:, 1] = audio
    return pygame.sndarray.make_sound(stereo_audio)

def metronome_thread():
    pygame.mixer.init()
    
    # Som do metrônomo (600Hz para ser menos agudo)
    metronome_sound = generate_sine_wave(600, 0.05)
    
    while True:
        if state.running:
            sleep_time = 60.0 / state.bpm
            start_time = time.time()
            
            metronome_sound.set_volume(state.volume)
            metronome_sound.play()
            
            while time.time() - start_time < sleep_time:
                if not state.running:
                    break
                time.sleep(0.001)
        else:
            time.sleep(0.1)

# Som de conclusão (OCR finalizado)
def play_completion_sound():
    threading.Thread(target=lambda: generate_sine_wave(880, 0.2, state.volume).play(), daemon=True).start()

# --- 2. Integração Obsidian ---
def save_to_obsidian(accuracy, score):
    os.makedirs(os.path.dirname(OBSIDIAN_FILE), exist_ok=True)
    content = f"""---
data: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
polling_rate: {state.polling_rate}
dpi: {state.dpi}
sensibilidade: {state.sensibilidade}
bpm_atingido: {state.bpm}
accuracy: {accuracy}
score: {score}
---

"""
    with open(OBSIDIAN_FILE, 'a', encoding='utf-8') as f:
        f.write(content)
    if state.app: state.app.log("Resultados salvos no Obsidian.")

# --- 3. Visão Computacional ---
def process_ocr(sct, ocr_box):
    if state.app: state.app.log("Capturando resultados (OCR)...")
    
    img = np.array(sct.grab(ocr_box))
    gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
    gray = cv2.convertScaleAbs(gray, alpha=1.5, beta=0)
    
    custom_config = r'--oem 3 --psm 6'
    text = pytesseract.image_to_string(gray, config=custom_config)
    
    score_match = re.search(r'(?i)score\s*[:\n]*\s*([\d,.]+)', text)
    acc_match = re.search(r'(?i)acc(?:uracy)?\s*[:\n]*\s*([\d,.]+)', text)
    
    if not acc_match:
        acc_match = re.search(r'([\d,.]+)\s*%', text)
        
    if score_match and acc_match:
        try:
            score_str = score_match.group(1).replace(',', '').replace('.', '')
            acc_str = acc_match.group(1).replace(',', '.')
            
            score = int(score_str)
            accuracy = float(acc_str)
            
            state.last_score = score
            state.last_accuracy = accuracy
            
            if accuracy == 100.0:
                state.bpm += 5
            elif accuracy < 97.0:
                state.bpm -= 3
            
            save_to_obsidian(accuracy, score)
            play_completion_sound()
            
            if state.app:
                state.app.update_metrics()
                state.app.log(f"Lido: {accuracy}% | Score: {score}")
                
        except ValueError:
            if state.app: state.app.log("Erro ao converter valores do OCR.")
    else:
        if state.app: state.app.log("Aguardando tela de resultados...")

def screen_processing():
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        w, h = 800, 600
        left = monitor["left"] + (monitor["width"] - w) // 2
        top = monitor["top"] + (monitor["height"] - h) // 2
        center_box = {"top": top, "left": left, "width": w, "height": h}
        
        last_frame = None
        no_movement_start = None
        ocr_done = False
        
        while True:
            if state.running:
                img = np.array(sct.grab(center_box))
                gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
                
                # Detecção de Tela Preta (Transição)
                mean_intensity = np.mean(gray)
                if mean_intensity < 10: # Limiar de tela escura
                    state.running = False
                    if state.app: 
                        state.app.log("Tela preta detectada! Metrônomo parado automaticamente.")
                        state.app.update_toggle_btn()
                    continue

                gray_blur = cv2.GaussianBlur(gray, (21, 21), 0)
                
                if last_frame is None:
                    last_frame = gray_blur
                    continue
                
                frame_delta = cv2.absdiff(last_frame, gray_blur)
                thresh = cv2.threshold(frame_delta, 25, 255, cv2.THRESH_BINARY)[1]
                last_frame = gray_blur
                
                movement_score = np.sum(thresh)
                is_moving = movement_score > 10000
                
                if is_moving:
                    no_movement_start = None
                    ocr_done = False
                else:
                    if no_movement_start is None:
                        no_movement_start = time.time()
                    
                    if time.time() - no_movement_start > 2.0 and not ocr_done:
                        process_ocr(sct, center_box)
                        ocr_done = True
                
                time.sleep(0.1)
            else:
                time.sleep(0.5)

# --- 4. Interface CustomTkinter ---
class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Aimlabs Training Automator Pro v2")
        self.geometry("950x600")
        
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Barra Lateral
        self.sidebar = ctk.CTkFrame(self, width=300, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        self.logo_label = ctk.CTkLabel(self.sidebar, text="CONTROLES", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.pack(padx=20, pady=(20, 30))

        # Inputs de Hardware
        self.create_input("DPI do Mouse", "dpi", str(state.dpi))
        self.create_input("Polling Rate (Hz)", "polling_rate", str(state.polling_rate))
        self.create_input("Sensibilidade In-game", "sensibilidade", str(state.sensibilidade))
        
        # BPM Entry (Novo)
        bpm_label = ctk.CTkLabel(self.sidebar, text="BPM de Treino")
        bpm_label.pack(padx=20, pady=(10, 0), anchor="w")
        self.bpm_entry = ctk.CTkEntry(self.sidebar, placeholder_text="250")
        self.bpm_entry.insert(0, str(state.bpm))
        self.bpm_entry.pack(padx=20, pady=(0, 10), fill="x")
        self.bpm_entry.bind("<FocusOut>", self.update_bpm_from_entry)
        self.bpm_entry.bind("<Return>", self.update_bpm_from_entry)

        # Volume Slider (Novo)
        self.vol_label = ctk.CTkLabel(self.sidebar, text=f"Volume Metrônomo: {int(state.volume * 100)}%")
        self.vol_label.pack(padx=20, pady=(20, 0), anchor="w")
        self.vol_slider = ctk.CTkSlider(self.sidebar, from_=0, to=1, command=self.update_volume)
        self.vol_slider.set(state.volume)
        self.vol_slider.pack(padx=20, pady=10)

        # Botão Start/Stop
        self.start_button = ctk.CTkButton(self.sidebar, text="INICIAR (F5)", fg_color="green", hover_color="#006400", 
                                        command=self.toggle_running, font=ctk.CTkFont(size=14, weight="bold"), height=45)
        self.start_button.pack(padx=20, pady=30, side="bottom")

        # Atalho Global (F5)
        keyboard.add_hotkey('F5', self.toggle_running)

        # Painel Principal
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        
        self.metrics_label = ctk.CTkLabel(self.main_frame, text="ESTATÍSTICAS DA SESSÃO", font=ctk.CTkFont(size=18, weight="bold"))
        self.metrics_label.pack(pady=20)

        self.cards_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.cards_frame.pack(fill="x", padx=20)

        self.bpm_card = self.create_metric_card("BPM ATUAL", str(state.bpm), "#1f538d")
        self.acc_card = self.create_metric_card("ÚLTIMA ACC", "0.0%", "#1f8d53")
        self.score_card = self.create_metric_card("ÚLTIMO SCORE", "0", "#8d1f1f")

        self.textbox = ctk.CTkTextbox(self.main_frame, height=150)
        self.textbox.pack(fill="both", padx=20, pady=20, expand=True)
        self.log("Sistema v2 online. Atalho F5 configurado para iniciar/parar.")

    def create_input(self, label_text, attr_name, default_val):
        label = ctk.CTkLabel(self.sidebar, text=label_text)
        label.pack(padx=20, pady=(10, 0), anchor="w")
        entry = ctk.CTkEntry(self.sidebar)
        entry.insert(0, default_val)
        entry.pack(padx=20, pady=(0, 10), fill="x")
        entry.bind("<FocusOut>", lambda e: self.update_state_from_entry(attr_name, entry))
        entry.bind("<Return>", lambda e: self.update_state_from_entry(attr_name, entry))

    def create_metric_card(self, title, value, color):
        card = ctk.CTkFrame(self.cards_frame, corner_radius=10, fg_color=color)
        card.pack(side="left", padx=10, expand=True, fill="both")
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12, weight="bold")).pack(pady=(15, 5))
        v_label = ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=36, weight="bold"))
        v_label.pack(pady=(5, 20))
        return v_label

    def update_volume(self, val):
        state.volume = float(val)
        self.vol_label.configure(text=f"Volume Metrônomo: {int(state.volume * 100)}%")

    def update_bpm_from_entry(self, event=None):
        try:
            val = int(self.bpm_entry.get())
            state.bpm = val
            self.bpm_card.configure(text=str(state.bpm))
            self.log(f"BPM ajustado para: {val}")
        except ValueError:
            self.log("Erro: BPM deve ser um número inteiro.")

    def update_state_from_entry(self, attr, entry):
        try:
            val = entry.get()
            if attr == "sensibilidade":
                setattr(state, attr, float(val))
            else:
                setattr(state, attr, int(val))
            self.log(f"{attr.capitalize()} atualizado para: {val}")
        except ValueError:
            self.log(f"Erro: Valor inválido para {attr}")

    def toggle_running(self):
        state.running = not state.running
        self.update_toggle_btn()

    def update_toggle_btn(self):
        # Atualiza a interface (thread-safe no CTk)
        if state.running:
            self.start_button.configure(text="PARAR (F5)", fg_color="red", hover_color="#8b0000")
            self.log("Automação ATIVADA.")
        else:
            self.start_button.configure(text="INICIAR (F5)", fg_color="green", hover_color="#006400")
            self.log("Automação DESATIVADA.")

    def update_metrics(self):
        self.bpm_card.configure(text=str(state.bpm))
        self.acc_card.configure(text=f"{state.last_accuracy}%")
        self.score_card.configure(text=str(state.last_score))
        self.bpm_entry.delete(0, "end")
        self.bpm_entry.insert(0, str(state.bpm))

    def log(self, message):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.textbox.insert("end", f"[{timestamp}] {message}\n")
        self.textbox.see("end")

if __name__ == "__main__":
    state.app = App()
    t_metro = threading.Thread(target=metronome_thread, daemon=True)
    t_screen = threading.Thread(target=screen_processing, daemon=True)
    t_metro.start()
    t_screen.start()
    state.app.mainloop()
