import time
import datetime
import os
import re
import cv2
import mss
import numpy as np
import pytesseract
from .state import state, CONFIG
from .audio_engine import audio_engine

class VisionEngine:
    """Processes screen captures and extracts performance data via OCR."""
    
    def __init__(self):
        pytesseract.pytesseract.tesseract_cmd = CONFIG["TESSERACT_PATH"]

    def _save_data(self, accuracy: float, score: int):
        path = CONFIG["OBSIDIAN_PATH"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        entry = f"""---
timestamp: {datetime.datetime.now().isoformat()}
hw_polling: {state.polling_rate}
hw_dpi: {state.dpi}
game_sens: {state.sensibilidade}
final_bpm: {state.bpm}
accuracy: {accuracy}
score: {score}
---

"""
        with open(path, 'a', encoding='utf-8') as f:
            f.write(entry)
        
        if state.app:
            state.app.log("Metrics persisted to Obsidian.")

    def process_results(self, sct, box):
        """Extracts score and accuracy from the results screen."""
        if state.app: state.app.log("Scanning results...")
        
        screenshot = np.array(sct.grab(box))
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2GRAY)
        processed = cv2.convertScaleAbs(gray, alpha=1.5, beta=0)
        
        text = pytesseract.image_to_string(processed, config='--oem 3 --psm 6')
        
        score_match = re.search(r'(?i)score\s*[:\n]*\s*([\d,.]+)', text)
        acc_match = re.search(r'(?i)acc(?:uracy)?\s*[:\n]*\s*([\d,.]+)', text) or re.search(r'([\d,.]+)\s*%', text)
        
        if score_match and acc_match:
            try:
                score = int(score_match.group(1).replace(',', '').replace('.', ''))
                accuracy = float(acc_match.group(1).replace(',', '.'))
                
                state.last_score = score
                state.last_accuracy = accuracy
                
                # Adaptive BPM logic
                if accuracy == 100.0:
                    state.bpm += 5
                elif accuracy < 97.0:
                    state.bpm -= 3
                
                self._save_data(accuracy, score)
                audio_engine.play_notification()
                
                if state.app:
                    state.app.update_metrics()
                    state.app.log(f"Detected: {accuracy}% | Score: {score}")
            except ValueError:
                if state.app: state.app.log("Failed to parse numeric data from OCR.")
        else:
            if state.app: state.app.log("Results not found. Retrying...")

    def monitor_gameplay(self):
        """Monitors game state to trigger OCR and handle auto-stop."""
        with mss.mss() as sct:
            mon = sct.monitors[1]
            w, h = 800, 600
            box = {
                "top": mon["top"] + (mon["height"] - h) // 2,
                "left": mon["left"] + (mon["width"] - w) // 2,
                "width": w, "height": h
            }
            
            last_frame = None
            stationary_time = None
            ocr_triggered = False
            
            while True:
                if state.running:
                    raw = np.array(sct.grab(box))
                    gray = cv2.cvtColor(raw, cv2.COLOR_BGRA2GRAY)
                    
                    # Auto-stop on transition (dark screen)
                    if np.mean(gray) < 10:
                        state.running = False
                        if state.app:
                            state.app.log("Transition detected. Metronome stopped.")
                            state.app.sync_ui()
                        continue

                    blur = cv2.GaussianBlur(gray, (21, 21), 0)
                    if last_frame is None:
                        last_frame = blur
                        continue
                    
                    delta = cv2.absdiff(last_frame, blur)
                    thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
                    last_frame = blur
                    
                    if np.sum(thresh) > 10000: # Moving
                        stationary_time = None
                        ocr_triggered = False
                    else: # Stationary
                        if stationary_time is None:
                            stationary_time = time.time()
                        
                        if time.time() - stationary_time > 2.0 and not ocr_triggered:
                            self.process_results(sct, box)
                            ocr_triggered = True
                    
                    time.sleep(0.1)
                else:
                    time.sleep(0.5)

vision_engine = VisionEngine()
