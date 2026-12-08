"""API checks against an isolated, seeded SQLite database."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app import app, db, seed


class ApprovalApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        with app.app_context():
            db.drop_all()
            seed()
            seed()
        rows = self.client.get("/api/approvals").get_json()
        self.assertEqual(len(rows), 1)
        self.id = rows[0]["id"]
        self.assertTrue(rows[0]["date"].endswith("+00:00"))

    def test_decision_is_atomic_and_cannot_be_replaced(self):
        approved = self.client.post(f"/api/approvals/{self.id}/approve")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(self.client.post(f"/api/approvals/{self.id}/reject").status_code, 409)
        rows = self.client.get("/api/approvals").get_json()
        self.assertEqual(rows[0]["status"], "APPROVED")
        self.assertEqual(
            [row["event"] for row in self.client.get("/api/audit").get_json()],
            ["REQUEST_APPROVED"],
        )

    def test_bad_action_creates_no_audit_record(self):
        self.assertEqual(self.client.post(f"/api/approvals/{self.id}/other").status_code, 400)
        self.assertEqual(self.client.get("/api/audit").get_json(), [])
        self.assertEqual(self.client.get("/api/approvals").get_json()[0]["status"], "PENDING")
