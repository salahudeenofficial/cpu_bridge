from setuptools import setup, find_packages

setup(
    name="message_broker",
    version="0.3.3",
    packages=find_packages(),
    install_requires=[
        "confluent_kafka",
    ],
    python_requires=">=3.6",
)
