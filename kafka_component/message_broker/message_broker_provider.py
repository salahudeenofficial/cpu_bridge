" module for kafka_broker"
from message_broker.kafka_broker import KafkaBroker
from message_broker.message_broker_interfaces import IMessageBroker

class MessageBrokerProvider:
    "class to provide message broker instances based on configuration file"
    def __init__(self, config):
        self.config = config

    def get_message_broker(self) -> IMessageBroker:
        "get message broker instance based on configuration file"
        broker_type = self.config["message_broker"]["type"].lower()
        if broker_type == "kafka":
            return KafkaBroker(
                bootstrap_servers=self.config["message_broker"]["connection_string"],
                topics=self.config["message_broker"]["topics"],
                group_id=self.config["message_broker"]["group_id"],
                auto_offset_reset=self.config["message_broker"].get("auto_offset_reset", "earliest"),
                enable_auto_commit=self.config["message_broker"].get("enable_auto_commit", True)
            )
