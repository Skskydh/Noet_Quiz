"""Lightweight automated unit & API smoke tests for Noet (zero external API keys required)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from backend import auth, db
from ml.personalization import LEVEL_MASCOT, recommended_difficulty, update_matrix_state


class NoetUnitTests(unittest.TestCase):
    def test_password_hash_and_verify(self) -> None:
        raw = "rahasia123"
        hashed = auth.hash_password(raw)
        self.assertTrue(hashed.startswith("pbkdf2_sha256$"))
        self.assertTrue(auth.verify_password(raw, hashed))
        self.assertFalse(auth.verify_password("salah123", hashed))

    def test_token_sign_and_verify(self) -> None:
        token = auth.create_token(user_id=99, email="uji@example.com", name="Salma Tester")
        payload = auth.verify_token(token)
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertEqual(payload["sub"], 99)
        self.assertEqual(payload["email"], "uji@example.com")
        self.assertIsNone(auth.verify_token(token + "tampered"))

    def test_personalization_matrix_adapts_up_and_down(self) -> None:
        self.assertEqual(recommended_difficulty(theta=-0.45, attempts=0), "mudah")
        state = update_matrix_state(
            state=None,
            question_difficulty="mudah",
            score_f1=1.0,
            is_correct=True,
            response_time_ms=4000,
        )
        self.assertGreater(state["ability_theta"], -0.45)
        self.assertEqual(state["streak"], 1)
        self.assertEqual(set(LEVEL_MASCOT.keys()), {"mudah", "sedang", "sulit"})
        self.assertEqual(LEVEL_MASCOT["mudah"]["name"], "Tiko")
        self.assertEqual(LEVEL_MASCOT["sedang"]["name"], "Buka")
        self.assertEqual(LEVEL_MASCOT["sulit"]["name"], "Zapi")

        wrong_state = update_matrix_state(
            state=state,
            question_difficulty="sulit",
            score_f1=0.0,
            is_correct=False,
            response_time_ms=12000,
        )
        self.assertLess(wrong_state["ability_theta"], state["ability_theta"])
        self.assertEqual(wrong_state["streak"], -1)

    def test_sqlite_schema_init_in_temp_db(self) -> None:
        orig_path = db.DB_PATH
        with tempfile.TemporaryDirectory() as td:
            db.DB_PATH = Path(td) / "test_app.db"
            try:
                db.init_db()
                user = db.create_user("Salma Uji", "ci_test@example.com", auth.hash_password("pass123"))
                sess = db.create_session(user["id"], title="Sesi CI")
                self.assertEqual(sess["title"], "Sesi CI")
                sessions = db.list_sessions(user["id"])
                self.assertEqual(len(sessions), 1)
                self.assertTrue(db.delete_session(sess["id"], user["id"]))
            finally:
                db.DB_PATH = orig_path

    def test_requested_count_parser_allows_one_to_twenty(self) -> None:
        from backend.app import _parse_requested_count

        self.assertEqual(_parse_requested_count("buatkan 1 soal oksigen"), 1)
        self.assertEqual(_parse_requested_count("generate 2 soal dari pdf"), 2)
        self.assertEqual(_parse_requested_count("buatkan latihan soal mengenai oksigen 3 soal"), 3)
        self.assertEqual(_parse_requested_count("minta 50 soal"), 20)
        self.assertIsNone(_parse_requested_count("tolong jelaskan konsep oksigen"))

    def test_api_health_and_auth_guard(self) -> None:
        from starlette.testclient import TestClient
        from backend.app import app

        client = TestClient(app)
        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

        self.assertEqual(client.get("/api/progress").status_code, 401)
        self.assertEqual(client.get("/plots/bad..name.png").status_code, 400)
        docs_resp = client.get("/api/docs/prd")
        self.assertEqual(docs_resp.status_code, 200)
        self.assertIn("Noet", docs_resp.json()["content"])


if __name__ == "__main__":
    os.environ.setdefault("NOET_SECRET_KEY", "ci-unit-test-secret-key-not-for-prod")
    unittest.main()
