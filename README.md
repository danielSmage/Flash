# FLASH // High-Precision Aim Performance Suite

![License](https://img.shields.io/badge/License-MIT-blue.svg)
![Python](https://img.shields.io/badge/Python-3.8%2B-green.svg)
![Framework](https://img.shields.io/badge/Framework-CustomTkinter-blue.svg)

**Flash** is a specialized performance orchestration tool designed for competitive FPS athletes. It integrates a high-precision, low-latency audio metronome with real-time computer vision to automate training cycles in environments like Aimlabs.

## 🚀 Key Features

- **Adaptive Metronome Engine**: A sub-millisecond precision audio engine that dynamically adjusts BPM based on real-time performance metrics.
- **Computer Vision ROI Processing**: Automated OCR pipeline that extracts accuracy and score data without impacting game frame rates (zero-injection).
- **Intelligent Session Management**: 
    - **Global Hotkey Interaction (F5)** for seamless in-game toggling.
    - **Context-Aware Auto-Stop**: Automatically pauses rhythmic feedback during game transitions or dark screens.
- **Obsidian Integration**: Automated persistence of session telemetry into Markdown/Obsidian vaults for long-term analytical tracking.

## 🛠 Architecture

The system is built on a modular, multi-threaded architecture to ensure UI responsiveness and high-precision timing:

- **Core Engine**: Handles signal generation (Sine waves) and hardware-level timing.
- **Vision Layer**: Utilizes `mss` for high-speed screen capture and `Tesseract OCR` for non-invasive data extraction.
- **UI/UX**: A modern, dark-themed dashboard built with `CustomTkinter` for a premium tactical experience.

## 📦 Installation

1. **Prerequisites**:
    - Python 3.10+
    - [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) installed and added to your path.

2. **Clone and Setup**:
    ```bash
    git clone https://github.com/youruser/flash.git
    cd flash
    pip install -r requirements.txt
    ```

3. **Configuration**:
    Update the `TESSERACT_PATH` in `src/core/state.py` if your installation directory differs.

## 🕹 Usage

1. Launch **Flash**:
    ```bash
    python src/main.py
    ```
2. Configure your **DPI** and **Sensitivity**.
3. Open your training scenario in Aimlabs.
4. Press **F5** to start the session. Flash will automatically track your performance and adjust the difficulty (BPM) in real-time.

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---
*Developed for elite performance.*
