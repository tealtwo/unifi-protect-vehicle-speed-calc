# Copyright ©️ Project Teal Lvbs. License Applies
"""
UniFi Protect API module
Handles all interactions with the UniFi Protect API
"""

import requests
import urllib3
from datetime import datetime, timedelta
from config import (
    UNIFI_HOST, UNIFI_USERNAME, UNIFI_PASSWORD, API_KEY, VERIFY_SSL,
    CAMERA_1_ID, CAMERA_2_ID, CAMERA_1_NAME, CAMERA_2_NAME,
    VEHICLE_LENGTH, SPEED_MULTIPLIER
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Global session for API requests
session = requests.Session()
auth_cookies = {}


def debug_print(message):
    """Simple debug print function with encoding safety"""
    try:
        print(f"[UNIFI DEBUG] {message}")
    except UnicodeEncodeError:
        safe_message = str(message).encode('ascii', errors='replace').decode('ascii')
        print(f"[UNIFI DEBUG] {safe_message}")


def authenticate_with_protect():
    """Authenticate with UniFi Protect using available methods"""
    global auth_cookies

    # Try API key authentication first
    debug_print("Trying API key authentication")
    session.headers.clear()
    session.headers.update({
        'X-API-KEY': API_KEY,
        'Accept': 'application/json'
    })

    bootstrap_url = f"{UNIFI_HOST}/proxy/protect/api/bootstrap"
    try:
        response = session.get(bootstrap_url, verify=VERIFY_SSL)
        debug_print(f"API key auth response: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                debug_print("API key authentication successful")
                return True
            except:
                debug_print("Response is not valid JSON")
    except Exception as e:
        debug_print(f"Error with API key auth: {str(e)}")

    # Try username/password authentication
    if UNIFI_USERNAME and UNIFI_PASSWORD:
        debug_print("Trying username/password authentication")
        login_endpoints = [
            "/api/auth/login",
            "/proxy/network/api/login",
            "/api/login",
            "/api/auth"
        ]

        for endpoint in login_endpoints:
            login_url = f"{UNIFI_HOST}{endpoint}"
            debug_print(f"Trying login endpoint: {login_url}")
            payload = {
                "username": UNIFI_USERNAME,
                "password": UNIFI_PASSWORD,
                "remember": True
            }

            session.headers.clear()
            session.cookies.clear()

            try:
                response = session.post(login_url, json=payload, verify=VERIFY_SSL)
                debug_print(f"Login response: {response.status_code}")

                if response.status_code in [200, 201, 204]:
                    auth_cookies = dict(session.cookies)
                    debug_print(f"Cookies received: {list(auth_cookies.keys())}")

                    # Verify authentication with bootstrap
                    try:
                        bootstrap_response = session.get(bootstrap_url, verify=VERIFY_SSL)
                        debug_print(f"Bootstrap response: {bootstrap_response.status_code}")

                        if bootstrap_response.status_code == 200:
                            try:
                                data = bootstrap_response.json()
                                debug_print("Username/password authentication successful")
                                return True
                            except:
                                debug_print("Bootstrap response is not valid JSON")
                    except Exception as e:
                        debug_print(f"Error with bootstrap: {str(e)}")
            except Exception as e:
                debug_print(f"Error with login: {str(e)}")

    debug_print("All authentication methods failed")
    return False


def get_all_cameras():
    """Fetch all cameras from UniFi Protect"""
    if not authenticate_with_protect():
        debug_print("Authentication failed, cannot get cameras")
        return []

    bootstrap_url = f"{UNIFI_HOST}/proxy/protect/api/bootstrap"
    debug_print(f"Getting cameras from: {bootstrap_url}")

    try:
        response = session.get(bootstrap_url, verify=VERIFY_SSL)
        debug_print(f"Bootstrap response: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                if "cameras" in data:
                    cameras = data["cameras"]
                    debug_print(f"Found {len(cameras)} cameras")

                    result = []
                    for camera in cameras:
                        camera_info = {
                            'id': camera.get("id") or "Unknown",
                            'name': camera.get("name") or "Unknown Camera",
                            'model': camera.get("type") or "Unknown",
                            'is_connected': camera.get("isConnected", False),
                            'is_recording': camera.get("isRecording", False)
                        }
                        result.append(camera_info)
                        debug_print(f"Camera: {camera_info['name']}, ID: {camera_info['id']}, Model: {camera_info['model']}")

                    return result
                else:
                    debug_print("No cameras found in response")
            except Exception as e:
                debug_print(f"Error parsing bootstrap response: {str(e)}")
        else:
            debug_print(f"Bootstrap request failed: {response.status_code}")
    except Exception as e:
        debug_print(f"Error getting bootstrap data: {str(e)}")

    return []


def get_camera_ids_from_protect():
    """Get camera IDs for legacy speed monitoring (backwards compatibility)"""
    if CAMERA_1_ID and CAMERA_2_ID:
        debug_print("Using manually configured camera IDs")
        return {
            "cam1": CAMERA_1_ID,
            "cam2": CAMERA_2_ID
        }

    if not authenticate_with_protect():
        debug_print("Authentication failed, cannot get camera IDs")
        return None

    cameras = get_all_cameras()
    cam_ids = {}

    for camera in cameras:
        name = camera.get("name", "")
        camera_id = camera.get("id", "")

        if name == CAMERA_1_NAME:
            cam_ids["cam1"] = camera_id
            debug_print(f"Matched Camera 1: {name}, ID: {camera_id}")
        elif name == CAMERA_2_NAME:
            cam_ids["cam2"] = camera_id
            debug_print(f"Matched Camera 2: {name}, ID: {camera_id}")

    if "cam1" in cam_ids and "cam2" in cam_ids:
        debug_print("Found both cameras")
        return cam_ids

    debug_print("Failed to find both cameras by name")
    return None


def get_camera_name_by_id(camera_id):
    """Get camera name from camera ID"""
    if not authenticate_with_protect():
        return "Unknown Camera"

    bootstrap_url = f"{UNIFI_HOST}/proxy/protect/api/bootstrap"
    try:
        response = session.get(bootstrap_url, verify=VERIFY_SSL)
        if response.status_code == 200:
            data = response.json()
            if "cameras" in data:
                for camera in data["cameras"]:
                    if camera.get("id") == camera_id:
                        return camera.get("name", "Unknown Camera")
    except Exception as e:
        debug_print(f"Error getting camera name: {str(e)}")

    return "Unknown Camera"


def get_smart_detection_events(hours_back=24, minutes_back=None):
    """
    Fetch smart detection events from UniFi Protect

    Args:
        hours_back: Number of hours to look back (default: 24)
        minutes_back: If specified, overrides hours_back to look back this many minutes
    """
    if not authenticate_with_protect():
        debug_print("Authentication failed, cannot get smart detection events")
        return []

    end_time = datetime.now()

    if minutes_back is not None:
        start_time = end_time - timedelta(minutes=minutes_back)
        debug_print(f"Getting smart detection events from the last {minutes_back} minutes")
    else:
        start_time = end_time - timedelta(hours=hours_back)
        debug_print(f"Getting smart detection events from the past {hours_back} hours")

    start_timestamp = int(start_time.timestamp() * 1000)
    end_timestamp = int(end_time.timestamp() * 1000)

    events_url = f"{UNIFI_HOST}/proxy/protect/api/events"

    # First try: Get ALL events to see what types exist (diagnostic)
    params_diagnostic = {
        "start": start_timestamp,
        "end": end_timestamp,
        "limit": 100  # Just get a sample
    }

    try:
        response_diagnostic = session.get(events_url, params=params_diagnostic, verify=VERIFY_SSL)
        if response_diagnostic.status_code == 200:
            all_events = response_diagnostic.json()
            if isinstance(all_events, list) and len(all_events) > 0:
                event_types = set(e.get("type") for e in all_events if e.get("type"))
                debug_print(f"DIAGNOSTIC: Found event types in API: {event_types}")
    except:
        pass

    # Now get smart detection events
    # Try WITHOUT type filter to get ALL events with smartDetectTypes
    params = {
        "start": start_timestamp,
        "end": end_timestamp,
        "limit": 5000  # Increased from 500 to capture more detections
    }

    try:
        response = session.get(events_url, params=params, verify=VERIFY_SSL)
        debug_print(f"Smart detection events response: {response.status_code}")

        if response.status_code == 200:
            try:
                all_events = response.json()
                # Filter for events with smartDetectTypes (actual smart detections)
                events = [e for e in all_events if e.get("smartDetectTypes")]
                debug_print(f"Found {len(all_events)} total events, {len(events)} have smartDetectTypes")
                return events if isinstance(events, list) else []
            except Exception as e:
                debug_print(f"Error parsing smart detection events: {str(e)}")
        else:
            debug_print(f"Failed to get smart detection events: {response.status_code}")
    except Exception as e:
        debug_print(f"Error fetching smart detection events: {str(e)}")

    return []


def get_motion_events(cam_id, hours_back=1):
    """Get motion events for a specific camera (for speed monitoring)"""
    if not cam_id:
        debug_print("Invalid camera ID")
        return []

    if not authenticate_with_protect():
        debug_print("Authentication failed, cannot get events")
        return []

    end_time = datetime.now()
    start_time = end_time - timedelta(hours=hours_back)
    start_timestamp = int(start_time.timestamp() * 1000)
    end_timestamp = int(end_time.timestamp() * 1000)

    events_url = f"{UNIFI_HOST}/proxy/protect/api/events"
    params = {
        "start": start_timestamp,
        "end": end_timestamp,
        "cameras": [cam_id],
        "limit": 500
    }

    debug_print(f"Getting all events for camera {cam_id}")

    try:
        response = session.get(events_url, params=params, verify=VERIFY_SSL)
        debug_print(f"Events response: {response.status_code}")

        if response.status_code == 200:
            try:
                all_events = response.json()
                if isinstance(all_events, list) and all_events:
                    filtered_events = [event for event in all_events if
                                       event.get("type") in ["motion", "smartDetectZone"] and
                                       "start" in event and
                                       ("end" in event or "lastSeen" in event)]
                    debug_print(f"Found {len(filtered_events)} usable events out of {len(all_events)} total")
                    return filtered_events
                debug_print(f"No events found or unexpected format")
                return []
            except Exception as e:
                debug_print(f"Error parsing events: {str(e)}")
    except Exception as e:
        debug_print(f"Error getting events: {str(e)}")

    debug_print("Failed to get events")
    return []


def get_event_thumbnail(event_id):
    """Download thumbnail image for an event"""
    if not authenticate_with_protect():
        debug_print("Authentication failed, cannot get thumbnail")
        return None

    thumbnail_url = f"{UNIFI_HOST}/proxy/protect/api/events/{event_id}/thumbnail"
    debug_print(f"Fetching thumbnail for event {event_id}")

    try:
        response = session.get(thumbnail_url, verify=VERIFY_SSL)
        if response.status_code == 200:
            return response.content
        else:
            debug_print(f"Failed to get thumbnail: {response.status_code}")
    except Exception as e:
        debug_print(f"Error fetching thumbnail: {str(e)}")

    return None


def calculate_speed_from_detection_duration(event, vehicle_length=VEHICLE_LENGTH, multiplier=SPEED_MULTIPLIER):
    """Calculate speed from event duration (for speed monitoring)"""
    try:
        start_time = event["start"] / 1000  # Convert from ms to seconds
        end_time = None

        if "end" in event:
            end_time = event["end"] / 1000
        elif "lastSeen" in event:
            end_time = event["lastSeen"] / 1000

        if not end_time:
            debug_print("No end time found in event")
            return None

        duration = end_time - start_time

        if duration < 0.1 or duration > 30:
            debug_print(f"Event duration out of range: {duration:.2f}s")
            return None

        raw_speed = (vehicle_length / duration) * 0.681818
        adjusted_speed = raw_speed * multiplier
        debug_print(f"Duration: {duration:.2f}s, Raw: {raw_speed:.1f} mph, Adjusted: {adjusted_speed:.1f} mph")
        return round(adjusted_speed, 1)
    except Exception as e:
        debug_print(f"Error in speed calculation: {str(e)}")
        return None