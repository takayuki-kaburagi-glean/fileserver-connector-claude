#!/usr/bin/env python3
"""
Glean File Server Connector - スライド用デモコード

ファイルサーバーのパーミッションをGleanのemail-basedアクセス制御に変換して
ドキュメントをインデックスする核心的な処理
"""

import os
import json
from pathlib import Path
from typing import Dict, List

# =============================================================================
# 1. パーミッション変換：ファイルシステム権限 → Glean email-based
# =============================================================================

def convert_file_permissions_to_glean(file_path: Path) -> Dict[str, List[str]]:
    """ファイルのパーミッションをGlean形式に変換"""
    
    # ファイルシステムからパーミッション情報を取得
    stat = file_path.stat()
    mode = stat.st_mode
    
    # パーミッションビットを解析
    owner_read = bool(mode & 0o400)
    group_read = bool(mode & 0o040) 
    other_read = bool(mode & 0o004)
    
    # ユーザー名・グループ名を取得してemailに変換
    import pwd, grp
    try:
        owner_name = pwd.getpwuid(stat.st_uid).pw_name
        group_name = grp.getgrgid(stat.st_gid).gr_name
        
        allowed_users = [f"{owner_name}@company.com"] if owner_read else []
        allowed_groups = [f"{group_name}@company.com"] if group_read else []
        
        if other_read:
            allowed_groups.append("everyone@company.com")
            
    except (KeyError, OSError):
        # フォールバック
        allowed_users, allowed_groups = [], ["everyone@company.com"]
    
    return {"allowedUsers": allowed_users, "allowedGroups": allowed_groups}

# =============================================================================
# 2. Glean APIプッシュ：ドキュメントをインデックス
# =============================================================================

def push_document_to_glean(file_path: Path, datasource: str, glean_client) -> bool:
    """ファイルをGleanにプッシュ"""
    
    # ファイル内容を読み取り
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    # パーミッション情報を自動変換
    permissions = convert_file_permissions_to_glean(file_path)
    
    # Gleanドキュメント形式で構築
    document = {
        "datasource": datasource,
        "id": file_path.name,
        "title": file_path.name,
        "body": {"mimeType": "text/plain", "textContent": content},
        "permissions": permissions  # 🔑 ファイルシステム権限を自動反映
    }
    
    # Glean Index APIにプッシュ
    try:
        # glean_client.indexing.documents.index([document])
        print(f"✓ Pushed: {file_path.name} with permissions: {permissions}")
        return True
    except Exception as e:
        print(f"❌ Failed to push {file_path.name}: {e}")
        return False

# =============================================================================
# 使用例
# =============================================================================

if __name__ == "__main__":
    # ファイルサーバーの文書をスキャン
    server_path = Path("/shared/documents")
    
    for file_path in server_path.glob("**/*.txt"):
        # 各ファイルの権限を自動変換してGleanにプッシュ
        push_document_to_glean(file_path, "fileserver", glean_client=None) 