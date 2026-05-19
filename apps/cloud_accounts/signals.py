from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender="cloud_accounts.AWSAccount")
def trigger_credential_validation(sender, instance, created, **kwargs):
    if created:
        from apps.cloud_accounts.tasks import validate_aws_credentials

        validate_aws_credentials.delay(str(instance.id))
