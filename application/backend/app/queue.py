from redis import Redis
from rq import Queue
from rq.job import Job
from rq.serializers import JSONSerializer

from app.config import get_settings


settings = get_settings()
redis_conn = Redis.from_url(settings.redis_url)
# JSON plutôt que pickle : plus sûr, et évite les warnings serializer de RQ 2.x.
audit_queue = Queue(
    "audits",
    connection=redis_conn,
    serializer=JSONSerializer,
)

RQ_JOB_KEY_PREFIX = "dede:audit:rq:"


def _rq_key(audit_id: int) -> str:
    return f"{RQ_JOB_KEY_PREFIX}{audit_id}"


def enqueue_audit(audit_id: int) -> str:
    """Enqueue an audit job. Returns the RQ job id."""
    from app.worker import run_audit

    # Surface large + Nuclei sur plusieurs hôtes peut dépasser 30 min.
    # 2 h laisse le temps à SSL / en-têtes / IA après la découverte.
    job = audit_queue.enqueue(run_audit, audit_id, job_timeout=7200)
    redis_conn.set(_rq_key(audit_id), job.id, ex=86400)
    return job.id


def cancel_queued_audit(audit_id: int) -> bool:
    """Annule le job RQ s'il est encore en file. Retourne True si un job a été touché."""
    raw = redis_conn.get(_rq_key(audit_id))
    if not raw:
        return False
    job_id = raw.decode() if isinstance(raw, bytes) else str(raw)
    try:
        job = Job.fetch(job_id, connection=redis_conn, serializer=JSONSerializer)
    except Exception:  # noqa: BLE001
        return False

    # queued / deferred : on retire. started : le worker doit observer le statut DB.
    try:
        job.cancel()
    except Exception:  # noqa: BLE001
        return False
    return True
