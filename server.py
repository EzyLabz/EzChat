

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip() if isinstance(data.get("name", ""), str) else ""
    password = data.get("password", "")
    user = get_user(name)
    if not user or user.get("is_npc"):
        return reply_error("Username or password is incorrect.", 401)

    valid, upgraded = check_password(user.get("password"), password)
    if not valid:
        return reply_error("Username or password is incorrect.", 401)
    if upgraded != user.get("password"):
        user["password"] = upgraded
        save_user(user)

    return jsonify({"ok": True, "user": public_user(user), "token": issue_session(user)})


@app.route("/users", methods=["GET"])
@require_login
def get_users():
    all_users = [json.loads(u) for u in r.hvals("users")]
    return jsonify([public_user(u) for u in all_users])


@app.route("/chat", methods=["GET"])
@require_login
def get_chat():
    return jsonify([json.loads(m) for m in r.lrange("chat", 0, -1)])


@app.route("/chat", methods=["POST"])
@require_login
def send_chat():
    data = request.get_json(silent=True) or {}
    message_text = data.get("text", "")
    if not isinstance(message_text, str) or not message_text.strip():
        return reply_error("Type a message before sending.")
    if len(message_text) > 1000:
        return reply_error("That message is too long. Keep it under 1000 characters.")

    if r.llen("chat") >= 5:
        r.delete("chat")
    user = request.current_user
    msg = {
        "time": datetime.now().strftime("%H:%M"),
        "sender": user["name"],
        "role": user.get("role", "Member"),
        "text": message_text.strip()
    }
    r.rpush("chat", json.dumps(msg))
    return jsonify({"ok": True, "messages": [json.loads(m) for m in r.lrange("chat", 0, -1)]})


@app.route("/account/rename", methods=["POST"])
@require_login
def rename_account():
    data = request.get_json(silent=True) or {}
    new_name = data.get("name", "").strip() if isinstance(data.get("name", ""), str) else ""
    user = request.current_user
    old_name = user["name"]
    if not valid_username(new_name):
        return reply_error("Username must be at least 5 characters long.")
    if new_name != old_name and r.hexists("users", new_name):
        return reply_error("That username is already taken.")
    user["name"] = new_name
    save_user(user, old_name)
    # Update every active session for this account.
    for key in r.scan_iter(match=SESSION_PREFIX + "*"):
        if r.get(key) == old_name:
            r.set(key, new_name, keepttl=True)
    return jsonify({"ok": True, "user": public_user(user)})


@app.route("/account/password", methods=["POST"])
@require_login
def change_password():
    data = request.get_json(silent=True) or {}
    old_password = data.get("old_password", "")
    new_password = data.get("new_password", "")
    user = request.current_user
    valid, _ = check_password(user.get("password"), old_password)
    if not valid:
        return reply_error("Your current password is incorrect.", 401)
    if not valid_password(new_password):
        return reply_error("New password must be at least 8 characters and include at least one letter and one number.")
    user["password"] = hash_password(new_password)
    save_user(user)
    return jsonify({"ok": True, "message": "Password changed successfully."})


@app.route("/admin/delete", methods=["POST"])
@require_admin
def admin_delete():
    data = request.get_json(silent=True) or {}
    target_name = data.get("name", "").strip() if isinstance(data.get("name", ""), str) else ""
    target = get_user(target_name)
    if not target:
        return reply_error("That account could not be found.", 404)
    if target.get("role") == "Admin":
        admins = [json.loads(u) for u in r.hvals("users") if json.loads(u).get("role") == "Admin"]
        if len(admins) <= 1:
            return reply_error("You cannot delete the only admin account.")
    r.hdel("users", target_name)
    for key in r.scan_iter(match=SESSION_PREFIX + "*"):
        if r.get(key) == target_name:
            r.delete(key)
    return jsonify({"ok": True, "message": f"Account '{target_name}' deleted."})


@app.route("/admin/transfer", methods=["POST"])
@require_admin
def admin_transfer():
    data = request.get_json(silent=True) or {}
    target_name = data.get("name", "").strip() if isinstance(data.get("name", ""), str) else ""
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
    return jsonify({"ok": True, "message": f"Admin role transferred to {target_name}. You are now a Member."})


@app.errorhandler(404)
def not_found(_error):
    return reply_error("That EZCHAT feature or address could not be found.", 404)


@app.errorhandler(500)
def server_error(_error):
    app.logger.exception("Unexpected EZCHAT server error")
    return reply_error("Something went wrong on the server. Please try again later.", 500)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
