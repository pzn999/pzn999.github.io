from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import hashlib
import os


_last_hash = {}


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


class Handler(FileSystemEventHandler):

    def __init__(self, callback, targets):
        self.callback = callback
        self.targets = {os.path.abspath(path) for path in targets if path}

    def on_any_event(self, event):
        global _last_hash
        if event.is_directory:
            return

        # Atomic replacement raises a moved event: inspect its destination too.
        candidates = [event.src_path]
        dest_path = getattr(event, "dest_path", None)
        if dest_path:
            candidates.append(dest_path)

        for candidate in candidates:
            path = os.path.abspath(candidate)
            if path not in self.targets:
                continue
            try:
                new_hash = md5(path)
            except Exception:
                return
            if new_hash == _last_hash.get(path):
                return
            _last_hash[path] = new_hash
            print(f"SIGNAL DETECTED ({os.path.basename(path)})")
            self.callback(path)
            return


def start_watcher(paths, callback):
    if isinstance(paths, str):
        paths = [paths]
    folders = {
        os.path.dirname(os.path.abspath(path)) for path in paths if path
    }
    observer = Observer()
    handler = Handler(callback, paths)
    for folder in folders:
        os.makedirs(folder, exist_ok=True)
        observer.schedule(handler, folder, recursive=False)
    observer.start()
    return observer
