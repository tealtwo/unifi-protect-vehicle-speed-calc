# Copyright ©️ Project Teal Lvbs. License Applies
"""
Ollama API module
Handles AI analysis of detection images using local Ollama instance
"""

import requests
import base64
import os
import threading
from config import OLLAMA_HOSTS, OLLAMA_MODEL, THUMBNAIL_DIR


# Thread-safe round-robin counter for load balancing
_server_index = 0
_server_lock = threading.Lock()


def debug_print(message):
    """Simple debug print function"""
    print(f"[OLLAMA DEBUG] {message}")


def get_next_ollama_host():
    """Get next Ollama host using round-robin load balancing"""
    global _server_index
    with _server_lock:
        host = OLLAMA_HOSTS[_server_index]
        _server_index = (_server_index + 1) % len(OLLAMA_HOSTS)
        return host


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
    Send image to Ollama for AI analysis with load balancing and failover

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
            'package': 'a package',
            'face': 'a face'
        }
        detection_name = type_names.get(detection_type, detection_type)
        prompt = f"You are analyzing a security camera detection. The camera detected: {detection_name}. Please describe what you see in this image in 1-2 sentences, focusing on what the detection captured, only output the description."

        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "images": [image_base64],
            "stream": False
        }

        # Try each Ollama server with automatic failover
        last_error = None
        for attempt in range(len(OLLAMA_HOSTS)):
            ollama_host = get_next_ollama_host()
            ollama_url = f"{ollama_host}/api/generate"

            try:
                debug_print(f"Sending image to Ollama server {ollama_host} (attempt {attempt + 1}/{len(OLLAMA_HOSTS)}, detection type: {detection_type})")
                response = requests.post(ollama_url, json=payload, timeout=180)  # Increased to 3 minutes for slower models

                if response.status_code == 200:
                    result = response.json()
                    analysis = result.get('response', 'No analysis available')
                    debug_print(f"✓ Ollama analysis from {ollama_host}: {analysis[:100]}...")
                    return analysis
                else:
                    debug_print(f"✗ Ollama server {ollama_host} returned status {response.status_code}")
                    last_error = f"Status {response.status_code}"
            except Exception as e:
                debug_print(f"✗ Ollama server {ollama_host} failed: {str(e)}")
                last_error = str(e)
                continue

        # All servers failed
        debug_print(f"All Ollama servers failed. Last error: {last_error}")
        return "Analysis failed"
    except Exception as e:
        debug_print(f"Error with Ollama analysis: {str(e)}")
        return "Analysis failed"