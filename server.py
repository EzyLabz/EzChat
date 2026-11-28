
import os
import json
import re
import secrets
import hashlib
import hmac
from datetime import datetime
from functools import wraps

from flask import Flask, request, jsonify
import redis


# APP SETUP
app = Flask(__name__)

raw_url = os.environ.get("REDIS_URL", "MISSING")
r = redis.from_url(
    raw_url.strip().strip('"').strip("'"),
    decode_responses=True
)

PASSWORD_ITERATIONS = 260_000
SESSION_PREFIX = "ezchat:session:"


# HELPERS
def reply_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def valid_username(name):
    return isinstance(name, str) and len(name.strip()) >= 5


def valid_password(password):
    return (
        isinstance(password, str)
        and len(password) >= 8
        and re.search(r"[A-Za-z]", password)
        and re.search(r"[0-9]", password)
    )


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        PASSWORD_ITERATIONS
    ).hex()

    return f"pbkdf2${PASSWORD_ITERATIONS}${salt}${digest}"


def check_password(stored, supplied):
    if not isinstance(stored, str) or not isinstance(supplied, str):
        return False, stored

    if stored.startswith("pbkdf2$"):
        try:
            _, iterations, salt, expected = stored.split("$", 3)

            actual = hashlib.pbkdf2_hmac(
                "sha256",
                supplied.encode("utf-8"),
                bytes.fromhex(salt),
                int(iterations)
            ).hex()

            return hmac.compare_digest(actual, expected), stored

        except (ValueError, TypeError):
            return False, stored

    # Upgrade older plain-text passwords after successful login.
    if hmac.compare_digest(stored, supplied):
        return True, hash_password(supplied)

    return False, stored


def get_user(username):
    raw = r.hget("users", username)
    return json.loads(raw) if raw else None


def save_user(user, old_name=None):
    old_name = old_name or user["name"]

    if old_name != user["name"]:
        r.hdel("users", old_name)

    r.hset("users", user["name"], json.dumps(user))


def public_user(user):
    return {
        "name": user["name"],
        "age": user.get("age", ""),
        "role": user.get("role", "Member")
    }


# AUTHENTICATION
def issue_session(user):
    token = secrets.token_urlsafe(32)

    r.setex(
        SESSION_PREFIX + token,
        60 * 60 * 24 * 30,
        user["name"]
    )

    return token


def authenticated_user():
    header = request.headers.get("Authorization", "")

    token = (
        header[7:].strip()
        if header.lower().startswith("bearer ")
        else ""
    )

    username = r.get(SESSION_PREFIX + token) if token else None

    return get_user(username) if username else None


def require_login(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = authenticated_user()

        if not user:
            return reply_error(
                "Please log in again. Your session may have expired.",
                401
            )

        request.current_user = user

        return fn(*args, **kwargs)

    return wrapper


def require_admin(fn):
    @wraps(fn)
    @require_login
    def wrapper(*args, **kwargs):
        if request.current_user.get("role") != "Admin":
            return reply_error("Only an admin can do that.", 403)

        return fn(*args, **kwargs)

    return wrapper


# DEFAULT NPC ACCOUNTS
if not r.exists("users"):
    npcs = {
        "shadow_fox": {
            "name": "shadow_fox",
            "age": 2,
            "role": "Member",
            "password": "foxPassword99!",
            "is_npc": True
        },
        "pixel_jay": {
            "name": "pixel_jay",
            "age": 1,
            "role": "Member",
            "password": "jaybird2024",
            "is_npc": True
        }
    }

    r.hset(
        "users",
        mapping={k: json.dumps(v) for k, v in npcs.items()}
    )


# REGISTER
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = (
        data.get("name", "").strip()
        if isinstance(data.get("name", ""), str)
        else ""
    )

    password = data.get("password")
    age = data.get("age")

    if not valid_username(name):
        return reply_error(
            "Username must be at least 5 characters long."
        )

    if not valid_password(password):
        return reply_error(
            "Password must be at least 8 characters "
            "and include at least one letter and one number."
        )

    try:
        age = int(age)

        if age < 1 or age > 120:
            raise ValueError

    except (ValueError, TypeError):
        return reply_error("Please enter a valid age.")

    if r.hexists("users", name):
        return reply_error("That username is already taken.")

    all_users = [
        json.loads(u) for u in r.hvals("users")
    ]

    has_real = any(not u.get("is_npc") for u in all_users)

    user = {
        "name": name,
        "age": age,
        "role": "Member" if has_real else "Admin",
        "password": hash_password(password),
        "is_npc": False
    }

    r.hset("users", name, json.dumps(user))

    return jsonify({
        "ok": True,
        "user": public_user(user),
        "token": issue_session(user)
    })


# LOGIN
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    name = (
        data.get("name", "").strip()
        if isinstance(data.get("name", ""), str)
        else ""
    )

    password = data.get("password", "")

    user = get_user(name)

    if not user or user.get("is_npc"):
        return reply_error(
            "Username or password is incorrect.",
            401
        )

    valid, upgraded = check_password(
        user.get("password"),
        password
    )

    if not valid:
        return reply_error(
            "Username or password is incorrect.",
            401
        )

    if upgraded != user.get("password"):
        user["password"] = upgraded
        save_user(user)

    return jsonify({
        "ok": True,
        "user": public_user(user),
        "token": issue_session(user)
    })


# VIEW USERS
@app.route("/users", methods=["GET"])
@require_login
def get_users():
    all_users = [
        json.loads(u) for u in r.hvals("users")
    ]

    return jsonify([
        public_user(u) for u in all_users
    ])


# GET CHAT
@app.route("/chat", methods=["GET"])
@require_login
def get_chat():
    messages = [
        json.loads(m)
        for m in r.lrange("chat", 0, -1)
    ]

    return jsonify(messages)


# SEND CHAT MESSAGE
@app.route("/chat", methods=["POST"])
@require_login
def send_chat():
    data = request.get_json(silent=True) or {}

    message_text = data.get("text", "")

    if not isinstance(message_text, str) or not message_text.strip():
        return reply_error("Type a message before sending.")

    if len(message_text) > 1000:
        return reply_error(
            "That message is too long. Keep it under 1000 characters."
        )

    if r.llen("chat") >= 5:
        r.delete("chat")

    user = request.current_user

    message = {
        "time": datetime.now().strftime("%H:%M"),
        "sender": user["name"],
        "role": user.get("role", "Member"),
        "text": message_text.strip()
    }

    r.rpush("chat", json.dumps(message))

    messages = [
        json.loads(m)
        for m in r.lrange("chat", 0, -1)
    ]

    return jsonify({
        "ok": True,
        "messages": messages
    })


# CHANGE USERNAME
@app.route("/account/rename", methods=["POST"])
@require_login
def rename_account():
    data = request.get_json(silent=True) or {}

    new_name = (
        data.get("name", "").strip()
        if isinstance(data.get("name", ""), str)
        else ""
    )

    user = request.current_user
    old_name = user["name"]

    if not valid_username(new_name):
        return reply_error(
            "Username must be at least 5 characters long."
        )

    if new_name != old_name and r.hexists("users", new_name):
        return reply_error("That username is already taken.")

    user["name"] = new_name
    save_user(user, old_name)

    # Update active sessions after the rename.
    for key in r.scan_iter(match=SESSION_PREFIX + "*"):
        if r.get(key) == old_name:
            r.set(key, new_name, keepttl=True)

    return jsonify({
        "ok": True,
        "user": public_user(user)
    })


# CHANGE PASSWORD
@app.route("/account/password", methods=["POST"])
@require_login
def change_password():
    data = request.get_json(silent=True) or {}

    old_password = data.get("old_password", "")
    new_password = data.get("new_password", "")

    user = request.current_user

    valid, _ = check_password(
        user.get("password"),
        old_password
    )

    if not valid:
        return reply_error(
            "Your current password is incorrect.",
            401
        )

    if not valid_password(new_password):
        return reply_error(
            "New password must be at least 8 characters "
            "and include at least one letter and one number."
        )

    user["password"] = hash_password(new_password)
    save_user(user)

    return jsonify({
        "ok": True,
        "message": "Password changed successfully."
    })


# ADMIN: DELETE ACCOUNT
@app.route("/admin/delete", methods=["POST"])
@require_admin
def admin_delete():
    data = request.get_json(silent=True) or {}

    target_name = (
        data.get("name", "").strip()
        if isinstance(data.get("name", ""), str)
        else ""
    )

    target = get_user(target_name)

    if not target:
        return reply_error(
            "That account could not be found.",
            404
        )

    if target.get("role") == "Admin":
        admins = [
            json.loads(u)
            for u in r.hvals("users")
            if json.loads(u).get("role") == "Admin"
        ]

        if len(admins) <= 1:
            return reply_error(
                "You cannot delete the only admin account."
            )

    r.hdel("users", target_name)

    # Revoke sessions belonging to the deleted account.
    for key in r.scan_iter(match=SESSION_PREFIX + "*"):
        if r.get(key) == target_name:
            r.delete(key)

    return jsonify({
        "ok": True,
        "message": f"Account '{target_name}' deleted."
    })


# ADMIN: TRANSFER ADMIN ROLE
@app.route("/admin/transfer", methods=["POST"])
@require_admin
def admin_transfer():
    data = request.get_json(silent=True) or {}

    target_name = (
        data.get("name", "").strip()
        if isinstance(data.get("name", ""), str)
        else ""
    )

    old_admin = request.current_user
    target = get_user(target_name)

    if not target or target.get("is_npc"):
        return reply_error("That account could not be found.")

    if target_name == old_admin["name"]:
        return reply_error("That account is already the admin.")

    target["role"] = "Admin"
    old_admin["role"] = "Member"

    save_user(target)
    save_user(old_admin)

    return jsonify({
        "ok": True,
        "message": (
            f"Admin role transferred to {target_name}. "
            "You are now a Member."
        )
    })


# FRIENDLY ERRORS
@app.errorhandler(404)
def not_found(_error):
    return reply_error(
        "That EZCHAT feature or address could not be found.",
        404
    )


@app.errorhandler(500)
def server_error(_error):
    app.logger.exception("Unexpected EZCHAT server error")

    return reply_error(
        "Something went wrong on the server. Please try again later.",
        500
    )


# START SERVER
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))

    app.run(
        host="0.0.0.0",
        port=port
    )
