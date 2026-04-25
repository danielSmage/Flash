import os
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class FlashState:
    """Manages the global application state and user configurations."""
    bpm: int = 250
    running: bool = False
    dpi: int = 800
    polling_rate: int = 1000
    sensibilidade: float = 0.42
    volume: float = 0.5
    last_accuracy: float = 0.0
    last_score: int = 0
    app: Optional[object] = None

# Global configuration paths
CONFIG = {
    "TESSERACT_PATH": r'E:\Arquivos e Programas\TesseractOCR\tesseract.exe',
    "OBSIDIAN_PATH": r'E:\ProgramasJogos\BPMValorant\Treinos_Aimlabs\treino_diario.md',
    "ASSETS_DIR": os.path.join(os.path.dirname(__file__), "..", "..", "assets")
}

state = FlashState()
