from celery import Celery


def create_celery_app():
    celery = Celery(
        "bookmyshow",
        broker="redis://localhost:6379/0",
        backend="redis://localhost:6379/0"
    )

    celery.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Kolkata",
        enable_utc=True,

        # Retry failed tasks automatically
        task_acks_late=True,
        task_reject_on_worker_lost=True,

        # Don't keep completed results forever
        result_expires=3600
    )

    return celery


celery = create_celery_app()