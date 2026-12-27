import os
import re
import time
import difflib
import subprocess
import webbrowser
import datetime
from builtins import Exception
from collections import deque
from chat_core import ChatBackendError, ask_ollama, new_history
from urllib.parse import quote_plus

import numpy as np
import sounddevice as sd
import pyttsx3
import pyautogui
from faster_whisper import WhisperModel

# ---------------- CONFIG ----------------
SAMPLE_RATE = 16000
CHUNK = 1280                      # 80 ms
PRE_ROLL_CHUNKS = 6               # keep ~0.5 s before speech starts
SILENCE_CHUNKS = 11               # ~0.9 s of silence ends a phrase
MAX_CHUNKS = 125                  # 10 s max per phrase
WAKE_VARIANTS = {"edith", "edit", "edie", "edy", "edyth", "eddith", "edeth", "adith"}

threshold = 500                   # set automatically in calibrate()
pyautogui.FAILSAFE = True         # slam mouse into a screen corner to abort

APPS = {
    "chrome": "chrome", "google chrome": "chrome", "edge": "msedge",
    "firefox": "firefox", "notepad": "notepad", "calculator": "calc",
    "paint": "mspaint", "command prompt": "cmd", "terminal": "cmd",
    "file explorer": "explorer", "explorer": "explorer",
    "task manager": "taskmgr", "settings": "ms-settings:",
    "vs code": "code", "visual studio code": "code", "word": "winword",
    "excel": "excel", "powerpoint": "powerpnt", "spotify": "spotify",
}
PROCESSES = {
    "chrome": "chrome.exe", "google chrome": "chrome.exe", "edge": "msedge.exe",
    "firefox": "firefox.exe", "notepad": "notepad.exe", "spotify": "spotify.exe",
    "vs code": "Code.exe", "visual studio code": "Code.exe",
    "word": "WINWORD.EXE", "excel": "EXCEL.EXE", "calculator": "CalculatorApp.exe",
}
SITES = {
    "youtube": "https://www.youtube.com", "gmail": "https://mail.google.com",
    "google": "https://www.google.com", "github": "https://github.com",
    "whatsapp": "https://web.whatsapp.com", "maps": "https://maps.google.com",
}

# ---------------- MODELS ----------------
print("🔄 Loading Whisper...")
whisper = WhisperModel("tiny", device="cpu", compute_type="int8")
chat_history = new_history()

# ---------------- VOICE OUTPUT ----------------
def speak(text):
    print(f"🤖 Edith: {text}")
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 160)
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        print("TTS error:", e)

# ---------------- AUDIO INPUT ----------------
def calibrate(stream):
    global threshold
    levels = [np.abs(stream.read(CHUNK)[0]).max() for _ in range(15)]
    threshold = max(400, int(np.mean(levels) * 3))
    print(f"🎚️ Speech threshold: {threshold}")

def drain(stream):
    while stream.read_available >= CHUNK:
        stream.read(CHUNK)

def listen_utterance(stream, wait_timeout=None):
    """Wait for speech, record until silence, return float32 audio (or None)."""
    pre = deque(maxlen=PRE_ROLL_CHUNKS)
    frames, started, silent = [], False, 0
    t0 = time.time()
    while True:
        data, _ = stream.read(CHUNK)
        chunk = data[:, 0].copy()
        loud = np.abs(chunk).max() > threshold
        if not started:
            pre.append(chunk)
            if loud:
                started, frames, silent = True, list(pre), 0
            elif wait_timeout and time.time() - t0 > wait_timeout:
                return None
        else:
            frames.append(chunk)
            silent = 0 if loud else silent + 1
            if silent >= SILENCE_CHUNKS or len(frames) >= MAX_CHUNKS:
                break
    audio = np.concatenate(frames).astype(np.float32) / 32768.0
    return audio if len(audio) > 0.4 * SAMPLE_RATE else None

def transcribe(audio):
    segments, _ = whisper.transcribe(
        audio, language="en", beam_size=1, vad_filter=True,
        initial_prompt="Hey Edith, open Chrome.")
    return " ".join(s.text for s in segments).strip()

# ---------------- WAKE WORD ----------------
def split_wake(text):
    """Return (heard_wake_word, rest_of_sentence)."""
    words = re.findall(r"[\w']+", text.lower())
    for i, w in enumerate(words[:3]):
        if w in WAKE_VARIANTS or difflib.get_close_matches(w, ["edith"], n=1, cutoff=0.75):
            return True, " ".join(words[i + 1:])
    return False, ""

# ---------------- ACTIONS ----------------
def confirm(question, stream):
    speak(f"{question} Say yes to confirm.")
    drain(stream)
    audio = listen_utterance(stream, wait_timeout=6)
    if audio is None:
        return False
    ans = transcribe(audio).lower()
    return any(w in ans for w in ("yes", "confirm", "do it", "go ahead", "yeah"))

def open_app(name):
    target = APPS.get(name)
    if target:
        subprocess.Popen(f'start "" {target}', shell=True)
    else:  # any installed app: use Windows search
        pyautogui.press("win")
        time.sleep(0.7)
        pyautogui.write(name, interval=0.03)
        time.sleep(0.9)
        pyautogui.press("enter")
    return f"Opening {name}."

def ask_llm(text):
    try:
        return ask_ollama(text, chat_history)
    except ChatBackendError as e:
        return f"I couldn't reach Ollama. {e}"

def handle(cmd, stream):
    """Returns (reply, should_quit)."""
    cmd = re.sub(r"[^\w\s\.\-']", "", cmd.lower()).strip()
    if not cmd:
        return "I'm listening.", False

    if cmd in ("stop", "exit", "quit", "goodbye", "go to sleep", "shut down edith"):
        return "Goodbye.", True

    m = re.match(r"^(open|launch|start)\s+(.+)$", cmd)
    if m:
        target = re.sub(r"^(the|my)\s+", "", m.group(2).strip())
        if target in SITES:
            webbrowser.open(SITES[target]); return f"Opening {target}.", False
        if "." in target and " " not in target:
            webbrowser.open("https://" + target); return f"Opening {target}.", False
        return open_app(target), False

    m = re.match(r"^(close|quit|kill)\s+(.+)$", cmd)
    if m:
        name = m.group(2).strip()
        proc = PROCESSES.get(name)
        if not proc:
            return f"I don't know how to close {name}.", False
        if confirm(f"Close {name}? Unsaved work may be lost.", stream):
            subprocess.run(f"taskkill /f /im {proc}", shell=True, capture_output=True)
            return f"Closed {name}.", False
        return "Cancelled.", False

    m = re.match(r"^(search|google|look up)\s+(for\s+)?(.+)$", cmd)
    if m:
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(m.group(3)))
        return f"Searching for {m.group(3)}.", False

    m = re.match(r"^play\s+(.+?)(\s+on youtube)?$", cmd)
    if m:
        webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(m.group(1)))
        return f"Searching YouTube for {m.group(1)}.", False

    if "volume up" in cmd or "louder" in cmd:
        pyautogui.press("volumeup", presses=5); return "Volume up.", False
    if "volume down" in cmd or "quieter" in cmd:
        pyautogui.press("volumedown", presses=5); return "Volume down.", False
    if cmd in ("mute", "unmute") or "mute" in cmd.split():
        pyautogui.press("volumemute"); return "Done.", False

    if "screenshot" in cmd:
        path = os.path.join(os.path.expanduser("~"), "Pictures", f"edith_{int(time.time())}.png")
        pyautogui.screenshot(path); return "Screenshot saved to your Pictures folder.", False

    if "new tab" in cmd:
        pyautogui.hotkey("ctrl", "t"); return "New tab.", False
    if "close tab" in cmd:
        pyautogui.hotkey("ctrl", "w"); return "Tab closed.", False
    if "minimize all" in cmd or "show desktop" in cmd:
        pyautogui.hotkey("win", "d"); return "Done.", False

    m = re.match(r"^type\s+(.+)$", cmd)
    if m:
        time.sleep(0.5); pyautogui.write(m.group(1), interval=0.02); return "Typed.", False

    if "lock" in cmd and ("computer" in cmd or "screen" in cmd or "pc" in cmd):
        subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True); return "Locking.", False

    if re.search(r"\b(shutdown|shut down|restart)\b", cmd) and "computer" in cmd or "pc" in cmd.split():
        restart = "restart" in cmd
        if confirm(f"{'Restart' if restart else 'Shut down'} the computer?", stream):
            subprocess.run(f"shutdown {'/r' if restart else '/s'} /t 5", shell=True)
            return "Okay, see you soon.", False
        return "Cancelled.", False

    m = re.match(r"^run (command|shell)\s+(.+)$", cmd)
    if m:
        shell_cmd = m.group(2)
        if confirm(f"Run the command: {shell_cmd}?", stream):
            try:
                r = subprocess.run(shell_cmd, shell=True, capture_output=True, text=True, timeout=20)
                out = (r.stdout or r.stderr).strip()[:200]
                return out or "Command finished.", False
            except Exception as e:
                return f"Command failed: {e}", False
        return "Cancelled.", False

    if "time" in cmd and ("what" in cmd or "tell" in cmd):
        return datetime.datetime.now().strftime("It's %I:%M %p."), False
    if "date" in cmd or "what day" in cmd:
        return datetime.datetime.now().strftime("Today is %A, %B %d."), False

    return ask_llm(cmd), False   # everything else: chat with Ollama

# ---------------- MAIN LOOP ----------------
def main():
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK) as stream:
        calibrate(stream)
        speak("Edith online.")
        print("🎧 Say 'Edith, open Chrome'  (Ctrl+C to quit)\n")
        try:
            while True:
                audio = listen_utterance(stream)
                if audio is None:
                    continue
                text = transcribe(audio)
                heard, rest = split_wake(text)
                if not heard:
                    continue
                print(f"🗣️ You: {text}")

                if not rest:                      # only the name was said
                    speak("Yes?")
                    drain(stream)
                    audio = listen_utterance(stream, wait_timeout=6)
                    if audio is None:
                        continue
                    rest = transcribe(audio)
                    print(f"🗣️ You: {rest}")

                reply, quit_now = handle(rest, stream)
                speak(reply)
                drain(stream)
                if quit_now:
                    break
        except KeyboardInterrupt:
            print("\n👋 Bye")

if __name__ == "__main__":
    main()