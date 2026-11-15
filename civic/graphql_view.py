from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken
from strawberry.django.views import AsyncGraphQLView

from .loaders import make_loaders


class BaladiyaGraphQLView(AsyncGraphQLView):
    async def get_context(self, request, response):
        claims = None
        header = request.headers.get("Authorization", "")
        if header.startswith("Bearer "):
            try:
                claims = AccessToken(header[7:]).payload
            except TokenError:
                claims = None                   # token expiré ou falsifié
        return {"request": request, "claims": claims, "loaders": make_loaders()}