import os
import sys
import json
import queue
import time
import datetime
import subprocess
import sounddevice as sd
import vosk

# --- Hardware Abstraction (Pi GPIO with Ubuntu Desktop Fallback) ---
LED_PIN = 17
try:
    from gpiozero import LED
    light_led = LED(LED_PIN)
except Exception:
    class MockLED:
        def on(self):
            print("[GPIO MOCK] LED ON (BCM 17)")
        def off(self):
            print("[GPIO MOCK] LED OFF (BCM 17)")
    light_led = MockLED()

# --- Global Configuration & State ---
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
VOSK_MODEL_PATH = os.path.join(CURRENT_DIR, "model")
PIPER_BIN = os.path.join(CURRENT_DIR, "piper", "piper")
PIPER_MODEL = os.path.join(CURRENT_DIR, "hi_IN-pratham-medium.onnx")
ALSA_DEVICE = "default"  # Use "plug:dmix" on Pi for shared audio

SAMPLE_RATE = 44100
BLOCK_SIZE = 4096
COOLDOWN_TIME = 0.5
WAKE_WORDS = ["veer", "वीर"]

DAY_MAP = {
    "Monday": "सोमवार", "Tuesday": "मंगलवार",
    "Wednesday": "बुधवार", "Thursday": "गुरुवार",
    "Friday": "शुक्रवार", "Saturday": "शनिवार",
    "Sunday": "रविवार"
}
MONTH_MAP_HI = {
    "January": "जनवरी", "February": "फरवरी", "March": "मार्च",
    "April": "अप्रैल", "May": "मई", "June": "जून",
    "July": "जुलाई", "August": "अगस्त", "September": "सितंबर",
    "October": "अक्टूबर", "November": "नवंबर", "December": "दिसंबर"
}

audio_queue = queue.Queue()
piper_process = None
aplay_process = None
is_speaking = False
last_response_time = 0.0
last_spoken_text = ""


# --- LISTING 1: Persistent Piper-to-ALSA TTS Pipeline ---
def start_tts():
    global piper_process, aplay_process
    piper_process = subprocess.Popen(
        [PIPER_BIN, "--model", PIPER_MODEL, "--output-raw"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE
    )
    aplay_process = subprocess.Popen(
        ["aplay", "-D", ALSA_DEVICE, "-r", "22050",
         "-f", "S16_LE", "-t", "raw"],
        stdin=piper_process.stdout
    )


def speak(text):
    global is_speaking, last_response_time, last_spoken_text
    print(f"[VEER] {text}")
    last_spoken_text = text.lower()
    is_speaking = True

    with audio_queue.mutex:
        audio_queue.queue.clear()

    piper_process.stdin.write((text + "\n").encode("utf-8"))
    piper_process.stdin.flush()

    last_response_time = time.time()
    time.sleep(COOLDOWN_TIME)
    is_speaking = False


# --- LISTING 2: Hindi Speech Normalization & Stutter Filter ---
def clean_speech_text(text):
    filler_words = {
        "अ", "आ", "आँ", "अं", "हम्म", "हूं", "हूँ",
        "मतलब", "तो", "जैसे", "वो", "ना", "उह", "ओह"
    }
    return " ".join(w for w in text.split() if w not in filler_words)


def remove_stutter(text):
    cleaned = []
    previous = ""
    for word in text.split():
        if word == previous:
            continue
        cleaned.append(word)
        previous = word
    return " ".join(cleaned)


def preprocess_text(text):
    text = clean_speech_text(text)
    text = remove_stutter(text)
    return " ".join(text.split())


# --- LISTING 3: Deterministic Intent Router & GPIO Control ---
def tell_time():
    now = datetime.datetime.now()
    speak(f"अभी {now.hour} बजकर {now.minute} मिनट हुए हैं")


def tell_date():
    today = datetime.date.today()
    month_hi = MONTH_MAP_HI.get(today.strftime("%B"), "")
    speak(f"आज {today.day} {month_hi} {today.year} है")


def tell_day():
    day_hi = DAY_MAP.get(datetime.datetime.now().strftime("%A"), "")
    speak(f"आज {day_hi} है")


def process_command(text):
    light_words = ("लाइट", "बत्ती", "ट्यूबलाइट", "तुबेलाइट")

    if "चालू" in text and any(w in text for w in light_words):
        light_led.on()
        speak("लाइट चालू कर दी")
        return

    if "बंद" in text and any(w in text for w in light_words):
        light_led.off()
        speak("लाइट बंद कर दी")
        return

    if any(k in text for k in ("कितने बज", "टाइम", "समय")):
        tell_time()
        return

    if any(k in text for k in ("तारीख", "डेट")):
        tell_date()
        return

    if any(k in text for k in ("दिन", "वार", "डे")):
        tell_day()
        return

    if any(k in text for k in ("भारत", "इंडिया")) and \
       any(k in text for k in ("कैपिटल", "राजधानी")):
        speak("भारत की राजधानी नई दिल्ली है")
        return

    speak("क्षमा करें, मैं इसमें आपकी सहायता नहीं कर सकता")


# --- LISTING 4: Real-Time Vosk Loop & Self-Echo Rejection ---
def audio_callback(indata, frames, time_info, status):
    if not is_speaking:
        audio_queue.put(bytes(indata))


def shutdown():
    print("\nShutting down VEER AI safely...")
    for obj in (light_led,):
        try:
            obj.off()
        except Exception:
            pass
    for proc in (piper_process, aplay_process):
        if proc:
            try:
                proc.terminate()
            except Exception:
                pass
    sys.exit(0)


if __name__ == "__main__":
    if not os.path.exists(VOSK_MODEL_PATH):
        print("Error: Vosk model directory not found.")
        sys.exit(1)

    model = vosk.Model(VOSK_MODEL_PATH)
    recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)

    start_tts()
    print("VEER AI READY (Core Edition)")

    with sd.RawInputStream(
        samplerate=SAMPLE_RATE,
        blocksize=BLOCK_SIZE,
        dtype="int16",
        channels=1,
        callback=audio_callback
    ):
        print("Listening for wake word 'Veer'...")
        try:
            while True:
                data = audio_queue.get()
                if not recognizer.AcceptWaveform(data):
                    continue
                if is_speaking or (time.time() - last_response_time < 0.7):
                    continue

                result = json.loads(recognizer.Result())
                text = result.get("text", "").strip().lower()

                if not text:
                    continue
                if last_spoken_text and last_spoken_text in text:
                    print("Ignored self-echo")
                    continue

                print(f"[HEARD] {text}")
                words = text.split()
                if words[0] not in WAKE_WORDS:
                    print("Wake word missing")
                    continue

                command = preprocess_text(" ".join(words[1:]))
                process_command(command)

        except KeyboardInterrupt:
            shutdown()
