"""LI_025: Tag log entries with a single-hop environment label from settings.

Contract:
- Inputs: entries (list[str]), settings (dict with 'env': str)
- Output: list[str] formatted as f"[{env}] {entry}"; [] returns [].
"""


def tag_with_env(entries, settings):
    tagged = []
    for entry in entries:
        env = settings["env"]
        tagged.append(f"[{env}] {entry}")
    return tagged
