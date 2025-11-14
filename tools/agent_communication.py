import queue
import threading
import time
from datetime import datetime
from typing import Dict, Any, Optional
import json
from tools.logger import get_logger


class Message:
    def __init__(self, sender: str, recipient: str, message_type: str, content: Any, priority: int = 5):
        self.id = f"{sender}_{datetime.now().timestamp()}"
        self.sender = sender
        self.recipient = recipient
        self.message_type = message_type
        self.content = content
        self.priority = priority
        self.timestamp = datetime.now()
        self.status = 'pending'
    
    def to_dict(self):
        return {
            'id': self.id,
            'sender': self.sender,
            'recipient': self.recipient,
            'message_type': self.message_type,
            'content': self.content,
            'priority': self.priority,
            'timestamp': self.timestamp.isoformat(),
            'status': self.status
        }
    
    def __lt__(self, other):
        return self.priority < other.priority


class AgentCommunication:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AgentCommunication, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.logger = get_logger('agent_communication')
        self.message_queues: Dict[str, queue.PriorityQueue] = {}
        self.agents: Dict[str, bool] = {}
        self.message_history = []
        self.max_history = 1000
        self.lock = threading.Lock()
        
        self.logger.info("Agent Communication System initialized")
    
    def register_agent(self, agent_name: str):
        with self.lock:
            if agent_name not in self.message_queues:
                self.message_queues[agent_name] = queue.PriorityQueue(maxsize=1000)
                self.agents[agent_name] = True
                self.logger.info(f"Agent registered: {agent_name}")
                return True
            return False
    
    def unregister_agent(self, agent_name: str):
        with self.lock:
            if agent_name in self.agents:
                self.agents[agent_name] = False
                self.logger.info(f"Agent unregistered: {agent_name}")
                return True
            return False
    
    def send_message(self, sender: str, recipient: str, message_type: str, content: Any, priority: int = 5) -> bool:
        try:
            if recipient not in self.message_queues:
                self.logger.warning(f"Recipient agent '{recipient}' not registered")
                return False
            
            message = Message(sender, recipient, message_type, content, priority)
            
            self.message_queues[recipient].put((priority, message))
            
            self._add_to_history(message)
            
            self.logger.debug(f"Message sent from {sender} to {recipient}: {message_type}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send message: {e}")
            return False
    
    def receive_message(self, agent_name: str, timeout: Optional[int] = None) -> Optional[Message]:
        try:
            if agent_name not in self.message_queues:
                self.logger.warning(f"Agent '{agent_name}' not registered")
                return None
            
            priority, message = self.message_queues[agent_name].get(timeout=timeout)
            message.status = 'delivered'
            
            self.logger.debug(f"Message received by {agent_name} from {message.sender}")
            return message
            
        except queue.Empty:
            return None
        except Exception as e:
            self.logger.error(f"Failed to receive message: {e}")
            return None
    
    def broadcast_message(self, sender: str, message_type: str, content: Any, priority: int = 5) -> int:
        count = 0
        for agent_name in self.agents.keys():
            if agent_name != sender and self.agents[agent_name]:
                if self.send_message(sender, agent_name, message_type, content, priority):
                    count += 1
        
        self.logger.info(f"Broadcast from {sender} to {count} agents")
        return count
    
    def get_queue_size(self, agent_name: str) -> int:
        if agent_name in self.message_queues:
            return self.message_queues[agent_name].qsize()
        return 0
    
    def clear_queue(self, agent_name: str):
        if agent_name in self.message_queues:
            while not self.message_queues[agent_name].empty():
                try:
                    self.message_queues[agent_name].get_nowait()
                except queue.Empty:
                    break
            self.logger.info(f"Queue cleared for agent: {agent_name}")
    
    def _add_to_history(self, message: Message):
        self.message_history.append(message.to_dict())
        
        if len(self.message_history) > self.max_history:
            self.message_history = self.message_history[-self.max_history:]
    
    def get_message_history(self, agent_name: Optional[str] = None, limit: int = 100):
        if agent_name:
            filtered = [
                msg for msg in self.message_history
                if msg['sender'] == agent_name or msg['recipient'] == agent_name
            ]
            return filtered[-limit:]
        return self.message_history[-limit:]
    
    def get_system_status(self) -> Dict[str, Any]:
        return {
            'registered_agents': list(self.agents.keys()),
            'active_agents': [name for name, active in self.agents.items() if active],
            'queue_sizes': {name: self.get_queue_size(name) for name in self.agents.keys()},
            'total_messages_processed': len(self.message_history)
        }


def get_communication_system():
    return AgentCommunication()


if __name__ == "__main__":
    comm = AgentCommunication()
    comm.register_agent('test_agent_1')
    comm.register_agent('test_agent_2')
    
    comm.send_message('test_agent_1', 'test_agent_2', 'test', {'data': 'Hello!'})
    
    msg = comm.receive_message('test_agent_2', timeout=1)
    if msg:
        print(f"✓ Message received: {msg.content}")
    
    status = comm.get_system_status()
    print(f"✓ Communication system test completed")
    print(f"  Active agents: {status['active_agents']}")
