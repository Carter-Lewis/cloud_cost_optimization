from rest_framework import serializers


class CostSummaryQuerySerializer(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    account_id = serializers.UUIDField(required=False)


class AnomalyQuerySerializer(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    account_id = serializers.UUIDField(required=False)
    severity = serializers.ChoiceField(choices=["warning", "critical"], required=False)
    resolved = serializers.BooleanField(required=False)


class CostAnomalySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    date = serializers.DateField()
    service = serializers.CharField()
    region = serializers.CharField()
    actual_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    baseline_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    percent_change = serializers.DecimalField(max_digits=8, decimal_places=1)
    severity = serializers.CharField()
    is_resolved = serializers.BooleanField()
    cloud_account_id = serializers.UUIDField()
