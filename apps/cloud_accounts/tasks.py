from celery import shared_task
from django.utils import timezone


@shared_task(bind=True, max_retries=3)
def validate_aws_credentials(self, aws_account_id: str):
    from apps.cloud_accounts.models import AWSAccount, CloudAccountStatus
    from apps.cloud_accounts.services.credentials import CredentialService

    try:
        aws_account = AWSAccount.objects.select_related("cloud_account").get(id=aws_account_id)
        service = CredentialService()
        session = service.get_boto3_session(aws_account)

        sts = session.client("sts")
        sts.get_caller_identity()

        aws_account.cloud_account.status = CloudAccountStatus.ACTIVE
        aws_account.cloud_account.last_validated = timezone.now()
        aws_account.cloud_account.save(update_fields=["status", "last_validated"])

    except Exception as exc:
        aws_account = AWSAccount.objects.select_related("cloud_account").get(id=aws_account_id)
        aws_account.cloud_account.status = CloudAccountStatus.INVALID
        aws_account.cloud_account.save(update_fields=["status"])
        raise self.retry(exc=exc, countdown=60 * (2**self.request.retries)) from exc
