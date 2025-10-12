# UniFi Protect Speed Monitor

A simple tool to calculate vehicle speeds using motion detection events from UniFi Protect cameras. Perfect for monitoring traffic patterns on your street without expensive specialized equipment.

![UniFi Protect Speed Monitor](https://i.ibb.co/0yQTz7KF/Screenshot-2025-10-11-234510.png)

## What is this?

I built this tool to monitor traffic speeds on my street using my existing Ubiquiti UniFi Protect cameras. Instead of buying expensive speed monitoring equipment, this app uses the smart AI detection capabilities of UniFi Protect cameras to calculate vehicle speeds based on how long vehicles appear in each camera's field of view (per frame).

The algorithm uses the known length of average vehicles combined with the time they're visible to estimate speed.

## DISCLAIMER (Well, not really):
I am working on a much better version of this app, it will be the apart of the v2 release. This release will contain local-AI-image processing to describe what is happening in the image with support for Protect Smart Detections.

## Getting Started

### Quick Start (Recommended)

1. Fill out the configuration in `config.py` with your UniFi Protect credentials and settings
2. Run the deployment script: `./deploy.sh`

The app will be available at http://localhost:8081/detections

### Docker (Manual)

If you prefer to use Docker manually:

```bash
# Build the Docker image
docker build -t unifi-speed-monitor .

# Run the container
docker run -d -p 8081:8081 --restart unless-stopped --name speed-monitor unifi-speed-monitor
```

The app will be available at http://localhost:8081 or http://yourlocalip:8081

### Manual Installation

1. Clone this repo
2. Install requirements: `pip install -r requirements.txt`
3. Edit the configuration variables in `config.py`
4. Run it: `python app.py`

## Configuration

All configuration is done in the `config.py` file. Edit these variables:

```python
# ====== UniFi Protect Configuration =======
UNIFI_HOST = "https://"  # Your Protect host
UNIFI_USERNAME = ""  # UniFi Protect Superuser Username
UNIFI_PASSWORD = ""  # UniFi Protect Superuser Password
API_KEY = ""  # UniFi Protect API key

# ====== Admin Credentials =======
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "password"  # CHANGE THIS!

# ====== Speed Monitoring Configuration =======
CAMERA_1_NAME = ""  # UniFi Protect Camera Name
CAMERA_2_NAME = ""  # UniFi Protect Camera Name
CAMERA_1_ID = ""  # UniFi Protect Camera ID
CAMERA_2_ID = ""  # UniFi Protect Camera ID
DISTANCE_FEET = 1.46  # Distance between cameras in feet

# ====== AI Detection Configuration =======
AI_PROVIDER = "ollama"  # Options: "ollama" or "gemini"
OLLAMA_HOSTS = ["http://localhost:11434"]  # Ollama server(s)
OLLAMA_MODEL = "gemma3:12b"  # Vision model for image analysis
```

The most important settings to get right:

- **Distance Between Cameras**: Distance between the lense of your two camera, the distance must be measured horizontally using something like iOS Measure, or an Android Equivalent, alternative methods may be used as well.

## How to Use

1. Access the web interface at http://localhost:8081
2. The dashboard displays estimated vehicle speeds from your cameras
3. Use the "Hours to look back" selector to choose how far back to analyze speeds

## Features

- 🚗 Calculates vehicle speeds based on UniFi Protect motion events
- 📊 Visual dashboard with speed statistics
- 🔄 Adjustable calibration
- 🔧 Easily Configurable
- 🐳 Easy Docker deployment

## Limitations

- Works best with cameras that have a clear view of the street
- Accuracy depends on camera placement and calibration
- Not intended for law enforcement or official speed measurements

## Troubleshooting

- **No events detected**: Make sure motion detection is enabled in UniFi Protect
- **Speeds seem wrong**: Adjust the speed multiplier in the configuration
- **Connection issues**: Verify your UniFi credentials and network connectivity
- **API errors**: Make sure your API key has the right permissions

## License

This project is licensed under the [Teal Lvbs License](https://github.com/tealtwo/license).

Copyright ©️ Project Teal Lvbs
