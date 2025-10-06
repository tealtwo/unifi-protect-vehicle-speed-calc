# Clean up detections with missing thumbnail files
import sqlite3
import os
from database import DATABASE_PATH

conn = sqlite3.connect(DATABASE_PATH)
cur = conn.cursor()

# Get all detections with missing thumbnails
cur.execute('SELECT id, event_id, thumbnail_path FROM detections')
all_detections = cur.fetchall()

missing_count = 0
deleted_count = 0

for det_id, event_id, thumbnail_path in all_detections:
    if not os.path.exists(thumbnail_path):
        print(f"Missing thumbnail: {event_id[:16]}... -> {thumbnail_path}")
        missing_count += 1

        # Delete this detection since we can't retry it without the thumbnail
        cur.execute('DELETE FROM detections WHERE id = ?', (det_id,))
        deleted_count += 1

conn.commit()
conn.close()

print(f"\nTotal detections with missing thumbnails: {missing_count}")
print(f"Deleted: {deleted_count}")
print("\nThese detections can't be retried without thumbnails.")
