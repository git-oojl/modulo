from rest_framework.routers import DefaultRouter, SimpleRouter

from .views import AccessRequestViewSet, UserViewSet

router = DefaultRouter()
router.register("", UserViewSet, basename="user")
access_request_router = SimpleRouter()
access_request_router.register("access-requests", AccessRequestViewSet, basename="access-request")
urlpatterns = access_request_router.urls + router.urls

