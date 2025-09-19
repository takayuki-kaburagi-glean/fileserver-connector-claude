import os
import platform
import json
from pathlib import Path
from typing import Dict, List, Set, Optional, Any
import re

# Windows固有のライブラリ（オプション）
try:
    if platform.system() == "Windows":
        import win32api
        import win32security
        import win32net
        import win32netcon
        WINDOWS_AVAILABLE = True
    else:
        WINDOWS_AVAILABLE = False
except ImportError:
    WINDOWS_AVAILABLE = False

# Unix/Linux固有のライブラリ
try:
    import pwd
    import grp
    UNIX_AVAILABLE = True
except ImportError:
    UNIX_AVAILABLE = False

class PermissionManager:
    """ファイルシステムのパーミッションを管理し、emailアドレスに変換するクラス"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.platform = platform.system()
        self.user_email_map: Dict[str, str] = {}  # username -> email
        self.group_email_map: Dict[str, List[str]] = {}  # groupname -> [emails]
        self.domain_suffix = ""  # デフォルトドメイン
        
        # 設定ファイルを読み込み
        self.load_permission_config(config_path)
    
    def load_permission_config(self, config_path: Optional[str] = None) -> None:
        """パーミッション設定ファイルを読み込み"""
        if config_path is None:
            config_path = "permission_config.json"
        
        config_file = Path(config_path)
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                self.user_email_map = config.get('user_email_map', {})
                self.group_email_map = config.get('group_email_map', {})
                self.domain_suffix = config.get('domain_suffix', '@company.com')
                
                print(f"Loaded permission config: {len(self.user_email_map)} users, {len(self.group_email_map)} groups")
            
            except Exception as e:
                print(f"Error loading permission config: {e}")
        else:
            print(f"Permission config not found: {config_path}")
            self.create_default_config(config_path)
    
    def create_default_config(self, config_path: str) -> None:
        """デフォルトの設定ファイルを作成"""
        default_config = {
            "domain_suffix": "@company.com",
            "user_email_map": {
                "administrator": "admin@company.com",
                "guest": "guest@company.com"
            },
            "group_email_map": {
                "administrators": ["admin@company.com"],
                "users": ["everyone@company.com"],
                "everyone": ["everyone@company.com"],
                "domain users": ["everyone@company.com"]
            },
            "fallback_permissions": {
                "default_group": "everyone@company.com",
                "enable_owner_access": True,
                "enable_group_access": True
            }
        }
        
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, ensure_ascii=False, indent=2)
            print(f"Created default permission config: {config_path}")
        except Exception as e:
            print(f"Error creating default config: {e}")
    
    def username_to_email(self, username: str) -> str:
        """ユーザー名をemailアドレスに変換"""
        # 直接マッピングがある場合
        if username in self.user_email_map:
            return self.user_email_map[username]
        
        # ドメイン\ユーザー形式の場合
        if '\\' in username:
            domain, user = username.split('\\', 1)
            if user in self.user_email_map:
                return self.user_email_map[user]
            # ドメインを除いてemail形式で推測
            clean_user = user.lower()
            return f"{clean_user}{self.domain_suffix}"
        
        # そのままemail形式で推測
        clean_user = username.lower().replace(' ', '.')
        return f"{clean_user}{self.domain_suffix}"
    
    def group_to_emails(self, group_name: str) -> List[str]:
        """グループ名をemailアドレスのリストに変換"""
        # 直接マッピングがある場合
        if group_name in self.group_email_map:
            return self.group_email_map[group_name]
        
        # ドメイン\グループ形式の場合
        if '\\' in group_name:
            domain, group = group_name.split('\\', 1)
            if group in self.group_email_map:
                return self.group_email_map[group]
        
        # デフォルトグループにフォールバック
        return ["everyone@company.com"]
    
    def get_windows_file_permissions(self, file_path: Path) -> Dict[str, Any]:
        """Windowsファイルのパーミッション情報を取得"""
        if not WINDOWS_AVAILABLE:
            return {"error": "Windows libraries not available"}
        
        try:
            # セキュリティ記述子を取得
            sd = win32security.GetFileSecurity(str(file_path), win32security.DACL_SECURITY_INFORMATION)
            dacl = sd.GetSecurityDescriptorDacl()
            
            permissions = {
                "owner": None,
                "allowed_users": set(),
                "allowed_groups": set(),
                "denied_users": set(),
                "denied_groups": set()
            }
            
            # オーナー情報を取得
            try:
                owner_sid = sd.GetSecurityDescriptorOwner()
                owner_name, domain, type = win32security.LookupAccountSid(None, owner_sid)
                if domain:
                    owner_full = f"{domain}\\{owner_name}"
                else:
                    owner_full = owner_name
                permissions["owner"] = owner_full
            except Exception as e:
                print(f"Error getting owner: {e}")
            
            # DACL（随意アクセス制御リスト）を解析
            if dacl:
                for i in range(dacl.GetAceCount()):
                    ace = dacl.GetAce(i)
                    ace_type, ace_flags = ace[0], ace[1]
                    sid = ace[2]
                    
                    try:
                        account_name, domain, account_type = win32security.LookupAccountSid(None, sid)
                        if domain:
                            full_name = f"{domain}\\{account_name}"
                        else:
                            full_name = account_name
                        
                        # アクセス許可の場合
                        if ace_type == win32security.ACCESS_ALLOWED_ACE_TYPE:
                            if account_type == win32security.SidTypeUser:
                                permissions["allowed_users"].add(full_name)
                            elif account_type == win32security.SidTypeGroup:
                                permissions["allowed_groups"].add(full_name)
                        
                        # アクセス拒否の場合
                        elif ace_type == win32security.ACCESS_DENIED_ACE_TYPE:
                            if account_type == win32security.SidTypeUser:
                                permissions["denied_users"].add(full_name)
                            elif account_type == win32security.SidTypeGroup:
                                permissions["denied_groups"].add(full_name)
                    
                    except Exception as e:
                        print(f"Error processing ACE: {e}")
                        continue
            
            return permissions
        
        except Exception as e:
            print(f"Error getting Windows permissions for {file_path}: {e}")
            return {"error": str(e)}
    
    def get_unix_file_permissions(self, file_path: Path) -> Dict[str, Any]:
        """Unix/Linuxファイルのパーミッション情報を取得"""
        if not UNIX_AVAILABLE:
            return {"error": "Unix libraries not available"}
        
        try:
            stat = file_path.stat()
            
            # オーナー情報を取得
            try:
                owner_info = pwd.getpwuid(stat.st_uid)
                owner_name = owner_info.pw_name
            except KeyError:
                owner_name = str(stat.st_uid)
            
            # グループ情報を取得
            try:
                group_info = grp.getgrgid(stat.st_gid)
                group_name = group_info.gr_name
            except KeyError:
                group_name = str(stat.st_gid)
            
            # パーミッション解析
            mode = stat.st_mode
            owner_read = bool(mode & 0o400)
            group_read = bool(mode & 0o040)
            other_read = bool(mode & 0o004)
            
            permissions = {
                "owner": owner_name,
                "group": group_name,
                "owner_read": owner_read,
                "group_read": group_read,
                "other_read": other_read,
                "allowed_users": set(),
                "allowed_groups": set()
            }
            
            # 読み取り権限があるユーザー・グループを特定
            if owner_read:
                permissions["allowed_users"].add(owner_name)
            
            if group_read:
                permissions["allowed_groups"].add(group_name)
            
            if other_read:
                permissions["allowed_groups"].add("everyone")
            
            return permissions
        
        except Exception as e:
            print(f"Error getting Unix permissions for {file_path}: {e}")
            return {"error": str(e)}
    
    def get_file_permissions(self, file_path: Path) -> Dict[str, Any]:
        """プラットフォーム別にファイルパーミッションを取得"""
        if self.platform == "Windows":
            return self.get_windows_file_permissions(file_path)
        else:
            return self.get_unix_file_permissions(file_path)
    
    def convert_permissions_to_glean(self, file_path: Path) -> Dict[str, List[str]]:
        """ファイルパーミッションをGlean形式に変換"""
        permissions = self.get_file_permissions(file_path)
        
        if "error" in permissions:
            # エラーの場合はデフォルト権限を返す
            return {
                "allowedUsers": [],
                "allowedGroups": ["everyone@company.com"]
            }
        
        allowed_users = set()
        allowed_groups = set()
        
        # オーナーのemail変換
        if permissions.get("owner"):
            owner_email = self.username_to_email(permissions["owner"])
            allowed_users.add(owner_email)
        
        # 許可されたユーザーのemail変換
        for user in permissions.get("allowed_users", set()):
            user_email = self.username_to_email(user)
            allowed_users.add(user_email)
        
        # 許可されたグループのemail変換
        for group in permissions.get("allowed_groups", set()):
            group_emails = self.group_to_emails(group)
            allowed_groups.update(group_emails)
        
        # グループ権限（Unix系）
        if permissions.get("group") and permissions.get("group_read"):
            group_emails = self.group_to_emails(permissions["group"])
            allowed_groups.update(group_emails)
        
        # other権限（Unix系）
        if permissions.get("other_read"):
            allowed_groups.add("everyone@company.com")
        
        # 空の場合はデフォルトを設定
        if not allowed_users and not allowed_groups:
            allowed_groups.add("everyone@company.com")
        
        return {
            "allowedUsers": sorted(list(allowed_users)),
            "allowedGroups": sorted(list(allowed_groups))
        } 