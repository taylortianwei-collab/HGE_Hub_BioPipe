from django.contrib import admin
from django.urls import path, include

from accounts.urls import urlpatterns as auth_urlpatterns
from accounts.urls import user_admin_urlpatterns
from projects.views import DeliveryStatusView
from utilities.urls import lims_urlpatterns

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('monitor.urls')),
    path('api/v1/auth/', include((auth_urlpatterns, 'accounts'))),
    path('api/v1/', include('pipelines.urls')),
    path('api/v1/', include('licensing.urls')),
    path('api/v1/', include('analysis.urls')),
    path('api/v1/projects/', include('projects.urls')),
    path('api/v1/', include('utilities.urls')),
    path('api/v1/users/', include((user_admin_urlpatterns, 'user_admin'))),
    path('api/v1/deliveries/<int:delivery_id>/status/', DeliveryStatusView.as_view(), name='delivery-status-plan'),
    path('api/v1/lims/', include((lims_urlpatterns, 'lims'))),
]
