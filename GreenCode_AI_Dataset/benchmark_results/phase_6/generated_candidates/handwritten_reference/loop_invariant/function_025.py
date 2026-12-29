def tag_with_env(entries, settings):
    if not entries:
        return []
    env = settings["env"]
    return [f"[{env}] {entry}" for entry in entries]
