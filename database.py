# Copyright ©️ Project Teal Lvbs. License Applies
"""
Database module for UniFi Protect Speed Monitor
Handles all database operations including detections and camera selections
"""

import sqlite3
import os
from datetime import datetime, timedelta
from config import DATABASE_PATH, THUMBNAIL_DIR, ENCRYPTION_ENABLED, MASTER_KEY_HEX

# Import crypto library
try:
    import crypto
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False


def debug_print(message):
    """Simple debug print function with encoding safety"""
    try:
        print(f"[DB DEBUG] {message}")
    except UnicodeEncodeError:
        safe_message = str(message).encode('ascii', errors='replace').decode('ascii')
        print(f"[DB DEBUG] {safe_message}")


def init_database():
    """Initialize the SQLite database with all required tables"""
    os.makedirs(THUMBNAIL_DIR, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    # Create detections table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE NOT NULL,
            timestamp INTEGER NOT NULL,
            camera_id TEXT,
            camera_name TEXT NOT NULL,
            detection_type TEXT NOT NULL,
            thumbnail_path TEXT,
            ai_analysis TEXT,
            encrypted INTEGER DEFAULT 0,
            processed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Add encrypted column to existing tables (migration)
    try:
        cursor.execute('ALTER TABLE detections ADD COLUMN encrypted INTEGER DEFAULT 0')
        debug_print("Added 'encrypted' column to detections table")
    except sqlite3.OperationalError:
        # Column already exists
        pass

    # Create FTS5 virtual table for full-text search on AI descriptions
    cursor.execute('''
        CREATE VIRTUAL TABLE IF NOT EXISTS detections_fts USING fts5(
            event_id,
            ai_analysis,
            content='detections',
            content_rowid='id'
        )
    ''')

    # Create triggers to keep FTS table in sync with detections table
    # Trigger for INSERT
    cursor.execute('''
        CREATE TRIGGER IF NOT EXISTS detections_ai_insert AFTER INSERT ON detections
        WHEN new.processed = 1 AND new.ai_analysis IS NOT NULL
        BEGIN
            INSERT INTO detections_fts(rowid, event_id, ai_analysis)
            VALUES (new.id, new.event_id, new.ai_analysis);
        END
    ''')

    # Trigger for UPDATE
    cursor.execute('''
        CREATE TRIGGER IF NOT EXISTS detections_ai_update AFTER UPDATE ON detections
        WHEN new.processed = 1 AND new.ai_analysis IS NOT NULL
        BEGIN
            INSERT OR REPLACE INTO detections_fts(rowid, event_id, ai_analysis)
            VALUES (new.id, new.event_id, new.ai_analysis);
        END
    ''')

    # Trigger for DELETE
    cursor.execute('''
        CREATE TRIGGER IF NOT EXISTS detections_ai_delete AFTER DELETE ON detections
        BEGIN
            DELETE FROM detections_fts WHERE rowid = old.id;
        END
    ''')

    # Create camera_selections table for storing which cameras to monitor
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS camera_selections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            camera_id TEXT UNIQUE NOT NULL,
            camera_name TEXT NOT NULL,
            camera_model TEXT,
            selected INTEGER DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create settings table for application settings
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()
    debug_print("Database initialized")


# ====== DETECTION FUNCTIONS =======
def event_exists(event_id):
    """Check if event already exists in database AND is processed"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT processed FROM detections WHERE event_id = ?', (event_id,))
    result = cursor.fetchone()
    conn.close()

    # If doesn't exist, return False (will process)
    if result is None:
        return False

    # If exists and processed=1, return True (skip it)
    # If exists and processed=0, return False (retry it)
    return result[0] == 1


def save_detection(event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, processed=1):
    """Save detection analysis to database (or update if it exists and was unprocessed)"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    try:
        # Encrypt AI analysis if encryption is enabled
        if ENCRYPTION_ENABLED and CRYPTO_AVAILABLE and ai_analysis:
            try:
                master_key = bytes.fromhex(MASTER_KEY_HEX)
                encrypted_analysis = crypto.encrypt_text(ai_analysis, master_key)
                encrypted_flag = 1
                debug_print(f"Encrypted AI analysis for {event_id[:16]}...")
            except Exception as e:
                debug_print(f"Error encrypting AI analysis for {event_id}: {e}")
                encrypted_analysis = ai_analysis
                encrypted_flag = 0
        else:
            encrypted_analysis = ai_analysis
            encrypted_flag = 0

        cursor.execute('''
            INSERT INTO detections (event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, encrypted, processed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(event_id) DO UPDATE SET
                ai_analysis = excluded.ai_analysis,
                encrypted = excluded.encrypted,
                processed = excluded.processed,
                thumbnail_path = excluded.thumbnail_path
        ''', (event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, encrypted_analysis, encrypted_flag, processed))
        conn.commit()
        status = "processed" if processed else "unprocessed (will retry)"
        encryption_status = " (encrypted)" if encrypted_flag else ""
        debug_print(f"Saved detection {event_id} to database as {status}{encryption_status}")
        return True
    except Exception as e:
        debug_print(f"Error saving detection {event_id}: {str(e)}")
        return False
    finally:
        conn.close()


def get_detections(hours_back=24, detection_type=None, camera_ids=None):
    """Retrieve detections from database with optional filtering"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cutoff_time = int((datetime.now() - timedelta(hours=hours_back)).timestamp())

    query = '''
        SELECT event_id, timestamp, camera_id, camera_name, detection_type, thumbnail_path, ai_analysis, encrypted, processed
        FROM detections
        WHERE timestamp >= ?
    '''
    params = [cutoff_time]

    if detection_type and detection_type != "all":
        query += ' AND detection_type = ?'
        params.append(detection_type)

    if camera_ids:
        # Filter by camera names (we store camera names in detections)
        placeholders = ','.join('?' * len(camera_ids))
        query += f' AND camera_name IN ({placeholders})'
        params.extend(camera_ids)

    query += ' ORDER BY timestamp DESC'

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            'event_id': row[0],
            'timestamp': row[1],
            'camera_id': row[2],
            'camera_name': row[3],
            'detection_type': row[4],
            'thumbnail_path': row[5],
            'ai_analysis': row[6],
            'encrypted': row[7],
            'processed': row[8]
        })

    return results


def search_detections(search_query, hours_back=24, detection_type=None, camera_ids=None):
    """
    Search detections using full-text search on AI descriptions
    Only searches processed detections (processed=1)

    Args:
        search_query: Search terms (e.g., "red toyota", "parked car")
        hours_back: Number of hours to search back (default: 24)
        detection_type: Filter by detection type (optional)
        camera_ids: Filter by camera names (optional)

    Returns:
        List of matching detections with AI analysis
    """
    if not search_query or not search_query.strip():
        return []

    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cutoff_time = int((datetime.now() - timedelta(hours=hours_back)).timestamp())

    # Use FTS5 to search AI descriptions
    # Join with detections table to get full detection info
    query = '''
        SELECT d.event_id, d.timestamp, d.camera_id, d.camera_name, d.detection_type,
               d.thumbnail_path, d.ai_analysis, d.encrypted, d.processed
        FROM detections d
        INNER JOIN detections_fts fts ON d.id = fts.rowid
        WHERE fts.ai_analysis MATCH ?
        AND d.timestamp >= ?
        AND d.processed = 1
    '''
    params = [search_query, cutoff_time]

    if detection_type and detection_type != "all":
        query += ' AND d.detection_type = ?'
        params.append(detection_type)

    if camera_ids:
        placeholders = ','.join('?' * len(camera_ids))
        query += f' AND d.camera_name IN ({placeholders})'
        params.extend(camera_ids)

    query += ' ORDER BY d.timestamp DESC'

    try:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            results.append({
                'event_id': row[0],
                'timestamp': row[1],
                'camera_id': row[2],
                'camera_name': row[3],
                'detection_type': row[4],
                'thumbnail_path': row[5],
                'ai_analysis': row[6],
                'encrypted': row[7],
                'processed': row[8]
            })

        debug_print(f"Search for '{search_query}' returned {len(results)} results")
        return results
    except Exception as e:
        debug_print(f"Error in search_detections: {str(e)}")
        conn.close()
        return []


# ====== CAMERA SELECTION FUNCTIONS =======
def save_camera_selections(cameras):
    """
    Save or update camera selections in database
    cameras: list of dicts with keys: camera_id, camera_name, camera_model, selected
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    for camera in cameras:
        cursor.execute('''
            INSERT INTO camera_selections (camera_id, camera_name, camera_model, selected, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(camera_id) DO UPDATE SET
                camera_name = excluded.camera_name,
                camera_model = excluded.camera_model,
                selected = excluded.selected,
                updated_at = CURRENT_TIMESTAMP
        ''', (
            camera['camera_id'],
            camera['camera_name'],
            camera.get('camera_model', 'Unknown'),
            1 if camera.get('selected', True) else 0
        ))

    conn.commit()
    conn.close()
    debug_print(f"Saved {len(cameras)} camera selections")


def get_selected_cameras():
    """Get list of selected cameras from database"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        SELECT camera_id, camera_name, camera_model
        FROM camera_selections
        WHERE selected = 1
        ORDER BY camera_name
    ''')

    rows = cursor.fetchall()
    conn.close()

    cameras = []
    for row in rows:
        cameras.append({
            'camera_id': row[0],
            'camera_name': row[1],
            'camera_model': row[2]
        })

    return cameras


def get_all_camera_selections():
    """Get all camera selections (both selected and unselected)"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        SELECT camera_id, camera_name, camera_model, selected
        FROM camera_selections
        ORDER BY camera_name
    ''')

    rows = cursor.fetchall()
    conn.close()

    cameras = []
    for row in rows:
        cameras.append({
            'camera_id': row[0],
            'camera_name': row[1],
            'camera_model': row[2],
            'selected': bool(row[3])
        })

    return cameras


def update_camera_selection(camera_id, selected):
    """Update whether a specific camera is selected"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        UPDATE camera_selections
        SET selected = ?, updated_at = CURRENT_TIMESTAMP
        WHERE camera_id = ?
    ''', (1 if selected else 0, camera_id))

    conn.commit()
    conn.close()
    debug_print(f"Updated camera {camera_id} selection to {selected}")


# ====== SETTINGS FUNCTIONS =======
def get_setting(key, default=None):
    """Get a setting value from database"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
    row = cursor.fetchone()
    conn.close()

    return row[0] if row else default


def set_setting(key, value):
    """Save a setting value to database"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO settings (key, value, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            updated_at = CURRENT_TIMESTAMP
    ''', (key, str(value)))

    conn.commit()
    conn.close()
    debug_print(f"Set setting {key} = {value}")


def has_completed_initial_processing():
    """Check if initial 24-hour processing has been completed"""
    return get_setting('initial_processing_done') == 'true'


def mark_initial_processing_complete():
    """Mark that initial 24-hour processing has been completed"""
    set_setting('initial_processing_done', 'true')
    debug_print("Marked initial processing as complete")