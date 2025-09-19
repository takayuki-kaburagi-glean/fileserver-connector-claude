#!/usr/bin/env python3
"""
Mac上でGlean File Server Connectorのテスト環境をセットアップするスクリプト
"""

import os
import json
from pathlib import Path
import shutil
import stat

def create_test_directory_structure():
    """テスト用のディレクトリ構造を作成"""
    base_path = Path("./test_fileserver")
    
    # ベースディレクトリを作成
    base_path.mkdir(exist_ok=True)
    
    # 部門別ディレクトリを作成
    departments = ["finance", "hr", "engineering", "sales", "shared"]
    
    for dept in departments:
        dept_path = base_path / dept
        dept_path.mkdir(exist_ok=True)
        
        # 各部門にサブディレクトリを作成
        if dept == "finance":
            (dept_path / "reports").mkdir(exist_ok=True)
            (dept_path / "budgets").mkdir(exist_ok=True)
        elif dept == "hr":
            (dept_path / "policies").mkdir(exist_ok=True)
            (dept_path / "recruitment").mkdir(exist_ok=True)
        elif dept == "engineering":
            (dept_path / "specs").mkdir(exist_ok=True)
            (dept_path / "docs").mkdir(exist_ok=True)
        elif dept == "sales":
            (dept_path / "proposals").mkdir(exist_ok=True)
            (dept_path / "contracts").mkdir(exist_ok=True)
        elif dept == "shared":
            (dept_path / "announcements").mkdir(exist_ok=True)
            (dept_path / "templates").mkdir(exist_ok=True)
    
    print(f"✓ Created directory structure at: {base_path.absolute()}")
    return base_path

def create_test_files(base_path: Path):
    """テスト用のファイルを作成"""
    test_files = [
        # Finance部門
        ("finance/reports/monthly_report_2024_01.txt", "Finance Monthly Report - January 2024\n\nRevenue: $1,000,000\nExpenses: $800,000\nProfit: $200,000"),
        ("finance/reports/quarterly_summary.docx", "Quarterly Financial Summary Q1 2024\n\nOverview of financial performance..."),
        ("finance/budgets/budget_2024.xlsx", "Annual Budget 2024\n\nDepartment allocations and projections..."),
        
        # HR部門
        ("hr/policies/remote_work_policy.pdf", "Remote Work Policy\n\n1. Eligibility\n2. Requirements\n3. Guidelines..."),
        ("hr/recruitment/job_descriptions.md", "# Job Descriptions\n\n## Software Engineer\n- Requirements\n- Responsibilities"),
        
        # Engineering部門
        ("engineering/specs/api_specification.txt", "API Specification v2.0\n\nEndpoints:\n- GET /users\n- POST /documents"),
        ("engineering/docs/architecture.md", "# System Architecture\n\n## Overview\nMicroservices architecture..."),
        
        # Sales部門
        ("sales/proposals/client_proposal_acme.txt", "Proposal for ACME Corp\n\nSolution overview and pricing..."),
        ("sales/contracts/contract_template.docx", "Service Agreement Template\n\nTerms and conditions..."),
        
        # Shared
        ("shared/announcements/company_meeting.txt", "All-Hands Meeting\n\nDate: March 15, 2024\nAgenda: Q1 results..."),
        ("shared/templates/presentation_template.pptx", "Company Presentation Template\n\nSlide layouts and branding guidelines..."),
        
        # ルートレベル
        ("README.txt", "Company File Server\n\nThis server contains departmental documents and shared resources."),
        ("directory_structure.md", "# Directory Structure\n\n- finance/\n- hr/\n- engineering/\n- sales/\n- shared/"),
    ]
    
    for file_path, content in test_files:
        full_path = base_path / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"✓ Created: {file_path}")
    
    print(f"✓ Created {len(test_files)} test files")

def set_test_permissions(base_path: Path):
    """テスト用のファイルパーミッションを設定（Unix/Linux風）"""
    
    # macOSでのパーミッション設定例
    permission_settings = [
        ("finance", 0o750, "finance部門のファイル - グループ読み取り可能"),
        ("hr", 0o700, "HR部門のファイル - オーナーのみアクセス可能"),
        ("engineering", 0o755, "Engineering部門のファイル - 全員読み取り可能"),
        ("sales", 0o740, "Sales部門のファイル - グループ読み取り可能"),
        ("shared", 0o755, "共有ファイル - 全員読み取り可能"),
    ]
    
    for dept, permission, description in permission_settings:
        dept_path = base_path / dept
        if dept_path.exists():
            # ディレクトリとファイルの権限を再帰的に設定
            for item in dept_path.rglob('*'):
                if item.is_file():
                    os.chmod(item, permission)
                elif item.is_dir():
                    os.chmod(item, permission | 0o111)  # ディレクトリには実行権限を追加
            
            print(f"✓ Set permissions {oct(permission)} for {dept}/ - {description}")

def create_test_env_file(base_path: Path):
    """テスト用の.envファイルを作成"""
    env_content = f"""# Glean API設定（テスト用のダミー値）
GLEAN_INDEXING_API_TOKEN=test_api_token_here
GLEAN_INSTANCE=test_instance

# データソース設定
DATASOURCE_NAME=mac-test-fileserver

# ファイルサーバー設定（ローカルテスト）
FILE_SERVER_PATH={base_path.absolute()}

# フィルタリング設定
ALLOWED_EXTENSIONS=.txt,.doc,.docx,.pdf,.ppt,.pptx,.xls,.xlsx,.md
MAX_FILE_SIZE_MB=10

# 監視設定
WATCH_ENABLED=true
SYNC_INTERVAL_SECONDS=60

# パーミッション設定
PERMISSION_CONFIG_PATH=permission_config.json
ENABLE_FILE_PERMISSIONS=true
DEFAULT_DOMAIN_SUFFIX=@testcompany.com
"""
    
    with open(".env.test", 'w') as f:
        f.write(env_content)
    
    print(f"✓ Created .env.test file with local test configuration")

def create_test_permission_config():
    """テスト用のパーミッション設定ファイルを作成"""
    
    # 現在のユーザー名を取得
    import getpass
    current_user = getpass.getuser()
    
    test_config = {
        "domain_suffix": "@testcompany.com",
        "user_email_map": {
            current_user: f"{current_user}@testcompany.com",
            "admin": "admin@testcompany.com",
            "testuser": "testuser@testcompany.com",
            "finance_manager": "finance.manager@testcompany.com",
            "hr_admin": "hr.admin@testcompany.com",
            "engineer": "engineer@testcompany.com",
            "sales_rep": "sales.rep@testcompany.com"
        },
        "group_email_map": {
            "staff": [f"{current_user}@testcompany.com", "everyone@testcompany.com"],
            "wheel": ["admin@testcompany.com"],
            "admin": ["admin@testcompany.com"],
            "finance": ["finance.manager@testcompany.com", "finance@testcompany.com"],
            "hr": ["hr.admin@testcompany.com", "hr@testcompany.com"],
            "engineering": ["engineer@testcompany.com", "engineering@testcompany.com"],
            "sales": ["sales.rep@testcompany.com", "sales@testcompany.com"],
            "everyone": ["everyone@testcompany.com"]
        },
        "fallback_permissions": {
            "default_group": "everyone@testcompany.com",
            "enable_owner_access": True,
            "enable_group_access": True,
            "inherit_from_parent": True
        }
    }
    
    with open("permission_config_test.json", 'w', encoding='utf-8') as f:
        json.dump(test_config, f, ensure_ascii=False, indent=2)
    
    print(f"✓ Created permission_config_test.json with test user mappings")
    print(f"  Current user '{current_user}' mapped to {current_user}@testcompany.com")

def main():
    """メイン関数"""
    print("🚀 Setting up Glean File Server Connector test environment on Mac...")
    print("=" * 70)
    
    try:
        # 1. ディレクトリ構造を作成
        base_path = create_test_directory_structure()
        
        # 2. テストファイルを作成
        create_test_files(base_path)
        
        # 3. パーミッションを設定
        set_test_permissions(base_path)
        
        # 4. テスト用の環境設定を作成
        create_test_env_file(base_path)
        
        # 5. テスト用のパーミッション設定を作成
        create_test_permission_config()
        
        print("\n" + "=" * 70)
        print("✅ Test environment setup completed!")
        print("\n📁 Test file server location:")
        print(f"   {base_path.absolute()}")
        print("\n🧪 Next steps:")
        print("1. Copy .env.test to .env (or set environment variables)")
        print("2. Copy permission_config_test.json to permission_config.json")
        print("3. Run: python main.py --test-permissions")
        print("4. Run: python main.py --test")
        print("5. Run: python main.py (full sync)")
        
        print(f"\n📊 Created test structure:")
        print(f"   - 5 departments (finance, hr, engineering, sales, shared)")
        print(f"   - {len(list(base_path.rglob('*')))} total items")
        print(f"   - Various file types (.txt, .md, .docx, .xlsx, .pdf, .pptx)")
        print(f"   - Different permission levels per department")
        
    except Exception as e:
        print(f"❌ Error setting up test environment: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main()) 