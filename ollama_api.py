# Copyright ©️ Project Teal Lvbs. License Applies
"""
AI API module
Handles AI analysis of detection images using Ollama (local) or Gemini (cloud)
"""

import requests
import base64
import os
import threading
from config import (
    AI_PROVIDER,
    OLLAMA_HOSTS, OLLAMA_MODEL,
    GEMINI_API_KEYS, GEMINI_MODEL,
    THUMBNAIL_DIR,
    ENCRYPTION_ENABLED, MASTER_KEY_HEX
)
from database import get_setting

# Import crypto library
try:
    import crypto
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False

# Normalize GEMINI_API_KEYS to always be a list (backward compatibility)
if isinstance(GEMINI_API_KEYS, str):
    GEMINI_API_KEYS = [GEMINI_API_KEYS]

# Thread-safe round-robin counters for load balancing
_server_index = 0
_server_lock = threading.Lock()
_gemini_key_index = 0
_gemini_key_lock = threading.Lock()


def debug_print(message):
    """Simple debug print function with encoding safety"""
    try:
        print(f"[OLLAMA DEBUG] {message}")
    except UnicodeEncodeError:
        # Handle encoding errors on Windows by replacing problematic characters
        safe_message = str(message).encode('ascii', errors='replace').decode('ascii')
        print(f"[OLLAMA DEBUG] {safe_message}")


def get_next_ollama_host():
    """Get next Ollama host using round-robin load balancing (or first host if parallel is disabled)"""
    global _server_index

    # Check if parallel processing is enabled
    parallel_enabled = get_setting('parallel_processing', 'false')
    parallel_enabled = parallel_enabled.lower() == 'true' if isinstance(parallel_enabled, str) else bool(parallel_enabled)

    # If parallel is disabled, always use first host
    if not parallel_enabled:
        return OLLAMA_HOSTS[0]

    # Parallel enabled: use round-robin load balancing
    with _server_lock:
        host = OLLAMA_HOSTS[_server_index]
        _server_index = (_server_index + 1) % len(OLLAMA_HOSTS)
        return host


def get_next_gemini_api_key():
    """Get next Gemini API key using round-robin load balancing (or first key if parallel is disabled)"""
    global _gemini_key_index

    # Check if parallel processing is enabled
    parallel_enabled = get_setting('parallel_processing', 'false')
    parallel_enabled = parallel_enabled.lower() == 'true' if isinstance(parallel_enabled, str) else bool(parallel_enabled)

    # If parallel is disabled, always use first key
    if not parallel_enabled:
        return GEMINI_API_KEYS[0]

    # Parallel enabled: use round-robin load balancing
    with _gemini_key_lock:
        key = GEMINI_API_KEYS[_gemini_key_index]
        _gemini_key_index = (_gemini_key_index + 1) % len(GEMINI_API_KEYS)
        return key


def save_thumbnail(event_id, image_data):
    """Save thumbnail image to disk (always unencrypted for AI analysis)"""
    if not image_data:
        return None

    # Always save thumbnails unencrypted so Ollama/Gemini can analyze them directly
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


def analyze_with_gemini(detection_type, image_path):
    """
    Send image to Google Gemini API for AI analysis with load balancing and failover

    Args:
        detection_type: Type of detection (person, vehicle, animal, etc.)
        image_path: Path to the thumbnail image (may be encrypted .enc file)

    Returns:
        AI analysis text or error message
    """
    if not GEMINI_API_KEYS or len(GEMINI_API_KEYS) == 0:
        return "Analysis failed: Gemini API key not configured in config.py"

    try:
        # Read image data (always unencrypted)
        with open(image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')

        # Map detection types to user-friendly names
        type_names = {
            'audio': 'an audio/sound event',
            'bark': 'a dog barking',
            'carhorn': 'a car horn',
            'burglar': 'a burglar alarm',
            'person': 'a person',
            'vehicle': 'a vehicle',
            'animal': 'an animal',
            'package': 'a package',
            'face': 'a face'
        }
        detection_name = type_names.get(detection_type, detection_type)
        prompt = f"You are analyzing a security camera detection. The camera detected: {detection_name}. Please describe what you see in this image in 1-2 sentences, focusing on what the detection captured, only output the description, if the detection type is a vehicle, output the color, and if possible the make and model of the vehicle as well."

        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": image_base64
                        }
                    }
                ]
            }]
        }

        # Try each Gemini API key with automatic failover
        last_error = None
        for attempt in range(len(GEMINI_API_KEYS)):
            api_key = get_next_gemini_api_key()
            key_preview = f"{api_key[:10]}...{api_key[-4:]}" if len(api_key) > 14 else api_key

            # Gemini API endpoint with current key
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"

            try:
                debug_print(f"Sending image to Gemini API key {key_preview} (attempt {attempt + 1}/{len(GEMINI_API_KEYS)}, model: {GEMINI_MODEL}, detection type: {detection_type}).")
                response = requests.post(url, json=payload, timeout=30)

                if response.status_code == 200:
                    result = response.json()
                    # Extract text from Gemini response
                    try:
                        analysis = result['candidates'][0]['content']['parts'][0]['text']
                        debug_print(f"[OK] Gemini analysis from key {key_preview}: {analysis[:100]}...")
                        return analysis
                    except (KeyError, IndexError) as e:
                        debug_print(f"[ERROR] Failed to parse Gemini response from key {key_preview}: {str(e)}")
                        debug_print(f"  Response: {str(result)[:200]}")
                        last_error = f"Unable to parse Gemini response: {str(e)}"
                else:
                    error_body = ""
                    try:
                        error_body = response.text[:200]
                    except:
                        error_body = "Unable to read response body"
                    debug_print(f"[ERROR] Gemini API key {key_preview} returned status {response.status_code}")
                    debug_print(f"  Response body: {error_body}")
                    last_error = f"HTTP {response.status_code}: {error_body}"
            except requests.exceptions.Timeout as e:
                debug_print(f"[ERROR] Gemini API key {key_preview} TIMEOUT after 30s: {str(e)}")
                last_error = f"Timeout (30s): {str(e)}"
                continue
            except requests.exceptions.ConnectionError as e:
                debug_print(f"[ERROR] Gemini API key {key_preview} CONNECTION ERROR: {str(e)}")
                last_error = f"Connection error: {str(e)}"
                continue
            except Exception as e:
                debug_print(f"[ERROR] Gemini API key {key_preview} EXCEPTION ({type(e).__name__}): {str(e)}")
                last_error = f"{type(e).__name__}: {str(e)}"
                continue

        # All API keys failed
        debug_print(f"[FAIL] ALL GEMINI API KEYS FAILED. Last error: {last_error}")
        return f"Analysis failed: {last_error}"
    except Exception as e:
        debug_print(f"[FAIL] CRITICAL ERROR in Gemini analysis ({type(e).__name__}): {str(e)}")
        import traceback
        debug_print(f"Traceback: {traceback.format_exc()}")
        return f"Analysis failed: {type(e).__name__} - {str(e)}"


def analyze_with_ollama(detection_type, image_path):
    """
    Send image to Ollama for AI analysis with load balancing and failover

    Args:
        detection_type: Type of detection (person, vehicle, animal, etc.)
        image_path: Path to the thumbnail image (may be encrypted .enc file)

    Returns:
        AI analysis text or error message
    """
    try:
        # Read image data (always unencrypted)
        with open(image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')

        # Prepare prompt - updated to request only the description
        # Map detection types to user-friendly names for better AI context
        type_names = {
            'audio': 'an audio/sound event',
            'bark': 'a dog barking',
            'carhorn': 'a car horn',
            'burglar': 'a burglar alarm',
            'person': 'a person',
            'vehicle': 'a vehicle',
            'animal': 'an animal',
            'package': 'a package',
            'face': 'a face'
        }
        detection_name = type_names.get(detection_type, detection_type)
        prompt = f"You are analyzing a security camera detection. The camera detected: {detection_name}. Please describe what you see in this image in 1-2 sentences, focusing on what the detection captured, only output the description, if the detection type is a vehicle, output the color, and if possible the make and model of the vehicle as well."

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
                    debug_print(f"[OK] Ollama analysis from {ollama_host}: {analysis[:100]}...")
                    return analysis
                else:
                    # Log detailed error response
                    error_body = ""
                    try:
                        error_body = response.text[:200]
                    except:
                        error_body = "Unable to read response body"
                    debug_print(f"[ERROR] Ollama server {ollama_host} returned status {response.status_code}")
                    debug_print(f"  Response body: {error_body}")
                    last_error = f"HTTP {response.status_code}: {error_body}"
            except requests.exceptions.Timeout as e:
                debug_print(f"[ERROR] Ollama server {ollama_host} TIMEOUT after 180s: {str(e)}")
                last_error = f"Timeout (180s): {str(e)}"
                continue
            except requests.exceptions.ConnectionError as e:
                debug_print(f"[ERROR] Ollama server {ollama_host} CONNECTION ERROR: {str(e)}")
                last_error = f"Connection error: {str(e)}"
                continue
            except Exception as e:
                debug_print(f"[ERROR] Ollama server {ollama_host} EXCEPTION ({type(e).__name__}): {str(e)}")
                last_error = f"{type(e).__name__}: {str(e)}"
                continue

        # All servers failed
        debug_print(f"[FAIL] ALL OLLAMA SERVERS FAILED. Last error: {last_error}")
        return f"Analysis failed: {last_error}"
    except Exception as e:
        debug_print(f"[FAIL] CRITICAL ERROR in Ollama analysis ({type(e).__name__}): {str(e)}")
        import traceback
        debug_print(f"Traceback: {traceback.format_exc()}")
        return f"Analysis failed: {type(e).__name__} - {str(e)}"


def analyze_image(detection_type, image_path, provider=None):
    """
    Analyze image using the configured AI provider (Ollama or Gemini)

    Args:
        detection_type: Type of detection (person, vehicle, animal, etc.)
        image_path: Path to the thumbnail image
        provider: Override AI provider ("ollama" or "gemini"), defaults to database setting or config

    Returns:
        AI analysis text or error message
    """
    # Priority: function parameter > database setting > config file
    if provider:
        selected_provider = provider
    else:
        # Check database for user preference
        db_provider = get_setting('ai_provider')
        selected_provider = db_provider if db_provider else AI_PROVIDER

    if selected_provider.lower() == "gemini":
        return analyze_with_gemini(detection_type, image_path)
    else:
        return analyze_with_ollama(detection_type, image_path)