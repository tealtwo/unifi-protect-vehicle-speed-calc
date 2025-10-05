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
from config import WEB_PORT, DEBUG
from database import init_database
from routes import register_routes
from detection_processor import detection_processor_loop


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