from rest_framework import serializers


class AddAWSAccountSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    aws_account_id = serializers.CharField(min_length=12, max_length=12)
    access_key_id = serializers.CharField()
    secret_access_key = serializers.CharField()
