from drf_spectacular.extensions import OpenApiAuthenticationExtension


class CustomTokenAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "scheduling.authentication.CustomTokenAuthentication"
    name = "TokenAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "Введите 'Token <ваш_токен>'",
        }
