# スライド用コード抜粋例

このドキュメントでは、プレゼンテーション用にどのコード部分を抜粋すると効果的かを示します。

## 📊 スライド1: システム概要

```python
"""
Glean File Server Connector - 概要

Windowsファイルサーバー上のドキュメントを
Glean Index APIにプッシュするアプリケーション

主要機能:
1. ファイルシステムパーミッションの自動取得・変換
2. 差分同期による効率的なインデックス  
3. リアルタイムファイル監視
4. バッチ処理によるスケーラブルな処理
"""
```

## 🔑 スライド2: パーミッション自動変換の仕組み

```python
def convert_permissions_to_glean(self, file_path: Path) -> Dict[str, List[str]]:
    """ファイルパーミッションをGlean形式に変換"""
    
    # 1. ファイルシステムからパーミッション情報を取得
    stat = file_path.stat()
    owner_name = pwd.getpwuid(stat.st_uid).pw_name
    group_name = grp.getgrgid(stat.st_gid).gr_name
    
    # 2. パーミッションビットを解析
    mode = stat.st_mode
    owner_read = bool(mode & 0o400)
    group_read = bool(mode & 0o040)
    other_read = bool(mode & 0o004)
    
    # 3. ユーザー名・グループ名をemailアドレスに変換
    allowed_users = []
    allowed_groups = []
    
    if owner_read:
        owner_email = self.user_email_map.get(owner_name, f"{owner_name}@company.com")
        allowed_users.append(owner_email)
    
    if group_read:
        group_emails = self.group_email_map.get(group_name, [f"{group_name}@company.com"])
        allowed_groups.extend(group_emails)
    
    return {
        "allowedUsers": allowed_users,
        "allowedGroups": allowed_groups
    }
```

**要点**: ファイルシステムの権限情報をGleanのemail-basedアクセス制御に自動変換

## ⚡ スライド3: 効率的な差分同期

```python
def perform_differential_sync(self, datasource: str) -> bool:
    """差分同期を実行 - 変更されたファイルのみを処理"""
    
    # 1. 現在のファイルをスキャン
    documents = self.file_processor.scan_directory(datasource)
    print(f"Found {len(documents)} files to process")
    
    # 2. 差分を特定
    files_to_index = []
    for doc in documents:
        relative_path = doc['customFields'][0]['value']
        timestamp = datetime.fromisoformat(doc['customFields'][2]['value']).timestamp()
        
        # 新しいファイルまたは更新されたファイルかチェック
        if (relative_path not in self.indexed_files or 
            abs(self.file_timestamps[relative_path] - timestamp) > 1):
            files_to_index.append(doc)
    
    # 3. 変更されたファイルのみをインデックス
    if files_to_index:
        print(f"Indexing {len(files_to_index)} new/updated files (out of {len(documents)} total)")
        return self.glean_client.index_documents(datasource, files_to_index)
    else:
        print("✅ No files need to be indexed (all files are up to date)")
        return True
```

**要点**: タイムスタンプベースで変更ファイルのみを特定し、効率的に同期

## 👀 スライド4: リアルタイムファイル監視

```python
class FileWatcher:
    """ファイルシステムの変更をリアルタイムで監視"""
    
    class ChangeHandler(FileSystemEventHandler):
        def on_modified(self, event):
            if not event.is_directory:
                print(f"📝 File modified: {event.src_path}")
                sync_manager.handle_file_change(event.src_path, 'modified')
        
        def on_created(self, event):
            if not event.is_directory:
                print(f"➕ File created: {event.src_path}")
                sync_manager.handle_file_change(event.src_path, 'created')
        
        def on_deleted(self, event):
            if not event.is_directory:
                print(f"🗑️ File deleted: {event.src_path}")
                sync_manager.handle_file_change(event.src_path, 'deleted')
    
    def start_watching(self):
        self.observer.start()
        print(f"👀 Started real-time file monitoring: {self.watch_path}")
```

**要点**: ファイル変更を即座に検知し、Gleanインデックスをリアルタイム更新

## 📤 スライド5: スケーラブルなバッチ処理

```python
def index_documents(self, datasource: str, documents: List[Dict], batch_size: int = 100) -> bool:
    """ドキュメントをバッチでインデックス"""
    
    print(f"📤 Indexing {len(documents)} documents to Glean...")
    
    # バッチ処理で効率的にアップロード
    for i in range(0, len(documents), batch_size):
        batch = documents[i:i + batch_size]
        
        try:
            request = {"datasource": datasource, "documents": batch}
            response = self.client.indexing.documents.index(request=request)
            
            print(f"✓ Batch {i//batch_size + 1}: {len(batch)} documents indexed")
            
            # レート制限対応のため待機
            time.sleep(0.5)
            
        except Exception as e:
            print(f"❌ Batch {i//batch_size + 1} failed: {e}")
            return False
    
    return True
```

**要点**: 大量ファイルを効率的に処理するバッチAPIとレート制限対応

## 🏗️ スライド6: Gleanドキュメント形式への変換

```python
def process_file_to_document(self, file_path: Path, datasource: str) -> Dict:
    """ファイルをGleanドキュメント形式に変換"""
    
    # 1. ファイル内容とメタデータを抽出
    content = self.read_file_content(file_path)
    stat = file_path.stat()
    relative_path = str(file_path.relative_to(self.base_path))
    
    # 2. パーミッション情報を取得・変換
    permissions = self.permission_manager.convert_permissions_to_glean(file_path)
    
    # 3. Gleanドキュメント形式で構築
    document = {
        "datasource": datasource,
        "id": hashlib.md5(relative_path.encode()).hexdigest(),
        "title": file_path.name,
        "viewURL": f"file:///{file_path}",
        "body": {
            "mimeType": "text/plain",
            "textContent": content[:50000]
        },
        "customFields": [
            {"name": "relative_path", "value": relative_path},
            {"name": "file_size", "value": str(stat.st_size)},
            {"name": "modified_time", "value": datetime.fromtimestamp(stat.st_mtime).isoformat()},
        ],
        "permissions": permissions  # 🔑 ファイルシステム権限を自動反映
    }
    
    return document
```

**要点**: ファイル情報をGlean APIで受け入れ可能な形式に変換

## 🚀 スライド7: システム全体のフロー

```python
def main():
    """メイン関数 - アプリケーションの実行フロー"""
    
    # 1. 同期マネージャーを初期化
    sync_manager = SyncManager(config)
    
    # 2. 初回の差分同期を実行  
    sync_manager.perform_differential_sync(config['datasource_name'])
    
    # 3. ファイル監視を開始（リアルタイム更新）
    file_watcher = FileWatcher(config['file_server_path'], sync_manager)
    file_watcher.start_watching()
    
    # 4. 定期的な差分同期をスケジュール
    def periodic_sync():
        while True:
            time.sleep(300)  # 5分間隔
            sync_manager.perform_differential_sync(config['datasource_name'])
    
    sync_thread = threading.Thread(target=periodic_sync, daemon=True)
    sync_thread.start()
    
    print("✅ Glean File Server Connector is running!")
    print("📊 Features active:")
    print("   • Real-time file monitoring")  
    print("   • Automatic permission mapping")
    print("   • Differential synchronization")
    print("   • Periodic sync (5min intervals)")
```

**要点**: 初期同期 → リアルタイム監視 → 定期同期の3段階アプローチ

## 📊 スライド8: 処理前後の比較

### Before（従来のファイルサーバー）
```bash
Windows共有フォルダ
├── finance/secret_budget.xlsx  (アクセス制御: NTFS ACL)
├── hr/policy.docx             (アクセス制御: Active Directory)
└── shared/memo.txt            (アクセス制御: 複雑な権限設定)

# 問題点:
# ❌ 検索が困難
# ❌ 権限設定が複雑  
# ❌ コンテンツが埋もれがち
```

### After（Glean連携後）
```json
{
  "documents": [
    {
      "title": "secret_budget.xlsx",
      "content": "Annual budget data...",
      "permissions": {
        "allowedUsers": ["finance.manager@company.com"],
        "allowedGroups": ["finance@company.com"]
      }
    },
    {
      "title": "policy.docx", 
      "content": "HR policy document...",
      "permissions": {
        "allowedUsers": ["hr.admin@company.com"],
        "allowedGroups": ["hr@company.com"]
      }
    }
  ]
}

# 改善点:
# ✅ 全文検索可能
# ✅ 権限が自動的に適用
# ✅ AI-poweredな情報発見
```

## 💡 スライド9: システムの価値

```python
"""
🎯 ビジネス価値:

• 情報アクセシビリティの向上
  - ファイルサーバーの埋もれた情報をGleanで発見可能に
  
• セキュリティの維持
  - ファイルシステムの権限設定をGleanに正確に反映
  
• 運用効率の改善  
  - 手動でのファイル管理・インデックス作業が不要
  
• スケーラビリティ
  - 大量ファイルの効率的な処理（差分同期）
  - リアルタイム更新によるタイムリーな情報反映

🔧 技術的特徴:
  - クロスプラットフォーム対応（Windows/Unix）
  - 設定ファイルによる柔軟なカスタマイズ
  - エラー耐性とロバストな運用設計
"""
```

---

## 📝 スライドでの使用推奨

### **コード量の目安**
- **概要スライド**: 10-15行程度
- **技術詳細**: 20-30行程度  
- **アーキテクチャ**: 図 + 簡潔なコード片

### **強調すべきポイント**
1. **パーミッション自動変換** - セキュリティが保たれる
2. **差分同期** - 効率性・スケーラビリティ
3. **リアルタイム監視** - タイムリーな情報更新
4. **企業対応** - 実運用を考慮した設計

### **デモ用の実行例**
```bash
# 実際のデモで見せる画面出力例
🚀 Starting Glean File Server Connector...
📁 Found 245 files to process
🔄 Indexing 12 new/updated files (out of 245 total)
  ✓ finance/budget.xlsx: allowedGroups=["finance@company.com"] 
  ✓ hr/policy.docx: allowedGroups=["hr@company.com"]
⚡ Differential sync completed in 2.3 seconds
👀 Started real-time file monitoring
✅ Glean File Server Connector is running!
```

# パーミッション変換の例
permissions = convert_file_permissions_to_glean(file_path)
# → {"allowedUsers": ["john@company.com"], "allowedGroups": ["engineering@company.com"]}

# Gleanへのプッシュ
document = {
    "datasource": "fileserver", 
    "title": "report.txt",
    "permissions": permissions  # �� ファイルシステム権限を自動反映
}