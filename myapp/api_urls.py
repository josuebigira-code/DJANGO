from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from . import api_views


router = DefaultRouter()

router.register("posts", api_views.PostViewSet, basename="post")
router.register("tags", api_views.TagViewSet, basename="tag")


urlpatterns = [
    path("", include(router.urls)),

    path("me/", api_views.me, name="me"),

    path("token/", TokenObtainPairView.as_view(), name="token"),

    path(
        "token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),
]
