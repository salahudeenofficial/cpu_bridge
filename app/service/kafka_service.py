"""Kafka service using message_broker abstraction"""
import logging
import json
import threading
from typing import Optional, Dict, Any, Callable
from confluent_kafka import Message

# Import the message broker abstraction
# The message_broker package should be installed via: pip install -e kafka_component
try:
    from message_broker.message_broker_provider import MessageBrokerProvider
except ImportError:
    # Fallback: add kafka_component to path if not installed
    import sys
    from pathlib import Path
    kafka_component_path = Path(__file__).parent.parent.parent / "kafka_component"
    if kafka_component_path.exists():
        sys.path.insert(0, str(kafka_component_path))
        from message_broker.message_broker_provider import MessageBrokerProvider
    else:
        raise ImportError("message_broker package not found. Install it with: pip install -e kafka_component")

from app.service.config import get_config
from app.database.connection import get_db
from models.db_models import VtonJob

logger = logging.getLogger(__name__)


class KafkaService:
    """Kafka service for consuming and producing messages"""
    
    def __init__(self):
        self.config = get_config()
        self.broker_config = self.config.get_message_broker_config()
        self.broker_provider = MessageBrokerProvider(self.broker_config)
        self.broker = self.broker_provider.get_message_broker()
        
        self.consumer = None
        self.producer_ready = True
        self._consumer_thread: Optional[threading.Thread] = None
        self._running = False
        
        logger.info("Kafka service initialized")
    
    def start_consumer(self, message_handler: Callable[[Dict[str, Any]], None]):
        """
        Start consuming messages from vton.completed.raw
        
        Args:
            message_handler: Function to handle consumed messages
        """
        if self._running:
            logger.warning("Consumer already running")
            return
        
        self._running = True
        self.consumer = self.broker.consume(topic_keys=["completed_raw"])
        
        def consume_loop():
            logger.info("Starting Kafka consumer loop")
            while self._running:
                try:
                    msg: Message = self.consumer.poll(timeout=1.0)
                    if msg is None:
                        continue
                    
                    if msg.error():
                        logger.error(f"Consumer error: {msg.error()}")
                        continue
                    
                    try:
                        # Parse message value
                        message_data = json.loads(msg.value().decode('utf-8'))
                        logger.debug(f"Received message: {message_data}")
                        
                        # Handle message
                        message_handler(message_data)
                        
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to decode message: {e}")
                    except Exception as e:
                        logger.error(f"Error handling message: {e}")
                        
                except Exception as e:
                    logger.error(f"Error in consumer loop: {e}")
            
            logger.info("Kafka consumer loop stopped")
        
        self._consumer_thread = threading.Thread(target=consume_loop, daemon=True)
        self._consumer_thread.start()
        logger.info("Kafka consumer started")
    
    def stop_consumer(self):
        """Stop consuming messages"""
        self._running = False
        if self._consumer_thread:
            self._consumer_thread.join(timeout=5.0)
        logger.info("Kafka consumer stopped")
    
    def produce_completion_event(self, job_data: Dict[str, Any]):
        """
        Produce a completion event to vton.completed.public
        
        Args:
            job_data: Job data dictionary with status, output_image_url, etc.
        """
        try:
            # Create simplified event
            event = {
                "job_id": job_data.get("job_id"),
                "user_id": job_data.get("user_id"),
                "session_id": job_data.get("session_id"),
                "provider": job_data.get("provider"),
                "status": job_data.get("status"),
                "output_image_url": job_data.get("output_image_url"),
                "error": job_data.get("error")
            }
            
            message_bytes = json.dumps(event).encode('utf-8')
            self.broker.produce(message_bytes, topic_key="completed_public")
            
            logger.info(f"Published completion event for job {job_data.get('job_id')}")
        except Exception as e:
            logger.error(f"Error producing completion event: {e}")
    
    def health_check(self) -> bool:
        """Check Kafka connectivity"""
        try:
            # Try to produce a test message (will fail if not connected)
            # For now, just check if broker is initialized
            return self.broker is not None and self.producer_ready
        except Exception as e:
            logger.error(f"Kafka health check failed: {e}")
            return False


# Global Kafka service instance
_kafka_service: Optional[KafkaService] = None


def get_kafka_service() -> KafkaService:
    """Get global Kafka service instance"""
    global _kafka_service
    if _kafka_service is None:
        _kafka_service = KafkaService()
    return _kafka_service

