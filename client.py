import os
import time
import msvcrt
import requests

# Replace this with your existing Render app URL
SERVER_URL = "SERVER_URL"

POLL_INTERVAL = 1.0
REQUEST_TIMEOUT = 5


def clear_chat_screen():
    """Clear the terminal only when redrawing the live chat."""
    os.system("cls" if os.name == "nt" else "clear")


def show_users():
    try:
        users = requests.get(
            f"{SERVER_URL}/users",
            timeout=REQUEST_TIMEOUT
        ).json()

        print("\n" + "=" * 34)
        print("{:<14} {:<6} {:<12}".format("USERNAME", "AGE", "ROLE"))
        print("=" * 34)

        for user in users:
            print("{:<14} {:<6} {:<12}".format(
                user["name"], user["age"], user["role"]
            ))

        print("=" * 34)

    except requests.RequestException as error:
        print(f"Could not load users: {error}")


def fetch_chat():
    response = requests.get(
        f"{SERVER_URL}/chat",
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def render_chat(messages, current_user, typed_text=""):
    clear_chat_screen()

    print("=" * 60)
    print(f"{'EZCHAT LIVE CHAT':^60}")
    print(f"{'Signed in as ' + current_user['name']:^60}")
    print("=" * 60)

    if not messages:
        print("\nNo messages yet. Say hi!")

    for msg in messages:
        print("[{}] [{}] {}: {}".format(
            msg.get("time", "--:--"),
            msg.get("role", "user"),
            msg.get("sender", "Unknown"),
            msg.get("text", "")
        ))

    print("=" * 60)
    print("Type a message and press ENTER. Type /back to leave.")
    print("> " + typed_text, end="", flush=True)


def live_chat(current_user):
    typed_text = ""
    last_messages = None
    last_poll = 0

    try:
        last_messages = fetch_chat()
    except requests.RequestException as error:
        print(f"Could not connect to chat: {error}")
        return

    render_chat(last_messages, current_user)

    while True:
        now = time.monotonic()

        # Check the server regularly. Every changed chat response redraws
        # the complete chat, replacing the previous screen.
        if now - last_poll >= POLL_INTERVAL:
            last_poll = now
            try:
                latest_messages = fetch_chat()
                if latest_messages != last_messages:
                    last_messages = latest_messages
                    render_chat(last_messages, current_user, typed_text)
            except requests.RequestException:
                # Keep the current display during temporary network errors.
                pass

        if msvcrt.kbhit():
            key = msvcrt.getwch()

            if key in ("\x00", "\xe0"):
                msvcrt.getwch()

            elif key == "\r":
                outgoing = typed_text.strip()
                typed_text = ""

                if outgoing.lower() == "/back":
                    print()
                    return

                if outgoing:
                    try:
                        response = requests.post(
                            f"{SERVER_URL}/chat",
                            json={
                                "sender": current_user["name"],
                                "role": current_user["role"],
                                "text": outgoing
                            },
                            timeout=REQUEST_TIMEOUT
                        )
                        response.raise_for_status()
