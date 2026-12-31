from celery import shared_task
from django.core.management import call_command


@shared_task(ignore_result=True)
def expire_reservations_task():
    call_command("expire_reservations")