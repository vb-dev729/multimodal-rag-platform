"""
Live Security Integration Tests (Stage 2) for the Multimodal RAG Platform.

Uses existing dependencies only: unittest, fastapi.testclient, httpx, pymupdf, SQLAlchemy.

Environment variables (read from process env or backend/.env):
  - TEST_USER_A_EMAIL
  - TEST_USER_A_PASSWORD
  - TEST_USER_B_EMAIL
  - TEST_USER_B_PASSWORD
  - SECURITY_TEST_BASE_URL (optional; if set, sends HTTP requests to a running server
    via httpx instead of in-process FastAPI TestClient)

Never prints or logs credentials, tokens, passwords, or connection strings.
"""

import os
import unittest
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pymupdf
from dotenv import load_dotenv
from sqlalchemy import text

from backend.app.database import engine, user_connection, user_session
from backend.app.services.conversation_service import ConversationService
from backend.app.services.memory_service import MemoryService


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(ENV_PATH)

TEST_USER_A_EMAIL = os.getenv("TEST_USER_A_EMAIL")
TEST_USER_A_PASSWORD = os.getenv("TEST_USER_A_PASSWORD")
TEST_USER_B_EMAIL = os.getenv("TEST_USER_B_EMAIL")
TEST_USER_B_PASSWORD = os.getenv("TEST_USER_B_PASSWORD")
BASE_URL = os.getenv("SECURITY_TEST_BASE_URL", "").strip().rstrip("/")

HAS_TEST_USERS = all([
    TEST_USER_A_EMAIL,
    TEST_USER_A_PASSWORD,
    TEST_USER_B_EMAIL,
    TEST_USER_B_PASSWORD,
])


def _make_client():
    """Return an httpx.Client against BASE_URL or an in-process FastAPI TestClient."""
    if BASE_URL:
        return httpx.Client(base_url=BASE_URL, timeout=60.0), True

    from fastapi.testclient import TestClient
    from backend.app.main import app

    return TestClient(app), False


def _build_test_pdf_bytes(marker_phrase: str) -> bytes:
    """Create a tiny in-memory PDF containing a unique marker phrase."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        f"Security integration test document. Unique marker: {marker_phrase}.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class TestAuthenticationLive(unittest.TestCase):
    """Unauthenticated and invalid-token checks against the real FastAPI app."""

    @classmethod
    def setUpClass(cls):
        cls.client, cls._is_external = _make_client()

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def test_missing_token_returns_401_on_documents(self):
        response = self.client.get("/documents")
        self.assertEqual(response.status_code, 401)

    def test_invalid_token_returns_401_on_documents(self):
        response = self.client.get(
            "/documents",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(response.status_code, 401)

    def test_missing_token_returns_401_on_extract(self):
        pdf_bytes = _build_test_pdf_bytes("UNAUTH_CHECK")
        response = self.client.post(
            "/documents/extract",
            files={"file": ("unauth.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(response.status_code, 401)

    def test_missing_token_returns_401_on_auth_me(self):
        response = self.client.get("/auth/me")
        self.assertEqual(response.status_code, 401)


class TestTransactionContextLive(unittest.TestCase):
    """Verify transaction-local user context and connection-pool isolation against PostgreSQL."""

    def test_user_connection_sets_and_clears_context_on_commit_and_rollback(self):
        uid = uuid4()
        with user_connection(uid) as conn:
            val = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertEqual(val, str(uid))

        with engine.connect() as conn:
            leaked = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertIn(leaked, (None, ""))

        with self.assertRaises(RuntimeError):
            with user_connection(uid) as conn:
                val = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
                self.assertEqual(val, str(uid))
                raise RuntimeError("force rollback")

        with engine.connect() as conn:
            leaked = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertIn(leaked, (None, ""))

    def test_user_session_sets_and_clears_context_on_commit_and_rollback(self):
        uid = uuid4()
        with user_session(uid) as session:
            val = session.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertEqual(val, str(uid))

        with engine.connect() as conn:
            leaked = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertIn(leaked, (None, ""))

        with self.assertRaises(RuntimeError):
            with user_session(uid) as session:
                val = session.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
                self.assertEqual(val, str(uid))
                raise RuntimeError("force rollback")

        with engine.connect() as conn:
            leaked = conn.execute(text("SELECT current_setting('app.current_user_id', true)")).scalar()
            self.assertIn(leaked, (None, ""))


@unittest.skipUnless(
    HAS_TEST_USERS,
    "Missing TEST_USER_A_EMAIL, TEST_USER_A_PASSWORD, "
    "TEST_USER_B_EMAIL, TEST_USER_B_PASSWORD in environment or backend/.env",
)
class TestMultiUserIsolationLive(unittest.TestCase):
    """
    End-to-end live isolation tests for User A vs. User B against real Supabase Auth
    and PostgreSQL. Cleans up only the exact records it created.
    """

    @classmethod
    def setUpClass(cls):
        cls.client, cls._is_external = _make_client()
        cls.conversation_service = ConversationService()
        cls.memory_service = MemoryService()

        cls.marker = f"SEC_AUDIT_MARKER_{uuid4().hex}"
        cls.doc_a_id = None
        cls.conv_a_id = None
        cls.user_a_id = None
        cls.user_b_id = None
        cls.headers_a = None
        cls.headers_b = None

        # Authenticate User A
        login_a = cls.client.post(
            "/auth/login",
            json={"email": TEST_USER_A_EMAIL, "password": TEST_USER_A_PASSWORD},
        )
        if login_a.status_code != 200:
            raise RuntimeError(
                f"Test User A login failed with status {login_a.status_code}."
            )
        data_a = login_a.json()
        cls.user_a_id = data_a["user"]["id"]
        cls.headers_a = {"Authorization": f"Bearer {data_a['access_token']}"}

        # Authenticate User B
        login_b = cls.client.post(
            "/auth/login",
            json={"email": TEST_USER_B_EMAIL, "password": TEST_USER_B_PASSWORD},
        )
        if login_b.status_code != 200:
            raise RuntimeError(
                f"Test User B login failed with status {login_b.status_code}."
            )
        data_b = login_b.json()
        cls.user_b_id = data_b["user"]["id"]
        cls.headers_b = {"Authorization": f"Bearer {data_b['access_token']}"}

        if cls.user_a_id == cls.user_b_id:
            raise RuntimeError("TEST_USER_A and TEST_USER_B must be distinct accounts.")

        # Upload a dedicated test PDF as User A
        pdf_bytes = _build_test_pdf_bytes(cls.marker)
        upload = cls.client.post(
            "/documents/embed",
            headers=cls.headers_a,
            files={"file": (f"sec_test_{cls.marker}.pdf", pdf_bytes, "application/pdf")},
        )
        if upload.status_code != 200:
            raise RuntimeError(
                f"Test document upload failed with status {upload.status_code}."
            )
        cls.doc_a_id = upload.json()["document_id"]

        # Create a dedicated test conversation and marker message for User A
        conv = cls.conversation_service.create_conversation(
            user_id=cls.user_a_id,
            title=f"Security Test {cls.marker}",
        )
        cls.conv_a_id = conv["id"]
        cls.conversation_service.save_message(
            conversation_id=cls.conv_a_id,
            user_id=cls.user_a_id,
            role="user",
            content=f"Private User A message {cls.marker}",
        )

    @classmethod
    def tearDownClass(cls):
        # Clean up ONLY the test document created by this suite
        if cls.doc_a_id and cls.headers_a:
            cls.client.delete(
                f"/documents/{cls.doc_a_id}",
                headers=cls.headers_a,
            )

        # Clean up ONLY the test conversation (and its messages) created by this suite
        if cls.conv_a_id and cls.user_a_id:
            with user_connection(cls.user_a_id) as conn:
                conn.execute(
                    text(
                        """
                        DELETE FROM messages
                        WHERE conversation_id = :conv_id
                          AND EXISTS (
                              SELECT 1 FROM conversations
                              WHERE id = :conv_id
                                AND user_id = :user_id
                          )
                        """
                    ),
                    {"conv_id": cls.conv_a_id, "user_id": UUID(str(cls.user_a_id))},
                )
                conn.execute(
                    text(
                        """
                        DELETE FROM conversations
                        WHERE id = :conv_id
                          AND user_id = :user_id
                        """
                    ),
                    {"conv_id": cls.conv_a_id, "user_id": UUID(str(cls.user_a_id))},
                )

        cls.client.close()

    # 1. Authentication
    def test_valid_user_a_and_user_b_tokens_authenticate(self):
        me_a = self.client.get("/auth/me", headers=self.headers_a)
        me_b = self.client.get("/auth/me", headers=self.headers_b)
        self.assertEqual(me_a.status_code, 200)
        self.assertEqual(me_b.status_code, 200)
        self.assertEqual(me_a.json()["user"]["id"], self.user_a_id)
        self.assertEqual(me_b.json()["user"]["id"], self.user_b_id)
        self.assertNotEqual(self.user_a_id, self.user_b_id)

    # 2. Document isolation
    def test_user_a_can_list_and_retrieve_own_document(self):
        list_resp = self.client.get("/documents", headers=self.headers_a)
        self.assertEqual(list_resp.status_code, 200)
        doc_ids = [d["document_id"] for d in list_resp.json()["documents"]]
        self.assertIn(self.doc_a_id, doc_ids)

        get_resp = self.client.get(
            f"/documents/{self.doc_a_id}",
            headers=self.headers_a,
        )
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.json()["document_id"], self.doc_a_id)

    def test_user_b_cannot_list_retrieve_or_delete_user_a_document(self):
        list_resp = self.client.get("/documents", headers=self.headers_b)
        self.assertEqual(list_resp.status_code, 200)
        doc_ids = [d["document_id"] for d in list_resp.json()["documents"]]
        self.assertNotIn(self.doc_a_id, doc_ids)

        get_resp = self.client.get(
            f"/documents/{self.doc_a_id}",
            headers=self.headers_b,
        )
        self.assertEqual(get_resp.status_code, 404)

        del_resp = self.client.delete(
            f"/documents/{self.doc_a_id}",
            headers=self.headers_b,
        )
        self.assertEqual(del_resp.status_code, 404)

    # 3. Retrieval isolation (with and without explicit User A document_id)
    def _assert_no_user_a_leak(self, endpoint: str, payload_base: dict):
        # Unfiltered search as User B: User B may have their own pre-existing docs,
        # so assert User A's document_id and unique marker never appear.
        resp_unfiltered = self.client.post(endpoint, headers=self.headers_b, json=payload_base)
        self.assertEqual(resp_unfiltered.status_code, 200)
        results_unfiltered = resp_unfiltered.json()["results"]
        leaked_doc_ids = [r.get("document_id") for r in results_unfiltered if r.get("document_id") == self.doc_a_id]
        self.assertEqual(leaked_doc_ids, [], f"{endpoint} leaked User A document_id to User B")
        for r in results_unfiltered:
            content = r.get("text") or r.get("description") or ""
            self.assertNotIn(self.marker, content, f"{endpoint} leaked User A content to User B")

        # Targeted search with explicit User A document_id: must always be empty.
        resp_targeted = self.client.post(
            endpoint,
            headers=self.headers_b,
            json={**payload_base, "document_id": self.doc_a_id},
        )
        self.assertEqual(resp_targeted.status_code, 200)
        self.assertEqual(
            resp_targeted.json()["results"],
            [],
            f"{endpoint} returned results for User A's document_id to User B",
        )

    def test_semantic_search_isolation(self):
        self._assert_no_user_a_leak("/search/semantic", {"query": self.marker, "top_k": 5})
        # Confirm User A can still retrieve their own document
        resp_a = self.client.post(
            "/search/semantic",
            headers=self.headers_a,
            json={"query": self.marker, "top_k": 5, "document_id": self.doc_a_id},
        )
        self.assertEqual(resp_a.status_code, 200)
        self.assertGreaterEqual(len(resp_a.json()["results"]), 1)
        self.assertTrue(all(r["document_id"] == self.doc_a_id for r in resp_a.json()["results"]))

    def test_hybrid_search_isolation(self):
        self._assert_no_user_a_leak("/search/hybrid", {"query": self.marker, "top_k": 5})
        resp_a = self.client.post(
            "/search/hybrid",
            headers=self.headers_a,
            json={"query": self.marker, "top_k": 5, "document_id": self.doc_a_id},
        )
        self.assertEqual(resp_a.status_code, 200)
        self.assertGreaterEqual(len(resp_a.json()["results"]), 1)
        self.assertTrue(all(r["document_id"] == self.doc_a_id for r in resp_a.json()["results"]))

    def test_reranked_search_isolation(self):
        self._assert_no_user_a_leak("/search/reranked", {"query": self.marker, "top_k": 3, "candidate_k": 10})
        resp_a = self.client.post(
            "/search/reranked",
            headers=self.headers_a,
            json={"query": self.marker, "top_k": 3, "candidate_k": 10, "document_id": self.doc_a_id},
        )
        self.assertEqual(resp_a.status_code, 200)
        self.assertGreaterEqual(len(resp_a.json()["results"]), 1)
        self.assertTrue(all(r["document_id"] == self.doc_a_id for r in resp_a.json()["results"]))

    def test_image_search_isolation(self):
        self._assert_no_user_a_leak("/search/images", {"query": self.marker, "top_k": 5})

    # 4. Conversation isolation
    def test_user_b_cannot_access_user_a_conversation_or_messages(self):
        conv_b = self.conversation_service.get_conversation(
            conversation_id=self.conv_a_id,
            user_id=self.user_b_id,
        )
        self.assertIsNone(conv_b)

        msgs_b = self.conversation_service.get_messages(
            conversation_id=self.conv_a_id,
            user_id=self.user_b_id,
        )
        self.assertEqual(msgs_b, [])

        with self.assertRaises(ValueError):
            self.memory_service.get_conversation_history(
                conversation_id=self.conv_a_id,
                user_id=self.user_b_id,
            )

        with self.assertRaises(ValueError):
            self.conversation_service.save_message(
                conversation_id=self.conv_a_id,
                user_id=self.user_b_id,
                role="user",
                content="Unauthorized injection attempt",
            )

        # Cross-user UPDATE must not modify User A's conversation
        conv_before = self.conversation_service.get_conversation(
            conversation_id=self.conv_a_id,
            user_id=self.user_a_id,
        )
        self.conversation_service.update_conversation(
            conversation_id=self.conv_a_id,
            user_id=self.user_b_id,
        )
        conv_after = self.conversation_service.get_conversation(
            conversation_id=self.conv_a_id,
            user_id=self.user_a_id,
        )
        self.assertEqual(conv_before["updated_at"], conv_after["updated_at"])

    def test_user_b_cannot_continue_user_a_conversation_via_ask(self):
        resp = self.client.post(
            "/ask",
            headers=self.headers_b,
            json={
                "query": "What did User A ask?",
                "conversation_id": str(self.conv_a_id),
            },
        )
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
