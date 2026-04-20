# attack_monitor.py
"""
Attack Monitoring - Track active attacks, auto-stop
Author: NEUTRONNNN_KILLER
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
from database import DatabaseManager, Attack

class AttackMonitor:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.active_attacks: Dict[str, Dict] = {}
        self.monitor_task = None
    
    async def start_monitoring(self):
        """Start attack monitoring"""
        self.monitor_task = asyncio.create_task(self._monitor_attacks())
    
    async def _monitor_attacks(self):
        """Monitor all active attacks"""
        while True:
            session = self.db.get_session()
            try:
                # Get all running attacks
                attacks = session.query(Attack).filter(Attack.status == "running").all()
                
                for attack in attacks:
                    # Check if attack should be stopped
                    elapsed = (datetime.utcnow() - attack.started_at).total_seconds()
                    
                    if elapsed >= attack.duration:
                        # Attack completed
                        attack.status = "completed"
                        attack.ended_at = datetime.utcnow()
                        
                        # Remove from active cache
                        if attack.attack_id in self.active_attacks:
                            del self.active_attacks[attack.attack_id]
                        
                        print(f"✅ Attack {attack.attack_id} completed naturally")
                    
                    elif attack.status == "stopped":
                        # Manually stopped
                        if attack.attack_id in self.active_attacks:
                            del self.active_attacks[attack.attack_id]
                    
                    else:
                        # Update cache
                        self.active_attacks[attack.attack_id] = {
                            "target": f"{attack.target_ip}:{attack.target_port}",
                            "method": attack.method,
                            "duration_remaining": max(0, attack.duration - elapsed),
                            "bandwidth_gbps": attack.bandwidth_gbps,
                            "started_at": attack.started_at.isoformat()
                        }
                
                session.commit()
            except Exception as e:
                print(f"Attack monitoring error: {e}")
            finally:
                session.close()
            
            await asyncio.sleep(2)  # Check every 2 seconds
    
    async def get_active_attacks(self) -> Dict:
        """Get all active attacks"""
        return self.active_attacks
    
    async def stop_attack(self, attack_id: str) -> bool:
        """Stop a specific attack"""
        session = self.db.get_session()
        try:
            attack = session.query(Attack).filter(Attack.attack_id == attack_id).first()
            if attack and attack.status == "running":
                attack.status = "stopped"
                attack.ended_at = datetime.utcnow()
                session.commit()
                
                if attack_id in self.active_attacks:
                    del self.active_attacks[attack_id]
                
                return True
            return False
        finally:
            session.close()
    
    async def stop_all_attacks(self) -> int:
        """Stop all active attacks"""
        session = self.db.get_session()
        try:
            attacks = session.query(Attack).filter(Attack.status == "running").all()
            count = 0
            
            for attack in attacks:
                attack.status = "stopped"
                attack.ended_at = datetime.utcnow()
                count += 1
                
                if attack.attack_id in self.active_attacks:
                    del self.active_attacks[attack.attack_id]
            
            session.commit()
            return count
        finally:
            session.close()