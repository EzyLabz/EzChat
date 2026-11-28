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

                        # Fetch straight away so the sender sees the update.
                        latest_messages = fetch_chat()
                        if latest_messages != last_messages:
                            last_messages = latest_messages
                            render_chat(last_messages, current_user)
                        else:
                            render_chat(last_messages, current_user)

                    except requests.RequestException as error:
                        render_chat(last_messages, current_user)
                        print(f"\nCould not send message: {error}")
                else:
                    render_chat(last_messages, current_user)

            elif key == "\b":
                typed_text = typed_text[:-1]
                # Keep the chat intact; only update the input line.
                print("\r> " + typed_text + "\033[K", end="", flush=True)

            elif key.isprintable():
                typed_text += key
                print(key, end="", flush=True)

        time.sleep(0.03)


# --- LOGIN / REGISTER ---
# These prompts and the main menu are unchanged and are not auto-cleared.

current_user = None

while not current_user:
    choice = input("\nType [login] or [register]: ").strip().lower()
    name = input("Username: ").strip()
    password = input("Password: ").strip()

    try:
        if choice == "register":
            age = int(input("Age: "))
            res = requests.post(
                f"{SERVER_URL}/register",
                json={
                    "name": name,
                    "age": age,
                    "password": password
                },
                timeout=REQUEST_TIMEOUT
            ).json()
        elif choice == "login":
            res = requests.post(
                f"{SERVER_URL}/login",
                json={
                    "name": name,
                    "password": password
                },
                timeout=REQUEST_TIMEOUT
            ).json()
        else:
            print("Please choose login or register.")
            continue

        if res.get("ok"):
            current_user = res["user"]
            print(
                f"Welcome, {current_user['name']} "
                f"({current_user['role']})!"
            )
        else:
            print(res.get("error", "Something went wrong."))

    except (requests.RequestException, ValueError) as error:
        print(f"Something went wrong: {error}")


# --- MAIN MENU ---

while True:
    cmd = input(
        f"\n[{current_user['name']}] (chat | view | exit) > "
    ).strip().lower()

    if cmd == "chat":
        live_chat(current_user)

    elif cmd == "view":
        show_users()

    elif cmd == "exit":
        break

    else:
        print("Unknown command. Use chat, view, or exit.")
