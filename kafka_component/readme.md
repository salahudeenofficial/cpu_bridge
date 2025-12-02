Message Broker Library

Overview

This package provides a message broker abstraction that supports Kafka for producing and consuming messages. The library follows the Provider Pattern, allowing seamless integration with different broker implementations if needed in the future.

Project Structure

message_broker/                  # Root folder for the shared component
    message_broker/              # Python package folder
        __init__.py              # Initializes the package
        kafka_broker.py          # Kafka broker implementation
        message_broker_interfaces.py # Interface for brokers
        message_broker_provider.py   # Factory class for message broker instances
    setup.py                     # Packaging and distribution
    README.md                    # Documentation
    requirements.txt              # Dependencies for the component

Installation

To install the package locally, navigate to the root directory of the package and run:

pip install .

This will install the package in your Python environment, making it available for import in any project.

Installing Dependencies

The package requires confluent-kafka for Kafka support. If not installed automatically, install it manually:

pip install -r requirements.txt

Configuration

Each module using this package must provide a configuration dictionary with the following structure:

config = {
    "message_broker": {
        "type": "kafka",  # Supported types: kafka (future support for rabbitmq can be added)
        "connection_string": "192.168.86.2:9092", # Kafka broker address
        "topic": "my_topic",   # Kafka topic
        "group_id": "my_group", # Consumer group ID
        "partitions": 0  # Kafka partition (optional, defaults to 1)
    }
}

Usage

Importing the Message Broker Provider

Once installed, you can use the package in your Python scripts as follows:

from message_broker.message_broker_provider import MessageBrokerProvider

# Load the configuration
config = {
    "message_broker": {
        "type": "kafka",
        "connection_string": "192.168.86.2:9092",
        "topic": "my_topic",
        "group_id": "my_group",
        "partitions": 0
    }
}

# Initialize the Message Broker Provider
broker_provider = MessageBrokerProvider(config)
broker = broker_provider.get_message_broker()

# Producing a message
broker.produce(b"Hello, Kafka!")

# Consuming messages
consumer = broker.consume()
msg = consumer.poll(1.0)  # Poll for new messages
if msg is not None:
    print(f"Received message: {msg.value()}")

Sharing the Package

Option 1: Install from Source

Copy the message_broker folder to another system and install it with:

pip install .

Option 2: Install from Git Repository

If hosted on GitHub, you can install it using:

pip install git+https://github.com/yourusername/message_broker.git

Option 3: Publish to PyPI

You can publish the package to PyPI for global installation:

python setup.py sdist
pip install twine

Follow PyPI’s guidelines to upload the package.

Future Enhancements

Add support for RabbitMQ and other brokers.

Implement logging and error handling improvements.

Extend the package for advanced Kafka configurations.

License

This package is open-source and can be modified as per project requirements.