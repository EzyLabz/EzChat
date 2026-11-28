# 💬 ezchat

A lightweight, real-time terminal chat app built with Python, Flask, and Redis. Features persistent user accounts, role-based permissions (`Admin` & `Member`), and an auto-wiping 5-message chat room.

## ✨ Features
* **Ephemeral 5-Message Chat**: Automatically clears the chat log once 5 messages are sent.
* **User Accounts & Roles**: Register or log in from different computers. The first real user to register automatically becomes `Admin`.
* **Privacy First**: Passwords are stored securely in the database and never exposed in the user list.
* **Live Terminal UI**: Clean, formatted tables and real-time timestamps.

## 🚀 How to Run the Client
1. Make sure Python is installed on your computer.
2. Install the required library:
   ```bash
   pip install requests
   pip install msvcrt
   ```
3. Open `client.py` and make sure `SERVER_URL` is set to the live server address.
```python
SERVER_URL="https://ezchat-s8c7.onrender.com"
```
4. Start chatting:
   ```bash
   python client.py
   ```

## 🛠️ Available Commands

| Command | Description |
| :--- | :--- |
| `chat` | Enter the live 5-message chat room (`/back` to leave) |
| `view` | View all registered users and their roles |
| `list` / `help` | Show the command menu |
| `logout` | Switch to another account |
| `exit` | Close the program |

### Admin Commands
* `promote` — Change a user's role
* `delete` — Remove a user from the database
* `wipechat` — Force-clear the chat room immediately

## ☁️ Server Deployment
The backend (`server.py`) runs on **Flask** + **Gunicorn** with **Upstash Redis** for persistent storage, hosted on **Render**.
