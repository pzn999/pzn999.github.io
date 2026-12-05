# ------------------------------------------------------
# Trading Signals Bot v1.2 - By ChatGPT - chat: Modifica Progetto TS Bot
#   Non serve più usare lo Strumento di cattura di Windows
#   Il nuovo bottone Cattura segnale sostituisce lo Strumento di Windows
# ------------------------------------------------------

import json
import threading
from pathlib import Path

from core.watcher import start_watcher
from core.ocr import read_image
from core.parser import parse_signal
from core.calculator import calculate
from core.state import state
from core.news import has_high_impact_news
from core.hotkey import register
from execution.ctrader import execute
from ui.review import ReviewWindow
from ui.capture import CaptureWindow
from config_loader import load_config


config = load_config()
WATCH_FILE = config["watch_file"]
WATCH_JSON_FILE = config["watch_json_file"]
ACCOUNTS = config["accounts"]
LAST_SIGNAL_KEY = None
APP = None


def execute_with_account(account):
    if state["last_signal"] is None:
        print("No confirmed signal.")
        return
    calculated = calculate(state["last_signal"], account["risk"])
    execute(calculated)


def on_hotkey(account):
    execute_with_account(account)


threading.Thread(
    target=register, args=(ACCOUNTS, on_hotkey), daemon=True
).start()


def write_json(path, signal):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(signal, f, indent=4, ensure_ascii=False)


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def process_signal(path):
    global LAST_SIGNAL_KEY
    ext = Path(path).suffix.lower()

    if ext == ".json":
        signal = read_json(path)
    else:
        print("==============================")
        print(">>> PROCESS START")
        print("==============================")
        # OCR once, using the path reported by the watcher.
        text = read_image(path)
        print("===== OCR TEXT =====")
        print(repr(text))
        print("====================")
        signal = parse_signal(text)
        write_json(WATCH_JSON_FILE, signal)

    print(signal)
    signal_key = (
        signal["symbol"], signal["side"], signal["order_type"],
        signal["entry"], signal["sl"], signal["tp1"], signal["tp2"],
        signal["tp3"], signal["be"]
    )
    if signal_key == LAST_SIGNAL_KEY:
        print("Segnale duplicato ignorato")
        return

    LAST_SIGNAL_KEY = signal_key
    state["last_signal"] = signal
    news_active, news_message, news_color = has_high_impact_news(
        signal["symbol"]
    )
    # Review dialogs must be created on the Tk main thread, not by watchdog.
    APP.call_soon(lambda: ReviewWindow(
        calculate(signal, ACCOUNTS[0]["risk"]),
        news_active, news_message, news_color,
        parent=APP.root
    ).show())


print("BOT STARTED")
# Create the Tk application before starting the watcher so every popup is
# dispatched onto the same GUI thread.
APP = CaptureWindow(WATCH_FILE)
start_watcher([WATCH_FILE, WATCH_JSON_FILE], process_signal)
APP.run()
