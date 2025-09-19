#!/usr/bin/env python3
"""
Glean File Server Connector
Windowsファイルサーバー上のドキュメントをGlean Index APIにプッシュするアプリケーション
"""

import argparse
import sys
import json
from pathlib import Path

from config import Config
from sync_manager import SyncManager
from glean_client import GleanIndexer
from permission_manager import PermissionManager

def test_connection():
    """Glean APIへの接続をテスト"""
    print("Testing Glean API connection...")
    
    try:
        Config.validate()
        
        with GleanIndexer(Config.GLEAN_API_TOKEN, Config.GLEAN_INSTANCE) as glean:
            # データソースの状態を確認
            status = glean.get_datasource_status(Config.DATASOURCE_NAME)
            if status:
                print("✓ Successfully connected to Glean API")
                print(f"✓ Datasource '{Config.DATASOURCE_NAME}' is accessible")
                return True
            else:
                print("✓ Connected to Glean API")
                print(f"? Datasource '{Config.DATASOURCE_NAME}' not found (will be created)")
                return True
    
    except Exception as e:
        print(f"✗ Connection test failed: {e}")
        return False

def show_status():
    """現在のステータスを表示"""
    print("Current Status:")
    print("-" * 50)
    
    # 設定情報
    print(f"Glean Instance: {Config.GLEAN_INSTANCE}")
    print(f"Datasource: {Config.DATASOURCE_NAME}")
    print(f"File Server Path: {Config.FILE_SERVER_PATH}")
    print(f"Allowed Extensions: {', '.join(Config.ALLOWED_EXTENSIONS)}")
    print(f"Max File Size: {Config.MAX_FILE_SIZE_MB} MB")
    print(f"Watch Enabled: {Config.WATCH_ENABLED}")
    print(f"Sync Interval: {Config.SYNC_INTERVAL_SECONDS} seconds")
    
    # 同期状態
    state_file = Path("sync_state.json")
    if state_file.exists():
        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                state = json.load(f)
            
            indexed_count = len(state.get('indexed_files', {}))
            last_sync = state.get('last_sync_time', 'Never')
            
            print(f"\nSync State:")
            print(f"Indexed Files: {indexed_count}")
            print(f"Last Sync: {last_sync}")
        
        except Exception as e:
            print(f"\nError reading sync state: {e}")
    else:
        print(f"\nSync State: No previous sync found")

def clear_index():
    """インデックスをクリア"""
    print(f"Clearing all documents from datasource: {Config.DATASOURCE_NAME}")
    
    confirm = input("Are you sure? This will delete all indexed documents. (y/N): ")
    if confirm.lower() != 'y':
        print("Operation cancelled")
        return
    
    try:
        Config.validate()
        
        with GleanIndexer(Config.GLEAN_API_TOKEN, Config.GLEAN_INSTANCE) as glean:
            if glean.clear_datasource(Config.DATASOURCE_NAME):
                print("✓ Index cleared successfully")
                
                # 同期状態もクリア
                state_file = Path("sync_state.json")
                if state_file.exists():
                    state_file.unlink()
                    print("✓ Sync state cleared")
            else:
                print("✗ Failed to clear index")
    
    except Exception as e:
        print(f"✗ Error clearing index: {e}")

def test_permissions():
    """パーミッション機能をテスト"""
    print("Testing permission functionality...")
    print("-" * 50)
    
    try:
        # PermissionManagerを初期化
        pm = PermissionManager("permission_config.json")
        
        # テスト用のファイル
        test_files = [".", "README.md", "main.py", "permission_config.json"]
        
        for file_name in test_files:
            file_path = Path(file_name)
            if file_path.exists():
                print(f"\n--- Testing: {file_name} ---")
                
                # 生のパーミッション情報
                raw_perms = pm.get_file_permissions(file_path)
                print(f"Platform: {pm.platform}")
                print(f"Raw permissions: {json.dumps(raw_perms, indent=2, default=str)}")
                
                # Glean形式に変換
                glean_perms = pm.convert_permissions_to_glean(file_path)
                print(f"Glean permissions: {json.dumps(glean_perms, indent=2)}")
            else:
                print(f"File not found: {file_name}")
        
        # ユーザー名変換テスト
        print(f"\n--- Username Conversion Test ---")
        test_users = ["administrator", "guest", "john.doe", "DOMAIN\\jane.smith"]
        for user in test_users:
            email = pm.username_to_email(user)
            print(f"{user} -> {email}")
        
        # グループ変換テスト
        print(f"\n--- Group Conversion Test ---")
        test_groups = ["administrators", "users", "finance", "DOMAIN\\Finance Team"]
        for group in test_groups:
            emails = pm.group_to_emails(group)
            print(f"{group} -> {emails}")
        
        print(f"\n✓ Permission functionality test completed!")
    
    except Exception as e:
        print(f"✗ Permission test failed: {e}")

def run_sync():
    """同期を実行"""
    try:
        sync_manager = SyncManager(Config)
        sync_manager.start()
    
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="Glean File Server Connector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    # 通常の同期を開始
  python main.py --test             # 接続テスト
  python main.py --status           # ステータス表示
  python main.py --clear-index      # インデックスをクリア
  python main.py --test-permissions # パーミッション機能をテスト
        """
    )
    
    parser.add_argument('--test', action='store_true',
                       help='Test connection to Glean API')
    parser.add_argument('--status', action='store_true',
                       help='Show current status')
    parser.add_argument('--clear-index', action='store_true',
                       help='Clear all documents from the index')
    parser.add_argument('--test-permissions', action='store_true',
                       help='Test file permission detection and conversion')
    
    args = parser.parse_args()
    
    # 引数に基づいて処理を分岐
    if args.test:
        if test_connection():
            print("Connection test passed!")
            sys.exit(0)
        else:
            print("Connection test failed!")
            sys.exit(1)
    
    elif args.status:
        show_status()
        sys.exit(0)
    
    elif args.clear_index:
        clear_index()
        sys.exit(0)
    
    elif args.test_permissions:
        test_permissions()
        sys.exit(0)
    
    else:
        # デフォルト: 同期を実行
        run_sync()

if __name__ == "__main__":
    main() 