" module to implement abstract classes"
from abc import ABC, abstractmethod
from typing import Optional, List

class IMessageBroker(ABC):
    "class to define interface for message broker"
    @abstractmethod
    def produce(self, message: bytes, topic_key: str, partition: Optional[int] = None):
        """
        Produce a message.
        Args:
            message: The message to produce
            topic_key: Key from the topics dictionary
            partition: Optional partition number
        """

    @abstractmethod
    def consume(self, topic_keys: Optional[List[str]] = None, partitions: Optional[List[int]] = None):
        """
        Consume messages.
        Args:
            topic_keys: List of topic keys to subscribe to
            partitions: List of partitions to assign
        """
