from typing import List, Dict

def trim_messages(messages: List[Dict], max_messages: int = 20) -> List[Dict]:
    # keep system + last N messages
    if not messages:
        return messages
    system = [m for m in messages if m["role"] == "system"]
    others = [m for m in messages if m["role"] != "system"]
    return system + others[-max_messages:]