from celery_app import celery


@celery.task
def test_task():
    print("================================")
    print("CELERY TASK EXECUTED SUCCESSFULLY")
    print("================================")

    return "Celery is working!"