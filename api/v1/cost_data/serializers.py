from rest_framework import serializers


class CostSummaryQuerySerializer(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    account_id = serializers.UUIDField(required=False)
