import os
from dotenv import load_dotenv
from typing import List, Optional

# .envファイルを読み込み
load_dotenv()

class Config:
    """アプリケーション設定を管理するクラス"""
    
    # Glean API設定
    GLEAN_API_TOKEN: str = os.getenv("GLEAN_INDEXING_API_TOKEN", "")
    GLEAN_INSTANCE: str = os.getenv("GLEAN_INSTANCE", "")
    
    # データソース設定
    DATASOURCE_NAME: str = os.getenv("DATASOURCE_NAME", "windows-fileserver")
    
    # ファイルサーバー設定
    FILE_SERVER_PATH: str = os.getenv("FILE_SERVER_PATH", "")
    
    # フィルタリング設定
    ALLOWED_EXTENSIONS: List[str] = os.getenv("ALLOWED_EXTENSIONS", ".txt,.doc,.docx,.pdf,.ppt,.pptx,.xls,.xlsx,.md").split(",")
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
    
    # 監視設定
    WATCH_ENABLED: bool = os.getenv("WATCH_ENABLED", "true").lower() == "true"
    SYNC_INTERVAL_SECONDS: int = int(os.getenv("SYNC_INTERVAL_SECONDS", "300"))
    
    @classmethod
    def validate(cls) -> None:
        """設定の妥当性を検証"""
        errors = []
        
        if not cls.GLEAN_API_TOKEN:
            errors.append("GLEAN_INDEXING_API_TOKEN is required")
        
        if not cls.GLEAN_INSTANCE:
            errors.append("GLEAN_INSTANCE is required")
        
        if not cls.FILE_SERVER_PATH:
            errors.append("FILE_SERVER_PATH is required")
        
        if not os.path.exists(cls.FILE_SERVER_PATH):
            errors.append(f"FILE_SERVER_PATH does not exist: {cls.FILE_SERVER_PATH}")
        
        if errors:
            raise ValueError("Configuration errors:\n" + "\n".join(errors)) 