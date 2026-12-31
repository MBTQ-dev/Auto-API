import asyncio
import unittest
from datetime import datetime, timedelta

from services.deafauth import DeafAuthService
from services.sovereignty import SovereigntyService


class SovereigntyTests(unittest.TestCase):
    def test_grant_authorization_and_revocation(self):
        async def run():
            service = SovereigntyService()
            grant = await service.grant(
                username="alice",
                partner_id="mbtq",
                scopes=["code.generate"],
                purpose="Generate a requested integration",
                expires_at=datetime.utcnow() + timedelta(hours=1),
            )

            self.assertTrue(await service.authorize(
                "alice", "mbtq", "code.generate", "Generate a requested integration"
            ))
            self.assertFalse(await service.authorize(
                "alice", "mbtq", "deployment.create", "Generate a requested integration"
            ))

            revoked = await service.revoke("alice", "mbtq")
            self.assertEqual(len(revoked), 1)
            self.assertFalse(await service.authorize(
                "alice", "mbtq", "code.generate", "Generate a requested integration"
            ))
            self.assertEqual(grant["partner_id"], "mbtq")

            audit = await service.list_audit("alice")
            self.assertIn("consent.denied", [event["action"] for event in audit])

        asyncio.run(run())


class DeafAuthTests(unittest.TestCase):
    def test_password_registration_and_verification(self):
        async def run():
            service = DeafAuthService()
            first = await service.authenticate("alice", "correct-password")
            second = await service.authenticate("alice", "wrong-password")

            self.assertTrue(first["success"])
            self.assertFalse(second["success"])
            verified = await service.verify_token(first["token"])
            self.assertEqual(verified["username"], "alice")
            self.assertNotIn("password_hash", verified)
            self.assertNotIn("password_salt", verified)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
