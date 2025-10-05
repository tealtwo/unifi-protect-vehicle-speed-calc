# Copyright ©️ Project Teal Lvbs. License Applies
"""
Ollama API module
Handles AI analysis of detection images using local Ollama instance
"""

import requests
import base64
import os
from config import OLLAMA_HOST, OLLAMA_MODEL, THUMBNAIL_DIR


def debug_print(message):
    """Simple debug print function"""
    print(f"[OLLAMA DEBUG] {message}")


def save_thumbnail(event_id, image_data):
    """Save thumbnail image to disk"""
    if not image_data:
        return None

    filename = f"{event_id}.jpg"
    filepath = os.path.join(THUMBNAIL_DIR, filename)

    try:
        with open(filepath, 'wb') as f:
            f.write(image_data)
        debug_print(f"Saved thumbnail to {filepath}")
        return filepath
    except Exception as e:
        debug_print(f"Error saving thumbnail: {str(e)}")
        return None


def analyze_with_ollama(detection_type, image_path):
    """
    Send image to Ollama for AI analysis

    Args:
        detection_type: Type of detection (person, vehicle, animal, etc.)
        image_path: Path to the thumbnail image

    Returns:
        AI analysis text or error message
    """
    try:
        # Read and encode image as base64
        with open(image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')

        # Prepare prompt - updated to request only the description
        # Map detection types to user-friendly names for better AI context
        type_names = {
            'audio': 'an audio/sound event',
            'person': 'a person',
            'vehicle': 'a vehicle',
            'animal': 'an animal',
            'package': 'a package'
        }
        detection_name = type_names.get(detection_type, detection_type)
        prompt = f"You are analyzing a security camera detection. The camera detected: {detection_name}. Please describe what you see in this image in 1-2 sentences, focusing on what the detection captured, only output the description."

        # Ollama API request
        ollama_url = f"{OLLAMA_HOST}/api/generate"
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "images": [image_base64],
            "stream": False
        }

        debug_print(f"Sending image to Ollama for analysis (detection type: {detection_type})")
        response = requests.post(ollama_url, json=payload, timeout=60)

        if response.status_code == 200:
            result = response.json()
            analysis = result.get('response', 'No analysis available')
            debug_print(f"Ollama analysis: {analysis[:100]}...")
            return analysis
        else:
            debug_print(f"Ollama request failed: {response.status_code}")
            return "Analysis unavailable"
    except Exception as e:
        debug_print(f"Error with Ollama analysis: {str(e)}")
        return "Analysis failed"