


def route_intent(user_text: str) -> str:
    t = (user_text or "").lower()

    # --- Weather (API service) ---
    weather_keywords = [
        "weather", "temperature", "forecast", "rain", "snow", "wind",
       
    ]
    if any(k in t for k in weather_keywords):
        return "weather"


    # --- Follow-up / rewrite requests (should NOT go to study_tool) ---
    followup_keywords = [
        "again", "simpler", "in simple terms", "simplify", "rephrase", "clarify",
        "can you explain again", "explain it again", "say it again",
    
    ]
    if any(k in t for k in followup_keywords):
        return "semantic"




