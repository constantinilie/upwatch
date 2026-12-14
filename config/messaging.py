"""RabbitMQ commands (Lab 13): the web app sends a command to a durable queue, a separate worker process does the work.

Shared by the producer (send_command) and the worker (alerts/management/commands/email_worker.py), so both
declare the queue with the same arguments; RabbitMQ refuses a redeclare with different ones.
"""
import json
import uuid
from dataclasses import asdict

import pika
from django.conf import settings

EMAIL_QUEUE = "upwatch.email"
DEAD_LETTER_EXCHANGE = "upwatch.dead-letter"
EMAIL_DEAD_QUEUE = "upwatch.email.dead"


def connect():
    return pika.BlockingConnection(pika.URLParameters(settings.RABBITMQ_URL))


def declare_email_queue(channel):
    """Durable queue; a message the worker rejects goes to the dead-letter queue instead of being lost."""
    channel.exchange_declare(DEAD_LETTER_EXCHANGE, exchange_type="fanout", durable=True)
    channel.queue_declare(EMAIL_DEAD_QUEUE, durable=True)
    channel.queue_bind(EMAIL_DEAD_QUEUE, DEAD_LETTER_EXCHANGE)
    channel.queue_declare(EMAIL_QUEUE, durable=True, arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE})


def send_command(queue, command):
    """Publishes a command (a dataclass) as JSON, persistent, so it survives a broker restart.

    shortcut: one connection per command (pika connections are not thread-safe); fine for a few emails a minute,
    use a per-thread connection or a pool if the volume grows.
    """
    connection = connect()
    try:
        channel = connection.channel()
        declare_email_queue(channel)
        channel.basic_publish(
            exchange="",
            routing_key=queue,
            body=json.dumps(asdict(command)).encode(),
            properties=pika.BasicProperties(
                delivery_mode=pika.DeliveryMode.Persistent,
                message_id=str(uuid.uuid4()),
                type=type(command).__name__,
                content_type="application/json",
            ),
        )
    finally:
        connection.close()
