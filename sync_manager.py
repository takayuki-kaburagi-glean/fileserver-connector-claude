import time
import threading
from pathlib import Path
from typing import Dict, Set, Any, Optional
from datetime import datetime
import json

from file_processor import FileProcessor
from glean_client import GleanIndexer
from file_watcher import FileWatcher
from config import Config

class SyncManager:
    """ファイルサーバーとGleanの同期を管理するクラス"""
    
    def __init__(self, config: Config):
        self.config = config
        self.file_processor = FileProcessor(
            config.FILE_SERVER_PATH,
            config.ALLOWED_EXTENSIONS,
            config.MAX_FILE_SIZE_MB,
            "permission_config.json"  # パーミッション設定ファイル
        )
        
        # 同期状態を保持
        self.indexed_files: Dict[str, str] = {}  # file_path -> document_id
        self.file_timestamps: Dict[str, float] = {}  # file_path -> last_modified_timestamp
        self.last_sync_time: Optional[datetime] = None
        self.sync_lock = threading.Lock()
        
        # ファイル監視
        self.file_watcher: Optional[FileWatcher] = None
        
        # 定期同期用
        self.sync_timer: Optional[threading.Timer] = None
        self.is_running = False
    
    def load_sync_state(self) -> None:
        """同期状態をファイルから読み込み"""
        state_file = Path("sync_state.json")
        
        if state_file.exists():
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                
                self.indexed_files = state.get('indexed_files', {})
                self.file_timestamps = state.get('file_timestamps', {})
                last_sync_str = state.get('last_sync_time')
                if last_sync_str:
                    self.last_sync_time = datetime.fromisoformat(last_sync_str)
                
                print(f"Loaded sync state: {len(self.indexed_files)} indexed files")
                if self.last_sync_time:
                    print(f"Last sync: {self.last_sync_time}")
            
            except Exception as e:
                print(f"Error loading sync state: {e}")
                self.indexed_files = {}
                self.last_sync_time = None
    
    def save_sync_state(self) -> None:
        """同期状態をファイルに保存"""
        state_file = Path("sync_state.json")
        
        try:
            state = {
                'indexed_files': self.indexed_files,
                'file_timestamps': self.file_timestamps,
                'last_sync_time': self.last_sync_time.isoformat() if self.last_sync_time else None
            }
            
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
        
        except Exception as e:
            print(f"Error saving sync state: {e}")
    
    def perform_full_sync(self) -> bool:
        """完全同期を実行"""
        print("Starting full synchronization...")
        start_time = time.time()
        
        with self.sync_lock:
            try:
                # Gleanクライアントを初期化
                with GleanIndexer(self.config.GLEAN_API_TOKEN, self.config.GLEAN_INSTANCE) as glean:
                    # データソースを作成
                    if not glean.create_datasource(self.config.DATASOURCE_NAME):
                        print("Failed to create datasource")
                        return False
                    
                    # 現在のファイルをスキャン
                    documents = self.file_processor.scan_directory(self.config.DATASOURCE_NAME)
                    print(f"Found {len(documents)} files to process")
                    
                    # 現在インデックスされているファイルと比較
                    current_files = {}  # relative_path -> document_id
                    current_timestamps = {}  # relative_path -> timestamp
                    
                    for doc in documents:
                        relative_path = doc['customFields'][3]['value']  # relative_path
                        current_files[relative_path] = doc['id']
                        # modified_timeから timestamp を取得
                        modified_time = doc['customFields'][6]['value']  # modified_time
                        timestamp = datetime.fromisoformat(modified_time).timestamp()
                        current_timestamps[relative_path] = timestamp
                    
                    # 削除されたファイルを特定
                    deleted_files = set(self.indexed_files.keys()) - set(current_files.keys())
                    if deleted_files:
                        deleted_doc_ids = [self.indexed_files[path] for path in deleted_files]
                        print(f"Deleting {len(deleted_doc_ids)} removed files from index")
                        glean.delete_documents(self.config.DATASOURCE_NAME, deleted_doc_ids)
                        
                        # 状態から削除
                        for path in deleted_files:
                            del self.indexed_files[path]
                            if path in self.file_timestamps:
                                del self.file_timestamps[path]
                    
                    # 新しいファイル・更新されたファイルのみを特定
                    files_to_index = []
                    for doc in documents:
                        relative_path = doc['customFields'][3]['value']  # relative_path
                        current_timestamp = current_timestamps[relative_path]
                        
                        # 新しいファイルまたは更新されたファイルかチェック
                        if (relative_path not in self.indexed_files or 
                            relative_path not in self.file_timestamps or
                            abs(self.file_timestamps[relative_path] - current_timestamp) > 1):  # 1秒の許容範囲
                            files_to_index.append(doc)
                    
                    # 差分ファイルのみをインデックス
                    if files_to_index:
                        print(f"Indexing {len(files_to_index)} new/updated files (out of {len(documents)} total)")
                        if glean.index_documents(self.config.DATASOURCE_NAME, files_to_index):
                            # 成功時に状態を更新
                            for doc in files_to_index:
                                relative_path = doc['customFields'][3]['value']
                                self.indexed_files[relative_path] = doc['id']
                                self.file_timestamps[relative_path] = current_timestamps[relative_path]
                            
                            self.last_sync_time = datetime.now()
                            self.save_sync_state()
                        else:
                            print("Failed to index documents")
                            return False
                    else:
                        print("No files need to be indexed (all files are up to date)")
                    
                    # 統計を表示
                    elapsed_time = time.time() - start_time
                    print(f"Full sync completed in {elapsed_time:.2f} seconds")
                    print(f"Total indexed files: {len(self.indexed_files)}")
                    
                    return True
            
            except Exception as e:
                print(f"Error during full sync: {e}")
                return False
    
    def handle_file_change(self, file_path: str, event_type: str) -> None:
        """ファイル変更の処理"""
        print(f"File {event_type}: {file_path}")
        
        with self.sync_lock:
            try:
                file_path_obj = Path(file_path)
                relative_path = str(file_path_obj.relative_to(self.file_processor.base_path)).replace('\\', '/')
                
                with GleanIndexer(self.config.GLEAN_API_TOKEN, self.config.GLEAN_INSTANCE) as glean:
                    if event_type == 'deleted':
                        # ファイル削除の処理
                        if relative_path in self.indexed_files:
                            doc_id = self.indexed_files[relative_path]
                            if glean.delete_documents(self.config.DATASOURCE_NAME, [doc_id]):
                                del self.indexed_files[relative_path]
                                if relative_path in self.file_timestamps:
                                    del self.file_timestamps[relative_path]
                                self.save_sync_state()
                                print(f"Removed from index: {relative_path}")
                    
                    elif event_type in ['created', 'modified']:
                        # ファイル作成・更新の処理
                        document = self.file_processor.process_file_to_document(file_path_obj, self.config.DATASOURCE_NAME)
                        if document:
                            if glean.index_documents(self.config.DATASOURCE_NAME, [document]):
                                self.indexed_files[relative_path] = document['id']
                                # タイムスタンプも更新
                                modified_time = document['customFields'][6]['value']  # modified_time
                                timestamp = datetime.fromisoformat(modified_time).timestamp()
                                self.file_timestamps[relative_path] = timestamp
                                self.save_sync_state()
                                print(f"{'Updated' if event_type == 'modified' else 'Added'} to index: {relative_path}")
            
            except Exception as e:
                print(f"Error handling file change {file_path}: {e}")
    
    def start_file_watching(self) -> None:
        """ファイル監視を開始"""
        if not self.config.WATCH_ENABLED:
            print("File watching is disabled")
            return
        
        if self.file_watcher and self.file_watcher.is_active():
            return
        
        try:
            allowed_extensions = set(self.config.ALLOWED_EXTENSIONS)
            self.file_watcher = FileWatcher(
                self.config.FILE_SERVER_PATH,
                allowed_extensions,
                self.handle_file_change
            )
            self.file_watcher.start_watching()
        
        except Exception as e:
            print(f"Error starting file watcher: {e}")
    
    def stop_file_watching(self) -> None:
        """ファイル監視を停止"""
        if self.file_watcher:
            self.file_watcher.stop_watching()
            self.file_watcher = None
    
    def start_periodic_sync(self) -> None:
        """定期同期を開始"""
        if self.sync_timer:
            return
        
        def sync_task():
            if self.is_running:
                print("Starting periodic sync...")
                self.perform_full_sync()
                # 次の同期をスケジュール
                self.sync_timer = threading.Timer(self.config.SYNC_INTERVAL_SECONDS, sync_task)
                self.sync_timer.start()
        
        # 初回同期をスケジュール
        self.sync_timer = threading.Timer(self.config.SYNC_INTERVAL_SECONDS, sync_task)
        self.sync_timer.start()
        print(f"Periodic sync scheduled every {self.config.SYNC_INTERVAL_SECONDS} seconds")
    
    def stop_periodic_sync(self) -> None:
        """定期同期を停止"""
        if self.sync_timer:
            self.sync_timer.cancel()
            self.sync_timer = None
    
    def start(self) -> None:
        """同期マネージャーを開始"""
        print("Starting Glean File Server Connector...")
        
        try:
            # 設定を検証
            Config.validate()
            
            # 同期状態を読み込み
            self.load_sync_state()
            
            # 初回完全同期を実行
            if not self.perform_full_sync():
                print("Initial sync failed")
                return
            
            self.is_running = True
            
            # ファイル監視を開始
            self.start_file_watching()
            
            # 定期同期を開始
            self.start_periodic_sync()
            
            print("Glean File Server Connector started successfully")
            print("Press Ctrl+C to stop")
            
            # メインループ
            try:
                while self.is_running:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\nShutdown requested...")
                self.stop()
        
        except Exception as e:
            print(f"Error starting sync manager: {e}")
            self.stop()
    
    def stop(self) -> None:
        """同期マネージャーを停止"""
        print("Stopping Glean File Server Connector...")
        
        self.is_running = False
        
        # ファイル監視を停止
        self.stop_file_watching()
        
        # 定期同期を停止
        self.stop_periodic_sync()
        
        # 最終状態を保存
        self.save_sync_state()
        
        print("Glean File Server Connector stopped")
    
    def get_status(self) -> Dict[str, Any]:
        """現在のステータスを取得"""
        return {
            "is_running": self.is_running,
            "indexed_files_count": len(self.indexed_files),
            "last_sync_time": self.last_sync_time.isoformat() if self.last_sync_time else None,
            "file_watching_enabled": self.config.WATCH_ENABLED,
            "file_watching_active": self.file_watcher.is_active() if self.file_watcher else False,
            "datasource": self.config.DATASOURCE_NAME,
            "watched_path": self.config.FILE_SERVER_PATH,
        } 