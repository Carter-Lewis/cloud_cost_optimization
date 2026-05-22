from django.utils.text import slugify
from rest_framework import serializers

from apps.accounts.models import Organization, User


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=8, write_only=True)
    org_name = serializers.CharField(max_length=255)
    org_slug = serializers.SlugField(max_length=50, required=False)

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        slug = attrs.get("org_slug") or slugify(attrs["org_name"])
        if Organization.objects.filter(slug=slug).exists():
            raise serializers.ValidationError(
                {"org_slug": "This organization slug is already taken."}
            )
        attrs["org_slug"] = slug
        return attrs
