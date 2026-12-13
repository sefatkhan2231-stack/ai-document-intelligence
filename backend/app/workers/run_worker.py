
from rq import SimpleWorker

from app.core.queue import redis_connection, document_queue


def main():
    worker = SimpleWorker(
        queues=[document_queue],
        connection=redis_connection
    )

    print("Document processing worker started...")
    worker.work()


if __name__ == "__main__":
    main()
