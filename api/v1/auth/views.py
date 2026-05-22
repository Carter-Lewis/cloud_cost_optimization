from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from api.v1.auth.serializers import RegisterSerializer
from apps.accounts.models import Membership, Organization, User


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        user = User.objects.create_user(email=d["email"], password=d["password"])
        org = Organization.objects.create(name=d["org_name"], slug=d["org_slug"], created_by=user)
        Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "org_slug": org.slug,
            },
            status=status.HTTP_201_CREATED,
        )
