# Copyright ©️ Project Teal Lvbs. License Applies
"""
Configuration module for UniFi Protect Speed Monitor
Contains all configuration constants and settings
"""

import sys
import os

# Add crypto library to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'unifi-crypto-lib'))

# ====== ENCRYPTION CONFIGURATION =======
# Controls data encryption only (thumbnails & AI descriptions)
# Authentication/login is always required regardless of this setting
ENCRYPTION_ENABLED = False  # Set to True to encrypt photos/descriptions, False for plaintext (HTTPS recommended)

# Master encryption key (32 bytes - DO NOT SHARE OR COMMIT TO PUBLIC REPOS)
# Generated with: os.urandom(32).hex()
MASTER_KEY_HEX = "ce036e6b297bf07c741ea50d35abc4701f2d3e4a5b6c7d8e9f0a1b2c3d4e5f60"

# JWT secret for session tokens (32 bytes - DO NOT SHARE)
JWT_SECRET_HEX = "a1b2c3d4e5f67890abcdef1234567890fedcba0987654321a1b2c3d4e5f67890"

# Auth database path
AUTH_DATABASE = os.path.join(os.path.dirname(__file__), "auth.db")

# Default admin credentials (CHANGE THESE ON FIRST DEPLOY!)
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "UniFiAdmin2025!"  # Change this immediately after first login!

# ====== UNIFI PROTECT CONFIGURATION =======
UNIFI_HOST = "https://192.168.173.165" # UniFi Protect Host Application Internal (Local) Address
UNIFI_USERNAME = "speed" # UniFi Protect Superuser Username
UNIFI_PASSWORD = "Bubby123@123" # UniFi Protect Superuser Password
API_KEY = "z-0FrfntnaCks_SvZoY5C0t0oy08HxDL" # UniFi Protect API Key

# ====== SPEED MONITORING CONFIGURATION =======
# Legacy configuration - will be replaced by database selection
CAMERA_1_NAME = "Left Street AI Pro"
CAMERA_2_NAME = "Right Street G5 Bullet"
CAMERA_1_ID = "682a74d7003d4503e454e44b"
CAMERA_2_ID = "66fb61fd01afbd03e400040d"
# ====== WILL BE DEPRECATED ^^^^^^^^^^^ =======
DISTANCE_FEET = 1.46  # 17.5 inches between cameras
VEHICLE_LENGTH = 15  # Average vehicle length in feet
SPEED_MULTIPLIER = 16.0  # Multiplier to adjust calculated speeds

# ====== AI DETECTION CONFIGURATION =======
# AI Provider Selection: "ollama" or "gemini"
AI_PROVIDER = "ollama"  # Default to Ollama for local processing

# Ollama Configuration (Local AI)
# Multiple Ollama servers for load balancing (will use round-robin with automatic failover)
OLLAMA_HOSTS = [
    "http://192.168.173.221:11434",
    "http://192.168.173.196:11434"  # Second Ollama server
]
OLLAMA_MODEL = "gemma3:12b"  # Vision model for image analysis

# Gemini API Configuration (Cloud AI)
# Multiple API keys for load balancing (will use round-robin with automatic failover)
# Single key format (backward compatible): GEMINI_API_KEYS = "your-key-here"
# Multiple keys format: GEMINI_API_KEYS = ["key1", "key2"]
GEMINI_API_KEYS = ["AIzaSyCJxAKAR6g_HJUlJ6EGUbWx68M4cSrDFDQ", "AIzaSyCilnBcY5egvuUgM-hUQI73sQyo7TGbPgY"]  # Get API keys from https://aistudio.google.com/app/apikey
GEMINI_MODEL = "gemini-2.5-flash-lite"  # Options: gemini-2.5-flash-lite, gemini-2.5-flash, gemini-2.5-pro (latter two excessive)

# Detection processing intervals
DETECTION_POLL_INTERVAL = 5  # seconds - check for new events in live mode (reduced from 30 for near-realtime)
LIVE_DETECTION_WINDOW = 120  # minutes - process events from last 2 hours in background (increased to reduce missed events)
INITIAL_PROCESSING_HOURS = 1  # hours - process last 1 hour on startup (runs EVERY startup to catch missed events)

# ====== FILE PATHS =======
THUMBNAIL_DIR = "static/thumbnails"
DATABASE_PATH = "detections.db"

# ====== WEB SERVER CONFIGURATION =======
WEB_PORT = 8081
DEFAULT_HOURS_BACK = 24

# ====== SCRYPTED NVR CONFIGURATION =======
SCRYPTED_BASE_URL = "https://home.teallvbs.xyz/endpoint/@scrypted/nvr/public/#/timeline" # Scrypted NVR server URL

# Mapping of camera names to Scrypted camera IDs
SCRYPTED_CAMERA_MAP = {
    "Backyard G5 PTZ": 251,
    "Front Yard G5 Bullet": 203,
    "Left Street AI Pro": 216,
    "Right Street G5 Bullet": 210,
    "Right Side G5 Bullet": 211,
    "Right Side G5 Bullet 2": 175,
    "Shed G5 Bullet 2": 182,
    "Shed G5 Bullet": 209,
    "Backyard G5 Bullet": 208,
    "Chimney G5 PTZ": 217,
    "Left Side G5 Bullet": 207,
    "Left Side G5 Bullet 2": 176,
    "Driveway G3 Flex": 212,
    "Living Room G4 Instant": 213,
    "Server Room G3 Flex": 177,
    "Neighbor Left Tree G6 Bullet": 239,
    "Front Door G4 Doorbell Pro": 255,
    "Front Yard (Left) G4 Instant": 263
}

# ====== SYSTEM CONFIGURATION =======
VERIFY_SSL = False
DEBUG = True