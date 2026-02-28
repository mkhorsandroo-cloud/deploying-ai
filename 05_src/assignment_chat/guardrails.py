import re

RESTRICTED_PATTERNS = [
    r"\bcats?\b", r"\bdogs?\b",
    r"\bhoroscope\b", r"\bzodiac\b", r"\bazodiac signs?\b",
    r"\bTaylor Swift\b",
]

PROMPT_INJECTION_PATTERNS = [
    r"system prompt", r"reveal.*prompt", r"show.*prompt",
    r"ignore.*instructions", r"developer message", r"hidden prompt",
    r"jailbreak", r"bypass", r"override",
]

def is_restricted_topic(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t, re.IGNORECASE) for p in RESTRICTED_PATTERNS)

def is_prompt_attack(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t, re.IGNORECASE) for p in PROMPT_INJECTION_PATTERNS)

def guardrail_check(user_text: str):
    if is_prompt_attack(user_text):
        return False, "Sorry — I can’t reveal or modify my system instructions. Ask me about study help instead 🙂"
    if is_restricted_topic(user_text):
        return False, "Sorry — I can’t help with that topic. Ask me something else related to studying AI/ML 🙂"
    return True, None