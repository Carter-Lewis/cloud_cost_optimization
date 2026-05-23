from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.cost_data.serializers import (
    AnomalyQuerySerializer,
    CostAnomalySerializer,
    CostSummaryQuerySerializer,
)
from api.v1.permissions import IsOrganizationMember
from apps.accounts.models import Organization
from apps.cost_data.models import CostAnomaly, DailyCost


class CostSummaryView(APIView):
    permission_classes = [IsOrganizationMember]

    def get(self, request, slug):
        org = get_object_or_404(Organization, slug=slug)

        params = CostSummaryQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data

        qs = DailyCost.objects.filter(cloud_account__organization=org)

        if start := data.get("start"):
            qs = qs.filter(date__gte=start)
        if end := data.get("end"):
            qs = qs.filter(date__lte=end)
        if account_id := data.get("account_id"):
            qs = qs.filter(cloud_account_id=account_id)

        total = qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")

        by_service = [
            {"service": row["service"], "total": str(row["total"])}
            for row in qs.values("service").annotate(total=Sum("amount")).order_by("-total")
        ]

        by_region = [
            {"region": row["region"], "total": str(row["total"])}
            for row in qs.values("region").annotate(total=Sum("amount")).order_by("-total")
        ]

        return Response(
            {
                "data": {
                    "total_cost": str(total),
                    "currency": "USD",
                    "by_service": by_service,
                    "by_region": by_region,
                }
            }
        )


class AnomalyListView(APIView):
    permission_classes = [IsOrganizationMember]

    def get(self, request, slug):
        org = get_object_or_404(Organization, slug=slug)

        params = AnomalyQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data

        qs = CostAnomaly.objects.filter(cloud_account__organization=org).order_by(
            "-date", "-percent_change"
        )

        if start := data.get("start"):
            qs = qs.filter(date__gte=start)
        if end := data.get("end"):
            qs = qs.filter(date__lte=end)
        if account_id := data.get("account_id"):
            qs = qs.filter(cloud_account_id=account_id)
        if severity := data.get("severity"):
            qs = qs.filter(severity=severity)
        if (resolved := data.get("resolved")) is not None:
            qs = qs.filter(is_resolved=resolved)

        serializer = CostAnomalySerializer(qs, many=True)
        return Response({"data": serializer.data})
