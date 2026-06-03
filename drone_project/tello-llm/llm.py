# llm.py
import json
from openai import OpenAI
from config import OPENAI_BASE_URL, PLANNER_MODEL, SYSTEM_PROMPT

# Bypass the API key check by passing a dummy string 'ollama'
client = OpenAI(base_url=OPENAI_BASE_URL, api_key='ollama')

def plan_next_commands(goal: str, telemetry: dict, vision: dict) -> list:
    """Uses Local LLM to calculate flight paths based on telemetry and vision analysis."""
    
    coordinate_hint = (
        "\nNote: Vision coordinates are [ymin, xmin, ymax, xmax] (0-1000 scale). "
        "Center of camera frame is [500, 500]."
    )

    try:
        response = client.chat.completions.create(
            model=PLANNER_MODEL,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT + coordinate_hint},
                {
                    "role": "user",
                    "content": f"Goal: {goal}\nTelemetry: {json.dumps(telemetry)}\nVision: {json.dumps(vision)}"
                }
            ],
            temperature=0.2
        )

        content = response.choices[0].message.content
        parsed = json.loads(content)
        return parsed.get("commands", [])
    except Exception as e:
        print(f"Planning Error: {e}")
        return [{"cmd": "hover", "seconds": 2.0}]