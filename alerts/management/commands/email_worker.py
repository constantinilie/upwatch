"""python manage.py email_worker   # sends the client emails queued on RabbitMQ (Ctrl+C to stop)

The worker of Lab 13, exercise 2. Several can run at once: they compete for the queue (competing consumers).
prefetch_count=1: a worker gets a new message only after it acked the current one.
The ack is sent by hand, only after the email went out: a worker that dies mid-message leaves it unacked,
so RabbitMQ gives it to another worker. A message that fails is rejected and moves to the dead-letter queue.
"""
import json
import logging
import time

from django.core.management.base import BaseCommand

from alerts.commands import SendConfirmationEmail, handle_send_confirmation_email
from config.messaging import EMAIL_QUEUE, connect, declare_email_queue

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Trimite emailurile către clienți din coada RabbitMQ."

    def add_arguments(self, parser):
        parser.add_argument("--delay", type=float, default=2, help="Secunde de așteptare per mesaj (simulează un server lent).")

    def handle(self, *args, delay, **options):
        connection = connect()
        channel = connection.channel()
        declare_email_queue(channel)
        channel.basic_qos(prefetch_count=1)

        def on_message(ch, method, properties, body):
            try:
                command = SendConfirmationEmail(**json.loads(body))
                logger.info(
                    "Procesez %s pentru %s: %s%s", properties.message_id, command.email, command.subject,
                    " (relivrat)" if method.redelivered else "",  # shows experiment 3: an unacked message comes back
                )
                time.sleep(delay)
                handle_send_confirmation_email(command)
            except Exception:
                logger.exception("Mesajul %s a eșuat, merge în coada de mesaje moarte", properties.message_id)
                ch.basic_nack(method.delivery_tag, requeue=False)
                return
            ch.basic_ack(method.delivery_tag)
            logger.info("Trimis %s", properties.message_id)

        channel.basic_consume(EMAIL_QUEUE, on_message, auto_ack=False)
        self.stdout.write(f"Worker pornit pe coada {EMAIL_QUEUE}. Ctrl+C pentru oprire.")
        try:
            channel.start_consuming()
        except KeyboardInterrupt:
            self.stdout.write("Worker oprit.")
        finally:
            if connection.is_open:
                connection.close()
