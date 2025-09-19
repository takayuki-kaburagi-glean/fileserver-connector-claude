# Glean File Server Connector

Windowsファイルサーバー上のドキュメントをGlean Index APIにプッシュするPythonアプリケーションです。

## 機能

- **自動ファイルスキャン**: 指定したディレクトリ内のファイルを自動的にスキャンしてGleanにインデックス
- **リアルタイム監視**: ファイルの作成・更新・削除をリアルタイムで監視し、Gleanインデックスを自動更新
- **フィルタリング**: ファイル拡張子やサイズによるフィルタリング機能
- **バッチ処理**: 大量のファイルを効率的に処理するバッチインデックス機能
- **エラーハンドリング**: 堅牢なエラーハンドリングと再試行機能
- **状態管理**: 同期状態の永続化と復旧機能

## 必要要件

- Python 3.8以上
- Glean Index API アクセストークン
- Windowsファイルサーバーまたはローカルファイルシステムへのアクセス

## セットアップ

### 1. 依存関係のインストール

```bash
pip install -r requirements.txt
```

### 2. 環境変数の設定

`.env.example`をコピーして`.env`ファイルを作成し、必要な設定を入力してください。

```bash
cp .env.example .env
```

`.env`ファイルの設定例：

```env
# Glean API設定
GLEAN_INDEXING_API_TOKEN=your_api_token_here
GLEAN_INSTANCE=your_instance_name

# データソース設定
DATASOURCE_NAME=windows-fileserver

# ファイルサーバー設定
FILE_SERVER_PATH=\\\\server\\share\\documents
# またはローカルパス
# FILE_SERVER_PATH=/path/to/documents

# フィルタリング設定
ALLOWED_EXTENSIONS=.txt,.doc,.docx,.pdf,.ppt,.pptx,.xls,.xlsx,.md
MAX_FILE_SIZE_MB=10

# 監視設定
WATCH_ENABLED=true
SYNC_INTERVAL_SECONDS=300
```

## 使用方法

### 接続テスト

```bash
python main.py --test
```

### ステータス確認

```bash
python main.py --status
```

### 同期の開始

```bash
python main.py
```

### インデックスのクリア

```bash
python main.py --clear-index
```

## 主要コンポーネント

### `config.py`
環境変数から設定を読み込み、検証を行います。

### `file_processor.py`
ファイルの読み取り、メタデータの抽出、Gleanドキュメント形式への変換を担当します。

### `glean_client.py`
Glean Index APIとの通信を管理します。バッチ処理、エラーハンドリング、レート制限を考慮しています。

### `file_watcher.py`
ファイルシステムの変更をリアルタイムで監視し、変更をコールバック関数に通知します。

### `sync_manager.py`
全体の同期処理を統合管理します。完全同期、増分同期、ファイル監視を調整します。

### `main.py`
アプリケーションのエントリーポイントです。コマンドライン引数の処理と各機能の実行を担当します。

## ファイル処理の仕組み

1. **ファイルスキャン**: 指定ディレクトリを再帰的にスキャン
2. **フィルタリング**: 拡張子、サイズ、ファイル名でフィルタリング
3. **内容読み取り**: 文字エンコーディングを自動検出してテキストを抽出
4. **メタデータ抽出**: ファイルサイズ、作成日時、更新日時などを収集
5. **ドキュメント形式変換**: Glean APIで受け入れ可能な形式に変換
6. **バッチ送信**: 効率的なバッチ処理でGleanに送信

## 監視機能

- **debounce機能**: 短時間での連続変更をまとめて処理
- **リアルタイム更新**: ファイルの作成・更新・削除を即座に反映
- **エラー耐性**: 一時的なファイルアクセスエラーを適切に処理

## トラブルシューティング

### よくあるエラー

1. **認証エラー**: API トークンが正しく設定されているか確認
2. **パスエラー**: ファイルサーバーパスが正しく設定されているか確認
3. **権限エラー**: ファイルアクセス権限があるか確認

### ログ確認

アプリケーションは詳細なログを出力します。エラーが発生した場合は、ログを確認してください。

### 同期状態のリセット

問題が発生した場合は、`sync_state.json`ファイルを削除して同期状態をリセットできます。

```bash
rm sync_state.json
```

## パーミッション機能

### ファイルシステムパーミッションの自動変換

アプリケーションは以下のパーミッション情報を自動的に取得し、Gleanのemail-basedアクセス制御に変換します：

#### **Windows (NTFS)**
- **ACL (Access Control List)**: ファイル/フォルダの詳細なアクセス権を解析
- **ユーザー・グループ**: `DOMAIN\username` 形式をemailに変換
- **継承権限**: 親ディレクトリからの権限継承をサポート

#### **Unix/Linux (POSIX)**
- **owner/group/other**: 標準的なPOSIX権限を解析  
- **読み取り権限**: ファイルアクセス可能なユーザー・グループを特定

### パーミッション設定

`permission_config.json`でユーザー名・グループ名とemailの対応を設定：

```json
{
  "domain_suffix": "@company.com",
  "user_email_map": {
    "john.doe": "john.doe@company.com",
    "DOMAIN\\jane.smith": "jane.smith@company.com"
  },
  "group_email_map": {
    "finance": ["finance@company.com"],
    "DOMAIN\\HR Team": ["hr@company.com"]
  }
}
```

### パーミッションテスト

```bash
# パーミッション機能のテスト
python test_permissions.py
```

## セキュリティ

- **API トークン**: 環境変数で安全に管理
- **ファイル内容**: 必要に応じて制限（最大50KB）
- **アクセス制御**: ファイルシステムパーミッションをGleanに自動反映
- **email-based権限**: Gleanのemail-basedアクセス制御に完全対応

## ライセンス

このプロジェクトはMITライセンスの下で公開されています。 