"""Pure-logic checks for the XMPP provisioning helper."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import provision_xmpp as xmpp  # noqa: E402

PROJECT = Path(__file__).resolve().parents[2]


class ProvisionXmppTests(unittest.TestCase):
    def test_account_names(self) -> None:
        for name in ("atak1", "pc.1", "squad_a-2"):
            self.assertIsNotNone(xmpp.ACCOUNT.fullmatch(name))
        for name in ("a", "Atak1", "user@host", "-lead", "a b", "x" * 64):
            self.assertIsNone(xmpp.ACCOUNT.fullmatch(name))

    def test_ecdsa_chain_uses_p384_and_sha384(self) -> None:
        spec = xmpp.CHAINS["ecdsa"]
        self.assertIn("ec_paramgen_curve:P-384", spec["key"])
        self.assertEqual(spec["digest"], ("-sha384",))

    def test_mldsa_chain_uses_mldsa87(self) -> None:
        self.assertIn("ML-DSA-87", xmpp.CHAINS["mldsa"]["key"])

    def test_container_mount_excludes_the_ca_key(self) -> None:
        self.assertEqual(xmpp.SERVER.parent, xmpp.CA.parent)
        self.assertNotEqual(xmpp.SERVER, xmpp.CA)
        compose = (PROJECT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("./runtime/pki/xmpp/server:/certs:ro", compose)
        self.assertNotIn("./runtime/pki/xmpp:/", compose)

    def test_profiles_in_the_prosody_config(self) -> None:
        config = (PROJECT / "config" / "xmpp" / "prosody.cfg.lua").read_text(encoding="utf-8")
        for text in ('cnsa1 = {', '["pq-hybrid"] = {', 'cnsa2 = {', '"MLKEM1024"',
                     'ciphersuites = "TLS_AES_256_GCM_SHA384"', "c2s_require_encryption = true"):
            self.assertIn(text, config)

    def test_ldap_env_holds_only_the_bind_password(self) -> None:
        self.assertEqual(xmpp.ldap_env("Abc-123_x"), "XMPP_LDAP_BIND_PASSWORD=Abc-123_x")
        for bad in ("", "a b", "a\nB=1", "a$b", 'a"b'):
            with self.assertRaises(SystemExit):
                xmpp.ldap_env(bad)

    def test_ldap_mode_in_the_service_files(self) -> None:
        config = (PROJECT / "config" / "xmpp" / "prosody.cfg.lua").read_text(encoding="utf-8")
        for text in ('ldap_mode = "bind"', 'ldap_server = "ldaps://tak-ldap:636"',
                     'Lua.os.getenv("XMPP_LDAP_BIND_PASSWORD")'):
            self.assertIn(text, config)
        compose = (PROJECT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("OPENSSL_CONF: /etc/prosody/openssl-${XMPP_AUTH:-internal}.cnf", compose)
        limit = "SignatureAlgorithms = ecdsa_secp384r1_sha384:mldsa87"
        internal = (PROJECT / "config" / "xmpp" / "openssl-internal.cnf").read_text(encoding="utf-8")
        self.assertIn(limit + "\n", internal)
        self.assertNotIn("rsa", internal.split("[system_default_sect]")[1])
        self.assertIn(limit + ":rsa_", (PROJECT / "config" / "xmpp" / "openssl-ldap.cnf").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
