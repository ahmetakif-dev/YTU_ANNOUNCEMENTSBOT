import os
import json
import requests
import urllib3
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Suppress missing SSL certificate warnings on .edu.tr subdomains
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Load environment variables from the .env file during local testing (GitHub Actions uses Secrets)
load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
TARGETS_FILE = "targets.json"
STATE_FILE = "state.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def load_json(file_path, default):
    """Reads the specified JSON file; returns the default value if the file does not exist yet."""
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(file_path, data):
    """Writes updated data to the JSON file while preserving non-ASCII characters."""
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def send_telegram_message(message):
    """Sends a notification to the target chat via the Telegram Bot API."""
    if not BOT_TOKEN or not CHAT_ID:
        print(f"[TEST MODE - Missing Telegram Credentials]\n{message}\n")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": True
    }
    response = requests.post(url, json=payload, timeout=10)
    response.raise_for_status()

def check_updates():
    targets = load_json(TARGETS_FILE, {})
    state = load_json(STATE_FILE, {})
    has_changes = False

    if not targets:
        print("Warning: targets.json is empty or not found.")
        return

    for site_code, info in targets.items():
        try:
            resp = requests.get(info["url"], headers=HEADERS, timeout=15, verify=False)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Capture the top (latest) announcement on the page using the CSS selector
            latest_announcement = soup.select_one(info["selector"])
            if not latest_announcement:
                print(f"[{site_code}] Warning: No announcement matched the selector.")
                continue

            # Collapse extra line breaks and whitespace in the title into a single space
            title = " ".join(latest_announcement.get_text(strip=True).split())
            link = latest_announcement.get("href", "").strip()

            # Convert relative links like /node/16768 or /duyurular/... into full URLs
            if link.startswith("/"):
                link = info["url"].rstrip("/") + link

            last_saved_link = state.get(site_code)

            # Scenario 1: If this site is being scanned for the first time, save it to state without spamming notifications
            if last_saved_link is None:
                print(f"[{site_code}] Initial record created -> {title}")
                state[site_code] = link
                has_changes = True

            # Scenario 2: If the top announcement link differs from the saved one, a new announcement has been posted
            elif link != last_saved_link:
                print(f"[{site_code}] NEW ANNOUNCEMENT DETECTED -> {title}")
                message = f"📢 [{info['name']}] New Announcement!\n\n📌 {title}\n🔗 {link}"
                send_telegram_message(message)
                state[site_code] = link
                has_changes = True

            # Scenario 3: If the link is identical, there are no updates
            else:
                print(f"[{site_code}] No new announcements.")

        except Exception as e:
            print(f"[{site_code}] Error occurred: {e}")

    # Write to disk only if an update occurred in state.json
    if has_changes:
        save_json(STATE_FILE, state)
        print("state.json updated.")

if __name__ == "__main__":
    check_updates()