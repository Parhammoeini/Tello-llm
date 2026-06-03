# vision.py
import cv2
import base64
import json
import logging
from openai import OpenAI
from config import OPENAI_BASE_URL, VISION_MODEL

log = logging.getLogger(__name__)
client = OpenAI(base_url=OPENAI_BASE_URL, api_key='ollama')

def analyze_frame(frame, goal, telemetry):
    """Performs Object Detection and Scene Analysis using local VLM."""
    if frame is None:
        return {"scene": "No frame captured", "detected_objects": [], "confidence": 0.0}
        
    # Resize to prevent excessive VRAM allocations on local processing loops
    resized_frame = cv2.resize(frame, (448, 448))
    height, width = resized_frame.shape[:2]
    _, buffer = cv2.imencode('.jpg', resized_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    img_b64 = base64.b64encode(buffer).decode('utf-8')

    prompt = (
        f"Task: Drone target acquisition for: {goal}. "
        "Identify the primary landing spot, surface, or target object. "
        "Return the location bounding box using normalized coordinates in [ymin, xmin, ymax, xmax] format (scale 0-1000). "
        "Return ONLY a JSON object with this exact schema:\n"
        "{\n"
        "  \"objects\": [{\"label\": \"landing spot\", \"box_2d\": [ymin, xmin, ymax, xmax]}],\n"
        "  \"description\": \"Describe target location relative to frame center [500,500]\",\n"
        "  \"confidence\": 0.85\n"
        "}"
    )

    print(f"🧠 Local VLM ({VISION_MODEL}) is processing image frame via Ollama...")
    try:
        response = client.chat.completions.create(
            model=VISION_MODEL,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                ],
            }],
            max_tokens=250,
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        analysis = json.loads(response.choices[0].message.content)
        return {
            "detected_objects": analysis.get("objects", []),
            "scene": analysis.get("description", "No description provided"),
            "confidence": analysis.get("confidence", 0.7),
            "resolution": {"w": width, "h": height}
        }
    except Exception as e:
        log.error(f"Vision Error: {e}")
        return {"scene": "error", "detected_objects": [], "confidence": 0.0}