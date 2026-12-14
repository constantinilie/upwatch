"""RabbitMQ (Lab 13).

Commands (exercise 2): the web app sends a command to a durable queue, a separate worker process does the work.
Shared by the producer (send_command) and the worker (alerts/management/commands/email_worker.py), so both
declare the queue with the same arguments; RabbitMQ refuses a redeclare with different ones.

Events (exercise 3): publish_event sends to a fanout exchange; every server instance runs subscribe_events with
a temporary queue of its own, so every instance gets a copy of every event.
"""
import json
import logging
import time
import uuid
from dataclasses import asdict

import pika
from django.conf import settings

EMAIL_QUEUE = "upwatch.email"
DEAD_LETTER_EXCHANGE = "upwatch.dead-letter"
EMAIL_DEAD_QUEUE = "upwatch.email.dead"
EVENTS_EXCHANGE = "upwatch.events"
RECONNECT_DELAY_SEC = 5

logger = logging.getLogger(__name__)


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


def publish_event(event):
    """Sends an event (a dict) to the fanout exchange. shortcut: one connection per event, as in send_command."""
    connection = connect()
    try:
        channel = connection.channel()
        channel.exchange_declare(EVENTS_EXCHANGE, exchange_type="fanout", durable=True)
        channel.basic_publish(
            exchange=EVENTS_EXCHANGE,
            routing_key="",
            body=json.dumps(event).encode(),
            properties=pika.BasicProperties(content_type="application/json", type=event["event"]),
        )
    finally:
        connection.close()


def subscribe_events(on_event, on_subscribed):
    """Runs forever (in a background thread): calls on_event(dict) for every event on the exchange.

    The queue is exclusive with a broker-generated name: RabbitMQ deletes it when this instance stops.
    auto_ack: a lost cache-clear message only costs a stale entry until it expires (at-most-once is enough).
    If the broker goes away the loop reconnects; events sent meanwhile were missed, so on_subscribed runs after
    every (re)connect to drop whatever they would have cleared.
    """
    def handle(channel, method, properties, body):
        try:
            on_event(json.loads(body))
        except Exception:
            logger.exception("Event %r could not be applied", body)

    while True:
        try:
            connection = connect()
            channel = connection.channel()
            channel.exchange_declare(EVENTS_EXCHANGE, exchange_type="fanout", durable=True)
            queue = channel.queue_declare("", exclusive=True).method.queue
            channel.queue_bind(queue, EVENTS_EXCHANGE)
            channel.basic_consume(queue, handle, auto_ack=True)
            logger.info("Subscribed to %s with queue %s", EVENTS_EXCHANGE, queue)
            on_subscribed()
            channel.start_consuming()
        except pika.exceptions.AMQPError:
            logger.warning("RabbitMQ unavailable, subscribing again in %ss", RECONNECT_DELAY_SEC)
            time.sleep(RECONNECT_DELAY_SEC)
