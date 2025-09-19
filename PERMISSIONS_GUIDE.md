# パーミッション機能ガイド

このガイドでは、Glean File Server Connectorのパーミッション機能について詳しく説明します。

## 概要

この機能により、ファイルシステムのパーミッション情報を自動的に取得し、Gleanのemail-basedアクセス制御に変換できます。

## 対応プラットフォーム

### Windows (NTFS)
- **ACL (Access Control List)**: ファイル・フォルダの詳細なアクセス権を解析
- **SID → ユーザー名変換**: Windows SIDからドメイン\ユーザー形式に変換
- **グループ権限**: Active Directoryグループに対応

### Unix/Linux (POSIX)
- **標準権限**: owner/group/other の rwx権限を解析
- **ユーザー・グループ情報**: `/etc/passwd`, `/etc/group`から取得

## 設定ファイル (permission_config.json)

### 基本設定

```json
{
  "domain_suffix": "@company.com",
  "user_email_map": {
    "administrator": "admin@company.com",
    "john.doe": "john.doe@company.com",
    "DOMAIN\\jane.smith": "jane.smith@company.com"
  },
  "group_email_map": {
    "administrators": ["admin@company.com"],
    "finance": ["finance@company.com"],
    "DOMAIN\\Finance Team": ["finance@company.com"]
  }
}
```

### 設定項目の説明

#### `domain_suffix`
- デフォルトのemailドメイン
- マッピングがないユーザーに自動付与
- 例: `@company.com`

#### `user_email_map`
- ユーザー名 → emailアドレスの直接マッピング
- Windows: `"DOMAIN\\username": "email@company.com"`
- Unix/Linux: `"username": "email@company.com"`

#### `group_email_map`
- グループ名 → emailアドレスリストのマッピング
- 1つのグループに複数のemailを設定可能
- 例: `"finance": ["finance@company.com", "accounting@company.com"]`

## パーミッション変換の仕組み

### Windows環境での例

```python
# ファイル: \\server\share\documents\finance\report.xlsx
# Windows ACL:
#   Owner: COMPANY\john.doe (Full Control)
#   Groups: COMPANY\Finance Team (Read)
#           COMPANY\Domain Users (No Access)

# 変換後のGlean権限:
{
  "allowedUsers": ["john.doe@company.com"],
  "allowedGroups": ["finance@company.com"]
}
```

### Unix/Linux環境での例

```python
# ファイル: /home/shared/documents/report.txt
# POSIX権限: -rw-r-----
#   Owner: john (rw-)
#   Group: finance (r--)
#   Other: --- (no access)

# 変換後のGlean権限:
{
  "allowedUsers": ["john@company.com"],
  "allowedGroups": ["finance@company.com"]
}
```

## 実行例

### 1. パーミッションテストの実行

```bash
python test_permissions.py
```

出力例:
```
=== Permission Manager Test ===

--- Testing: README.md ---
Raw permissions: {
  "owner": "COMPANY\\john.doe",
  "allowed_users": ["COMPANY\\john.doe"],
  "allowed_groups": ["COMPANY\\Domain Users"]
}
Glean permissions: {
  "allowedUsers": ["john.doe@company.com"],
  "allowedGroups": ["everyone@company.com"]
}

=== Username to Email Conversion Test ===
john.doe -> john.doe@company.com
DOMAIN\jane.smith -> jane.smith@company.com
administrator -> admin@company.com
unknown_user -> unknown_user@company.com
```

### 2. 通常の同期実行

```bash
python main.py
```

出力例:
```
Loaded permission config: 5 users, 8 groups
Starting full synchronization...
Found 245 files to process
Indexing 245 new/updated files (out of 245 total)
- README.md: allowedUsers=["john.doe@company.com"], allowedGroups=["everyone@company.com"]
- finance/report.xlsx: allowedUsers=["jane.smith@company.com"], allowedGroups=["finance@company.com"]
Full sync completed in 12.3 seconds
```

## トラブルシューティング

### よくある問題

#### 1. "Windows libraries not available"
**原因**: `pywin32`がインストールされていない（Windows環境）
**解決方法**: 
```bash
pip install pywin32
```

#### 2. パーミッション取得エラー
**原因**: ファイルアクセス権限不足
**解決方法**: 
- アプリケーションを管理者権限で実行
- ファイルサーバーへの読み取り権限を確認

#### 3. email変換がうまくいかない
**原因**: `permission_config.json`の設定不足
**解決方法**: 
- ユーザー名・グループ名のマッピングを追加
- `domain_suffix`の設定確認

### 設定ファイルの検証

```python
from permission_manager import PermissionManager

# 設定ファイルのテスト
pm = PermissionManager("permission_config.json")

# 特定のユーザー変換をテスト
email = pm.username_to_email("DOMAIN\\test.user")
print(f"変換結果: {email}")

# 特定のグループ変換をテスト
emails = pm.group_to_emails("finance")
print(f"グループメンバー: {emails}")
```

## セキュリティ考慮事項

### 権限の原則
- **最小権限の原則**: 必要最小限のアクセス権のみを付与
- **ファイルオーナー**: ファイルのオーナーは常にアクセス可能
- **継承権限**: 親ディレクトリの権限を適切に継承

### フォールバック戦略
- **エラー時**: `everyone@company.com`にフォールバック
- **不明ユーザー**: `domain_suffix`を使用してemail推測
- **不明グループ**: デフォルトグループを適用

### プライバシー保護
- **機密ファイル**: 適切なアクセス制御の設定を確認
- **個人情報**: ファイル内容のスキャン範囲を制限
- **ログ**: パーミッション情報をログに記録しない

## 高度な設定

### Active Directory統合
```json
{
  "user_email_map": {
    "COMPANY\\john.doe": "john.doe@company.com",
    "COMPANY\\jane.smith": "jane.smith@company.com"
  },
  "group_email_map": {
    "COMPANY\\Domain Admins": ["admin@company.com"],
    "COMPANY\\Finance Team": ["finance@company.com"],
    "COMPANY\\HR Team": ["hr@company.com"]
  }
}
```

### 部門別アクセス制御
```json
{
  "group_email_map": {
    "finance": ["finance@company.com"],
    "hr": ["hr@company.com"],
    "engineering": ["engineering@company.com"],
    "sales": ["sales@company.com"],
    "executives": ["finance@company.com", "hr@company.com", "ceo@company.com"]
  }
}
```

これで、ファイルシステムのパーミッションがGleanのemail-basedアクセス制御に自動的に反映されます！ 