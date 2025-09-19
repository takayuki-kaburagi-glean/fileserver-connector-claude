#!/usr/bin/env python3
"""
パーミッション機能のテストスクリプト
"""

from pathlib import Path
from permission_manager import PermissionManager
import json

def test_permission_manager():
    """PermissionManagerのテスト"""
    print("=== Permission Manager Test ===")
    
    # PermissionManagerを初期化
    pm = PermissionManager("permission_config.json")
    
    # テスト用のファイルパス
    test_files = [
        ".",  # 現在のディレクトリ
        "README.md",
        "main.py",
        "permission_config.json"
    ]
    
    for file_path in test_files:
        path = Path(file_path)
        if path.exists():
            print(f"\n--- Testing: {file_path} ---")
            
            # 生のパーミッション情報を取得
            raw_permissions = pm.get_file_permissions(path)
            print(f"Raw permissions: {json.dumps(raw_permissions, indent=2, default=str)}")
            
            # Glean形式に変換
            glean_permissions = pm.convert_permissions_to_glean(path)
            print(f"Glean permissions: {json.dumps(glean_permissions, indent=2)}")
        else:
            print(f"File not found: {file_path}")

def test_username_conversion():
    """ユーザー名→email変換のテスト"""
    print("\n=== Username to Email Conversion Test ===")
    
    pm = PermissionManager("permission_config.json")
    
    test_users = [
        "john.doe",
        "DOMAIN\\jane.smith",
        "administrator",
        "unknown_user"
    ]
    
    for user in test_users:
        email = pm.username_to_email(user)
        print(f"{user} -> {email}")

def test_group_conversion():
    """グループ名→email変換のテスト"""
    print("\n=== Group to Email Conversion Test ===")
    
    pm = PermissionManager("permission_config.json")
    
    test_groups = [
        "administrators",
        "finance",
        "DOMAIN\\Finance Team",
        "unknown_group"
    ]
    
    for group in test_groups:
        emails = pm.group_to_emails(group)
        print(f"{group} -> {emails}")

if __name__ == "__main__":
    test_permission_manager()
    test_username_conversion()
    test_group_conversion() 