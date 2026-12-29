"""The LangGraph "bookmark": saves the frozen state of paused question graphs in checkpoints.db."""
import sqlite3
import threading
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from app.config import CHECKPOINTS_DB_PATH

# One shared instance for the whole app, created on first use.
# Tests pass db_path to get their own throwaway one.
app_checkpointer: SqliteSaver | None = None
# Worker threads may ask at the same moment; the lock makes sure only one instance is built.
checkpointer_lock = threading.Lock()


def build_checkpointer(db_path: Path) -> SqliteSaver:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: worker threads share this one connection (SqliteSaver locks it).
    connection = sqlite3.connect(str(db_path), check_same_thread=False, timeout=30)
    connection.execute("PRAGMA journal_mode=WAL")
    return SqliteSaver(connection)


def get_checkpointer(db_path: Path | None = None) -> SqliteSaver:
    global app_checkpointer
    if db_path is not None:
        return build_checkpointer(db_path)
    with checkpointer_lock:
        if app_checkpointer is None:
            app_checkpointer = build_checkpointer(CHECKPOINTS_DB_PATH)
    return app_checkpointer
