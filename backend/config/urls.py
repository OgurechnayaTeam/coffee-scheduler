from django.http import JsonResponse
from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="swagger-ui", permanent=False)),
    path("health/", lambda request: JsonResponse({"status": "ok"})),
    # Админка Django
    path('admin/', admin.site.urls),

    # Все API-маршруты приложения scheduling (они начинаются с /api/...)
    path('api/', include('scheduling.urls')),

    # Маршруты для Swagger (документация API)
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
