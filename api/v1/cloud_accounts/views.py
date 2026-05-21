from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.cloud_accounts.serializers import AddAWSAccountSerializer
from api.v1.permissions import IsOrganizationMember
from apps.accounts.models import Organization
from apps.cloud_accounts.models import (
    AWSAccount,
    AWSCredentialMethod,
    CloudAccount,
    CloudAccountStatus,
)
from apps.cloud_accounts.services.credentials import CredentialService
from apps.jobs.tasks import poll_aws_costs


class CloudAccountListView(APIView):
    permission_classes = [IsOrganizationMember]

    def get(self, request, slug):
        org = get_object_or_404(Organization, slug=slug)
        accounts = CloudAccount.objects.filter(organization=org).order_by("name")
        return Response(
            {
                "data": [
                    {
                        "id": str(a.id),
                        "name": a.name,
                        "provider": a.provider,
                        "status": a.status,
                        "last_synced": a.last_synced,
                    }
                    for a in accounts
                ]
            }
        )


class AddAWSAccountView(APIView):
    permission_classes = [IsOrganizationMember]

    def post(self, request, slug):
        org = get_object_or_404(Organization, slug=slug)
        ser = AddAWSAccountSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        encrypted = CredentialService().encrypt(
            {
                "access_key_id": d["access_key_id"],
                "secret_access_key": d["secret_access_key"],
            }
        )

        cloud_account, _ = CloudAccount.objects.get_or_create(
            organization=org,
            name=d["name"],
            defaults={"provider": "aws", "status": CloudAccountStatus.ACTIVE},
        )
        cloud_account.status = CloudAccountStatus.ACTIVE
        cloud_account.save(update_fields=["status"])

        AWSAccount.objects.update_or_create(
            cloud_account=cloud_account,
            defaults={
                "aws_account_id": d["aws_account_id"],
                "credential_method": AWSCredentialMethod.IAM_KEYS,
                "encrypted_credentials": encrypted,
            },
        )

        return Response(
            {
                "data": {
                    "id": str(cloud_account.id),
                    "name": cloud_account.name,
                    "provider": cloud_account.provider,
                    "status": cloud_account.status,
                }
            },
            status=status.HTTP_201_CREATED,
        )


class PollTriggerView(APIView):
    permission_classes = [IsOrganizationMember]

    def post(self, request, slug):
        account_id = request.data.get("account_id")
        if not account_id:
            return Response({"error": "account_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        cloud_account = get_object_or_404(CloudAccount, id=account_id, organization__slug=slug)
        aws_account = get_object_or_404(AWSAccount, cloud_account=cloud_account)

        task = poll_aws_costs.delay(str(aws_account.id))
        return Response({"job_id": task.id}, status=status.HTTP_202_ACCEPTED)
