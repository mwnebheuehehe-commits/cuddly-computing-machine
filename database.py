# database.py
"""
Database models and operations
Author: NEUTRONNNN_KILLER
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, JSON, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime, timedelta
from typing import Optional, List, Dict
import json
import secrets

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    balance = Column(Integer, default=1000)
    is_admin = Column(Boolean, default=False)
    is_reseller = Column(Boolean, default=False)
    reseller_parent_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    commission_rate = Column(Float, default=0.20)
    is_banned = Column(Boolean, default=False)
    ban_reason = Column(String(500), nullable=True)
    ban_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    
    api_keys = relationship("ApiKey", back_populates="owner")
    attacks = relationship("Attack", back_populates="user")
    reseller_commissions = relationship("Commission", back_populates="reseller")

class ApiKey(Base):
    __tablename__ = "api_keys"
    
    id = Column(Integer, primary_key=True)
    key_value = Column(String(64), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    max_concurrent = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used = Column(DateTime, nullable=True)
    total_attacks = Column(Integer, default=0)
    total_bandwidth_used = Column(Float, default=0.0)
    status = Column(String(20), default="active")
    expiry_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    rate_limit_calls = Column(Integer, default=500)
    rate_limit_period = Column(Integer, default=60)
    
    owner = relationship("User", back_populates="api_keys")

class Attack(Base):
    __tablename__ = "attacks"
    
    id = Column(Integer, primary_key=True)
    attack_id = Column(String(36), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    api_key_id = Column(Integer, ForeignKey("api_keys.id"), nullable=False)
    target_ip = Column(String(45), nullable=False)
    target_port = Column(Integer, nullable=False)
    method = Column(String(20), nullable=False)
    duration = Column(Integer, nullable=False)
    bandwidth_gbps = Column(Float, nullable=False)
    pps = Column(Integer, nullable=False)
    status = Column(String(20), default="running")
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    logs = Column(Text, nullable=True)
    
    user = relationship("User", back_populates="attacks")
    api_key = relationship("ApiKey")
    source_attacks = relationship("SourceAttack", back_populates="attack")

class Source(Base):
    __tablename__ = "sources"
    
    id = Column(Integer, primary_key=True)
    source_id = Column(String(36), unique=True, nullable=False)
    ip = Column(String(45), nullable=False)
    port = Column(Integer, nullable=False)
    bandwidth_capacity = Column(Float, nullable=False)
    current_load = Column(Float, default=0.0)
    location = Column(String(100), nullable=True)
    status = Column(String(20), default="offline")
    auth_key = Column(String(64), nullable=False)
    last_heartbeat = Column(DateTime, nullable=True)
    total_attacks = Column(Integer, default=0)
    total_bandwidth_used = Column(Float, default=0.0)
    uptime_seconds = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    source_attacks = relationship("SourceAttack", back_populates="source")

class SourceAttack(Base):
    __tablename__ = "source_attacks"
    
    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    attack_id = Column(Integer, ForeignKey("attacks.id"), nullable=False)
    portion_gbps = Column(Float, nullable=False)
    portion_pps = Column(Integer, nullable=False)
    status = Column(String(20), default="running")
    
    source = relationship("Source", back_populates="source_attacks")
    attack = relationship("Attack", back_populates="source_attacks")

class Bot(Base):
    __tablename__ = "bots"
    
    id = Column(Integer, primary_key=True)
    bot_id = Column(String(36), unique=True, nullable=False)
    ip = Column(String(45), nullable=False)
    port = Column(Integer, nullable=False)
    os_type = Column(String(50), nullable=True)
    cpu_cores = Column(Integer, default=1)
    bandwidth_mbps = Column(Float, default=100)
    status = Column(String(20), default="offline")
    last_heartbeat = Column(DateTime, nullable=True)
    connected_at = Column(DateTime, default=datetime.utcnow)
    total_attacks = Column(Integer, default=0)

class Commission(Base):
    __tablename__ = "commissions"
    
    id = Column(Integer, primary_key=True)
    reseller_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    from_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sale_amount = Column(Integer, nullable=False)
    commission_rate = Column(Float, nullable=False)
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)
    
    reseller = relationship("User", foreign_keys=[reseller_id], back_populates="reseller_commissions")

class SystemLog(Base):
    __tablename__ = "system_logs"
    
    id = Column(Integer, primary_key=True)
    level = Column(String(20), nullable=False)
    module = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class SystemConfig(Base):
    __tablename__ = "system_config"
    
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    value_type = Column(String(20), default="string")
    description = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ApiKeyLog(Base):
    __tablename__ = "api_key_logs"
    
    id = Column(Integer, primary_key=True)
    key_id = Column(Integer, ForeignKey("api_keys.id"), nullable=False)
    action = Column(String(50), nullable=False)  # create/revoke/update/use
    timestamp = Column(DateTime, default=datetime.utcnow)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)

class DatabaseManager:
    def __init__(self, database_url: str):
        self.engine = create_engine(database_url, pool_pre_ping=True)
        self.SessionLocal = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
    
    def get_session(self):
        return self.SessionLocal()
    
    def create_user(self, username: str, password_hash: str, telegram_id: int = None, email: str = None) -> User:
        session = self.get_session()
        try:
            user = User(username=username, password_hash=password_hash, telegram_id=telegram_id, email=email)
            session.add(user)
            session.commit()
            return user
        finally:
            session.close()
    
    def get_user_by_telegram(self, telegram_id: int) -> Optional[User]:
        session = self.get_session()
        try:
            return session.query(User).filter(User.telegram_id == telegram_id).first()
        finally:
            session.close()
    
    def create_api_key(self, user_id: int, max_concurrent: int = 1, expiry_days: int = None) -> ApiKey:
        session = self.get_session()
        try:
            key_value = secrets.token_hex(32)
            expiry_date = datetime.utcnow() + timedelta(days=expiry_days) if expiry_days else None
            api_key = ApiKey(key_value=key_value, user_id=user_id, max_concurrent=max_concurrent, expiry_date=expiry_date)
            session.add(api_key)
            session.commit()
            return api_key
        finally:
            session.close()
    
    def validate_api_key(self, key_value: str) -> Optional[ApiKey]:
        session = self.get_session()
        try:
            api_key = session.query(ApiKey).filter(ApiKey.key_value == key_value, ApiKey.status == "active").first()
            if api_key and api_key.expiry_date and api_key.expiry_date < datetime.utcnow():
                api_key.status = "expired"
                session.commit()
                return None
            return api_key
        finally:
            session.close()
    
    def log_attack(self, attack_data: Dict) -> Attack:
        session = self.get_session()
        try:
            attack = Attack(**attack_data)
            session.add(attack)
            session.commit()
            return attack
        finally:
            session.close()