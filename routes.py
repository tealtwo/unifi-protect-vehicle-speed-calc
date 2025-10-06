# Copyright ©️ Project Teal Lvbs. License Applies
"""
Flask Routes module
Defines all web application routes and API endpoints
"""

from flask import render_template, jsonify, request, send_from_directory
from datetime import datetime, timedelta
from config import (
    DISTANCE_FEET, CAMERA_1_NAME, CAMERA_2_NAME,
    VEHICLE_LENGTH, SPEED_MULTIPLIER, DEFAULT_HOURS_BACK,
    THUMBNAIL_DIR
)
from database import (
    get_detections,
    search_detections,
    save_camera_selections,
    get_selected_cameras,
    get_all_camera_selections,
    get_setting,
    set_setting
)
from unifi_api import (
    get_all_cameras,
    get_camera_ids_from_protect,
    get_motion_events,
    calculate_speed_from_detection_duration
)
from detection_processor import (
    run_live_processing,
    run_manual_historical_processing
)


# Global state
speed_results = []
camera_ids = {}
last_update_time = None
debug_logs = []


def debug_print(message):
    global debug_logs
    print(f"[ROUTES DEBUG] {message}")
    timestamp = datetime.now().strftime('%H:%M:%S')
    debug_logs.append(f"[{timestamp}] {message}")
    if len(debug_logs) > 1000:
        debug_logs = debug_logs[-1000:]


def process_events(hours_back=DEFAULT_HOURS_BACK, vehicle_length=VEHICLE_LENGTH, speed_multiplier=SPEED_MULTIPLIER):
    """Process speed monitoring events (legacy functionality)"""
    global speed_results, camera_ids, last_update_time, debug_logs

    debug_print(f"Processing events from the past {hours_back} hours")
    debug_print(f"Using vehicle length: {vehicle_length}ft, speed multiplier: {speed_multiplier}")

    debug_logs = []
    camera_ids = get_camera_ids_from_protect()

    if not camera_ids or "cam1" not in camera_ids or "cam2" not in camera_ids:
        debug_print("Failed to get valid camera IDs")
        return []

    debug_print(f"Using camera IDs: cam1={camera_ids['cam1']}, cam2={camera_ids['cam2']}")

    cam1_events = get_motion_events(camera_ids["cam1"], hours_back)
    cam2_events = get_motion_events(camera_ids["cam2"], hours_back)

    debug_print(f"Found {len(cam1_events)} usable events for camera 1")
    debug_print(f"Found {len(cam2_events)} usable events for camera 2")

    results = []

    for camera_name, events in [
        (CAMERA_1_NAME, cam1_events),
        (CAMERA_2_NAME, cam2_events)
    ]:
        for event in events:
            speed = calculate_speed_from_detection_duration(event, vehicle_length, speed_multiplier)
            if speed is not None:
                timestamp = event["start"] / 1000
                end_time = event.get("end", event.get("lastSeen", 0)) / 1000
                duration = end_time - timestamp
                result = {
                    "camera": camera_name,
                    "camera_time": datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S'),
                    "speed_mph": speed,
                    "timestamp": int(timestamp),
                    "duration": round(duration, 2)
                }
                results.append(result)
                debug_print(f"Added result: {camera_name}, speed: {speed} mph, duration: {duration:.2f}s")

    results.sort(key=lambda x: x["timestamp"], reverse=True)
    debug_print(f"Total valid speed calculations: {len(results)}")

    speed_results = results
    last_update_time = datetime.now()

    return results


def register_routes(app):
    """Register all Flask routes"""

    @app.route('/')
    def index():
        return render_template('index.html',
                               distance=DISTANCE_FEET,
                               camera1=CAMERA_1_NAME,
                               camera2=CAMERA_2_NAME,
                               vehicle_length=VEHICLE_LENGTH,
                               speed_multiplier=SPEED_MULTIPLIER)

    @app.route('/api/speeds')
    def get_speeds():
        global speed_results, last_update_time, debug_logs
        try:
            hours = int(request.args.get('hours', DEFAULT_HOURS_BACK))
        except ValueError:
            hours = DEFAULT_HOURS_BACK

        try:
            vehicle_length = float(request.args.get('vehicleLength', VEHICLE_LENGTH))
        except ValueError:
            vehicle_length = VEHICLE_LENGTH

        try:
            speed_multiplier = float(request.args.get('speedMultiplier', SPEED_MULTIPLIER))
        except ValueError:
            speed_multiplier = SPEED_MULTIPLIER

        results = process_events(hours, vehicle_length, speed_multiplier)

        return jsonify({
            'results': speed_results,
            'last_update': last_update_time.isoformat() if last_update_time else None,
            'debug': debug_logs
        })

    @app.route('/detections')
    def detections_page():
        """Serve the AI detections page"""
        return render_template('detections.html')

    @app.route('/camera-select')
    def camera_select_page():
        """Serve the camera selection page"""
        return render_template('camera_select.html')

    @app.route('/api/detections')
    def api_detections():
        """API endpoint to get detection analysis data"""
        try:
            hours = int(request.args.get('hours', DEFAULT_HOURS_BACK))
        except ValueError:
            hours = DEFAULT_HOURS_BACK

        detection_type = request.args.get('type', 'all')

        # Get selected cameras to filter results
        selected_cameras = get_selected_cameras()
        camera_names = [cam['camera_name'] for cam in selected_cameras] if selected_cameras else None

        # If cameras are selected, filter by them; otherwise show all
        results = get_detections(
            hours_back=hours,
            detection_type=detection_type,
            camera_ids=camera_names
        )

        return jsonify({
            'results': results,
            'count': len(results),
            'filtered_cameras': camera_names
        })

    @app.route('/api/detections/search')
    def api_search_detections():
        """API endpoint to search detections by AI description"""
        search_query = request.args.get('q', '').strip()

        if not search_query:
            return jsonify({
                'results': [],
                'count': 0,
                'search_query': '',
                'error': 'No search query provided'
            }), 400

        try:
            hours = int(request.args.get('hours', DEFAULT_HOURS_BACK))
        except ValueError:
            hours = DEFAULT_HOURS_BACK

        detection_type = request.args.get('type', 'all')

        # Get selected cameras to filter results
        selected_cameras = get_selected_cameras()
        camera_names = [cam['camera_name'] for cam in selected_cameras] if selected_cameras else None

        # Search detections using FTS5
        results = search_detections(
            search_query=search_query,
            hours_back=hours,
            detection_type=detection_type,
            camera_ids=camera_names
        )

        return jsonify({
            'results': results,
            'count': len(results),
            'search_query': search_query,
            'filtered_cameras': camera_names
        })

    @app.route('/api/process-detections', methods=['POST'])
    def api_process_detections():
        """Manually trigger detection processing"""
        try:
            # Get hours parameter from request
            hours = request.json.get('hours', 24) if request.json else 24

            debug_print(f"Manual processing requested for {hours} hours")
            processed, skipped = run_manual_historical_processing(hours)

            return jsonify({
                'success': True,
                'processed': processed,
                'skipped': skipped,
                'message': f'Processed {processed} new detections, skipped {skipped} existing'
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/cameras')
    def api_cameras():
        """Get all available cameras from UniFi Protect"""
        try:
            cameras = get_all_cameras()

            # Get current selections from database
            selections = get_all_camera_selections()
            selections_dict = {sel['camera_id']: sel['selected'] for sel in selections}

            # Merge with current camera list
            for camera in cameras:
                camera['selected'] = selections_dict.get(camera['id'], False)

            return jsonify({
                'success': True,
                'cameras': cameras,
                'count': len(cameras)
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/cameras/select', methods=['POST'])
    def api_select_cameras():
        """Update selected cameras"""
        try:
            data = request.json
            selected_camera_ids = data.get('camera_ids', [])

            # Get all cameras
            all_cameras = get_all_cameras()

            # Build camera selection list
            camera_selections = []
            for camera in all_cameras:
                camera_selections.append({
                    'camera_id': camera['id'],
                    'camera_name': camera['name'],
                    'camera_model': camera['model'],
                    'selected': camera['id'] in selected_camera_ids
                })

            # Save to database
            save_camera_selections(camera_selections)

            return jsonify({
                'success': True,
                'message': f'Updated selections for {len(camera_selections)} cameras',
                'selected_count': len(selected_camera_ids)
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/cameras/selected')
    def api_selected_cameras():
        """Get currently selected cameras"""
        try:
            cameras = get_selected_cameras()
            return jsonify({
                'success': True,
                'cameras': cameras,
                'count': len(cameras)
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/ai-provider')
    def api_get_ai_provider():
        """Get current AI provider setting"""
        try:
            from config import AI_PROVIDER
            provider = get_setting('ai_provider', AI_PROVIDER)
            return jsonify({
                'success': True,
                'provider': provider
            })
        except Exception as e:
            debug_print(f"Error getting AI provider: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/ai-provider', methods=['POST'])
    def api_set_ai_provider():
        """Set AI provider preference"""
        try:
            data = request.json
            provider = data.get('provider', 'ollama')

            # Validate provider
            if provider not in ['ollama', 'gemini']:
                return jsonify({
                    'success': False,
                    'error': 'Invalid provider. Must be "ollama" or "gemini"'
                }), 400

            set_setting('ai_provider', provider)
            debug_print(f"AI provider set to: {provider}")

            return jsonify({
                'success': True,
                'provider': provider
            })
        except Exception as e:
            debug_print(f"Error setting AI provider: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/parallel-processing')
    def api_get_parallel_processing():
        """Get current parallel processing setting"""
        try:
            enabled = get_setting('parallel_processing', 'false')
            # Convert string to boolean
            is_enabled = enabled.lower() == 'true' if isinstance(enabled, str) else bool(enabled)
            return jsonify({
                'success': True,
                'enabled': is_enabled
            })
        except Exception as e:
            debug_print(f"Error getting parallel processing: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/api/parallel-processing', methods=['POST'])
    def api_set_parallel_processing():
        """Set parallel processing preference"""
        try:
            data = request.json
            enabled = data.get('enabled', False)

            # Validate boolean
            if not isinstance(enabled, bool):
                return jsonify({
                    'success': False,
                    'error': 'Invalid value. Must be boolean'
                }), 400

            set_setting('parallel_processing', str(enabled).lower())
            debug_print(f"Parallel processing set to: {enabled}")

            return jsonify({
                'success': True,
                'enabled': enabled
            })
        except Exception as e:
            debug_print(f"Error setting parallel processing: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500

    @app.route('/static/thumbnails/<path:filename>')
    def serve_thumbnail(filename):
        """Serve thumbnail images"""
        return send_from_directory(THUMBNAIL_DIR, filename)