# Copyright ©️ Project Teal Lvbs. License Applies
"""
UniFi Protect Speed Monitor with AI Detection
Main application entry point

This is a refactored modular version of the application.
All functionality has been split into separate modules for better maintainability.
"""

import os
import time
import threading
from flask import Flask

# Import modular components
from config import (
    WEB_PORT, DEBUG,
    ENCRYPTION_ENABLED, MASTER_KEY_HEX, JWT_SECRET_HEX,
    AUTH_DATABASE, DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD
)
from database import init_database
from routes import register_routes
from detection_processor import detection_processor_loop

# Import crypto library
try:
    import crypto
    import auth
    CRYPTO_AVAILABLE = True
except ImportError as e:
    print(f"[!] Warning: Crypto library not available: {e}")
    CRYPTO_AVAILABLE = False


def create_html_templates():
    """Create HTML templates if they don't exist"""
    template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
    os.makedirs(template_dir, exist_ok=True)

    # Templates are already created in the templates/ directory
    # This function ensures the directory exists
    print(f"[+] Template directory: {template_dir}")


def create_app():
    """Create and configure Flask application"""
    app = Flask(__name__)

    # Disable template caching for development
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.jinja_env.auto_reload = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

    # Create templates
    create_html_templates()

    # Register all routes
    register_routes(app)

    return app


def run_web_server(app):
    """Run the Flask web server"""
    app.run(host='0.0.0.0', port=WEB_PORT, debug=False)


def init_encryption():
    """Initialize authentication system and create default admin user"""
    if not CRYPTO_AVAILABLE:
        print("[+] Crypto library not available - authentication disabled")
        return

    print("[+] Initializing authentication system...")

    try:
        # Convert JWT secret to bytes
        jwt_secret = bytes.fromhex(JWT_SECRET_HEX)

        # Initialize JWT secret in auth module
        auth.init_jwt_secret(jwt_secret)
        print("[+]   - JWT secret initialized")

        # Initialize auth database
        auth.init_auth_database(AUTH_DATABASE)
        print("[+]   - Auth database initialized")

        # Check if any users exist
        existing_users = auth.list_users(AUTH_DATABASE)

        if not existing_users:
            # Create default admin user
            print(f"[+]   - Creating default admin user: {DEFAULT_ADMIN_USERNAME}")

            # Only use master key if encryption is enabled
            master_key = None
            if ENCRYPTION_ENABLED:
                master_key = bytes.fromhex(MASTER_KEY_HEX)
                print("[+]   - Encryption enabled: user will have encrypted master key")
            else:
                print("[+]   - Encryption disabled: data stored in plaintext")

            auth.create_user(
                db_path=AUTH_DATABASE,
                username=DEFAULT_ADMIN_USERNAME,
                password=DEFAULT_ADMIN_PASSWORD,
                is_admin=True,
                master_key=master_key
            )
            print("[+]   WARNING: CHANGE DEFAULT PASSWORD IMMEDIATELY AFTER FIRST LOGIN!")
        else:
            print(f"[+]   - Found {len(existing_users)} existing user(s)")

        print("[+] Authentication system initialized successfully")

    except Exception as e:
        print(f"[!] Error initializing authentication: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main application entry point"""
    print("[+] ========================================")
    print("[+] UniFi Protect Speed Monitor v2.0")
    print("[+] With AI-Powered Detection Analysis")
    print("[+] ========================================")
    print()

    # Initialize database
    print("[+] Initializing database...")
    init_database()
    print("[+] Database initialized successfully")

    # Initialize encryption and authentication
    init_encryption()

    # Create Flask app
    print("[+] Creating Flask application...")
    app = create_app()

    # Start background detection processor
    print("[+] Starting background detection processor...")
    print("[+]   - Initial 1-hour processing will run on startup")
    print("[+]   - Live processing (last 60 minutes) will run every 30 seconds")
    detector_thread = threading.Thread(target=detection_processor_loop)
    detector_thread.daemon = True
    detector_thread.start()

    # Start web server
    print()
    print("[+] ========================================")
    print("[+] Web interface starting...")
    print(f"[+] Speed Monitor:    http://localhost:{WEB_PORT}")
    print(f"[+] AI Detections:    http://localhost:{WEB_PORT}/detections")
    print(f"[+] Camera Selection: http://localhost:{WEB_PORT}/camera-select")
    print("[+] ========================================")
    print()

    web_thread = threading.Thread(target=run_web_server, args=(app,))
    web_thread.daemon = True
    web_thread.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        print("[+] Shutting down...")
        print("[+] Goodbye!")


if __name__ == "__main__":
    main()