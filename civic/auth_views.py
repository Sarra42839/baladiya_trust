from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password as dj_validate_password
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

User = get_user_model()


class BaladiyaTokenSerializer(TokenObtainPairSerializer):
    """Ajoute role, governorate et wallet_address dans le token."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["governorate"] = user.governorate
        token["wallet_address"] = user.wallet_address or ""
        return token


class LoginView(TokenObtainPairView):
    serializer_class = BaladiyaTokenSerializer
    permission_classes = [AllowAny]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        # "role" et "voice_credits" volontairement ABSENTS : le client ne les choisit pas
        fields = ["username", "email", "password", "governorate",
                  "wallet_address", "preferred_dialect"]

    def validate_password(self, value):
        dj_validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(role=User.Role.CITIZEN, **validated_data)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]