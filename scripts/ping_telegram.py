# scripts/ping_telegram.py
# Quick connectivity/secrets test for Telegram in Actions.
import os
from utils.notifier import notify_start, notify_success, notify_failure

print("TELEGRAM_BOT_TOKEN set:", bool(os.environ.get("TELEGRAM_BOT_TOKEN")))
print("TELEGRAM_CHAT_ID set:", bool(os.environ.get("TELEGRAM_CHAT_ID")))

try:
    notify_start("diagnostic", os.environ.get("APPLY","false"))
    notify_success(["Ping OK", "This is a diagnostic message."])
    print("Sent start/success messages (check Telegram).");
except Exception as e:
    notify_failure("Notifier exception", str(e))
    raise
