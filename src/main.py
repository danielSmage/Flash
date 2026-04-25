import threading
import sys
import os

# Ensure modules are discoverable when running from the root or src directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.state import state
from core.audio_engine import audio_engine
from core.vision_engine import vision_engine
from ui.interface import FlashApp

def main():
    """Application entry point."""
    print("Initializing Flash...")
    
    # Instance the UI
    app = FlashApp()
    state.app = app
    
    # Launch background services
    services = [
        threading.Thread(target=audio_engine.run_metronome, daemon=True),
        threading.Thread(target=vision_engine.monitor_gameplay, daemon=True)
    ]
    
    for service in services:
        service.start()
    
    # Run UI Loop
    try:
        app.mainloop()
    except KeyboardInterrupt:
        print("\nShutdown signal received. Closing Flash.")
        sys.exit(0)

if __name__ == "__main__":
    main()
