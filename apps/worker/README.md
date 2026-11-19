# ReplyPilot Worker

Celery distributed task worker and beat scheduler.

## Responsibilities
- Periodic review polling from Google Business Profile locations (15-min intervals with jitter)
- Review sync upon receiving Google Cloud Pub/Sub webhook events
- Automated reply generation, critique validation, and scheduling
- Publishing approved replies during tenant local active business hours
