# VEER AI – Offline Hindi Voice Assistant (Core Edition)

Official companion repository for the *Circuit Cellar* article on building a 100% offline, deterministic Hindi voice assistant on Raspberry Pi 4 using Vosk (STT), Piper (neural TTS), ALSA, and `gpiozero`.

> **Want the Complete Plug-and-Play Kit?** https://whop.com/veer-ai-bb9f/veer-ai-master-file/ 
> This repository contains the core educational codebase to recreate VEER AI from scratch. If you want the **VEER AI Pro Kit**—featuring a one-command automated installer (`setup.sh`), `systemd` auto-start, Hindi calculator, multiplication tables (*पाड़ा*), timers, alarms, reminders, relative calendar math, local MP3/WAV music player, `config_data.json`, and troubleshooting guide—get it here: **[VEER AI Pro Kit on Whop]([YOUR_WHOP_LINK])**

## Core Features
- Wake word: `"Veer"` / `"वीर"`
- Offline Hindi speech recognition (`vosk-model-small-hi-0.22` at 44,100 Hz)
- Persistent Piper-to-ALSA neural Hindi TTS (`hi_IN-pratham-medium.onnx` at 22,050 Hz)
- Acoustic self-echo rejection and Hindi filler/stutter normalization
- GPIO LED control (BCM Pin 17) and offline time, date, and day queries

## Quick Setup (Raspberry Pi 4 / Ubuntu)
1. Install system dependencies:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv python3-pip alsa-utils wget unzip
