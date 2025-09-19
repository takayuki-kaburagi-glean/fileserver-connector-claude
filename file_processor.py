import os
import mimetypes
import chardet
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import hashlib
from permission_manager import PermissionManager

class FileProcessor:
    """ファイルを処理してGlean用のドキュメント形式に変換するクラス"""
    
    def __init__(self, base_path: str, allowed_extensions: List[str], max_size_mb: int, 
                 permission_config_path: Optional[str] = None):
        self.base_path = Path(base_path)
        self.allowed_extensions = [ext.lower() for ext in allowed_extensions]
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.permission_manager = PermissionManager(permission_config_path)
    
    def should_process_file(self, file_path: Path) -> bool:
        """ファイルが処理対象かどうかを判定"""
        # 拡張子チェック
        if file_path.suffix.lower() not in self.allowed_extensions:
            return False
        
        # ファイルサイズチェック
        try:
            if file_path.stat().st_size > self.max_size_bytes:
                return False
        except OSError:
            return False
        
        # 隠しファイル・システムファイルを除外
        if file_path.name.startswith('.') or file_path.name.startswith('~'):
            return False
        
        return True
    
    def read_file_content(self, file_path: Path) -> Optional[str]:
        """ファイルの内容を読み取り"""
        try:
            # バイナリで読み込んでエンコーディングを検出
            with open(file_path, 'rb') as f:
                raw_data = f.read()
            
            # エンコーディング検出
            detected = chardet.detect(raw_data)
            encoding = detected.get('encoding', 'utf-8')
            
            # テキストとして読み込み
            try:
                content = raw_data.decode(encoding)
                return content
            except UnicodeDecodeError:
                # UTF-8で再試行
                try:
                    content = raw_data.decode('utf-8', errors='ignore')
                    return content
                except:
                    return None
        
        except Exception as e:
            print(f"Error reading file {file_path}: {e}")
            return None
    
    def generate_document_id(self, file_path: Path) -> str:
        """ファイルパスに基づいてユニークなドキュメントIDを生成"""
        relative_path = file_path.relative_to(self.base_path)
        # パスをハッシュ化してIDとして使用
        path_str = str(relative_path).replace('\\', '/')
        return hashlib.md5(path_str.encode()).hexdigest()
    
    def get_file_url(self, file_path: Path) -> str:
        """ファイルのURLを生成（Windows共有パス形式）"""
        # Windowsの共有パス形式に変換
        relative_path = file_path.relative_to(self.base_path)
        if str(self.base_path).startswith('\\\\'):
            # UNCパスの場合
            base_unc = str(self.base_path).replace('/', '\\')
            file_url = f"{base_unc}\\{relative_path}".replace('/', '\\')
        else:
            # ローカルパスの場合
            file_url = f"file:///{file_path}".replace('\\', '/')
        
        return file_url
    
    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """ファイルからメタデータを抽出"""
        stat = file_path.stat()
        
        metadata = {
            "file_size": stat.st_size,
            "created_time": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "file_extension": file_path.suffix.lower(),
            "mime_type": mimetypes.guess_type(str(file_path))[0] or "application/octet-stream",
            "relative_path": str(file_path.relative_to(self.base_path)).replace('\\', '/'),
            "directory": str(file_path.parent.relative_to(self.base_path)).replace('\\', '/'),
        }
        
        return metadata
    
    def process_file_to_document(self, file_path: Path, datasource: str) -> Optional[Dict[str, Any]]:
        """ファイルをGleanドキュメント形式に変換"""
        if not self.should_process_file(file_path):
            return None
        
        # ファイル内容を読み取り
        content = self.read_file_content(file_path)
        if content is None:
            return None
        
        # メタデータを抽出
        metadata = self.extract_metadata(file_path)
        
        # ファイルパーミッションを取得
        file_permissions = self.permission_manager.convert_permissions_to_glean(file_path)
        
        # Gleanドキュメント形式で構築
        document = {
            "datasource": datasource,
            "id": self.generate_document_id(file_path),
            "title": file_path.name,
            "viewURL": self.get_file_url(file_path),
            "body": {
                "mimeType": "text/plain",
                "textContent": content[:50000]  # 最大50KB制限
            },
            "customFields": [
                {"name": "file_size", "value": str(metadata["file_size"])},
                {"name": "file_extension", "value": metadata["file_extension"]},
                {"name": "mime_type", "value": metadata["mime_type"]},
                {"name": "relative_path", "value": metadata["relative_path"]},
                {"name": "directory", "value": metadata["directory"]},
                {"name": "created_time", "value": metadata["created_time"]},
                {"name": "modified_time", "value": metadata["modified_time"]},
            ],
            "permissions": file_permissions
        }
        
        return document
    
    def scan_directory(self, datasource: str) -> List[Dict[str, Any]]:
        """ディレクトリをスキャンしてすべての処理対象ファイルをドキュメント形式で取得"""
        documents = []
        
        try:
            for file_path in self.base_path.rglob('*'):
                if file_path.is_file():
                    document = self.process_file_to_document(file_path, datasource)
                    if document:
                        documents.append(document)
        
        except Exception as e:
            print(f"Error scanning directory {self.base_path}: {e}")
        
        return documents 