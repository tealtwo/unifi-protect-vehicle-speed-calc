# Copyright ©️ Project Teal Lvbs. License Applies
"""
Detection Processor module
Handles smart detection processing with live and historical modes
"""

import time
from config import (
    DETECTION_POLL_INTERVAL,
    LIVE_DETECTION_WINDOW,
    INITIAL_PROCESSING_HOURS
)
from database import (
    event_exists,
    save_detection,
    get_selected_cameras
)
from unifi_api import get_smart_detection_events, get_event_thumbnail, get_camera_name_by_id
from ollama_api import save_thumbnail, analyze_with_ollama


def debug_print(message):
    """Simple debug print function"""
    print(f"[PROCESSOR DEBUG] {message}")


def normalize_detection_type(detection_type):
    """Normalize detection type names for better display"""
    type_map = {
        'alrmSpeak': 'audio',
        'person': 'person',
        'vehicle': 'vehicle',
        'animal': 'animal',
        'package': 'package',
        'face': 'face'
    }
    return type_map.get(detection_type, detection_type)


def process_smart_detections(hours_back=None, minutes_back=None, camera_filter=None):
    """
    Process smart detection events and analyze with AI

    Args:
        hours_back: Number of hours to look back (default: None, uses live window)
        minutes_back: Number of minutes to look back (overrides hours_back if specified)
        camera_filter: List of camera names to filter (None = process all cameras)

    Returns:
        Tuple of (processed_count, skipped_count)
    """
    # Determine time window
    if minutes_back is not None:
        debug_print(f"Processing detections from the last {minutes_back} minutes")
        events = get_smart_detection_events(minutes_back=minutes_back)
    elif hours_back is not None:
        debug_print(f"Processing detections from the past {hours_back} hours")
        events = get_smart_detection_events(hours_back=hours_back)
    else:
        # Default to live window
        debug_print(f"Processing live detections from the last {LIVE_DETECTION_WINDOW} minutes")
        events = get_smart_detection_events(minutes_back=LIVE_DETECTION_WINDOW)

    debug_print(f"Retrieved {len(events)} events from UniFi Protect")

    if events:
        timestamps = [e.get("start", 0) // 1000 for e in events]
        debug_print(f"Event time range: newest={max(timestamps)}, oldest={min(timestamps)}")
        debug_print(f"Event IDs (first 3): {[e.get('id', 'N/A')[:16] + '...' for e in events[:3]]}")

    # Sort events newest first by start timestamp
    events.sort(key=lambda x: x.get("start", 0), reverse=True)
    debug_print(f"Sorted events newest to oldest for sequential processing")

    debug_print(f"Processing ALL cameras - filtering happens only on frontend display")

    processed_count = 0
    skipped_count = 0

    for event in events:
        event_id = event.get("id")
        if not event_id:
            continue

        # Get event details for logging
        timestamp = event.get("start", 0) // 1000
        camera_id = event.get("camera")
        camera_name = get_camera_name_by_id(camera_id) if camera_id else "Unknown Camera"
        smart_detect_types = event.get("smartDetectTypes", [])
        raw_detection_type = smart_detect_types[0] if smart_detect_types else "unknown"
        detection_type = normalize_detection_type(raw_detection_type)

        # Skip if already processed
        if event_exists(event_id):
            skipped_count += 1
            debug_print(f"SKIP (exists in DB): {event_id[:16]}... | {detection_type} | {camera_name} | ts={timestamp}")
            continue

        # NO CAMERA FILTERING - Process all cameras, filter only on frontend
        # Apply camera filter only if explicitly specified (for special use cases)
        if camera_filter and camera_name not in camera_filter:
            debug_print(f"SKIP (camera filter): {event_id[:16]}... | {camera_name} not in {camera_filter}")
            continue

        debug_print(f"PROCESSING: {event_id[:16]}... | {detection_type} (raw: {raw_detection_type}) | {camera_name} | ts={timestamp}")

        # Download thumbnail
        thumbnail_data = get_event_thumbnail(event_id)
        if not thumbnail_data:
            debug_print(f"Skipping event {event_id}: no thumbnail available")
            continue

        # Save thumbnail
        thumbnail_path = save_thumbnail(event_id, thumbnail_data)
        if not thumbnail_path:
            debug_print(f"Skipping event {event_id}: failed to save thumbnail")
            continue

        # Analyze with Ollama
        ai_analysis = analyze_with_ollama(detection_type, thumbnail_path)

        # Check if AI analysis failed
        analysis_failed = ai_analysis in ["Analysis failed", "Analysis unavailable"]
        processed_flag = 0 if analysis_failed else 1

        # Save to database (mark as unprocessed if analysis failed so it can be retried)
        if save_detection(event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, processed_flag):
            if analysis_failed:
                debug_print(f"Detection {event_id} saved as UNPROCESSED (analysis failed, will retry)")
            else:
                debug_print(f"Successfully processed event {event_id}")
            processed_count += 1
        else:
            skipped_count += 1

    debug_print(f"Processing complete: {processed_count} new, {skipped_count} already processed")

    if processed_count == 0 and len(events) > 0:
        debug_print(f"WARNING: Retrieved {len(events)} events but ALL were already in database")
        debug_print(f"This means no new events occurred in the time window")

    return processed_count, skipped_count


def run_initial_processing():
    """
    Run initial historical processing on startup
    Always runs to catch events that happened while app was down
    """
    debug_print(f"Starting initial {INITIAL_PROCESSING_HOURS}-hour historical processing")
    debug_print("This runs EVERY startup to catch any events missed during downtime")
    processed, skipped = process_smart_detections(hours_back=INITIAL_PROCESSING_HOURS)

    debug_print(f"Initial processing complete: {processed} new, {skipped} skipped")
    return processed, skipped


def run_live_processing():
    """Run live processing (last few minutes only)"""
    return process_smart_detections(minutes_back=LIVE_DETECTION_WINDOW)


def run_manual_historical_processing(hours_back):
    """
    Run manual historical processing for a specified time period

    Args:
        hours_back: Number of hours to process

    Returns:
        Tuple of (processed_count, skipped_count)
    """
    debug_print(f"Starting manual historical processing for {hours_back} hours")
    return process_smart_detections(hours_back=hours_back)


def detection_processor_loop():
    """
    Background thread that processes detections every DETECTION_POLL_INTERVAL seconds
    Only processes recent events (LIVE_DETECTION_WINDOW) in live mode
    """
    debug_print("Detection processor thread started")

    # Wait a bit for the system to fully initialize
    time.sleep(5)

    # Run initial processing
    debug_print("Running initial processing...")
    try:
        initial_processed, initial_skipped = run_initial_processing()
        debug_print(f"Initial processing done: {initial_processed} new, {initial_skipped} skipped")
    except Exception as e:
        debug_print(f"Error in initial processing: {str(e)}")

    # Enter live processing loop
    while True:
        try:
            time.sleep(DETECTION_POLL_INTERVAL)
            debug_print("Running live detection processing...")
            processed, skipped = run_live_processing()
            debug_print(f"Live processing complete: {processed} new, {skipped} skipped")
        except Exception as e:
            debug_print(f"Error in detection processor loop: {str(e)}")