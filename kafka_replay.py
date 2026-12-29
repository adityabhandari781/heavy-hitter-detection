"""Publish and consume one local Kafka replay at a time."""
import argparse
import json
from pathlib import Path
from time import monotonic

from detector import INPUT_PAUSED
from workload import Event, Ingestion, RESEARCH_WORKLOADS, generate, read_csv

BROKER = "127.0.0.1:9092"
TOPIC = "heavy-hitter-events"
END = object()


def decode(payload):
    try:
        record = json.loads(payload)
    except (TypeError, ValueError):
        return None
    if record == {"end": True} and record["end"] is True:
        return END
    if not isinstance(record, dict) or not isinstance(record.get("phase", ""), str):
        return None
    try:
        return Event(record["event_id"], record["event_time"], record["item_id"], record.get("phase", ""))
    except KeyError:
        return None


def consume_messages(consumer, connection_errors=None):
    deadline = monotonic() + 0.04
    count = 0
    while True:
        message = consumer.poll(0)
        if connection_errors:
            raise ValueError(connection_errors[0])
        if message is not None:
            if message.error():
                raise ValueError(str(message.error()))
            event = decode(message.value())
            if event is END:
                return
            count += 1
            yield event
        if message is None or count >= 1000 or monotonic() >= deadline:
            yield INPUT_PAUSED
            count = 0
            deadline = monotonic() + 0.04


def subscribe(topic=TOPIC):
    from confluent_kafka import Consumer, KafkaError, KafkaException, TopicPartition

    connection_errors = []

    def connection_error(error):
        if error.code() == KafkaError._ALL_BROKERS_DOWN and not connection_errors:
            connection_errors.append(str(error))

    consumer = Consumer({"bootstrap.servers": BROKER, "group.id": "heavy-hitter-dashboard",
                         "enable.auto.commit": False, "auto.offset.reset": "error",
                         "queued.max.messages.kbytes": 1024, "error_cb": connection_error})
    try:
        _, end = consumer.get_watermark_offsets(TopicPartition(topic, 0), timeout=1)
        consumer.assign([TopicPartition(topic, 0, end)])
    except (KafkaException, TypeError) as exc:
        consumer.close()
        raise ValueError(f"Kafka topic {topic} is unavailable on {BROKER}: {exc}") from exc
    return consumer, consume_messages(consumer, connection_errors)


def publish(events, topic=TOPIC):
    from confluent_kafka import Producer

    producer = Producer({"bootstrap.servers": BROKER, "enable.idempotence": True,
                         "message.timeout.ms": 5000, "queue.buffering.max.messages": 10000})
    failures = []

    def delivered(error, _message):
        if error is not None and not failures:
            failures.append(str(error))

    def send(record):
        if failures:
            raise ValueError(failures[0])
        producer.produce(topic, json.dumps(record, separators=(",", ":")), on_delivery=delivered)

    ingestion = Ingestion()
    count = 0
    for count, event in enumerate(ingestion.accept(events), 1):
        send({"event_id": event.id, "event_time": event.time, "item_id": event.key, "phase": event.phase})
        producer.poll(0)
        if count % 1000 == 0 and (producer.flush(6) or failures):
            raise ValueError(failures[0] if failures else "Kafka delivery timed out")
    if producer.flush(6) or failures:
        raise ValueError(failures[0] if failures else "Kafka delivery timed out")
    send({"end": True})
    if producer.flush(6) or failures:
        raise ValueError(failures[0] if failures else "Kafka end marker delivery timed out")
    return count, ingestion.rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["publish"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workload", choices=RESEARCH_WORKLOADS, default="pilot")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    try:
        from confluent_kafka import KafkaException
    except ImportError:
        parser.error("Install the Kafka client using the README command")
    try:
        if args.csv:
            with args.csv.open(newline="", encoding="utf-8-sig") as source:
                count, rejected = publish(read_csv(source))
        else:
            count, rejected = publish(generate(args.seed, workload=args.workload))
    except (KafkaException, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Published {count:,} events. Rejected {rejected:,} records.")


if __name__ == "__main__":
    main()
