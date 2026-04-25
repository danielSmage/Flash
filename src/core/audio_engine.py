import time
import threading
import numpy as np
import pygame
from .state import state

class AudioEngine:
    """Handles high-precision audio generation and metronome playback."""
    
    def __init__(self):
        pygame.mixer.init()
        self.metronome_sound = self._generate_sine_wave(600, 0.05)
        self.notification_sound = self._generate_sine_wave(880, 0.15)

    def _generate_sine_wave(self, frequency: float, duration: float, volume: float = 1.0) -> pygame.mixer.Sound:
        sample_rate = 44100
        t = np.linspace(0, duration, int(sample_rate * duration), False)
        wave = np.sin(frequency * t * 2 * np.pi)
        
        # Apply anti-aliasing fade
        fadeout = np.linspace(1.0, 0.0, int(sample_rate * 0.01))
        wave[-len(fadeout):] *= fadeout
        
        audio = np.int16(wave * 32767 * volume)
        stereo_audio = np.empty((audio.size, 2), dtype=np.int16)
        stereo_audio[:, 0] = audio
        stereo_audio[:, 1] = audio
        return pygame.sndarray.make_sound(stereo_audio)

    def play_notification(self):
        """Plays a short completion tone."""
        self.notification_sound.set_volume(state.volume)
        self.notification_sound.play()

    def run_metronome(self):
        """Continuous loop for the metronome beat."""
        while True:
            if state.running:
                beat_interval = 60.0 / state.bpm
                start_time = time.time()
                
                self.metronome_sound.set_volume(state.volume)
                self.metronome_sound.play()
                
                # Active waiting for high precision
                while time.time() - start_time < beat_interval:
                    if not state.running:
                        break
                    time.sleep(0.001)
            else:
                time.sleep(0.1)

audio_engine = AudioEngine()
