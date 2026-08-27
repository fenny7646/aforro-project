"""
Config package initialization.
Exports Celery app so that shared_task will always use this app.
"""
from .celery import app as celery_app

__all__ = ('celery_app',)
