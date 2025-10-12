# Copyright ©️ Project Teal Lvbs. License Applies
"""
Detection Processor module
Handles smart detection processing with live and historical modes
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import (
    DETECTION_POLL_INTERVAL,
    LIVE_DETECTION_WINDOW,
    INITIAL_PROCESSING_HOURS,
    OLLAMA_HOSTS,
    GEMINI_API_KEYS
)
from database import (
    event_exists,
    save_detection,
    get_selected_cameras,
    get_setting
)
from unifi_api import get_smart_detection_events, get_event_thumbnail, get_camera_name_by_id
from ollama_api import save_thumbnail, analyze_image, GEMINI_API_KEYS as GEMINI_KEYS


def debug_print(message):
    """Simple debug print function with encoding safety"""
    try:
        print(f"[PROCESSOR DEBUG] {message}")
    except UnicodeEncodeError:
        safe_message = str(message).encode('ascii', errors='replace').decode('ascii')
        print(f"[PROCESSOR DEBUG] {safe_message}")


def normalize_detection_type(detection_type):
    """Normalize detection type names for better display"""
    type_map = {
        'alrmSpeak': 'audio',
        'alrmBark': 'bark',
        'alrmCarHorn': 'carhorn',
        'alrmBurglar': 'burglar',
        'person': 'person',
        'vehicle': 'vehicle',
        'animal': 'animal',
        'package': 'package',
        'face': 'face'
    }
    return type_map.get(detection_type, detection_type)


def process_single_detection(event):
    """
    Process a single detection event

    Args:
        event: Detection event dictionary

    Returns:
        Tuple of (success: bool, event_id: str, message: str)
    """
    event_id = event.get("id")
    if not event_id:
        return False, None, "No event ID"

    # Get event details
    timestamp = event.get("start", 0) // 1000
    camera_id = event.get("camera")
    camera_name = get_camera_name_by_id(camera_id) if camera_id else "Unknown Camera"
    smart_detect_types = event.get("smartDetectTypes", [])
    raw_detection_type = smart_detect_types[0] if smart_detect_types else "unknown"
    detection_type = normalize_detection_type(raw_detection_type)

    # Download thumbnail
    thumbnail_data = get_event_thumbnail(event_id)
    if not thumbnail_data:
        return False, event_id, f"No thumbnail available for {event_id[:16]}..."

    # Save thumbnail
    thumbnail_path = save_thumbnail(event_id, thumbnail_data)
    if not thumbnail_path:
        return False, event_id, f"Failed to save thumbnail for {event_id[:16]}..."

    # Analyze with AI
    ai_analysis = analyze_image(detection_type, thumbnail_path)

    # Check if AI analysis failed
    analysis_failed = ai_analysis.startswith("Analysis failed") or ai_analysis == "Analysis unavailable"
    processed_flag = 0 if analysis_failed else 1

    if analysis_failed:
        debug_print(f"[WARN] AI ANALYSIS FAILED for {event_id[:16]}... | {camera_name} | Type: {detection_type}")
        debug_print(f"   Error: {ai_analysis}")

    # Save to database
    if save_detection(event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, processed_flag):
        status = "UNPROCESSED (will retry)" if analysis_failed else "SUCCESS"
        return True, event_id, f"Detection {event_id[:16]}... saved as {status}"
    else:
        return False, event_id, f"Failed to save detection {event_id[:16]}... to database"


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

    # Get selected cameras from database if no camera_filter specified
    if camera_filter is None:
        selected_cameras = get_selected_cameras()
        if selected_cameras:
            camera_filter = [cam['camera_name'] for cam in selected_cameras]
            debug_print(f"Processing {len(camera_filter)} selected cameras from database: {camera_filter}")
        else:
            debug_print(f"No cameras selected in database - processing ALL cameras")
    else:
        debug_print(f"Using provided camera_filter: {camera_filter}")

    # Check if parallel processing is enabled
    parallel_enabled = get_setting('parallel_processing', 'false')
    parallel_enabled = parallel_enabled.lower() == 'true' if isinstance(parallel_enabled, str) else bool(parallel_enabled)

    # Determine max workers based on available resources
    ai_provider = get_setting('ai_provider', 'ollama')
    if ai_provider == 'gemini':
        max_workers = len(GEMINI_KEYS) if parallel_enabled and len(GEMINI_KEYS) > 1 else 1
    else:
        max_workers = len(OLLAMA_HOSTS) if parallel_enabled and len(OLLAMA_HOSTS) > 1 else 1

    if parallel_enabled and max_workers > 1:
        debug_print(f"[PARALLEL MODE] Using {max_workers} workers for parallel processing ({ai_provider.upper()})")
    else:
        debug_print(f"[SEQUENTIAL MODE] Processing one at a time")

    processed_count = 0
    skipped_count = 0

    # Process events immediately (no queue building)
    if parallel_enabled and max_workers > 1:
        # Parallel processing: Submit jobs as we find new events
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}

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

                # Apply camera filter if specified
                if camera_filter and camera_name not in camera_filter:
                    debug_print(f"SKIP (camera filter): {event_id[:16]}... | {camera_name} not in {camera_filter}")
                    continue

                # Submit immediately for processing
                debug_print(f"PROCESSING: {event_id[:16]}... | {detection_type} (raw: {raw_detection_type}) | {camera_name} | ts={timestamp}")
                future = executor.submit(process_single_detection, event)
                futures[future] = event_id

            # Collect results as they complete
            for future in as_completed(futures):
                success, event_id, message = future.result()
                if success:
                    processed_count += 1
                    debug_print(f"[PARALLEL] {message}")
                else:
                    if event_id:
                        debug_print(f"[PARALLEL] {message}")
    else:
        # Sequential processing: Process immediately as we find new events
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

            # Apply camera filter if specified
            if camera_filter and camera_name not in camera_filter:
                debug_print(f"SKIP (camera filter): {event_id[:16]}... | {camera_name} not in {camera_filter}")
                continue

            # Process immediately
            debug_print(f"PROCESSING: {event_id[:16]}... | {detection_type} (raw: {raw_detection_type}) | {camera_name} | ts={timestamp}")
            success, event_id, message = process_single_detection(event)
            if success:
                processed_count += 1
                debug_print(f"[SEQUENTIAL] {message}")
            else:
                if event_id:
                    debug_print(f"[SEQUENTIAL] {message}")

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