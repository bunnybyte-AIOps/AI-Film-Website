import os
import json
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.parse
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import _configured_key, settings
from app.core.database import _PostgresCursor, get_db, initialize_database
from app.core.security import hash_password
from app.api import social_routes
from app.main import app
from app.services.gemini_service import GeminiAPIError, gemini_orchestrator
from app.services.groq_service import groq_orchestrator
from app.services.grok_service import grok_orchestrator
from app.services.otp_delivery import OTPDeliveryError


class PostgresDatabaseAdapterTests(unittest.TestCase):
    def test_user_credits_insert_does_not_return_nonexistent_id_column(self) -> None:
        cursor = MagicMock()
        cursor.rowcount = 1
        adapter = _PostgresCursor(cursor)

        adapter.execute(
            "INSERT OR IGNORE INTO user_credits (user_id) VALUES (?)",
            (1,),
        )

        query = cursor.execute.call_args.args[0]
        self.assertIn("ON CONFLICT DO NOTHING", query)
        self.assertNotIn("RETURNING id", query)
        self.assertIsNone(adapter.lastrowid)
        cursor.fetchone.assert_not_called()

    def test_regular_insert_still_captures_generated_id(self) -> None:
        cursor = MagicMock()
        cursor.rowcount = 1
        cursor.fetchone.return_value = {"id": 42}
        adapter = _PostgresCursor(cursor)

        adapter.execute("INSERT INTO projects (title) VALUES (?)", ("Test",))

        query = cursor.execute.call_args.args[0]
        self.assertIn("RETURNING id", query)
        self.assertEqual(adapter.lastrowid, 42)


class SocialProviderAdapterTests(unittest.TestCase):
    def test_tiktok_success_error_code_is_not_treated_as_failure(self) -> None:
        self.assertFalse(social_routes._has_api_error({"code": "ok"}))

    def test_tiktok_video_pagination_uses_cursor_and_window(self) -> None:
        now = int(social_routes.time.time())
        with patch.object(
            social_routes,
            "_json_request",
            side_effect=[
                {"error": {"code": "ok"}, "data": {"videos": [], "has_more": True, "cursor": 42}},
                {
                    "error": {"code": "ok"},
                    "data": {
                        "videos": [
                            {
                                "id": "recent-video",
                                "create_time": now,
                                "view_count": 12,
                            },
                            {
                                "id": "old-video",
                                "create_time": now - 60 * 24 * 60 * 60,
                            },
                        ],
                        "has_more": False,
                        "cursor": 42,
                    },
                },
            ],
        ) as request:
            rows = social_routes._tiktok_rows("test-token", 30)

        self.assertEqual([row["external_content_id"] for row in rows], ["recent-video"])
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args_list[1].kwargs["json_data"]["cursor"], 42)

    def test_meta_pagination_removes_access_tokens_from_urls(self) -> None:
        next_page = "https://graph.facebook.com/v24.0/page/posts?after=next&access_token=leaked"
        with patch.object(
            social_routes,
            "_json_request",
            side_effect=[
                {"data": [{"id": "post-1"}], "paging": {"next": next_page}},
                {"data": [{"id": "post-2"}]},
            ],
        ) as request:
            rows = social_routes._meta_pages(
                "https://graph.facebook.com/v24.0/page/posts?access_token=initial",
                "test-token",
            )

        self.assertEqual([row["id"] for row in rows], ["post-1", "post-2"])
        for call in request.call_args_list:
            self.assertNotIn("access_token", call.args[0])
            self.assertEqual(call.kwargs["token"], "test-token")

    def test_meta_pagination_rejects_non_graph_hosts(self) -> None:
        with self.assertRaises(HTTPException) as caught:
            social_routes._meta_pages("https://example.test/collect", "test-token")

        self.assertEqual(caught.exception.status_code, 502)

    def test_tiktok_publish_uploads_explicit_privacy_and_ai_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "render.mp4"
            video.write_bytes(b"test-video")
            with (
                patch.object(
                    social_routes,
                    "_json_request",
                    side_effect=[
                        {"data": {"privacy_level_options": ["SELF_ONLY"]}},
                        {
                            "data": {
                                "publish_id": "publish-1",
                                "upload_url": "https://open-upload.tiktokapis.com/upload/1",
                            }
                        },
                        {"data": {"status": "PROCESSING_UPLOAD"}},
                    ],
                ) as request,
                patch.object(social_routes, "_binary_json_request") as upload,
            ):
                result = social_routes._publish_tiktok(
                    "test-token",
                    video,
                    "Test caption",
                    "SELF_ONLY",
                    True,
                )

        self.assertEqual(
            result, {"status": "processing", "external_post_id": "publish-1"}
        )
        self.assertEqual(request.call_args_list[1].kwargs["json_data"]["post_info"]["privacy_level"], "SELF_ONLY")
        self.assertTrue(request.call_args_list[1].kwargs["json_data"]["post_info"]["is_aigc"])
        upload.assert_called_once()

    def test_tiktok_publish_rejects_unavailable_privacy_option(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "render.mp4"
            video.write_bytes(b"test-video")
            with patch.object(
                social_routes,
                "_json_request",
                return_value={"data": {"privacy_level_options": ["SELF_ONLY"]}},
            ) as request:
                with self.assertRaises(HTTPException) as caught:
                    social_routes._publish_tiktok(
                        "test-token", video, "caption", "PUBLIC_TO_EVERYONE", True
                    )

        self.assertEqual(caught.exception.status_code, 422)
        request.assert_called_once()

    def test_youtube_publish_uses_resumable_upload_and_privacy_status(self) -> None:
        initiation_response = MagicMock()
        initiation_response.__enter__.return_value.headers.get.return_value = (
            "https://www.googleapis.com/upload/youtube/v3/videos/session"
        )
        upload_response = MagicMock()
        upload_response.__enter__.return_value.read.return_value = json.dumps(
            {"id": "youtube-video-1"}
        ).encode()
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "render.mp4"
            video.write_bytes(b"test-video")
            with patch(
                "app.api.social_routes.urllib.request.urlopen",
                side_effect=[initiation_response, upload_response],
            ) as urlopen:
                result = social_routes._publish_youtube(
                    "test-token", video, "Title", "Description", "private", True
                )

        self.assertEqual(
            result, {"status": "published", "external_post_id": "youtube-video-1"}
        )
        metadata = json.loads(urlopen.call_args_list[0].args[0].data)
        self.assertEqual(metadata["status"]["privacyStatus"], "private")
        self.assertTrue(metadata["status"]["containsSyntheticMedia"])

    def test_facebook_publish_uploads_file_handle_to_page(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "render.mp4"
            video.write_bytes(b"test-video")
            with (
                patch.object(
                    social_routes,
                    "_json_request",
                    side_effect=[{"id": "upload:123"}, {"id": "facebook-video-1"}],
                ) as request,
                patch.object(
                    social_routes, "_binary_json_request", return_value={"h": "file-handle"}
                ) as upload,
                patch.object(social_routes.settings, "META_APP_ID", "test-app"),
            ):
                result = social_routes._publish_facebook(
                    "test-token", "page-1", video, "Title", "Description"
                )

        self.assertEqual(
            result, {"status": "published", "external_post_id": "facebook-video-1"}
        )
        upload.assert_called_once()
        self.assertEqual(
            request.call_args_list[1].kwargs["data"]["fbuploader_video_file_chunk"],
            "file-handle",
        )

    def test_instagram_publish_creates_uploads_and_publishes_reel(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "render.mp4"
            video.write_bytes(b"test-video")
            with (
                patch.object(
                    social_routes,
                    "_json_request",
                    side_effect=[
                        {"id": "container-1"},
                        {"status_code": "FINISHED"},
                        {"id": "instagram-media-1"},
                    ],
                ) as request,
                patch.object(
                    social_routes, "_binary_json_request", return_value={"success": True}
                ) as upload,
            ):
                result = social_routes._publish_instagram(
                    "test-token", "instagram-1", video, "Caption", True
                )

        self.assertEqual(
            result, {"status": "published", "external_post_id": "instagram-media-1"}
        )
        self.assertEqual(request.call_args_list[0].kwargs["data"]["media_type"], "REELS")
        self.assertEqual(request.call_args_list[0].kwargs["data"]["is_ai_generated"], "true")
        upload.assert_called_once()


class GeminiServiceErrorTests(unittest.TestCase):
    def test_primary_timeout_is_converted_to_safe_provider_error(self) -> None:
        orchestrator = type(gemini_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "primary-model"

        with patch(
            "app.services.gemini_service.urllib.request.urlopen",
            side_effect=TimeoutError(),
        ):
            with self.assertRaisesRegex(
                GeminiAPIError, "không phản hồi trong 45 giây"
            ) as caught:
                orchestrator._request_model("primary-model", {})

        self.assertNotIn("private-test-key", str(caught.exception))

    def test_primary_timeout_can_use_fallback(self) -> None:
        fallback_response = {
            "candidates": [
                {"content": {"parts": [{"text": '{"concepts": []}'}]}}
            ]
        }
        orchestrator = type(gemini_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "primary-model"
        orchestrator.fallback_model = "fallback-model"

        with patch.object(
            orchestrator,
            "_request_model",
            side_effect=[
                GeminiAPIError(503, "primary timed out"),
                fallback_response,
            ],
        ) as request_model:
            result = orchestrator._call_gemini("", "test prompt")

        self.assertEqual(result, '{"concepts": []}')
        self.assertEqual(request_model.call_count, 2)

    def test_model_not_found_includes_provider_detail_without_key(self) -> None:
        response = Mock()
        response.read.return_value = (
            b'{"error":{"message":"Model not found for API version v1beta."}}'
        )
        error = urllib.error.HTTPError(
            url="https://generativelanguage.googleapis.com/",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=response,
        )
        orchestrator = type(gemini_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "missing-model"

        with patch("app.services.gemini_service.urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "Model 'missing-model'") as caught:
                orchestrator._call_gemini("", "test")

        self.assertIn("Model not found for API version v1beta.", str(caught.exception))
        self.assertNotIn("private-test-key", str(caught.exception))

    def test_overloaded_primary_model_uses_fallback_model(self) -> None:
        primary_error = GeminiAPIError(
            503, "Gemini API trả về HTTP 503. Chi tiết từ Google: overloaded"
        )
        fallback_response = {
            "candidates": [
                {"content": {"parts": [{"text": '{"concepts": []}'}]}}
            ]
        }
        orchestrator = type(gemini_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "primary-model"
        orchestrator.fallback_model = "fallback-model"

        with patch.object(
            orchestrator,
            "_request_model",
            side_effect=[primary_error, fallback_response],
        ) as request_model:
            result = orchestrator._call_gemini("", "test prompt")

        self.assertEqual(result, '{"concepts": []}')
        self.assertEqual(
            [call.args[0] for call in request_model.call_args_list],
            ["primary-model", "fallback-model"],
        )

    def test_non_transient_model_error_does_not_use_fallback(self) -> None:
        orchestrator = type(gemini_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "primary-model"
        orchestrator.fallback_model = "fallback-model"

        with patch.object(
            orchestrator,
            "_request_model",
            side_effect=GeminiAPIError(404, "model unavailable"),
        ) as request_model:
            with self.assertRaisesRegex(GeminiAPIError, "model unavailable"):
                orchestrator._call_gemini("", "test prompt")

        request_model.assert_called_once()


class GeminiConfigurationTests(unittest.TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY": "your_gemini_api_key_here"})
    @patch("app.core.config.dotenv_values", return_value={"GEMINI_API_KEY": "file-key"})
    def test_placeholder_environment_key_falls_back_to_env_file(self, dotenv_mock) -> None:
        self.assertEqual(_configured_key("GEMINI_API_KEY"), "file-key")
        dotenv_mock.assert_called_once()

    @patch.dict(os.environ, {"GEMINI_API_KEY": "environment-key"})
    @patch("app.core.config.dotenv_values", return_value={"GEMINI_API_KEY": "file-key"})
    def test_configured_environment_key_takes_precedence(self, dotenv_mock) -> None:
        self.assertEqual(_configured_key("GEMINI_API_KEY"), "environment-key")
        dotenv_mock.assert_not_called()

    @patch.dict(os.environ, {"GROK_XAI_API_KEY": "xai-test-key"}, clear=True)
    @patch("app.core.config.dotenv_values", return_value={})
    def test_xai_key_alias_is_supported(self, dotenv_mock) -> None:
        self.assertEqual(_configured_key("XAI_API_KEY"), "xai-test-key")
        dotenv_mock.assert_not_called()

    @patch.dict(os.environ, {}, clear=True)
    @patch(
        "app.core.config.dotenv_values",
        return_value={"GROK_XAI_API_KEY": "xai-file-test-key"},
    )
    def test_xai_key_alias_is_loaded_from_env_file(self, dotenv_mock) -> None:
        self.assertEqual(_configured_key("XAI_API_KEY"), "xai-file-test-key")
        dotenv_mock.assert_called_once()


class GrokServiceTests(unittest.TestCase):
    def test_invalid_xai_key_error_is_returned_without_exposing_key(self) -> None:
        response = Mock()
        response.read.return_value = json.dumps(
            {
                "code": "unauthorized",
                "error": "Incorrect API key provided.",
            }
        ).encode("utf-8")
        error = urllib.error.HTTPError(
            url="https://api.x.ai/v1/chat/completions",
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=response,
        )
        orchestrator = type(grok_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "grok-test"

        with patch(
            "app.services.openai_compatible_service.urllib.request.urlopen",
            side_effect=error,
        ):
            with self.assertRaisesRegex(
                GeminiAPIError, "Incorrect API key provided."
            ) as caught:
                orchestrator._call_gemini("", "test")

        self.assertNotIn("private-test-key", str(caught.exception))

    def test_grok_uses_xai_chat_completions_and_reads_json_content(self) -> None:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "choices": [
                    {"message": {"content": '{"concepts": []}'}}
                ]
            }
        ).encode("utf-8")
        orchestrator = type(grok_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "grok-test"

        with patch(
            "app.services.openai_compatible_service.urllib.request.urlopen",
            return_value=response,
        ) as urlopen:
            result = orchestrator._call_gemini("system", "prompt")

        self.assertEqual(result, '{"concepts": []}')
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.x.ai/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer private-test-key")
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "grok-test")
        self.assertEqual(payload["response_format"], {"type": "json_object"})


class GroqConfigurationTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_API_KEY": "groq-test-key"}, clear=True)
    @patch("app.core.config.dotenv_values", return_value={})
    def test_groq_api_key_is_loaded_from_environment(self, dotenv_mock) -> None:
        self.assertEqual(_configured_key("GROQ_API_KEY"), "groq-test-key")
        dotenv_mock.assert_not_called()


class GroqServiceTests(unittest.TestCase):
    def test_groq_uses_openai_compatible_chat_completions(self) -> None:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": '{"concepts": []}'}}]}
        ).encode("utf-8")
        orchestrator = type(groq_orchestrator)()
        orchestrator.api_key = "private-test-key"
        orchestrator.model = "groq-test-model"

        with patch(
            "app.services.openai_compatible_service.urllib.request.urlopen",
            return_value=response,
        ) as urlopen:
            result = orchestrator._call_gemini("system", "prompt")

        self.assertEqual(result, '{"concepts": []}')
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.groq.com/openai/v1/chat/completions",
        )
        self.assertEqual(
            request.get_header("Authorization"), "Bearer private-test-key"
        )
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "groq-test-model")
        self.assertEqual(payload["response_format"], {"type": "json_object"})


class ApiWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = settings.DATABASE_PATH
        self.original_gemini_key = settings.GEMINI_API_KEY
        self.original_groq_key = settings.GROQ_API_KEY
        self.original_xai_key = settings.XAI_API_KEY
        self.original_stability_key = settings.STABILITY_API_KEY
        self.original_google_client_id = settings.GOOGLE_CLIENT_ID
        self.original_youtube_client_id = settings.SOCIAL_YOUTUBE_CLIENT_ID
        self.original_youtube_client_secret = settings.SOCIAL_YOUTUBE_CLIENT_SECRET
        self.original_tiktok_client_key = settings.TIKTOK_CLIENT_KEY
        self.original_tiktok_client_secret = settings.TIKTOK_CLIENT_SECRET
        self.original_meta_app_id = settings.META_APP_ID
        self.original_meta_app_secret = settings.META_APP_SECRET
        self.original_sepay_webhook_api_key = settings.SEPAY_WEBHOOK_API_KEY
        self.original_sepay_bank_account = settings.SEPAY_BANK_ACCOUNT
        settings.DATABASE_PATH = Path(self.temp_dir.name) / "cinai-test.sqlite"
        settings.GEMINI_API_KEY = "unit-test-key"
        settings.GROQ_API_KEY = None
        settings.XAI_API_KEY = None
        settings.STABILITY_API_KEY = None
        settings.GOOGLE_CLIENT_ID = None
        settings.SOCIAL_YOUTUBE_CLIENT_ID = None
        settings.SOCIAL_YOUTUBE_CLIENT_SECRET = None
        settings.TIKTOK_CLIENT_KEY = None
        settings.TIKTOK_CLIENT_SECRET = None
        settings.META_APP_ID = None
        settings.META_APP_SECRET = None
        settings.SEPAY_WEBHOOK_API_KEY = "test-sepay-webhook-key"
        settings.SEPAY_BANK_ACCOUNT = "0123456789"
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()
        registration = self._register_account(
            "creator@example.test", "email", "Test Creator", "valid-test-password"
        )
        self.assertEqual(registration.status_code, 201, registration.text)
        self.headers = {
            "Authorization": f"Bearer {registration.json()['access_token']}"
        }
        project = self.client.post(
            "/api/projects/", json={"title": "Test project"}, headers=self.headers
        )
        self.assertEqual(project.status_code, 201, project.text)
        self.project_id = project.json()["id"]

    def _register_account(
        self, contact: str, channel: str, full_name: str, password: str
    ):
        with patch("app.api.auth_routes.send_otp") as send_otp:
            requested = self.client.post(
                "/api/auth/otp/request",
                json={"channel": channel, "contact": contact, "purpose": "register"},
            )
            if requested.status_code != 200:
                return requested
            code = send_otp.call_args.args[2]
        return self.client.post(
            "/api/auth/register/verify",
            json={
                "channel": channel,
                "contact": contact,
                "otp": code,
                "password": password,
                "full_name": full_name,
            },
        )

    def test_existing_users_survive_auth_schema_migration(self) -> None:
        active_database_path = settings.DATABASE_PATH
        legacy_path = Path(self.temp_dir.name) / "legacy.sqlite"
        settings.DATABASE_PATH = legacy_path
        try:
            connection = sqlite3.connect(legacy_path)
            connection.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    full_name TEXT,
                    role TEXT NOT NULL DEFAULT 'creator',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            stored_hash = hash_password("legacy-test-password")
            connection.execute(
                "INSERT INTO users (email, hashed_password, full_name) VALUES (?, ?, ?)",
                ("legacy@example.test", stored_hash, "Legacy User"),
            )
            connection.commit()
            connection.close()

            initialize_database()
            with get_db() as upgraded:
                legacy = upgraded.execute(
                    "SELECT * FROM users WHERE email = ?", ("legacy@example.test",)
                ).fetchone()
            self.assertEqual(legacy["hashed_password"], stored_hash)
            self.assertEqual(legacy["email_verified"], 1)
            self.assertEqual(legacy["phone_verified"], 0)
        finally:
            settings.DATABASE_PATH = active_database_path

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)
        settings.DATABASE_PATH = self.original_database_path
        settings.GEMINI_API_KEY = self.original_gemini_key
        settings.GROQ_API_KEY = self.original_groq_key
        settings.XAI_API_KEY = self.original_xai_key
        settings.STABILITY_API_KEY = self.original_stability_key
        settings.GOOGLE_CLIENT_ID = self.original_google_client_id
        settings.SOCIAL_YOUTUBE_CLIENT_ID = self.original_youtube_client_id
        settings.SOCIAL_YOUTUBE_CLIENT_SECRET = self.original_youtube_client_secret
        settings.TIKTOK_CLIENT_KEY = self.original_tiktok_client_key
        settings.TIKTOK_CLIENT_SECRET = self.original_tiktok_client_secret
        settings.META_APP_ID = self.original_meta_app_id
        settings.META_APP_SECRET = self.original_meta_app_secret
        settings.SEPAY_WEBHOOK_API_KEY = self.original_sepay_webhook_api_key
        settings.SEPAY_BANK_ACCOUNT = self.original_sepay_bank_account
        self.temp_dir.cleanup()

    def test_landing_and_studio_are_served_from_their_source_files(self) -> None:
        landing = self.client.get("/")
        studio = self.client.get("/studio?tab=analytics")
        studio_html = self.client.get("/studio.html")

        self.assertEqual(landing.status_code, 200)
        self.assertEqual(studio.status_code, 200)
        self.assertEqual(studio_html.status_code, 200)
        self.assertEqual(studio.text, studio_html.text)
        self.assertNotEqual(landing.text, studio.text)
        self.assertIn('id="cinai-landing-page"', landing.text)
        self.assertNotIn('id="cinai-studio-frame"', landing.text)
        self.assertIn("window.location.replace(studioUrl.href)", landing.text)
        self.assertIn('href="/login.html?next=/studio"', landing.text)
        self.assertNotIn('href="/#studio"', landing.text)
        self.assertNotIn("Dùng thử CINAI", landing.text)
        login = self.client.get("/login")
        self.assertEqual(login.status_code, 200)
        self.assertNotIn('id="guest-studio-link"', login.text)
        self.assertIn("previewCharacterVoice", studio.text)
        self.assertIn("Tải media lên", studio.text)
        self.assertIn("Đăng video", studio.text)

        legal = self.client.get("/legal")
        self.assertEqual(legal.status_code, 200, legal.text)
        self.assertIn("BẢN NHÁP", legal.text)
        self.assertIn("Cá nhân phát triển dự án", legal.text)
        self.assertIn("thanhthaozzz28@gmail.com", legal.text)

    def test_studio_routes_redirect_unauthenticated_users_to_login(self) -> None:
        self.client.cookies.clear()

        for path in ("/studio", "/studio.html"):
            with self.subTest(path=path):
                response = self.client.get(path, follow_redirects=False)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers["location"], "/login?next=/studio")

    def test_scene_can_be_created_for_selected_episode_and_updated(self) -> None:
        created = self.client.post(
            f"/api/projects/{self.project_id}/scenes",
            json={
                "scene_number": 1,
                "title": "Cảnh ban đầu",
                "episode_number": 2,
            },
            headers=self.headers,
        )
        self.assertEqual(created.status_code, 201, created.text)
        scene_id = created.json()["id"]
        self.assertEqual(created.json()["episode_number"], 2)

        updated = self.client.put(
            f"/api/projects/{self.project_id}/scenes/{scene_id}",
            json={"title": "Cảnh đã sửa", "dialogue": "Lời thoại mới"},
            headers=self.headers,
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["title"], "Cảnh đã sửa")
        self.assertEqual(updated.json()["dialogue"], "Lời thoại mới")
        self.assertEqual(updated.json()["episode_number"], 2)

        scenes = self.client.get(
            f"/api/projects/{self.project_id}/scenes?episode_number=2",
            headers=self.headers,
        )
        self.assertEqual(scenes.status_code, 200, scenes.text)
        self.assertEqual([scene["title"] for scene in scenes.json()], ["Cảnh đã sửa"])

        empty_update = self.client.put(
            f"/api/projects/{self.project_id}/scenes/{scene_id}",
            json={},
            headers=self.headers,
        )
        self.assertEqual(empty_update.status_code, 400, empty_update.text)

    def test_local_frontend_origin_can_call_api_with_credentials(self) -> None:
        response = self.client.options(
            "/api/auth/login",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "http://127.0.0.1:5173",
        )
        self.assertEqual(response.headers["access-control-allow-credentials"], "true")

    def _create_story_and_script(self) -> None:
        concepts = {
            "concepts": [
                {"title": "Test concept", "logline": "A test story."}
            ]
        }
        with patch.object(gemini_orchestrator, "generate_concepts", return_value=concepts):
            response = self.client.post(
                "/api/ai/ideas/generate",
                json={
                    "project_id": self.project_id,
                    "raw_idea": "A story about a lost signal",
                    "genre": "Sci-Fi",
                },
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 200, response.text)

        bible = {
            "logline": "A test story.",
            "world_bible": {
                "world_name": "Test World",
                "era_setting": "Near future",
                "rules_and_lore": ["Rule one"],
            },
            "character_bible": [
                {
                    "name": "Ari",
                    "role": "Protagonist",
                    "visual_prompt": "A pilot",
                    "voice_id": "vi-VN-HoaiMyNeural",
                }
            ],
        }
        with patch.object(
            gemini_orchestrator, "generate_story_bible", return_value=bible
        ):
            response = self.client.post(
                "/api/ai/story-bible/generate",
                json={
                    "project_id": self.project_id,
                    "selected_concept": concepts["concepts"][0],
                    "creator_answers": {},
                },
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 200, response.text)

        script = {
            "fountain_script": "INT. STUDIO - NIGHT",
            "scenes": [
                {
                    "scene_number": 1,
                    "scene_title": "The signal",
                    "visual_prompt_en": "A quiet studio",
                    "dialogue_vi": "Có ai nghe thấy tôi không?",
                    "estimated_duration": 8,
                }
            ],
        }
        with patch.object(
            gemini_orchestrator, "generate_script_and_scenes", return_value=script
        ):
            response = self.client.post(
                "/api/ai/scripts/generate",
                json={
                    "project_id": self.project_id,
                    "story_bible": bible,
                    "episode_number": 1,
                },
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_authentication_and_project_isolation(self) -> None:
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/api/projects/").status_code, 401)
        self.assertEqual(
            self.client.get("/api/auth/me", headers=self.headers).status_code, 200
        )
        other = self._register_account(
            "other@example.test",
            "email",
            "Other Creator",
            "another-test-password",
        )
        other_headers = {
            "Authorization": f"Bearer {other.json()['access_token']}"
        }
        self.assertEqual(self.client.get("/api/projects/", headers=other_headers).json(), [])
        self.assertEqual(
            self.client.get(
                f"/api/projects/{self.project_id}/analytics", headers=other_headers
            ).status_code,
            404,
        )

    def test_registration_login_and_password_reset_with_email_otp(self) -> None:
        self.client.cookies.clear()
        self.assertEqual(
            self.client.post(
                "/api/auth/register",
                json={
                    "email": "legacy@example.test",
                    "password": "another-test-password",
                    "full_name": "Legacy",
                },
            ).status_code,
            410,
        )
        wrong_code = self.client.post(
            "/api/auth/register/verify",
            json={
                "channel": "email",
                "contact": "new@example.test",
                "otp": "000000",
                "password": "new-test-password",
                "full_name": "New User",
            },
        )
        self.assertEqual(wrong_code.status_code, 400)

        with patch("app.api.auth_routes.send_otp") as send_otp:
            requested = self.client.post(
                "/api/auth/otp/request",
                json={
                    "channel": "email",
                    "contact": "new@example.test",
                    "purpose": "register",
                },
            )
            self.assertEqual(requested.status_code, 200, requested.text)
            code = send_otp.call_args.args[2]
        registered = self.client.post(
            "/api/auth/register/verify",
            json={
                "channel": "email",
                "contact": "new@example.test",
                "otp": code,
                "password": "new-test-password",
                "full_name": "New User",
            },
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        self.assertEqual(registered.json()["user"]["email"], "new@example.test")
        self.assertIsNone(registered.json()["user"]["phone"])

        self.client.cookies.clear()
        login = self.client.post(
            "/api/auth/login",
            json={"identifier": "new@example.test", "password": "new-test-password"},
        )
        self.assertEqual(login.status_code, 200, login.text)

        self.client.cookies.clear()
        with patch("app.api.auth_routes.send_otp") as send_otp:
            requested = self.client.post(
                "/api/auth/otp/request",
                json={
                    "channel": "email",
                    "contact": "new@example.test",
                    "purpose": "password_reset",
                },
            )
            self.assertEqual(requested.status_code, 200, requested.text)
            reset_code = send_otp.call_args.args[2]
        reset = self.client.post(
            "/api/auth/password/reset",
            json={
                "channel": "email",
                "contact": "new@example.test",
                "otp": reset_code,
                "new_password": "updated-test-password",
            },
        )
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"identifier": "new@example.test", "password": "new-test-password"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={
                    "identifier": "new@example.test",
                    "password": "updated-test-password",
                },
            ).status_code,
            200,
        )

    def test_phone_registration_and_login(self) -> None:
        self.client.cookies.clear()
        registered = self._register_account(
            "0901234567", "phone", "Phone User", "phone-test-password"
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        self.assertIsNone(registered.json()["user"]["email"])
        self.assertEqual(registered.json()["user"]["phone"], "+84901234567")

        self.client.cookies.clear()
        login = self.client.post(
            "/api/auth/login",
            json={"identifier": "0901234567", "password": "phone-test-password"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual(login.json()["user"]["phone"], "+84901234567")

    def test_google_sign_in_creates_verified_account_and_sets_session(self) -> None:
        self.assertEqual(
            self.client.get("/api/auth/google/config").json(),
            {"configured": False, "client_id": None},
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/google", json={"credential": "google-id-token"}
            ).status_code,
            503,
        )

        settings.GOOGLE_CLIENT_ID = "test-google-client.apps.googleusercontent.com"
        claims = {
            "sub": "google-subject-123",
            "email": "google-user@example.test",
            "email_verified": True,
            "name": "Google User",
        }
        with patch(
            "app.api.auth_routes.id_token.verify_oauth2_token",
            return_value=claims,
        ) as verify_token:
            response = self.client.post(
                "/api/auth/google", json={"credential": "signed-google-id-token"}
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["email"], claims["email"])
        self.assertIsNone(response.json()["user"]["phone"])
        verify_token.assert_called_once()
        self.assertEqual(verify_token.call_args.args[0], "signed-google-id-token")
        self.assertEqual(
            verify_token.call_args.args[2], settings.GOOGLE_CLIENT_ID
        )
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

        with patch(
            "app.api.auth_routes.id_token.verify_oauth2_token",
            return_value=claims,
        ):
            duplicate = self.client.post(
                "/api/auth/google", json={"credential": "another-google-id-token"}
            )
        self.assertEqual(duplicate.status_code, 200)
        with get_db() as connection:
            user_count = connection.execute(
                "SELECT COUNT(*) FROM users WHERE lower(email) = ?",
                (claims["email"],),
            ).fetchone()[0]
        self.assertEqual(user_count, 1)

    def test_google_sign_in_rejects_unverified_email_and_bad_token(self) -> None:
        settings.GOOGLE_CLIENT_ID = "test-google-client.apps.googleusercontent.com"
        with patch(
            "app.api.auth_routes.id_token.verify_oauth2_token",
            return_value={
                "sub": "unverified-subject",
                "email": "unverified@example.test",
                "email_verified": False,
            },
        ):
            unverified = self.client.post(
                "/api/auth/google", json={"credential": "unverified-token"}
            )
        self.assertEqual(unverified.status_code, 401)

        with patch(
            "app.api.auth_routes.id_token.verify_oauth2_token",
            side_effect=ValueError("invalid signature"),
        ):
            invalid = self.client.post(
                "/api/auth/google", json={"credential": "invalid-token"}
            )
        self.assertEqual(invalid.status_code, 401)

    def test_otp_attempt_and_send_limits(self) -> None:
        contact = "limited@example.test"
        for _ in range(3):
            with patch("app.api.auth_routes.send_otp"):
                response = self.client.post(
                    "/api/auth/otp/request",
                    json={
                        "channel": "email",
                        "contact": contact,
                        "purpose": "register",
                    },
                )
            self.assertEqual(response.status_code, 200)
        limited = self.client.post(
            "/api/auth/otp/request",
            json={
                "channel": "email",
                "contact": contact,
                "purpose": "register",
            },
        )
        self.assertEqual(limited.status_code, 429)

        with get_db() as connection:
            connection.execute(
                """
                UPDATE auth_otps SET expires_at = 0
                WHERE destination = ? AND purpose = 'register'
                """,
                (contact,),
            )
        expired = self.client.post(
            "/api/auth/register/verify",
            json={
                "channel": "email",
                "contact": contact,
                "otp": "123456",
                "password": "long-test-password",
                "full_name": "Limited User",
            },
        )
        self.assertEqual(expired.status_code, 400)

        with patch("app.api.auth_routes.send_otp") as send_otp:
            self.client.post(
                "/api/auth/otp/request",
                json={
                    "channel": "email",
                    "contact": "attempts@example.test",
                    "purpose": "register",
                },
            )
            valid_code = send_otp.call_args.args[2]
        for _ in range(5):
            rejected = self.client.post(
                "/api/auth/register/verify",
                json={
                    "channel": "email",
                    "contact": "attempts@example.test",
                    "otp": "000000" if valid_code != "000000" else "000001",
                    "password": "long-test-password",
                    "full_name": "Attempt User",
                },
            )
            self.assertEqual(rejected.status_code, 400)
        locked = self.client.post(
            "/api/auth/register/verify",
            json={
                "channel": "email",
                "contact": "attempts@example.test",
                "otp": valid_code,
                "password": "long-test-password",
                "full_name": "Attempt User",
            },
        )
        self.assertEqual(locked.status_code, 400)

        with patch(
            "app.api.auth_routes.send_otp",
            side_effect=OTPDeliveryError("SMTP chưa cấu hình."),
        ):
            delivery_failure = self.client.post(
                "/api/auth/otp/request",
                json={
                    "channel": "email",
                    "contact": "delivery@example.test",
                    "purpose": "register",
                },
            )
        self.assertEqual(delivery_failure.status_code, 503)
        self.assertIn("SMTP", delivery_failure.json()["detail"])

    def test_episode_management_and_continuity_context(self) -> None:
        first = self.client.post(
            f"/api/projects/{self.project_id}/episodes",
            json={"title": "Tập mở đầu", "synopsis": "Nhân vật tìm thấy tín hiệu."},
            headers=self.headers,
        )
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(first.json()["episode_number"], 1)
        second = self.client.post(
            f"/api/projects/{self.project_id}/episodes",
            json={"title": "Tập tiếp nối", "synopsis": "Tìm nguồn tín hiệu."},
            headers=self.headers,
        )
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(second.json()["episode_number"], 2)

        updated = self.client.put(
            f"/api/projects/{self.project_id}/episodes/2",
            json={"title": "Tập hai", "synopsis": "Tiếp tục điều tra."},
            headers=self.headers,
        )
        self.assertEqual(updated.status_code, 200)
        self._create_story_and_script()

        script = {
            "fountain_script": "INT. HARBOR - NIGHT",
            "scenes": [
                {
                    "scene_number": 1,
                    "scene_title": "Nguồn tín hiệu",
                    "visual_prompt_en": "Harbor at night",
                    "dialogue_vi": "Tín hiệu đến từ đây.",
                    "estimated_duration": 7,
                }
            ],
        }
        with patch.object(
            gemini_orchestrator,
            "generate_script_and_scenes",
            return_value=script,
        ) as generate:
            response = self.client.post(
                "/api/ai/scripts/generate",
                json={
                    "project_id": self.project_id,
                    "story_bible": {"logline": "A test story."},
                    "episode_number": 2,
                },
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 200, response.text)
        context = generate.call_args.args[0]["_cinai_continuity"]
        self.assertEqual(context["episode"]["title"], "Tập hai")
        self.assertEqual(context["character_memory"][0]["name"], "Ari")
        self.assertEqual(context["previous_episode_scenes"][0]["title"], "The signal")
        self.assertEqual(
            self.client.get(
                f"/api/projects/{self.project_id}/scenes?episode_number=2",
                headers=self.headers,
            ).json()[0]["title"],
            "Nguồn tín hiệu",
        )

    def test_story_panel_keeps_latest_nonempty_screenplay_visible(self) -> None:
        original_script = "INT. HARBOR - NIGHT\nA signal cuts through the rain."
        saved = self.client.put(
            f"/api/projects/{self.project_id}/story",
            json={"fountain_script": original_script, "episode_number": 1},
            headers=self.headers,
        )
        self.assertEqual(saved.status_code, 200, saved.text)

        with get_db() as connection:
            connection.execute(
                """
                INSERT INTO stories
                    (project_id, episode_number, fountain_script, data_json)
                VALUES (?, 1, '', ?)
                """,
                (self.project_id, json.dumps({"scenes": []})),
            )

        response = self.client.get(
            f"/api/projects/{self.project_id}/story?episode_number=1",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["fountain_script"], original_script)

    def test_character_and_world_crud_stays_project_scoped(self) -> None:
        created_character = self.client.post(
            f"/api/projects/{self.project_id}/characters",
            json={
                "name": "Ari",
                "role": "Nhân vật chính",
                "visual_prompt": "Cyberpunk portrait",
                "voice_profile": "vi-VN-HoaiMyNeural",
            },
            headers=self.headers,
        )
        self.assertEqual(created_character.status_code, 201, created_character.text)
        character_id = created_character.json()["id"]

        updated_character = self.client.put(
            f"/api/projects/{self.project_id}/characters/{character_id}",
            json={"name": "Ari Updated", "role": "Mentor"},
            headers=self.headers,
        )
        self.assertEqual(updated_character.status_code, 200, updated_character.text)
        self.assertEqual(updated_character.json()["name"], "Ari Updated")
        self.assertEqual(updated_character.json()["role"], "Mentor")

        missing_character = self.client.put(
            f"/api/projects/{self.project_id}/characters/999999",
            json={"name": "Không tồn tại"},
            headers=self.headers,
        )
        self.assertEqual(missing_character.status_code, 404)

        created_world = self.client.post(
            f"/api/projects/{self.project_id}/worlds",
            json={
                "name": "Neo Sai Gon",
                "setting_description": "A cyberpunk megacity",
                "factions": '["Tập đoàn"]',
                "locations": '["Cảng"]',
                "rules": '["Không bay vào lõi"]',
            },
            headers=self.headers,
        )
        self.assertEqual(created_world.status_code, 201, created_world.text)

        deleted_world = self.client.delete(
            f"/api/projects/{self.project_id}/worlds",
            headers=self.headers,
        )
        self.assertEqual(deleted_world.status_code, 200, deleted_world.text)
        self.assertIsNone(
            self.client.get(
                f"/api/projects/{self.project_id}/worlds",
                headers=self.headers,
            ).json()
        )

    def test_season_management_and_episode_assignment(self) -> None:
        seasons = self.client.get(
            f"/api/projects/{self.project_id}/seasons", headers=self.headers
        )
        self.assertEqual(seasons.status_code, 200, seasons.text)
        self.assertEqual(seasons.json()[0]["season_number"], 1)

        created_season = self.client.post(
            f"/api/projects/{self.project_id}/seasons",
            json={"title": "Mùa hai", "synopsis": "Câu chuyện tiếp nối."},
            headers=self.headers,
        )
        self.assertEqual(created_season.status_code, 201, created_season.text)
        self.assertEqual(created_season.json()["season_number"], 2)

        created_episode = self.client.post(
            f"/api/projects/{self.project_id}/episodes",
            json={
                "title": "Tín hiệu mới",
                "synopsis": "Tập mở đầu mùa hai.",
                "season_number": 2,
            },
            headers=self.headers,
        )
        self.assertEqual(created_episode.status_code, 201, created_episode.text)
        self.assertEqual(created_episode.json()["season_id"], created_season.json()["id"])
        listed_episodes = self.client.get(
            f"/api/projects/{self.project_id}/episodes", headers=self.headers
        ).json()
        self.assertEqual(listed_episodes[0]["season_number"], 2)

        blocked_delete = self.client.delete(
            f"/api/projects/{self.project_id}/seasons/2", headers=self.headers
        )
        self.assertEqual(blocked_delete.status_code, 409)

        renamed = self.client.put(
            f"/api/projects/{self.project_id}/seasons/2",
            json={"title": "Mùa hai sửa", "synopsis": ""},
            headers=self.headers,
        )
        self.assertEqual(renamed.status_code, 200, renamed.text)
        self.assertEqual(renamed.json()["title"], "Mùa hai sửa")

        missing_season = self.client.post(
            f"/api/projects/{self.project_id}/episodes",
            json={"title": "Sai mùa", "season_number": 3},
            headers=self.headers,
        )
        self.assertEqual(missing_season.status_code, 404)

        registration = self._register_account(
            "other@example.test", "email", "Other Creator", "other-valid-password"
        )
        self.assertEqual(registration.status_code, 201, registration.text)
        other_headers = {}
        forbidden = self.client.get(
            f"/api/projects/{self.project_id}/seasons", headers=other_headers
        )
        self.assertEqual(forbidden.status_code, 404)

    def test_social_oauth_state_and_analytics_sync(self) -> None:
        missing_config = self.client.get(
            f"/api/social/projects/{self.project_id}/youtube/connect",
            headers=self.headers,
            follow_redirects=False,
        )
        self.assertEqual(missing_config.status_code, 503)

        settings.SOCIAL_YOUTUBE_CLIENT_ID = "youtube-test-client"
        settings.SOCIAL_YOUTUBE_CLIENT_SECRET = "youtube-test-secret"
        redirect = self.client.get(
            f"/api/social/projects/{self.project_id}/youtube/connect",
            headers=self.headers,
            follow_redirects=False,
        )
        self.assertEqual(redirect.status_code, 302)
        authorization = urllib.parse.urlparse(redirect.headers["location"])
        authorization_params = urllib.parse.parse_qs(authorization.query)
        state = authorization_params["state"][0]
        self.assertIn(
            "https://www.googleapis.com/auth/youtube.upload",
            authorization_params["scope"][0],
        )
        with get_db() as connection:
            oauth_state = connection.execute(
                "SELECT project_id, user_id, platform FROM social_oauth_states WHERE state = ?",
                (state,),
            ).fetchone()
        self.assertEqual(oauth_state["project_id"], self.project_id)
        self.assertEqual(oauth_state["platform"], "youtube")

        with (
            patch.object(
                social_routes,
                "_exchange_code",
                return_value={
                    "access_token": "plain-access-token",
                    "refresh_token": "plain-refresh-token",
                    "expires_in": 3600,
                },
            ),
            patch.object(
                social_routes,
                "_account_for_platform",
                return_value=("channel-1", "Test Channel", "page-token"),
            ),
        ):
            callback = self.client.get(
                f"/api/social/youtube/callback?state={state}&code=auth-code",
                follow_redirects=False,
            )
        self.assertEqual(callback.status_code, 303)
        self.assertIn("social=connected", callback.headers["location"])
        with get_db() as connection:
            linked = connection.execute(
                "SELECT * FROM social_connections WHERE project_id = ? AND platform = 'youtube'",
                (self.project_id,),
            ).fetchone()
            remaining_states = connection.execute(
                "SELECT COUNT(*) FROM social_oauth_states WHERE state = ?", (state,)
            ).fetchone()[0]
        self.assertNotEqual(linked["access_token"], "page-token")
        self.assertEqual(
            social_routes._decrypt_token(linked["access_token"]), "page-token"
        )
        self.assertEqual(remaining_states, 0)

        metrics = {
            "external_content_id": "video-1",
            "view_count": 1234,
            "watch_time_avg_sec": 28.5,
            "like_count": 41,
            "comment_count": 7,
            "share_count": 3,
            "unique_viewers": 0,
            "retention_rate": 0,
        }
        with (
            patch.object(
                social_routes, "_refresh_token", return_value=("access-token", None)
            ),
            patch.object(social_routes, "_youtube_rows", return_value=[metrics]) as sync,
        ):
            result = self.client.post(
                f"/api/social/projects/{self.project_id}/youtube/sync?days=14",
                headers=self.headers,
            )
            repeated = self.client.post(
                f"/api/social/projects/{self.project_id}/youtube/sync?days=14",
                headers=self.headers,
            )
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["synced"], 1)
        self.assertEqual(result.json()["totals"]["view_count"], 1234)
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(sync.call_count, 2)
        sync.assert_called_with("access-token", 14)

        with get_db() as connection:
            analytics = connection.execute(
                """
                SELECT platform, external_content_id, view_count
                FROM analytics WHERE project_id = ? AND platform = 'youtube'
                """,
                (self.project_id,),
            ).fetchall()
        self.assertEqual(len(analytics), 1)
        self.assertEqual(analytics[0]["external_content_id"], "video-1")
        self.assertEqual(analytics[0]["view_count"], 1234)

    def test_generation_restore_and_analytics_csv_import(self) -> None:
        self._create_story_and_script()
        generations = self.client.get(
            f"/api/projects/{self.project_id}/generations?limit=50",
            headers=self.headers,
        ).json()
        script_generation = next(item for item in generations if item["step"] == "script")
        restored = self.client.post(
            f"/api/projects/{self.project_id}/generations/{script_generation['id']}/restore",
            headers=self.headers,
        )
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()["step"], "script")
        self.assertEqual(restored.json()["episode_number"], 1)
        scenes = self.client.get(
            f"/api/projects/{self.project_id}/scenes?episode_number=1",
            headers=self.headers,
        ).json()
        self.assertEqual(len(scenes), 1)
        self.assertEqual(scenes[0]["title"], "The signal")
        subtitles = self.client.get(
            f"/api/media/projects/{self.project_id}/episodes/1/subtitles.srt",
            headers=self.headers,
        )
        self.assertEqual(subtitles.status_code, 200, subtitles.text)
        self.assertEqual(subtitles.text.count("Có ai nghe thấy tôi không?"), 1)

        csv_content = (
            "id,project_id,view_count,unique_viewers,watch_time_avg_sec,"
            "retention_rate,like_count,comment_count,share_count,recorded_at\r\n"
            f",999,1200,900,23.5,68.2,45,6,9,2026-11-06T10:00:00\r\n"
            f",999,1500,1100,25,70,51,7,11,2026-11-07T10:00:00\r\n"
        )
        imported = self.client.post(
            f"/api/projects/{self.project_id}/analytics/import-csv",
            files={"file": ("analytics.csv", BytesIO(csv_content.encode()), "text/csv")},
            headers=self.headers,
        )
        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual(imported.json()["imported"], 2)
        analytics = self.client.get(
            f"/api/projects/{self.project_id}/analytics", headers=self.headers
        ).json()["data"]
        self.assertEqual(len(analytics["history"]), 2)
        self.assertEqual(analytics["latest"]["view_count"], 1500)

        invalid = self.client.post(
            f"/api/projects/{self.project_id}/analytics/import-csv",
            files={"file": ("bad.csv", BytesIO(b"wrong,columns\n1,2\n"), "text/csv")},
            headers=self.headers,
        )
        self.assertEqual(invalid.status_code, 422)

    def test_story_bible_restore_updates_existing_world_and_characters(self) -> None:
        story_bible = {
            "logline": "A test story.",
            "theme": "Trust",
            "world_bible": {
                "world_name": "Signal City",
                "era_setting": "2088",
                "rules_and_lore": ["Signals are rare."],
            },
            "character_bible": [
                {
                    "name": "Ari",
                    "role": "protagonist",
                    "personality": "Curious",
                }
            ],
        }
        with patch.object(
            gemini_orchestrator, "generate_story_bible", return_value=story_bible
        ):
            generated = self.client.post(
                "/api/ai/story-bible/generate",
                json={
                    "project_id": self.project_id,
                    "selected_concept": {"title": "Test concept"},
                },
                headers=self.headers,
            )
        self.assertEqual(generated.status_code, 200, generated.text)
        history = self.client.get(
            f"/api/projects/{self.project_id}/generations?step=story_bible",
            headers=self.headers,
        ).json()
        restored = self.client.post(
            f"/api/projects/{self.project_id}/generations/{history[0]['id']}/restore",
            headers=self.headers,
        )
        self.assertEqual(restored.status_code, 200, restored.text)
        with get_db() as connection:
            world_count = connection.execute(
                "SELECT COUNT(*) FROM worlds WHERE project_id = ? AND name = ?",
                (self.project_id, "Signal City"),
            ).fetchone()[0]
            character_count = connection.execute(
                "SELECT COUNT(*) FROM characters WHERE project_id = ? AND name = ?",
                (self.project_id, "Ari"),
            ).fetchone()[0]
            story_bible_count = connection.execute(
                "SELECT COUNT(*) FROM story_bibles WHERE project_id = ?",
                (self.project_id,),
            ).fetchone()[0]
        self.assertEqual(world_count, 1)
        self.assertEqual(character_count, 1)
        self.assertEqual(story_bible_count, 2)

    def test_video_render_uses_selected_episode(self) -> None:
        with (
            patch("app.api.media_routes._find_ffmpeg", return_value="ffmpeg"),
            patch(
                "app.api.media_routes._approved_scenes_for_project",
                return_value=[{"id": 1}],
            ) as select_scenes,
            patch("app.api.media_routes._render_video") as render_video,
        ):
            response = self.client.post(
                f"/api/media/projects/{self.project_id}/render?episode_number=2",
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 202, response.text)
        select_scenes.assert_called_once_with(self.project_id, 2)
        render_video.assert_called_once()
        with get_db() as connection:
            render = connection.execute(
                "SELECT episode_number, status FROM video_renders WHERE id = ?",
                (response.json()["render_id"],),
            ).fetchone()
        self.assertEqual(render["episode_number"], 2)
        self.assertEqual(render["status"], "rendering")
        with get_db() as connection:
            connection.execute(
                "UPDATE video_renders SET status = 'failed' WHERE id = ?",
                (response.json()["render_id"],),
            )
        with (
            patch("app.api.media_routes._find_ffmpeg", return_value="ffmpeg"),
            patch(
                "app.api.media_routes._approved_scenes_for_project",
                return_value=[{"id": 1}],
            ) as select_scenes,
            patch("app.api.media_routes._render_video"),
        ):
            retried = self.client.post(
                f"/api/media/projects/{self.project_id}/renders/{response.json()['render_id']}/retry",
                headers=self.headers,
            )
        self.assertEqual(retried.status_code, 202, retried.text)
        select_scenes.assert_called_once_with(self.project_id, 2)
        with get_db() as connection:
            retry_render = connection.execute(
                "SELECT episode_number FROM video_renders WHERE id = ?",
                (retried.json()["render_id"],),
            ).fetchone()
        self.assertEqual(retry_render["episode_number"], 2)

    def test_video_render_uses_selected_resolution_and_aspect_ratio(self) -> None:
        with (
            patch("app.api.media_routes._find_ffmpeg", return_value="ffmpeg"),
            patch(
                "app.api.media_routes._approved_scenes_for_project",
                return_value=[{"id": 1}],
            ),
            patch("app.api.media_routes._render_video") as render_video,
        ):
            response = self.client.post(
                f"/api/media/projects/{self.project_id}/render"
                "?episode_number=2&resolution=1080p&aspect_ratio=9%3A16",
                headers=self.headers,
            )

        self.assertEqual(response.status_code, 202, response.text)
        self.assertEqual(response.json()["resolution"], "1080p")
        self.assertEqual(response.json()["aspect_ratio"], "9:16")
        render_video.assert_called_once()
        self.assertEqual(render_video.call_args.args[-2:], ("1080p", "9:16"))
        with get_db() as connection:
            row = connection.execute(
                "SELECT resolution, aspect_ratio FROM video_renders WHERE id = ?",
                (response.json()["render_id"],),
            ).fetchone()
        self.assertEqual((row["resolution"], row["aspect_ratio"]), ("1080p", "9:16"))

    def test_media_retry_status_and_subtitle_download(self) -> None:
        self._create_story_and_script()
        with get_db() as connection:
            scene = connection.execute(
                "SELECT id FROM scenes WHERE project_id = ? ORDER BY id LIMIT 1",
                (self.project_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                INSERT INTO assets
                    (project_id, scene_id, name, asset_type, status, error_message, request_json)
                VALUES (?, ?, 'Ảnh cảnh lỗi', 'visual', 'failed', 'Provider lỗi', ?)
                """,
                (
                    self.project_id,
                    scene["id"],
                    json.dumps({"prompt": "A detailed cinematic scene"}, ensure_ascii=False),
                ),
            )
            failed_asset_id = cursor.lastrowid

        settings.STABILITY_API_KEY = "test-stability-key"
        with patch("app.api.media_routes._generate_image") as generate_image:
            retry = self.client.post(
                f"/api/media/assets/{failed_asset_id}/retry",
                headers=self.headers,
            )
        self.assertEqual(retry.status_code, 202, retry.text)
        self.assertEqual(retry.json()["status"], "generating")
        generate_image.assert_called_once()

        subtitles = self.client.get(
            f"/api/media/projects/{self.project_id}/episodes/1/subtitles.srt",
            headers=self.headers,
        )
        self.assertEqual(subtitles.status_code, 200)
        self.assertIn("Có ai nghe thấy tôi không?", subtitles.text)
        capabilities = self.client.get(
            "/api/media/capabilities", headers=self.headers
        )
        self.assertEqual(capabilities.status_code, 200)
        self.assertEqual(capabilities.json()["image_provider"], "configured")

    def test_grok_requires_key_and_selected_provider_is_used(self) -> None:
        payload = {
            "project_id": self.project_id,
            "raw_idea": "A story about a lost signal",
            "genre": "Sci-Fi",
            "ai_provider": "grok",
        }
        missing_key = self.client.post(
            "/api/ai/ideas/generate", json=payload, headers=self.headers
        )
        self.assertEqual(missing_key.status_code, 503)
        self.assertIn("XAI_API_KEY", missing_key.json()["detail"])

        settings.XAI_API_KEY = "unit-test-xai-key"
        expected = {"concepts": [{"title": "Grok concept", "logline": "Test."}]}
        with patch.object(
            grok_orchestrator, "generate_concepts", return_value=expected
        ) as generate:
            response = self.client.post(
                "/api/ai/ideas/generate", json=payload, headers=self.headers
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), expected)
        generate.assert_called_once_with(payload["raw_idea"], payload["genre"])

    def test_groq_requires_key_and_selected_provider_is_used(self) -> None:
        payload = {
            "project_id": self.project_id,
            "raw_idea": "A story about a quiet signal from space",
            "genre": "Science fiction",
            "ai_provider": "groq",
        }
        missing_key = self.client.post(
            "/api/ai/ideas/generate", json=payload, headers=self.headers
        )
        self.assertEqual(missing_key.status_code, 503)
        self.assertIn("GROQ_API_KEY", missing_key.json()["detail"])

        settings.GROQ_API_KEY = "unit-test-groq-key"
        expected = {"concepts": [{"title": "Groq concept", "logline": "Test."}]}
        with patch.object(
            groq_orchestrator, "generate_concepts", return_value=expected
        ) as generate:
            response = self.client.post(
                "/api/ai/ideas/generate", json=payload, headers=self.headers
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), expected)
        generate.assert_called_once_with(payload["raw_idea"], payload["genre"])

    def test_user_stats_overview_uses_authenticated_dashboard_data(self) -> None:
        response = self.client.get(
            "/api/users/stats/overview", headers=self.headers
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json(),
            {
                "total_projects": 1,
                "total_scenes": 0,
                "total_assets": 0,
                "total_views": 0,
                "ai_credits_used": 0,
            },
        )

    def test_paid_credit_topup_requires_verified_sepay_transfer(self) -> None:
        qr_asset = self.client.get("/payment-assets/payment-qr.png")
        self.assertEqual(qr_asset.status_code, 200)
        self.assertTrue(qr_asset.content.startswith(b"\x89PNG\r\n\x1a\n"))

        access_cookie = self.client.cookies.get("cinai_access_token")
        self.client.cookies.delete("cinai_access_token")
        unauthenticated = self.client.post(
            "/api/credits/topup", json={"package_code": "creator"}
        )
        self.client.cookies.set("cinai_access_token", access_cookie)
        self.assertEqual(unauthenticated.status_code, 401)

        order_response = self.client.post(
            "/api/credits/topup",
            json={
                "package_code": "creator",
                "credits": 999999,
                "amount_vnd": 1,
            },
            headers=self.headers,
        )
        self.assertEqual(order_response.status_code, 201, order_response.text)
        order = order_response.json()
        self.assertEqual(order["credits"], 250)
        self.assertEqual(order["amount_vnd"], 130000)
        self.assertEqual(order["status"], "pending")
        self.assertRegex(order["payment_reference"], r"^CINAI[A-F0-9]{12}$")
        self.assertTrue(order["automatic_confirmation_configured"])

        initial_credits = self.client.get(
            "/api/credits", headers=self.headers
        ).json()
        self.assertEqual(initial_credits["balance"], 100)

        webhook_headers = {"Authorization": "Apikey test-sepay-webhook-key"}
        webhook_payload = {
            "id": 812345,
            "transferType": "in",
            "transferAmount": 130000,
            "content": f"Thanh toan {order['payment_reference']}",
            "accountNumber": "0123456789",
        }
        rejected_amount = self.client.post(
            "/api/payments/sepay/webhook",
            json={**webhook_payload, "transferAmount": 129999},
            headers=webhook_headers,
        )
        self.assertEqual(rejected_amount.status_code, 200)
        self.assertEqual(rejected_amount.json()["reason"], "amount_mismatch")
        self.assertEqual(
            self.client.get("/api/credits", headers=self.headers).json()["balance"],
            100,
        )

        unauthenticated_webhook = self.client.post(
            "/api/payments/sepay/webhook", json=webhook_payload
        )
        self.assertEqual(unauthenticated_webhook.status_code, 401)

        confirmed = self.client.post(
            "/api/payments/sepay/webhook",
            json=webhook_payload,
            headers=webhook_headers,
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        self.assertEqual(confirmed.json()["status"], "paid")
        self.assertEqual(confirmed.json()["credits_added"], 250)
        paid_credits = self.client.get("/api/credits", headers=self.headers).json()
        self.assertEqual(paid_credits["balance"], 350)
        self.assertEqual(paid_credits["total_earned"], 350)

        duplicate = self.client.post(
            "/api/payments/sepay/webhook",
            json=webhook_payload,
            headers=webhook_headers,
        )
        self.assertEqual(duplicate.json()["status"], "already_processed")
        self.assertEqual(
            self.client.get("/api/credits", headers=self.headers).json()["balance"],
            350,
        )

        status_response = self.client.get(
            f"/api/credits/topup-orders/{order['order_id']}",
            headers=self.headers,
        )
        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.json()["status"], "paid")

    def test_tool_quote_returns_server_price_and_authenticated_balance(self) -> None:
        response = self.client.post(
            "/api/tools/text-to-speech/quote",
            json={
                "model_id": "eleven-cinema-pro",
                "duration_seconds": 20,
            },
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["quote"]["total_xu"], 42)
        self.assertEqual(
            payload["quote"]["formula_text"],
            "2 xu/giây × 20 giây + 2 xu (khởi tạo)",
        )
        self.assertEqual(payload["remaining_credits"], 100)

    def test_social_publish_options_require_a_connected_account(self) -> None:
        response = self.client.get(
            f"/api/social/projects/{self.project_id}/youtube/publish-options",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 409, response.text)

    def test_video_publish_queues_only_owned_ready_renders(self) -> None:
        storage = Path(self.temp_dir.name) / "storage"
        render_path = storage / "projects" / str(self.project_id) / "renders" / "render-1.mp4"
        render_path.parent.mkdir(parents=True)
        render_path.write_bytes(b"test-video")
        user_id = self.client.get("/api/auth/me", headers=self.headers).json()["id"]
        with get_db() as connection:
            render_cursor = connection.execute(
                """
                INSERT INTO video_renders (project_id, status, file_url)
                VALUES (?, 'ready', ?)
                """,
                (self.project_id, f"/storage/projects/{self.project_id}/renders/render-1.mp4"),
            )
            render_id = int(render_cursor.lastrowid)
            connection.execute(
                """
                INSERT INTO social_connections
                    (project_id, user_id, platform, account_id, account_name, access_token)
                VALUES (?, ?, 'youtube', 'channel-1', 'Test channel', 'encrypted-token')
                """,
                (self.project_id, user_id),
            )

        with (
            patch.object(settings, "STORAGE_LOCAL_DIR", str(storage)),
            patch.object(social_routes, "_publish_video_background") as publish,
        ):
            response = self.client.post(
                f"/api/social/projects/{self.project_id}/youtube/publish",
                json={
                    "render_id": render_id,
                    "title": "Test upload",
                    "caption": "Created for regression tests",
                },
                headers=self.headers,
            )

        self.assertEqual(response.status_code, 202, response.text)
        self.assertEqual(response.json()["status"], "queued")
        publish.assert_called_once_with(response.json()["publication_id"])
        publication = self.client.get(
            f"/api/social/projects/{self.project_id}/publications/{response.json()['publication_id']}",
            headers=self.headers,
        )
        self.assertEqual(publication.status_code, 200, publication.text)
        self.assertEqual(publication.json()["status"], "queued")

    def test_latest_render_lookup_is_scoped_to_the_selected_episode(self) -> None:
        with get_db() as connection:
            connection.execute(
                """
                INSERT INTO video_renders (project_id, episode_number, status, file_url)
                VALUES (?, 1, 'ready', '/storage/projects/1/renders/episode-1.mp4')
                """,
                (self.project_id,),
            )
            second = connection.execute(
                """
                INSERT INTO video_renders (project_id, episode_number, status, file_url)
                VALUES (?, 2, 'ready', '/storage/projects/1/renders/episode-2.mp4')
                """,
                (self.project_id,),
            )
            second_id = int(second.lastrowid)

        response = self.client.get(
            f"/api/media/projects/{self.project_id}/renders/latest?episode_number=2",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["id"], second_id)

    def test_video_render_history_filters_episode_and_orders_newest_first(self) -> None:
        with get_db() as connection:
            first = connection.execute(
                """
                INSERT INTO video_renders (project_id, episode_number, status, file_url)
                VALUES (?, 1, 'ready', '/storage/projects/1/renders/first.mp4')
                """,
                (self.project_id,),
            )
            first_id = int(first.lastrowid)
            second = connection.execute(
                """
                INSERT INTO video_renders (project_id, episode_number, status, file_url)
                VALUES (?, 1, 'ready', '/storage/projects/1/renders/second.mp4')
                """,
                (self.project_id,),
            )
            second_id = int(second.lastrowid)
            connection.execute(
                """
                INSERT INTO video_renders (project_id, episode_number, status, file_url)
                VALUES (?, 2, 'ready', '/storage/projects/1/renders/other-episode.mp4')
                """,
                (self.project_id,),
            )

        response = self.client.get(
            f"/api/media/projects/{self.project_id}/renders?episode_number=1",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            [render["id"] for render in response.json()["renders"]],
            [second_id, first_id],
        )

    def test_authenticated_media_upload_creates_review_asset(self) -> None:
        image_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
        with patch.object(settings, "STORAGE_LOCAL_DIR", self.temp_dir.name):
            response = self.client.post(
                "/api/media/upload",
                data={"project_id": str(self.project_id), "asset_type": "visual"},
                files={"file": ("poster.png", image_bytes, "image/png")},
                headers=self.headers,
            )

        self.assertEqual(response.status_code, 201, response.text)
        asset = response.json()
        self.assertEqual(asset["status"], "review")
        self.assertEqual(asset["name"], "poster")
        uploaded_file = (
            Path(self.temp_dir.name)
            / "projects"
            / str(self.project_id)
            / "uploads"
            / Path(asset["file_url"]).name
        )
        self.assertTrue(uploaded_file.is_file())
        listed = self.client.get(
            f"/api/projects/{self.project_id}/assets", headers=self.headers
        )
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(listed.json()[0]["id"], asset["id"])

    def test_media_upload_rejects_mismatched_file_signature(self) -> None:
        response = self.client.post(
            "/api/media/upload",
            data={"project_id": str(self.project_id), "asset_type": "visual"},
            files={"file": ("not-image.png", b"not an image", "image/png")},
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 415, response.text)

    def test_voice_preview_returns_audio_without_creating_asset(self) -> None:
        async def save_preview(text: str, voice: str, output_path: Path) -> None:
            output_path.write_bytes(b"preview-audio")

        with patch(
            "app.api.media_routes._save_speech",
            new_callable=AsyncMock,
            side_effect=save_preview,
        ):
            response = self.client.post(
                "/api/media/speech/preview",
                json={"text": "Xin chào", "voice": "vi-VN-HoaiMyNeural"},
                headers=self.headers,
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.headers["content-type"].startswith("audio/mpeg"))
        self.assertEqual(response.content, b"preview-audio")
        assets = self.client.get(
            f"/api/projects/{self.project_id}/assets", headers=self.headers
        )
        self.assertEqual(assets.json(), [])

    def test_logout_clears_cookie_and_unconfigured_image_provider_is_explicit(self) -> None:
        logout = self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        response = self.client.post(
            "/api/media/images",
            json={
                "project_id": self.project_id,
                "scene_id": 1,
                "prompt": "A cinematic landscape for the scene",
            },
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 503)

    def test_ai_outputs_persist_and_regeneration_keeps_previous_versions(self) -> None:
        self._create_story_and_script()
        scenes = self.client.get(
            f"/api/projects/{self.project_id}/scenes", headers=self.headers
        )
        self.assertEqual(scenes.status_code, 200, scenes.text)
        self.assertEqual(scenes.json()[0]["title"], "The signal")

        replacement = {
            "fountain_script": "INT. HARBOR - NIGHT",
            "scenes": [
                {
                    "scene_number": 1,
                    "scene_title": "At the harbor",
                    "visual_prompt_en": "A dark harbor",
                    "dialogue_vi": "Tín hiệu ở kia.",
                    "estimated_duration": 10,
                }
            ],
        }
        with patch.object(
            gemini_orchestrator,
            "generate_script_and_scenes",
            return_value=replacement,
        ):
            regenerated = self.client.post(
                "/api/ai/scripts/generate",
                json={
                    "project_id": self.project_id,
                    "story_bible": {"logline": "A test story."},
                    "episode_number": 1,
                },
                headers=self.headers,
            )
        self.assertEqual(regenerated.status_code, 200, regenerated.text)
        current_scenes = self.client.get(
            f"/api/projects/{self.project_id}/scenes", headers=self.headers
        ).json()
        self.assertEqual([scene["title"] for scene in current_scenes], ["At the harbor"])

        connection = sqlite3.connect(settings.DATABASE_PATH)
        try:
            scene_versions = connection.execute(
                "SELECT COUNT(*) FROM scenes WHERE project_id = ?",
                (self.project_id,),
            ).fetchone()[0]
            generation_count = connection.execute(
                "SELECT COUNT(*) FROM ai_generations WHERE project_id = ?",
                (self.project_id,),
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(scene_versions, 2)
        self.assertEqual(generation_count, 4)
        self.assertEqual(
            self.client.get(
                f"/api/projects/{self.project_id}/characters", headers=self.headers
            ).json()[0]["name"],
            "Ari",
        )

    def test_ai_failure_does_not_overwrite_saved_scenes(self) -> None:
        self._create_story_and_script()
        with patch.object(
            gemini_orchestrator,
            "generate_script_and_scenes",
            side_effect=RuntimeError("provider unavailable"),
        ):
            response = self.client.post(
                "/api/ai/scripts/generate",
                json={
                    "project_id": self.project_id,
                    "story_bible": {},
                    "episode_number": 1,
                },
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 502)
        scenes = self.client.get(
            f"/api/projects/{self.project_id}/scenes", headers=self.headers
        ).json()
        self.assertEqual(scenes[0]["title"], "The signal")

    def test_analytics_and_gemini_recommendations_persist(self) -> None:
        self.client.post(
            f"/api/projects/{self.project_id}/analytics",
            json={
                "view_count": 250,
                "unique_viewers": 200,
                "watch_time_avg_sec": 32.5,
                "retention_rate": 60,
                "like_count": 14,
                "comment_count": 3,
                "share_count": 2,
            },
            headers=self.headers,
        )
        recommendation = {
            "recommendations": [
                {"title": "Open with action", "description": "Use a shorter hook."}
            ]
        }
        with patch.object(
            gemini_orchestrator,
            "generate_analytics_recommendations",
            return_value=recommendation,
        ):
            response = self.client.post(
                f"/api/projects/{self.project_id}/recommendations",
                headers=self.headers,
            )
        self.assertEqual(response.status_code, 200, response.text)
        saved = self.client.get(
            f"/api/projects/{self.project_id}/analytics", headers=self.headers
        ).json()["data"]
        self.assertEqual(saved["latest"]["view_count"], 250)
        self.assertEqual(saved["ai_recommendations"][0]["title"], "Open with action")


class AdditiveMigrationTests(unittest.TestCase):
    def test_fresh_database_creates_schema_without_demo_seed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            original_path = settings.DATABASE_PATH
            settings.DATABASE_PATH = Path(temp_dir) / "fresh.sqlite"
            try:
                initialize_database()
                with get_db() as connection:
                    tables = {
                        row["name"]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        ).fetchall()
                    }
                    scene_count = connection.execute(
                        "SELECT COUNT(*) FROM scenes"
                    ).fetchone()[0]
                self.assertIn("users", tables)
                self.assertIn("projects", tables)
                self.assertIn("ai_generations", tables)
                self.assertEqual(scene_count, 0)
            finally:
                settings.DATABASE_PATH = original_path

    def test_existing_sqlite_rows_survive_schema_initialization(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            original_path = settings.DATABASE_PATH
            settings.DATABASE_PATH = Path(temp_dir) / "legacy.sqlite"
            try:
                connection = sqlite3.connect(settings.DATABASE_PATH)
                try:
                    connection.executescript(
                        """
                        CREATE TABLE users (
                            id INTEGER PRIMARY KEY, email TEXT, hashed_password TEXT,
                            full_name TEXT, role TEXT, created_at TEXT
                        );
                        CREATE TABLE projects (
                            id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT,
                            description TEXT, genre TEXT, status TEXT, created_at TEXT
                        );
                        CREATE TABLE video_renders (
                            id INTEGER PRIMARY KEY, project_id INTEGER,
                            status TEXT, file_url TEXT, created_at TEXT,
                            updated_at TEXT
                        );
                        CREATE TABLE story_bibles (
                            id INTEGER PRIMARY KEY, project_id INTEGER, logline TEXT,
                            theme TEXT, world_setting TEXT, character_profiles TEXT,
                            data_json TEXT, created_at TEXT
                        );
                        CREATE TABLE scenes (
                            id INTEGER PRIMARY KEY, project_id INTEGER,
                            scene_number INTEGER, title TEXT, visual_prompt TEXT,
                            dialogue TEXT, created_at TEXT
                        );
                        INSERT INTO users VALUES (1, 'legacy@example.test', 'hash', 'Legacy', 'creator', '2025-01-01');
                        INSERT INTO projects VALUES (7, 1, 'Legacy project', '', 'Drama', 'draft', '2025-01-01');
                        INSERT INTO video_renders VALUES (11, 7, 'failed', NULL, '2025-01-01', '2025-01-01');
                        INSERT INTO scenes VALUES (9, 7, 1, 'Legacy scene', 'prompt', 'dialogue', '2025-01-01');
                        """
                    )
                finally:
                    connection.close()
                initialize_database()
                connection = sqlite3.connect(settings.DATABASE_PATH)
                try:
                    project = connection.execute(
                        "SELECT title FROM projects WHERE id = 7"
                    ).fetchone()
                    scene = connection.execute(
                        "SELECT title FROM scenes WHERE id = 9"
                    ).fetchone()
                    render = connection.execute(
                        "SELECT status, episode_number FROM video_renders WHERE id = 11"
                    ).fetchone()
                    tables = {
                        row[0]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        )
                    }
                finally:
                    connection.close()
                self.assertEqual(project[0], "Legacy project")
                self.assertEqual(scene[0], "Legacy scene")
                self.assertEqual(render[0], "failed")
                self.assertIsNone(render[1])
                self.assertIn("ai_generations", tables)
                self.assertIn("video_renders", tables)
            finally:
                settings.DATABASE_PATH = original_path


if __name__ == "__main__":
    unittest.main()
