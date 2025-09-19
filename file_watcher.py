import time
from pathlib import Path
from typing import Set, Dict, Any, Callable
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading

class FileChangeHandler(FileSystemEventHandler):
    """ファイルシステムの変更を処理するハンドラー"""
    
    def __init__(self, callback: Callable[[str, str], None], allowed_extensions: Set[str]):
        self.callback = callback
        self.allowed_extensions = allowed_extensions
        self.pending_changes = {}  # ファイルパス -> (イベントタイプ, 最終更新時刻)
        self.debounce_seconds = 2  # 連続変更をまとめる時間
        
        # 定期的に保留中の変更を処理するタイマー
        self.timer = None
        self.start_timer()
    
    def start_timer(self):
        """タイマーを開始"""
        if self.timer:
            self.timer.cancel()
        self.timer = threading.Timer(self.debounce_seconds, self.process_pending_changes)
        self.timer.start()
    
    def process_pending_changes(self):
        """保留中の変更を処理"""
        current_time = time.time()
        to_process = []
        
        # debounce時間を経過した変更のみ処理
        for file_path, (event_type, timestamp) in list(self.pending_changes.items()):
            if current_time - timestamp >= self.debounce_seconds:
                to_process.append((file_path, event_type))
                del self.pending_changes[file_path]
        
        # 変更を処理
        for file_path, event_type in to_process:
            try:
                self.callback(file_path, event_type)
            except Exception as e:
                print(f"Error processing file change {file_path}: {e}")
        
        # まだ保留中の変更があれば再度タイマー開始
        if self.pending_changes:
            self.start_timer()
        else:
            # 1秒後に再度チェック
            self.timer = threading.Timer(1.0, self.process_pending_changes)
            self.timer.start()
    
    def should_process_file(self, file_path: str) -> bool:
        """ファイルが処理対象かどうか判定"""
        path = Path(file_path)
        
        # ディレクトリは無視
        if not path.is_file():
            return False
        
        # 拡張子チェック
        if path.suffix.lower() not in self.allowed_extensions:
            return False
        
        # 隠しファイル・一時ファイルを除外
        if path.name.startswith('.') or path.name.startswith('~'):
            return False
        
        return True
    
    def on_created(self, event):
        """ファイル作成時の処理"""
        if not event.is_directory and self.should_process_file(event.src_path):
            self.pending_changes[event.src_path] = ('created', time.time())
    
    def on_modified(self, event):
        """ファイル変更時の処理"""
        if not event.is_directory and self.should_process_file(event.src_path):
            self.pending_changes[event.src_path] = ('modified', time.time())
    
    def on_deleted(self, event):
        """ファイル削除時の処理"""
        if not event.is_directory:
            # 削除されたファイルは拡張子チェックをスキップ
            self.pending_changes[event.src_path] = ('deleted', time.time())
    
    def on_moved(self, event):
        """ファイル移動時の処理"""
        if not event.is_directory:
            # 移動元は削除として処理
            self.pending_changes[event.src_path] = ('deleted', time.time())
            # 移動先は作成として処理
            if self.should_process_file(event.dest_path):
                self.pending_changes[event.dest_path] = ('created', time.time())
    
    def stop(self):
        """ハンドラーを停止"""
        if self.timer:
            self.timer.cancel()

class FileWatcher:
    """ファイルシステムの変更を監視するクラス"""
    
    def __init__(self, watch_path: str, allowed_extensions: Set[str], change_callback: Callable[[str, str], None]):
        self.watch_path = Path(watch_path)
        self.allowed_extensions = allowed_extensions
        self.change_callback = change_callback
        self.observer = Observer()
        self.handler = FileChangeHandler(change_callback, allowed_extensions)
        self.is_watching = False
    
    def start_watching(self):
        """監視を開始"""
        if self.is_watching:
            return
        
        print(f"Starting file system monitoring: {self.watch_path}")
        
        try:
            self.observer.schedule(
                self.handler,
                str(self.watch_path),
                recursive=True
            )
            self.observer.start()
            self.is_watching = True
            print("File system monitoring started successfully")
        
        except Exception as e:
            print(f"Error starting file watcher: {e}")
            self.is_watching = False
    
    def stop_watching(self):
        """監視を停止"""
        if not self.is_watching:
            return
        
        print("Stopping file system monitoring...")
        
        try:
            self.handler.stop()
            self.observer.stop()
            self.observer.join(timeout=5)
            self.is_watching = False
            print("File system monitoring stopped")
        
        except Exception as e:
            print(f"Error stopping file watcher: {e}")
    
    def is_active(self) -> bool:
        """監視が有効かどうか"""
        return self.is_watching and self.observer.is_alive() 