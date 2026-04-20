# user_manager.py
"""
User & Reseller Management - COMPLETE
Author: NEUTRONNNN_KILLER
"""

import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from sqlalchemy import func
from database import DatabaseManager, User, Commission, ApiKey, Attack

class UserManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def hash_password(self, password: str) -> str:
        """Hash password using SHA256"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password: str, hashed: str) -> bool:
        """Verify password against hash"""
        return self.hash_password(password) == hashed
    
    def create_user(self, username: str, password: str, email: str = None,
                   telegram_id: int = None, referrer_id: int = None) -> Optional[Dict]:
        """Create new user"""
        session = self.db.get_session()
        try:
            # Check if user exists
            existing = session.query(User).filter(User.username == username).first()
            if existing:
                return None
            
            # Check if telegram_id already used
            if telegram_id:
                existing_telegram = session.query(User).filter(User.telegram_id == telegram_id).first()
                if existing_telegram:
                    return {"error": "Telegram ID already registered"}
            
            # Create user
            user = User(
                username=username,
                password_hash=self.hash_password(password),
                email=email,
                telegram_id=telegram_id,
                balance=1000,
                reseller_parent_id=referrer_id,
                created_at=datetime.utcnow()
            )
            session.add(user)
            session.commit()
            
            # Add referral commission if applicable
            if referrer_id:
                referrer = session.query(User).filter(User.id == referrer_id).first()
                if referrer and referrer.is_reseller:
                    commission = Commission(
                        reseller_id=referrer.id,
                        amount=100,
                        from_user_id=user.id,
                        sale_amount=1000,
                        commission_rate=referrer.commission_rate,
                        created_at=datetime.utcnow()
                    )
                    session.add(commission)
                    referrer.balance += 100
                    session.commit()
            
            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "balance": user.balance,
                "telegram_id": user.telegram_id,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller,
                "created_at": user.created_at.isoformat()
            }
        except Exception as e:
            session.rollback()
            return {"error": str(e)}
        finally:
            session.close()
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user and return user info"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.username == username).first()
            
            if not user or not self.verify_password(password, user.password_hash):
                return None
            
            if user.is_banned:
                # Check if ban expired
                if user.ban_until and user.ban_until < datetime.utcnow():
                    user.is_banned = False
                    user.ban_reason = None
                    user.ban_until = None
                    session.commit()
                else:
                    return {"error": "User is banned", "ban_reason": user.ban_reason, "ban_until": user.ban_until.isoformat() if user.ban_until else None}
            
            user.last_login = datetime.utcnow()
            session.commit()
            
            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "balance": user.balance,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller,
                "telegram_id": user.telegram_id,
                "last_login": user.last_login.isoformat() if user.last_login else None
            }
        finally:
            session.close()
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        """Get user by ID"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return None
            
            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "balance": user.balance,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller,
                "is_banned": user.is_banned,
                "ban_reason": user.ban_reason,
                "ban_until": user.ban_until.isoformat() if user.ban_until else None,
                "telegram_id": user.telegram_id,
                "created_at": user.created_at.isoformat(),
                "last_login": user.last_login.isoformat() if user.last_login else None
            }
        finally:
            session.close()
    
    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """Get user by username"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.username == username).first()
            if not user:
                return None
            
            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "balance": user.balance,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller,
                "is_banned": user.is_banned
            }
        finally:
            session.close()
    
    def get_user_by_telegram(self, telegram_id: int) -> Optional[Dict]:
        """Get user by Telegram ID"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.telegram_id == telegram_id).first()
            if not user:
                return None
            
            return {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "balance": user.balance,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller,
                "is_banned": user.is_banned
            }
        finally:
            session.close()
    
    def update_user_profile(self, user_id: int, **kwargs) -> bool:
        """Update user profile"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return False
            
            allowed_fields = ['email', 'username']
            for field, value in kwargs.items():
                if field in allowed_fields:
                    setattr(user, field, value)
            
            session.commit()
            return True
        finally:
            session.close()
    
    def update_balance(self, user_id: int, amount: int, deduct: bool = False) -> Dict:
        """Update user balance (add or deduct)"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            if deduct:
                if user.balance < amount:
                    return {"success": False, "error": "Insufficient balance", "current_balance": user.balance}
                user.balance -= amount
                message = f"Deducted {amount} coins"
            else:
                user.balance += amount
                message = f"Added {amount} coins"
            
            session.commit()
            
            return {
                "success": True,
                "new_balance": user.balance,
                "message": message
            }
        finally:
            session.close()
    
    def get_balance(self, user_id: int) -> Dict:
        """Get user balance"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            return {
                "success": True,
                "balance": user.balance,
                "currency": "coins"
            }
        finally:
            session.close()
    
    def deduct_attack_cost(self, user_id: int, bandwidth_gbps: float, duration_seconds: int) -> Dict:
        """Deduct attack cost from user balance"""
        cost = int(bandwidth_gbps * duration_seconds * 10)
        
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            if user.balance < cost:
                return {"success": False, "error": "Insufficient balance", "required": cost, "available": user.balance}
            
            user.balance -= cost
            session.commit()
            
            # Calculate reseller commission if applicable
            if user.reseller_parent_id:
                parent = session.query(User).filter(User.id == user.reseller_parent_id).first()
                if parent and parent.is_reseller:
                    commission_amount = int(cost * parent.commission_rate)
                    parent.balance += commission_amount
                    
                    commission = Commission(
                        reseller_id=parent.id,
                        amount=commission_amount,
                        from_user_id=user.id,
                        sale_amount=cost,
                        commission_rate=parent.commission_rate,
                        created_at=datetime.utcnow()
                    )
                    session.add(commission)
                    session.commit()
            
            return {
                "success": True,
                "cost": cost,
                "new_balance": user.balance
            }
        finally:
            session.close()
    
    def ban_user(self, admin_id: int, user_id: int, reason: str, duration_hours: int = 24) -> Dict:
        """Ban a user (admin only)"""
        session = self.db.get_session()
        try:
            # Check if admin
            admin = session.query(User).filter(User.id == admin_id).first()
            if not admin or not admin.is_admin:
                return {"success": False, "error": "Admin access required"}
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            if user.is_admin:
                return {"success": False, "error": "Cannot ban another admin"}
            
            user.is_banned = True
            user.ban_reason = reason
            user.ban_until = datetime.utcnow() + timedelta(hours=duration_hours)
            session.commit()
            
            return {
                "success": True,
                "message": f"User {user.username} banned for {duration_hours} hours",
                "reason": reason
            }
        finally:
            session.close()
    
    def unban_user(self, admin_id: int, user_id: int) -> Dict:
        """Unban a user (admin only)"""
        session = self.db.get_session()
        try:
            # Check if admin
            admin = session.query(User).filter(User.id == admin_id).first()
            if not admin or not admin.is_admin:
                return {"success": False, "error": "Admin access required"}
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            user.is_banned = False
            user.ban_reason = None
            user.ban_until = None
            session.commit()
            
            return {
                "success": True,
                "message": f"User {user.username} unbanned"
            }
        finally:
            session.close()
    
    def create_reseller(self, admin_id: int, user_id: int, commission_rate: float = 0.20) -> Dict:
        """Upgrade user to reseller (admin only)"""
        session = self.db.get_session()
        try:
            # Check if admin
            admin = session.query(User).filter(User.id == admin_id).first()
            if not admin or not admin.is_admin:
                return {"success": False, "error": "Admin access required"}
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            user.is_reseller = True
            user.commission_rate = commission_rate
            session.commit()
            
            return {
                "success": True,
                "message": f"User {user.username} is now a reseller with {commission_rate*100}% commission"
            }
        finally:
            session.close()
    
    def get_reseller_stats(self, user_id: int) -> Dict:
        """Get reseller statistics"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user or not user.is_reseller:
                return {"success": False, "error": "Not a reseller"}
            
            # Get commissions
            commissions = session.query(Commission).filter(Commission.reseller_id == user_id).all()
            
            total_commission = sum(c.amount for c in commissions)
            paid_commission = sum(c.amount for c in commissions if c.status == "paid")
            pending_commission = total_commission - paid_commission
            
            # Get downline users
            downline = session.query(User).filter(User.reseller_parent_id == user_id).all()
            
            # Get total sales from downline
            downline_ids = [u.id for u in downline]
            total_sales = 0
            if downline_ids:
                keys = session.query(ApiKey).filter(ApiKey.user_id.in_(downline_ids)).all()
                for key in keys:
                    total_sales += key.total_attacks
            
            return {
                "success": True,
                "total_sales": len(commissions),
                "total_commission_coins": total_commission,
                "paid_commission": paid_commission,
                "pending_commission": pending_commission,
                "downline_count": len(downline),
                "commission_rate": user.commission_rate * 100,
                "downline_users": [{"id": u.id, "username": u.username, "balance": u.balance} for u in downline]
            }
        finally:
            session.close()
    
    def get_reseller_commission_report(self, user_id: int, period: str = "month") -> Dict:
        """Get detailed commission report"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user or not user.is_reseller:
                return {"success": False, "error": "Not a reseller"}
            
            # Filter by period
            query = session.query(Commission).filter(Commission.reseller_id == user_id)
            
            if period == "week":
                query = query.filter(Commission.created_at > datetime.utcnow() - timedelta(days=7))
            elif period == "month":
                query = query.filter(Commission.created_at > datetime.utcnow() - timedelta(days=30))
            elif period == "year":
                query = query.filter(Commission.created_at > datetime.utcnow() - timedelta(days=365))
            
            commissions = query.order_by(Commission.created_at.desc()).all()
            
            return {
                "success": True,
                "period": period,
                "total_commission": sum(c.amount for c in commissions),
                "commissions": [
                    {
                        "id": c.id,
                        "amount": c.amount,
                        "from_user": session.query(User).filter(User.id == c.from_user_id).first().username,
                        "sale_amount": c.sale_amount,
                        "commission_rate": c.commission_rate * 100,
                        "status": c.status,
                        "created_at": c.created_at.isoformat(),
                        "paid_at": c.paid_at.isoformat() if c.paid_at else None
                    }
                    for c in commissions
                ]
            }
        finally:
            session.close()
    
    def get_all_users(self, admin_id: int, page: int = 1, per_page: int = 20, 
                     search: str = None, role: str = None) -> Dict:
        """Get all users (admin only)"""
        session = self.db.get_session()
        try:
            # Check if admin
            admin = session.query(User).filter(User.id == admin_id).first()
            if not admin or not admin.is_admin:
                return {"success": False, "error": "Admin access required"}
            
            query = session.query(User)
            
            # Apply filters
            if search:
                query = query.filter(User.username.ilike(f"%{search}%"))
            if role == "admin":
                query = query.filter(User.is_admin == True)
            elif role == "reseller":
                query = query.filter(User.is_reseller == True)
            elif role == "user":
                query = query.filter(User.is_admin == False, User.is_reseller == False)
            elif role == "banned":
                query = query.filter(User.is_banned == True)
            
            total = query.count()
            offset = (page - 1) * per_page
            users = query.offset(offset).limit(per_page).all()
            
            return {
                "success": True,
                "total": total,
                "page": page,
                "per_page": per_page,
                "users": [
                    {
                        "id": u.id,
                        "username": u.username,
                        "email": u.email,
                        "balance": u.balance,
                        "is_admin": u.is_admin,
                        "is_reseller": u.is_reseller,
                        "is_banned": u.is_banned,
                        "ban_reason": u.ban_reason,
                        "ban_until": u.ban_until.isoformat() if u.ban_until else None,
                        "telegram_id": u.telegram_id,
                        "created_at": u.created_at.isoformat(),
                        "last_login": u.last_login.isoformat() if u.last_login else None
                    }
                    for u in users
                ]
            }
        finally:
            session.close()
    
    def get_user_attack_history(self, user_id: int, limit: int = 10, offset: int = 0) -> Dict:
        """Get user's attack history"""
        session = self.db.get_session()
        try:
            attacks = session.query(Attack).filter(Attack.user_id == user_id)\
                .order_by(Attack.started_at.desc()).offset(offset).limit(limit).all()
            
            total = session.query(Attack).filter(Attack.user_id == user_id).count()
            
            return {
                "success": True,
                "total": total,
                "attacks": [
                    {
                        "attack_id": a.attack_id,
                        "target": f"{a.target_ip}:{a.target_port}",
                        "method": a.method,
                        "duration": a.duration,
                        "bandwidth_gbps": a.bandwidth_gbps,
                        "pps": a.pps,
                        "status": a.status,
                        "started_at": a.started_at.isoformat(),
                        "ended_at": a.ended_at.isoformat() if a.ended_at else None
                    }
                    for a in attacks
                ]
            }
        finally:
            session.close()
    
    def link_telegram_account(self, user_id: int, telegram_id: int) -> Dict:
        """Link Telegram account to user"""
        session = self.db.get_session()
        try:
            # Check if telegram_id already linked
            existing = session.query(User).filter(User.telegram_id == telegram_id).first()
            if existing:
                return {"success": False, "error": "Telegram ID already linked to another account"}
            
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            user.telegram_id = telegram_id
            session.commit()
            
            return {
                "success": True,
                "message": f"Telegram account linked to {user.username}"
            }
        finally:
            session.close()
    
    def get_dashboard_stats(self, user_id: int) -> Dict:
        """Get user dashboard statistics"""
        session = self.db.get_session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return {"success": False, "error": "User not found"}
            
            # Count user's keys
            keys = session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.status == "active").count()
            
            # Count user's attacks
            total_attacks = session.query(Attack).filter(Attack.user_id == user_id).count()
            active_attacks = session.query(Attack).filter(Attack.user_id == user_id, Attack.status == "running").count()
            
            # Total bandwidth used
            total_bandwidth = session.query(Attack).filter(Attack.user_id == user_id).with_entities(
                func.sum(Attack.bandwidth_gbps * Attack.duration)
            ).scalar() or 0
            
            return {
                "success": True,
                "username": user.username,
                "balance": user.balance,
                "active_keys": keys,
                "total_attacks": total_attacks,
                "active_attacks": active_attacks,
                "total_bandwidth_used_gbps": total_bandwidth,
                "is_admin": user.is_admin,
                "is_reseller": user.is_reseller
            }
        finally:
            session.close()