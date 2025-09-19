from typing import List, Dict, Any, Optional
from glean.api_client import Glean
import time

class GleanIndexer:
    """Glean Index APIのラッパークラス"""
    
    def __init__(self, api_token: str, instance: str):
        self.api_token = api_token
        self.instance = instance
        self.client = None
    
    def __enter__(self):
        """コンテキストマネージャーのエントリ"""
        self.client = Glean(
            api_token=self.api_token,
            instance=self.instance,
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """コンテキストマネージャーのエグジット"""
        if self.client:
            self.client.close()
    
    def create_datasource(self, datasource_name: str, display_name: Optional[str] = None) -> bool:
        """データソースを作成"""
        try:
            request = {
                "name": datasource_name,
                "displayName": display_name or datasource_name,
                "description": f"Windows File Server - {datasource_name}",
                "connectorType": "CUSTOM",
            }
            
            response = self.client.indexing.datasources.create(request=request)
            print(f"Datasource created successfully: {datasource_name}")
            return True
        
        except Exception as e:
            # データソースが既に存在する場合は無視
            if "already exists" in str(e).lower() or "conflict" in str(e).lower():
                print(f"Datasource already exists: {datasource_name}")
                return True
            else:
                print(f"Error creating datasource {datasource_name}: {e}")
                return False
    
    def index_documents(self, datasource: str, documents: List[Dict[str, Any]], batch_size: int = 100) -> bool:
        """ドキュメントをバッチでインデックス"""
        if not documents:
            print("No documents to index")
            return True
        
        print(f"Indexing {len(documents)} documents to datasource: {datasource}")
        
        # バッチ処理
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]
            
            try:
                request = {
                    "datasource": datasource,
                    "documents": batch
                }
                
                response = self.client.indexing.documents.index(request=request)
                print(f"Batch {i//batch_size + 1}: Successfully indexed {len(batch)} documents")
                
                # レート制限回避のため少し待機
                time.sleep(0.5)
            
            except Exception as e:
                print(f"Error indexing batch {i//batch_size + 1}: {e}")
                return False
        
        print(f"Successfully indexed all {len(documents)} documents")
        return True
    
    def delete_documents(self, datasource: str, document_ids: List[str], batch_size: int = 100) -> bool:
        """ドキュメントをバッチで削除"""
        if not document_ids:
            print("No documents to delete")
            return True
        
        print(f"Deleting {len(document_ids)} documents from datasource: {datasource}")
        
        # バッチ処理
        for i in range(0, len(document_ids), batch_size):
            batch = document_ids[i:i + batch_size]
            
            try:
                request = {
                    "datasource": datasource,
                    "documentIds": batch
                }
                
                response = self.client.indexing.documents.delete(request=request)
                print(f"Batch {i//batch_size + 1}: Successfully deleted {len(batch)} documents")
                
                # レート制限回避のため少し待機
                time.sleep(0.5)
            
            except Exception as e:
                print(f"Error deleting batch {i//batch_size + 1}: {e}")
                return False
        
        print(f"Successfully deleted all {len(document_ids)} documents")
        return True
    
    def clear_datasource(self, datasource: str) -> bool:
        """データソースのすべてのドキュメントを削除"""
        try:
            request = {
                "datasource": datasource,
                "deleteAll": True
            }
            
            response = self.client.indexing.documents.delete(request=request)
            print(f"Successfully cleared all documents from datasource: {datasource}")
            return True
        
        except Exception as e:
            print(f"Error clearing datasource {datasource}: {e}")
            return False
    
    def get_datasource_status(self, datasource: str) -> Optional[Dict[str, Any]]:
        """データソースのステータスを取得"""
        try:
            response = self.client.indexing.datasources.get(datasource=datasource)
            return response
        
        except Exception as e:
            print(f"Error getting datasource status {datasource}: {e}")
            return None 