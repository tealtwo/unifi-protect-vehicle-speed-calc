# Copyright ©️ Project Teal Lvbs. License Applies
"""
Configuration module for UniFi Protect Speed Monitor
Contains all configuration constants and settings
"""

import sys
import os

# Add crypto library to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'unifi-crypto-lib'))
# Auth database path
AUTH_DATABASE = os.path.join(os.path.dirname(__file__), "auth.db")
# Controls data encryption only (thumbnails & AI descriptions)
# Authentication/login is always required regardless of this setting
ENCRYPTION_ENABLED = False  # Set to True to encrypt photos/descriptions, False for plaintext (HTTP if False)

# Master encryption key (32 bytes), this is your master encryption key
# Generated with: os.urandom(32).hex()
MASTER_KEY_HEX = ""

# JWT secret for session tokens (32 bytes), this is your encryption session token secret.
JWT_SECRET_HEX = ""

# Admin Credentials
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "password"  # CHANGE THIS!

# ====== UniFi Protect Configuration =======
UNIFI_HOST = "https://" # UniFi Protect Host Application Internal (Local) Address
UNIFI_USERNAME = "" # UniFi Protect Superuser Username
UNIFI_PASSWORD = "" # UniFi Protect Superuser Password
API_KEY = "" # UniFi Protect API Key

# ====== SPEED MONITORING CONFIGURATION =======
# Legacy configuration for v1 speed monitor, this will be replaced in v3.
CAMERA_1_NAME = "" # UniFi Protect Camera Name
CAMERA_2_NAME = "" # UniFi Protect Camera Name
CAMERA_1_ID = "" # UniFi Protect Camera ID, Must Match Corresponding Camera Name (CAM X NAME / ID Must Match)
CAMERA_2_ID = "" # UniFi Protect Camera ID, Must Match Corresponding Camera Name (CAM X NAME / ID Must Match)
# ====== WILL BE DEPRECATED ^^^^^^^^^^^ =======
DISTANCE_FEET = 1.46  # SCALED VALUE, 17.5 inches between cameras
VEHICLE_LENGTH = 15  # Average vehicle length in feet
SPEED_MULTIPLIER = 16.0  # Multiplier to adjust calculated speeds
# ====== WILL BE DEPRECATED ^^^^^^^^^^^ =======

# ====== AI DETECTION CONFIGURATION =======
# AI Provider Selection: "ollama" or "gemini"
AI_PROVIDER = "ollama"  # Default to Ollama for local processing

# Ollama Configuration
# Multiple Ollama servers for load balancing (will use round-robin with automatic failover)
OLLAMA_HOSTS = [
    "http://192.168.173.221:11434",
    "http://192.168.173.196:11434"
]
OLLAMA_MODEL = "gemma3:12b"  # Vision model for image analysis (default gemma3 12b)

# Gemini API Configuration
# Multiple API keys for load balancing (will use round-robin with automatic failover)
# Multiple keys format: GEMINI_API_KEYS = ["key1", "key2"]
GEMINI_API_KEYS = ["AIzaSyCJxAKAR6g_HJUlJ6EGUbWx68M4cSrDFDQ", "AIzaSyCilnBcY5egvuUgM-hUQI73sQyo7TGbPgY"]  # Get API keys from https://aistudio.google.com/app/apikey, keep in mind free accounts have max API query limit of 1,000 per day.
GEMINI_MODEL = "gemini-2.5-flash-lite"  # Options: gemini-2.5-flash-lite, gemini-2.5-flash, gemini-2.5-pro (latter two highly excessive)

# Detection processing intervals
DETECTION_POLL_INTERVAL = 5  # seconds - check for new events in live mode, near realtime
LIVE_DETECTION_WINDOW = 120  # minutes - process events from last 2 hours in background incase of missed events (this will not reprocess already processed detections, only those marked as unprocessed)
INITIAL_PROCESSING_HOURS = 1  # hours - process last 1 hour on startup (runs on every startup to catch up on missed events)

# ====== FILE PATHS =======
THUMBNAIL_DIR = "static/thumbnails" # Static UniFi Protect Detection Snap Storage
DATABASE_PATH = "detections.db"

# ====== WEB SERVER CONFIGURATION =======
WEB_PORT = 8081 # Web Application HTTP Port
DEFAULT_HOURS_BACK = 24 # Default Detections Show (hours)

# ====== SCRYPTED NVR CONFIGURATION =======
SCRYPTED_BASE_URL = "" # Scrypted NVR server URL, this only applies if you have a Scrypted NVR Server, otherwise can be ignored.

# Mapping of camera names to Scrypted camera IDs, this only applies if you have a Scrypted NVR Server, otherwise can be ignored.
SCRYPTED_CAMERA_MAP = {
    "Camera Name": 000, # Replace 000 With 3 Digit Scrypted NVR Camera ID
}

# ====== SYSTEM CONFIGURATION =======
VERIFY_SSL = False # Verify SSL for HTTPS
DEBUG = True # Debug Log Outputs