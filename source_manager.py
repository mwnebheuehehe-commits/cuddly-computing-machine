# source_manager.py
"""
Source Management - Add/remove sources, health monitoring
Author: NEUTRONNNN_KILLER
"""

import asyncio
import time
from typing import Dict, List, Optional
from datetime import datetime
from database import DatabaseManager, Source
import aiohttp

class SourceManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.sources: Dict[str, Dict] = {}
        self.monitoring_task = None
        
    async def start_monitoring(self):
        """Start source health monitoring"""
        self.monitoring_task = asyncio.create_task(self._monitor_sources())
    
    async def _monitor_sources(self):
        """Monitor all sources for health"""
        while True:
            session = self.db.get_session()
            try:
                sources = session.query(Source).all()
                
                for source in sources:
                    # Check last heartbeat
                    if source.last_heartbeat:
                        time_diff = (datetime.utcnow() - source.last_heartbeat).total_seconds()
                        
                        if time_diff > 30:  # 30 seconds timeout
                            if source.status == "online":
                                source.status = "offline"
                                print(f"⚠️ Source {source.source_id} went offline")
                    
                    # Update source status in cache
                    self.sources[source.source_id] = {
                        "id": source.source_id,
                        "ip": source.ip,
                        "port": source.port,
                        "bandwidth": source.bandwidth_capacity,
                        "current_load": source.current_load,
                        "status": source.status,
                        "location": source.location
                    }
                
                session.commit()
            except Exception as e:
                print(f"Source monitoring error: {e}")
            finally:
                session.close()
            
            await asyncio.sleep(10)  # Check every 10 seconds
    
    async def add_source(self, ip: str, port: int, bandwidth_gbps: float, 
                        location: str = None, auth_key: str = None) -> Dict:
        """Add new attack source"""
        import secrets
        session = self.db.get_session()
        try:
            source = Source(
                source_id=secrets.token_hex(16),
                ip=ip,
                port=port,
                bandwidth_capacity=bandwidth_gbps,
                location=location,
                auth_key=auth_key or secrets.token_hex(16),
                status="offline"
            )
            session.add(source)
            session.commit()
            
            return {
                "source_id": source.source_id,
                "ip": source.ip,
                "port": source.port,
                "bandwidth_gbps": source.bandwidth_capacity,
                "auth_key": source.auth_key
            }
        finally:
            session.close()
    
    async def remove_source(self, source_id: str) -> bool:
        """Remove attack source"""
        session = self.db.get_session()
        try:
            source = session.query(Source).filter(Source.source_id == source_id).first()
            if source:
                session.delete(source)
                session.commit()
                if source_id in self.sources:
                    del self.sources[source_id]
                return True
            return False
        finally:
            session.close()
    
    async def update_source_status(self, source_id: str, status: str) -> bool:
        """Update source status"""
        session = self.db.get_session()
        try:
            source = session.query(Source).filter(Source.source_id == source_id).first()
            if source:
                source.status = status
                source.last_heartbeat = datetime.utcnow()
                session.commit()
                return True
            return False
        finally:
            session.close()
    
    async def get_online_sources(self) -> List[Dict]:
        """Get all online sources"""
        return [s for s in self.sources.values() if s["status"] == "online"]
    
    async def get_total_bandwidth(self) -> float:
        """Get total bandwidth from online sources"""
        return sum(s["bandwidth"] for s in self.sources.values() if s["status"] == "online")
    
    async def distribute_attack_load(self, required_gbps: float) -> List[Dict]:
        """Distribute attack load across sources"""
        online_sources = await self.get_online_sources()
        
        if not online_sources:
            return []
        
        total_bandwidth = sum(s["bandwidth"] for s in online_sources)
        
        if total_bandwidth < required_gbps:
            # Scale down
            required_gbps = total_bandwidth
        
        assignments = []
        for source in online_sources:
            portion = required_gbps * (source["bandwidth"] / total_bandwidth)
            assignments.append({
                "source_id": source["id"],
                "ip": source["ip"],
                "port": source["port"],
                "bandwidth_gbps": portion,
                "status": source["status"]
            })
        
        return assignments