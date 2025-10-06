# Manual retry script for failed detections
import sqlite3
from detection_processor import process_smart_detections
from database import DATABASE_PATH
from ollama_api import analyze_image
from database import save_detection
from unifi_api import get_event_thumbnail
from ollama_api import save_thumbnail

# Get all failed detections
conn = sqlite3.connect(DATABASE_PATH)
cur = conn.cursor()
cur.execute('''
    SELECT event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path
    FROM detections
    WHERE processed = 0
    ORDER BY timestamp DESC
''')
failed = cur.fetchall()
conn.close()

print(f"Found {len(failed)} failed detections to retry")

for event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path in failed:
    print(f"\nRetrying: {event_id[:16]}... | {camera_name} | {detection_type}")

    # Re-analyze with AI (Ollama or Gemini based on config)
    ai_analysis = analyze_image(detection_type, thumbnail_path)

    # Check if still failed
    analysis_failed = ai_analysis.startswith("Analysis failed") or ai_analysis == "Analysis unavailable"
    processed_flag = 0 if analysis_failed else 1

    # Update database
    save_detection(event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, processed_flag)

    if analysis_failed:
        print(f"  [FAIL] STILL FAILED: {ai_analysis}")
    else:
        print(f"  [OK] SUCCESS: {ai_analysis[:80]}...")

print("\n\nRetry complete!")
