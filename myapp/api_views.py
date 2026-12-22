from drf_spectacular.utils import extend_schema
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Post, Tag
from .serializers import (
    PostSerializer,
    PostSerializerV2,
    TagSerializer,
    MeSerializer,
)
from .permissions import IsAuthorOrReadOnly


# Step 4a: The post viewset
class PostViewSet(viewsets.ModelViewSet):
    """list, create, retrieve, update, partial_update, destroy"""

    serializer_class = PostSerializer

    permission_classes = [
        permissions.IsAuthenticatedOrReadOnly,  # writing needs login
        IsAuthorOrReadOnly,                      # changing needs author
    ]

    def get_serializer_class(self):
        if self.request.version == "v2":
            return PostSerializerV2
        return PostSerializer

    def get_queryset(self):
        posts = Post.objects.select_related("author").order_by(
            "created_at",
            "pk",
        )
        posts = posts.prefetch_related("tags")

        author = self.request.query_params.get("author")

        if author:  # e.g. /api/v1/posts/?author=aline
            posts = posts.filter(author__username=author)

        return posts

    def perform_create(self, serializer):
        # The author is whoever owns the token
        serializer.save(author=self.request.user)


# Step 4b: The tag viewset
class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [permissions.AllowAny()]  # anyone may read tags

        return [permissions.IsAdminUser()]  # only staff manage them


# Step 4c: A function-based view: /me/
@extend_schema(responses=MeSerializer)
@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def me(request, version):
    """The logged-in user's own account and profile."""

    serializer = MeSerializer(request.user)

    return Response(serializer.data)
