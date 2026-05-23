from celery import shared_task
from django.utils import timezone

from apps.jobs.models import JobRun, JobStatus


@shared_task(bind=True, max_retries=3)
def poll_aws_costs(self, aws_account_id: str):
    from apps.cloud_accounts.models import AWSAccount
    from apps.cost_data.services.aws_poller import AWSCostPoller

    aws_account = AWSAccount.objects.select_related("cloud_account__organization").get(
        id=aws_account_id
    )

    job = JobRun.objects.create(
        task_name="poll_aws_costs",
        organization=aws_account.cloud_account.organization,
        cloud_account=aws_account.cloud_account,
        celery_task_id=self.request.id,
        status=JobStatus.RUNNING,
        started_at=timezone.now(),
    )

    try:
        poller = AWSCostPoller()
        poller.poll(aws_account)
        job.status = JobStatus.SUCCESS

        job.finished_at = timezone.now()
        job.save(update_fields=["status", "finished_at"])

        detect_cost_anomalies.delay(str(aws_account.cloud_account_id))

    except Exception as exc:
        job.status = JobStatus.FAILED
        job.error_message = str(exc)

        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at"])
        raise self.retry(exc=exc, countdown=60 * (2**self.request.retries)) from exc


@shared_task
def detect_cost_anomalies(cloud_account_id: str):
    from datetime import date

    from apps.cloud_accounts.models import CloudAccount
    from apps.cost_data.services.anomaly_detector import AnomalyDetector

    cloud_account = CloudAccount.objects.get(id=cloud_account_id)
    detector = AnomalyDetector()
    detector.detect(cloud_account, date.today())


@shared_task
def dispatch_aws_cost_polls():
    from apps.cloud_accounts.models import AWSAccount, CloudAccountStatus

    account_ids = AWSAccount.objects.filter(
        cloud_account__status=CloudAccountStatus.ACTIVE
    ).values_list("id", flat=True)
    for account_id in account_ids:
        poll_aws_costs.delay(str(account_id))
