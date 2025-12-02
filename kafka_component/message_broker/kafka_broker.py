"module for kafka python API"
from confluent_kafka import Producer, Consumer, TopicPartition
from typing import Dict, Optional, List, Union
from message_broker.message_broker_interfaces import IMessageBroker

class KafkaBroker(IMessageBroker):
    "class for kafka broker"
    def __init__(self, bootstrap_servers: str, topics: Dict[str, str], group_id: str, 
                 auto_offset_reset: str = 'earliest', enable_auto_commit: bool = True):
        self.bootstrap_servers = bootstrap_servers
        self.topics = topics
        
        # Producer configuration
        self.producer = Producer({
            'bootstrap.servers': self.bootstrap_servers
        })
        
        # Consumer configuration
        self.consumer = Consumer({
            'bootstrap.servers': self.bootstrap_servers,
            'group.id': group_id,
            'auto.offset.reset': auto_offset_reset,
            'enable.auto.commit': enable_auto_commit
        })

    def produce(self, message: bytes, topic_key: str, partition: Optional[int] = None):
        """
        Produce a message to a specific topic and partition
        Args:
            message: The message to produce
            topic_key: Key from the topics dictionary
            partition: Optional partition number. If None, Kafka will use its partitioning strategy
        """
        if topic_key not in self.topics:
            raise ValueError(f"Invalid topic key: {topic_key}. Valid keys are: {list(self.topics.keys())}")
            
        topic = self.topics[topic_key]
        # Only pass partition if it's not None
        if partition is not None:
            self.producer.produce(topic, value=message, partition=partition)
        else:
            self.producer.produce(topic, value=message)
        self.producer.flush()

    def consume(self, topic_keys: Optional[List[str]] = None, partitions: Optional[List[int]] = None):
        """
        Configure consumer for specific topics and partitions
        Args:
            topic_keys: List of topic keys to subscribe to
            partitions: List of partitions to assign. If provided, will use assign() instead of subscribe()
        """
        if topic_keys and partitions:
            # Create TopicPartition objects for each topic-partition pair
            topic_partitions = []
            for topic_key in topic_keys:
                if topic_key not in self.topics:
                    continue
                topic = self.topics[topic_key]
                for partition in partitions:
                    topic_partitions.append(TopicPartition(topic, partition))
            self.consumer.assign(topic_partitions)
        elif topic_keys:
            topics_to_subscribe = [self.topics[key] for key in topic_keys if key in self.topics]
            self.consumer.subscribe(topics_to_subscribe)
        else:
            # Subscribe to all topics
            self.consumer.subscribe(list(self.topics.values()))
            
        return self.consumer
