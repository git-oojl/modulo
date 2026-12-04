from django.urls import path

from .views import create_access_request, csrf, me, own_profile, session_login, session_logout

urlpatterns = [
    path("csrf/", csrf, name="csrf"),
    path("login/", session_login, name="session-login"),
    path("logout/", session_logout, name="session-logout"),
    path("me/", me, name="current-user"),
    path("profile/", own_profile, name="own-profile"),
    path("access-requests/", create_access_request, name="access-request"),
]
