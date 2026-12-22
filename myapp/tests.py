from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Post, Profile, Tag


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SecureApiTests(APITestCase):
    api = "/api/v1/"

    def setUp(self):
        cache.clear()
        self.aline = User.objects.create_user(
            username="aline",
            email="aline@example.com",
            password="pass12345",
        )
        self.bosco = User.objects.create_user(
            username="bosco",
            email="bosco@example.com",
            password="pass12345",
        )
        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            password="pass12345",
            is_staff=True,
        )
        self.django_tag = Tag.objects.create(name="django")
        Tag.objects.create(name="python")
        self.post = Post.objects.create(
            author=self.aline,
            title="My First Post",
            content="Hello!",
        )

    def login(self, username):
        response = self.client.post(
            f"{self.api}token/",
            {"username": username, "password": "pass12345"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}"
        )
        return response.data

    def test_posts_are_public_and_paginated(self):
        for index in range(10):
            Post.objects.create(
                author=self.aline,
                title=f"Post {index}",
                content="Content",
            )
        response = self.client.get(f"{self.api}posts/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 11)
        self.assertEqual(len(response.data["results"]), 10)

    def test_post_detail_is_public(self):
        response = self.client.get(f"{self.api}posts/{self.post.pk}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], self.post.title)

    def test_post_creation_requires_authentication(self):
        response = self.client.post(
            f"{self.api}posts/",
            {"title": "New post", "content": "Content"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_post_author_comes_from_token_not_request_body(self):
        self.login("bosco")
        response = self.client.post(
            f"{self.api}posts/",
            {
                "title": "Who wrote me?",
                "content": "Content",
                "author": "aline",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["author"], "bosco")

    def test_author_can_update_post(self):
        self.login("aline")
        response = self.client.patch(
            f"{self.api}posts/{self.post.pk}/",
            {"title": "Updated title"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Updated title")

    def test_author_can_delete_post(self):
        self.login("aline")
        response = self.client.delete(f"{self.api}posts/{self.post.pk}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_other_user_cannot_edit_post(self):
        self.login("bosco")
        response = self.client.patch(
            f"{self.api}posts/{self.post.pk}/",
            {"title": "Changed by another user"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_other_user_cannot_delete_post(self):
        self.login("bosco")
        response = self.client.delete(f"{self.api}posts/{self.post.pk}/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_short_title_is_rejected(self):
        self.login("bosco")
        response = self.client.post(
            f"{self.api}posts/",
            {"title": "Hi", "content": "Content"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("title", response.data)

    def test_unknown_tag_is_rejected(self):
        self.login("bosco")
        response = self.client.post(
            f"{self.api}posts/",
            {"title": "Valid title", "content": "Content", "tags": ["nope"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("tags", response.data)

    def test_tags_are_public(self):
        response = self.client.get(f"{self.api}tags/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"][0]["name"], "django")

    def test_only_staff_can_manage_tags(self):
        tag_url = f"{self.api}tags/"
        self.login("bosco")
        denied = self.client.post(tag_url, {"name": "new"}, format="json")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.login("admin")
        allowed = self.client.post(tag_url, {"name": "new"}, format="json")
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)

    def test_me_requires_authentication(self):
        response = self.client.get(f"{self.api}me/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.value")
        response = self.client.get(f"{self.api}me/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_the_authenticated_users_profile(self):
        Profile.objects.create(
            user=self.aline,
            bio="Hello",
            location="Kigali",
        )
        self.login("aline")
        response = self.client.get(f"{self.api}me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "aline@example.com")
        self.assertEqual(response.data["profile"]["location"], "Kigali")

    def test_token_endpoint_returns_access_and_refresh_tokens(self):
        response = self.client.post(
            f"{self.api}token/",
            {"username": "aline", "password": "pass12345"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_refresh_token_returns_a_new_access_token(self):
        tokens = self.login("aline")
        response = self.client.post(
            f"{self.api}token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_v1_and_v2_keep_their_author_response_shapes(self):
        v1 = self.client.get(f"/api/v1/posts/{self.post.pk}/")
        v2 = self.client.get(f"/api/v2/posts/{self.post.pk}/")

        self.assertEqual(v1.status_code, status.HTTP_200_OK)
        self.assertEqual(v2.status_code, status.HTTP_200_OK)
        self.assertEqual(v1.data["author"], "aline")
        self.assertEqual(
            v2.data["author"],
            {"id": self.aline.pk, "username": "aline"},
        )
        self.assertEqual(v1.data["title"], v2.data["title"])

    def test_v2_post_creation_keeps_authentication_and_ownership_rules(self):
        post_url = "/api/v2/posts/"
        data = {"title": "Version two", "content": "Content"}
        anonymous = self.client.post(post_url, data, format="json")
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

        self.login("bosco")
        created = self.client.post(post_url, data, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            created.data["author"],
            {"id": self.bosco.pk, "username": "bosco"},
        )

    def test_unknown_version_returns_not_found(self):
        response = self.client.get(f"/api/v3/posts/{self.post.pk}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_post_returns_not_found(self):
        response = self.client.get("/api/v1/posts/9999/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_openapi_schema_is_available(self):
        response = self.client.get("/api/schema/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("/api/v1/posts/", response.data["paths"])

    def test_anonymous_requests_are_throttled(self):
        for _ in range(60):
            response = self.client.get(f"{self.api}posts/")
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.get(f"{self.api}posts/")
        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )
