import os
import json
from datetime import datetime
from flask import Flask, request, jsonify
import redis

app = Flask(__name__)

raw_url = os.environ.get("REDIS_URL", "MISSING")
print("DEBUG REDIS_URL STARTS WITH:", repr(raw_url[:15]))
r = redis.from_url(raw_url.strip().strip('"').strip("'"), decode_responses=True)


# Seed fake NPCs once if database has no users yet
if not r.exists("users"):
    npcs = {
        "shadow_fox": {"name": "shadow_fox", "age": 2, "role": "Member", "password": "foxPassword99!", "is_npc": True},
        "pixel_jay": {"name": "pixel_jay", "age": 1, "role": "Member", "password": "jaybird2024", "is_npc": True}
    }
    r.hset("users", mapping={k: json.dumps(v) for k, v in npcs.items()})

@app.route("/register", methods=["POST"])
def register():
    data = request.json
    if r.hexists("users", data["name"]):
        return jsonify({"ok": False, "error": "Username already taken!"})

    all_users = [json.loads(u) for u in r.hvals("users")]
    has_real = any(not u.get("is_npc") for u in all_users)
    role = "Member" if has_real else "Admin"

    new_user = {
        "name": data["name"],
        "age": data["age"],
        "role": role,
        "password": data["password"],
        "is_npc": False
    }
    r.hset("users", data["name"], json.dumps(new_user))
    return jsonify({"ok": True, "user": new_user})

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    raw = r.hget("users", data["name"])
    if raw:
        user = json.loads(raw)
        if user["password"] == data["password"]:
            return jsonify({"ok": True, "user": user})
    return jsonify({"ok": False, "error": "Wrong username or password."})

@app.route("/users", methods=["GET"])
def get_users():
    all_users = [json.loads(u) for u in r.hvals("users")]
    safe_users = [{"name": u["name"], "age": u["age"], "role": u["role"]} for u in all_users]
    return jsonify(safe_users)

@app.route("/chat", methods=["GET"])
def get_chat():
    msgs = [json.loads(m) for m in r.lrange("chat", 0, -1)]
    return jsonify(msgs)

@app.route("/chat", methods=["POST"])
def send_chat():
    data = request.json
    # Wipe chat automatically once it hits 5 messages
    if r.llen("chat") >= 5:
        r.delete("chat")

    msg = {
        "time": datetime.now().strftime("%H:%M"),
        "sender": data["sender"],
        "role": data["role"],
        "text": data["text"]
    }
    r.rpush("chat", json.dumps(msg))
    msgs = [json.loads(m) for m in r.lrange("chat", 0, -1)]
    return jsonify({"ok": True, "messages": msgs})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
