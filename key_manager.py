# key_manager.py
"""
API Key Management System
Author: NEUTRONNNN_KILLER
"""

import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from database import DatabaseManager, ApiKey, User

class KeyManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def generate_key(self, user_id: int, max_concurrent: int = 1, 
                    expiry_days: Optional[int] = None) -> Dict:
        """Generate new API key"""
        session = self.db.get_session()
        try:
            key_value = secrets.token_hex(32)  # 64 characters
            expiry_date = datetime.utcnow() + timedelta(days=expiry_days) if expiry_days else None
            
            api_key = ApiKey(
                key_value=key_value,
                user_id=user_id,
                max_concurrent=max_concurrent,
                expiry_date=expiry_date
            )
            session.add(api_key)
            session.commit()
            
            return {
                "api_key": key_value,
                "max_concurrent": max_concurrent,
                "expiry": expiry_date.isoformat() if expiry_date else "never",
                "created_at": datetime.utcnow().isoformat()
            }
        finally:
            session.close()
    
    def validate_key(self, key_value: str) -> Optional[Dict]:
        """Validate API key and return its info"""
        session = self.db.get_session()
        try:
            api_key = session.query(ApiKey).filter(
                ApiKey.key_value == key_value,
                ApiKey.status == "active"
            ).first()
            
            if not api_key:
                return None
            
            # Check expiry
            if api_key.expiry_date and api_key.expiry_date < datetime.utcnow():
                api_key.status = "expired"
                session.commit()
                return None
            
            # Update last used
            api_key.last_used = datetime.utcnow()
            session.commit()
            
            # Get user
            user = session.query(User).filter(User.id == api_key.user_id).first()
            
            return {
                "key_id": api_key.id,
                "user_id": api_key.user_id,
                "username": user.username if user else "unknown",
                "max_concurrent": api_key.max_concurrent,
                "total_attacks": api_key.total_attacks,
                "total_bandwidth": api_key.total_bandwidth_used,
                "is_admin": user.is_admin if user else False
            }
        finally:
            session.close()
    
    def revoke_key(self, key_value: str, user_id: int) -> bool:
        """Revoke API key"""
        session = self.db.get_session()
        try:
            api_key = session.query(ApiKey).filter(
                ApiKey.key_value == key_value,
                ApiKey.user_id == user_id
            ).first()
            
            if not api_key:
                return False
            
            api_key.status = "revoked"
            session.commit()
            return True
        finally:
            session.close()
    
    def update_key_limits(self, key_value: str, user_id: int, 
                          max_concurrent: Optional[int] = None,
                          expiry_days: Optional[int] = None) -> bool:
        """Update key limits"""
        session = self.db.get_session()
        try:
            api_key = session.query(ApiKey).filter(
                ApiKey.key_value == key_value,
                ApiKey.user_id == user_id
            ).first()
            
            if not api_key:
                return False
            
            if max_concurrent:
                api_key.max_concurrent = max_concurrent
            if expiry_days:
                api_key.expiry_date = datetime.utcnow() + timedelta(days=expiry_days)
            
            session.commit()
            return True
        finally:
            session.close()
    
    def list_user_keys(self, user_id: int) -> List[Dict]:
        """List all keys for a user"""
        session = self.db.get_session()
        try:
            keys = session.query(ApiKey).filter(ApiKey.user_id == user_id).all()
            
            return [
                {
                    "id": k.id,
                    "key_value": k.key_value[:8] + "..." + k.key_value[-8:],
                    "max_concurrent": k.max_concurrent,
                    "total_attacks": k.total_attacks,
                    "total_bandwidth": k.total_bandwidth_used,
                    "status": k.status,
                    "created_at": k.created_at.isoformat(),
                    "last_used": k.last_used.isoformat() if k.last_used else None,
                    "expiry": k.expiry_date.isoformat() if k.expiry_date else None
                }
                for k in keys
            ]
        finally:
            session.close()
    
    def track_usage(self, key_value: str, bandwidth_gbps: float):
        """Track key usage for statistics"""
        session = self.db.get_session()
        try:
            api_key = session.query(ApiKey).filter(ApiKey.key_value == key_value).first()
            if api_key:
                api_key.total_attacks += 1
                api_key.total_bandwidth_used += bandwidth_gbps
                session.commit()
        finally:
            session.close()