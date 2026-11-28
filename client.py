import requests

# Replace this with your live Deplexo app URL!
SERVER_URL = "http://127.0.0.1:8080"

def show_users():
    users = requests.get(f"{SERVER_URL}/users").json()
    print("\n" + "=" * 34)
    print("{:<14} {:<6} {:<12}".format("USERNAME", "AGE", "ROLE"))
    print("=" * 34)
    for u in users:
        print("{:<14} {:<6} {:<12}".format(u["name"], u["age"], u["role"]))
    print("=" * 34)

def render_chat():
    messages = requests.get(f"{SERVER_URL}/chat").json()
    print("\n" + "=" * 46)
    print("{:^46}".format(f"ECHO5 LIVE CHAT ({len(messages)}/5 messages)"))
    print("=" * 46)
    if not messages:
        print("{:^46}".format("(No messages yet. Say hi!)"))
    else:
        for msg in messages:
            print("[{}] [{}] {}: {}".format(msg["time"], msg["role"], msg["sender"], msg["text"]))
    print("=" * 46)

# --- LOGIN / REGISTER ---
current_user = None
while not current_user:
    choice = input("\nType [login] or [register]: ").strip().lower()
    name = input("Username: ").strip()
    password = input("Password: ").strip()

    if choice == "register":
        age = int(input("Age: "))
        res = requests.post(f"{SERVER_URL}/register", json={"name": name, "age": age, "password": password}).json()
    else:
        res = requests.post(f"{SERVER_URL}/login", json={"name": name, "password": password}).json()

    if res.get("ok"):
        current_user = res["user"]
        print(f"Welcome, {current_user['name']} ({current_user['role']})!")
    else:
        print(res.get("error", "Something went wrong."))

# --- MAIN LOOP ---
while True:
    cmd = input(f"\n[{current_user['name']}] (chat | view | exit) > ").strip().lower()

    if cmd == "chat":
        while True:
            render_chat()
            text = input(f"({current_user['name']}) Say (or '/back'): ").strip()
            if text.lower() == "/back":
                break
            if text:
                requests.post(f"{SERVER_URL}/chat", json={
                    "sender": current_user["name"],
                    "role": current_user["role"],
                    "text": text
                })

    elif cmd == "view":
        show_users()

    elif cmd == "exit":
        break
