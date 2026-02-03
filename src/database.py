import sqlite3
import os
import datetime
from typing import Optional
from contextlib import contextmanager

# Database file path
DB_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(DB_DIR, "english_dailize.db")


@contextmanager
def get_connection():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    """Initialize database tables."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # Words table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'learn',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(word, mode)
            )
        ''')

        # Messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (word_id) REFERENCES words(id) ON DELETE CASCADE
            )
        ''')

        # Index for faster lookups
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_words_word_mode ON words(word, mode)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_word_id ON messages(word_id)')


def sanitize_word(word: str) -> str:
    """Sanitize word for storage (no file system restrictions needed for DB)."""
    return word.strip()[:200] if word else "unknown"


def get_word_id(word: str, mode: str = "learn") -> Optional[int]:
    """Get word ID if exists."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT id FROM words WHERE word = ? AND mode = ?',
            (sanitize_word(word), mode)
        )
        row = cursor.fetchone()
        return row['id'] if row else None


def save_dialogue(word: str, messages: list[dict], mode: str = "learn"):
    """
    Save dialogue to database.
    Replaces existing dialogue for the same word+mode.
    """
    word = sanitize_word(word)

    with get_connection() as conn:
        cursor = conn.cursor()

        # Check if word exists
        cursor.execute(
            'SELECT id FROM words WHERE word = ? AND mode = ?',
            (word, mode)
        )
        row = cursor.fetchone()

        if row:
            word_id = row['id']
            # Update timestamp
            cursor.execute(
                'UPDATE words SET updated_at = ? WHERE id = ?',
                (datetime.datetime.now(), word_id)
            )
            # Delete old messages
            cursor.execute('DELETE FROM messages WHERE word_id = ?', (word_id,))
        else:
            # Insert new word
            cursor.execute(
                'INSERT INTO words (word, mode, created_at, updated_at) VALUES (?, ?, ?, ?)',
                (word, mode, datetime.datetime.now(), datetime.datetime.now())
            )
            word_id = cursor.lastrowid

        # Insert messages (skip system prompts and setup prompts for storage)
        for msg in messages:
            role = msg['role']
            content = msg['content']

            # Skip system prompts
            if role == 'system':
                continue

            # Skip setup prompts
            if role == 'user':
                if content.strip().startswith('Generate the initial dialogue'):
                    continue
                if content.strip().startswith('Generate an educational dialogue'):
                    continue
                if 'Reference Style:' in content:
                    continue
                # Skip simple learn setup prompt
                if content.strip().startswith('请为单词'):
                    continue

            cursor.execute(
                'INSERT INTO messages (word_id, role, content, created_at) VALUES (?, ?, ?, ?)',
                (word_id, role, content, datetime.datetime.now())
            )


def load_dialogue(word: str, mode: str = "learn") -> list[dict]:
    """Load dialogue from database."""
    word = sanitize_word(word)

    with get_connection() as conn:
        cursor = conn.cursor()

        # Get word ID
        cursor.execute(
            'SELECT id FROM words WHERE word = ? AND mode = ?',
            (word, mode)
        )
        row = cursor.fetchone()

        if not row:
            return []

        word_id = row['id']

        # Get messages
        cursor.execute(
            'SELECT role, content FROM messages WHERE word_id = ? ORDER BY id',
            (word_id,)
        )

        return [{'role': row['role'], 'content': row['content']} for row in cursor.fetchall()]


def delete_dialogue(word: str, mode: str = "learn") -> bool:
    """Delete dialogue from database."""
    word = sanitize_word(word)

    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute(
            'SELECT id FROM words WHERE word = ? AND mode = ?',
            (word, mode)
        )
        row = cursor.fetchone()

        if not row:
            return False

        word_id = row['id']

        # Delete messages first (foreign key)
        cursor.execute('DELETE FROM messages WHERE word_id = ?', (word_id,))
        # Delete word
        cursor.execute('DELETE FROM words WHERE id = ?', (word_id,))

        return True


def get_all_words(mode: str = "all") -> list[dict]:
    """
    Get all words sorted by updated_at descending.
    mode: 'learn', 'simple', or 'all'
    """
    with get_connection() as conn:
        cursor = conn.cursor()

        if mode == "all":
            cursor.execute(
                'SELECT word, mode, updated_at FROM words ORDER BY updated_at DESC'
            )
        else:
            cursor.execute(
                'SELECT word, mode, updated_at FROM words WHERE mode = ? ORDER BY updated_at DESC',
                (mode,)
            )

        return [
            {
                'word': row['word'],
                'mode': row['mode'],
                'updated_at': row['updated_at']
            }
            for row in cursor.fetchall()
        ]


def search_words(query: str, mode: str = "all") -> list[dict]:
    """Search words by fuzzy match."""
    with get_connection() as conn:
        cursor = conn.cursor()

        search_pattern = f'%{query}%'

        if mode == "all":
            cursor.execute(
                'SELECT word, mode, updated_at FROM words WHERE word LIKE ? ORDER BY updated_at DESC',
                (search_pattern,)
            )
        else:
            cursor.execute(
                'SELECT word, mode, updated_at FROM words WHERE word LIKE ? AND mode = ? ORDER BY updated_at DESC',
                (search_pattern, mode)
            )

        return [
            {
                'word': row['word'],
                'mode': row['mode'],
                'updated_at': row['updated_at']
            }
            for row in cursor.fetchall()
        ]


def get_stats() -> dict:
    """Get learning statistics."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # Total counts
        cursor.execute('SELECT COUNT(*) as count FROM words WHERE mode = ?', ('learn',))
        learn_count = cursor.fetchone()['count']

        cursor.execute('SELECT COUNT(*) as count FROM words WHERE mode = ?', ('simple',))
        simple_count = cursor.fetchone()['count']

        # Last word
        cursor.execute(
            'SELECT word, mode, updated_at FROM words ORDER BY updated_at DESC LIMIT 1'
        )
        last_row = cursor.fetchone()

        return {
            'total_words': learn_count + simple_count,
            'learn_words': learn_count,
            'simple_words': simple_count,
            'last_word': last_row['word'] if last_row else None,
            'last_mode': last_row['mode'] if last_row else None,
            'last_time': datetime.datetime.fromisoformat(last_row['updated_at']) if last_row else None
        }


# Initialize database on module import
init_database()
