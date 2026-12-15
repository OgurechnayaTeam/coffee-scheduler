import secrets
from django.contrib.auth.backends import BaseBackend
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import User  # ← ИСПРАВЛЕНО: было .modelsAnn


class CustomAuthBackend(BaseBackend):
    def authenticate(self, request, login=None, password=None, **kwargs):
        # Совместимость: Django admin вызывает authenticate(username=...),
        # а наш LoginView вызывает authenticate(login=...)
        if login is None:
            login = kwargs.get('username')
        if login is None or password is None:
            return None

        try:
            user = User.objects.get(login=login, is_active=True)
            if user.check_password(password):  # ← ИСПРАВЛЕНО: было == password
                return user
        except User.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id, is_active=True)
        except User.DoesNotExist:
            return None


class CustomTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Token '):
            return None

        token_key = auth_header.split(' ')[1]
        try:
            user = User.objects.get(token=token_key, role__isnull=False, is_active=True)
            return (user, None)
        except User.DoesNotExist:
            raise AuthenticationFailed('Неверный или просроченный токен')

    def authenticate_header(self, request):
        return 'Token'

def generate_token():
    return secrets.token_hex(32)