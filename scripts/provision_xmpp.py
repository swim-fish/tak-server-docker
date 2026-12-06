#!/usr/bin/env python3
"""Create the certificates and accounts of the optional XMPP service for TAK Chat.

The XMPP service has its own certificate chains. They are separate from the TAK CA:

  ecdsa  root CA and server key on P-384, signed with SHA-384 (CNSA 1.0)
  mldsa  root CA and server key with ML-DSA-87 (CNSA 2.0 target; needs OpenSSL 3.5)
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

from bootstrap_local import dns_name


PROJECT = Path(__file__).resolve().parents[1]
RUNTIME = PROJECT / "runtime"
XMPP_PKI = RUNTIME / "pki" / "xmpp"
CA = XMPP_PKI / "ca"
SERVER = XMPP_PKI / "server"
SECRETS = RUNTIME / "secrets"
PACKAGES = RUNTIME / "packages" / "xmpp"
SERVICE = "tak-xmpp"
ACCOUNT = re.compile(r"[a-z0-9][a-z0-9._-]{1,62}")
CHAINS = {
    "ecdsa": {"key": ("-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-384",
                      "-pkeyopt", "ec_param_enc:named_curve"), "digest": ("-sha384",)},
    "mldsa": {"key": ("-algorithm", "ML-DSA-87"), "digest": ()},
}


def run(*args: str, env: dict[str, str] | None = None, capture: bool = False) -> str:
    result = subprocess.run(args, check=True, env=env, text=True,
                            capture_output=capture, cwd=PROJECT)
    return result.stdout if capture else ""


def tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise SystemExit(f"{name} must be available on PATH")
    return path


def write_secret(path: Path, value: str) -> None:
    """Create a secret file for the owner only. The call fails if the file exists."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="ascii") as output:
        output.write(value + "\n")


def secret(name: str) -> str:
    path = SECRETS / name
    if not path.is_file():
        write_secret(path, secrets.token_urlsafe(30))
        print(f"created runtime/secrets/{name}")
    return path.read_text(encoding="ascii").strip()


def issue_chain(openssl: str, chain: str, domain: str) -> None:
    root_key, root_cert = CA / f"{chain}-root-ca.key.pem", CA / f"{chain}-root-ca.crt.pem"
    key, fullchain = SERVER / f"{chain}-key.pem", SERVER / f"{chain}-fullchain.pem"
    outputs = (root_key, root_cert, key, fullchain)
    present = [path.exists() for path in outputs]
    if all(present):
        print(f"{chain}: certificate chain exists; nothing to do")
        return
    if any(present):
        raise SystemExit(f"{chain}: certificate files are incomplete; inspect {XMPP_PKI} before retrying")
    spec = CHAINS[chain]
    env = os.environ.copy()
    env["XMPP_ROOT_PASS"] = secret("xmpp_root_ca_password")
    CA.mkdir(parents=True, exist_ok=True)
    SERVER.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"xmpp-{chain}-", dir=XMPP_PKI) as stage_name:
        stage = Path(stage_name)
        ext = stage / "ext.cnf"
        ext.write_text(
            "[root_ext]\nbasicConstraints=critical,CA:TRUE,pathlen:0\n"
            "keyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n"
            "[leaf_ext]\nbasicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n"
            "subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid,issuer\n"
            f"subjectAltName=DNS:{domain},DNS:conference.{domain}\n", encoding="ascii")
        new_root_key, new_root = stage / "root.key.pem", stage / "root.crt.pem"
        new_key, csr, cert = stage / "server.key.pem", stage / "server.csr.pem", stage / "server.crt.pem"
        run(openssl, "genpkey", *spec["key"], "-aes-256-cbc", "-pass", "env:XMPP_ROOT_PASS",
            "-out", str(new_root_key), env=env)
        run(openssl, "req", "-new", "-x509", *spec["digest"], "-days", "3650",
            "-key", str(new_root_key), "-passin", "env:XMPP_ROOT_PASS",
            "-subj", f"/C=TW/O=TAK Local/OU=XMPP/CN=TAK Local XMPP Root CA ({chain})",
            "-config", str(ext), "-extensions", "root_ext", "-out", str(new_root), env=env)
        # Prosody reads the server key at start, so the key has no passphrase.
        run(openssl, "genpkey", *spec["key"], "-out", str(new_key), env=env)
        run(openssl, "req", "-new", *spec["digest"], "-key", str(new_key),
            "-subj", f"/C=TW/O=TAK Local/OU=XMPP/CN={domain}", "-out", str(csr), env=env)
        run(openssl, "x509", "-req", *spec["digest"], "-days", "730", "-in", str(csr),
            "-CA", str(new_root), "-CAkey", str(new_root_key), "-passin", "env:XMPP_ROOT_PASS",
            "-CAcreateserial", "-extfile", str(ext), "-extensions", "leaf_ext",
            "-out", str(cert), env=env)
        run(openssl, "verify", "-purpose", "sslserver", "-CAfile", str(new_root), str(cert), env=env)
        os.replace(new_root_key, root_key)
        os.replace(new_root, root_cert)
        os.replace(new_key, key)
        os.chmod(root_key, 0o600)
        os.chmod(key, 0o600)
        fullchain.write_bytes(cert.read_bytes())
    print(f"{chain}: issued the root CA and the server certificate for {domain}")


def truststore(chain: str) -> None:
    """Write the PKCS #12 truststore that TAK Chat imports."""
    target = PACKAGES / f"xmpp-truststore-{chain}.p12"
    if target.exists():
        return
    keytool = tool("keytool")
    env = os.environ.copy()
    env["XMPP_TRUST_PASS"] = secret("xmpp_truststore_password")
    PACKAGES.mkdir(parents=True, exist_ok=True)
    run(keytool, "-importcert", "-noprompt", "-alias", f"xmpp-root-{chain}",
        "-file", str(CA / f"{chain}-root-ca.crt.pem"), "-keystore", str(target),
        "-storetype", "PKCS12", "-storepass:env", "XMPP_TRUST_PASS", env=env)
    print(f"{chain}: wrote runtime/packages/xmpp/{target.name}")


def prepare(args: argparse.Namespace) -> None:
    openssl = tool("openssl")
    issue_chain(openssl, "ecdsa", args.domain)
    truststore("ecdsa")
    if args.mldsa:
        issue_chain(openssl, "mldsa", args.domain)
    print("prepared; next: docker compose --profile xmpp up -d tak-xmpp")


def user(args: argparse.Namespace) -> None:
    if not ACCOUNT.fullmatch(args.name):
        raise SystemExit("The account name must be 2-63 lowercase letters, digits, dots, dashes or underscores")
    password_file = SECRETS / f"xmpp_user_{args.name}"
    if password_file.exists():
        raise SystemExit(f"runtime/secrets/{password_file.name} exists; the account was created before")
    password = secrets.token_urlsafe(18)
    run(tool("docker"), "compose", "--profile", "xmpp", "exec", "-T", SERVICE,
        "prosodyctl", "register", args.name, args.domain, password)
    write_secret(password_file, password)
    print(f"created {args.name}@{args.domain}; the password is in runtime/secrets/{password_file.name}")


def ldap_env(bind_password: str) -> str:
    """Content of the env file that gives Prosody the directory bind password."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", bind_password):
        raise SystemExit("The directory bind password has characters an env file cannot hold")
    return f"XMPP_LDAP_BIND_PASSWORD={bind_password}"


def ldap(_: argparse.Namespace) -> None:
    """Prepare the files for XMPP_AUTH=ldap. The TAK directory must be prepared first."""
    root = RUNTIME / "pki" / "ldap" / "root-ca.pem"
    bind = SECRETS / "ldap_bind_password"
    if not root.is_file() or not bind.is_file():
        raise SystemExit("Prepare the TAK directory first: scripts/manage_tak_ldap.py prepare")
    SERVER.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root, SERVER / "ldap-root-ca.pem")
    target = SECRETS / "xmpp-ldap.env"
    target.unlink(missing_ok=True)
    write_secret(target, ldap_env(bind.read_text(encoding="ascii").strip()))
    print("prepared; set XMPP_AUTH=ldap in .env, then: "
          "docker compose --profile ldap --profile xmpp up -d tak-xmpp")


def ldap_password(args: argparse.Namespace) -> None:
    """Give a directory user a password, for TAK Server and XMPP logins."""
    if not ACCOUNT.fullmatch(args.name):
        raise SystemExit("The account name must be 2-63 lowercase letters, digits, dots, dashes or underscores")
    password_file = SECRETS / f"ldap_user_{args.name}"
    if password_file.exists():
        raise SystemExit(f"runtime/secrets/{password_file.name} exists; the password was set before")
    password = secrets.token_urlsafe(18)
    script = ('ldappasswd -x -D "cn=$LDAP_ADMIN,$LDAP_BASE_DN" -y <(printf %s "$LDAP_ADMIN_PASSWORD") '
              f'-H ldapi:/// -T <(cat) "uid={args.name},ou=People,$LDAP_BASE_DN"')
    subprocess.run([tool("docker"), "compose", "--profile", "ldap", "exec", "-T", "tak-ldap",
                    "bash", "-c", script], check=True, input=password, text=True, cwd=PROJECT)
    write_secret(password_file, password)
    print(f"set the directory password of {args.name}; it is in runtime/secrets/{password_file.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare", help="issue the certificate chains and the truststore")
    prepare_parser.add_argument("--domain", type=dns_name, default="takbox.local")
    prepare_parser.add_argument("--mldsa", action="store_true",
                                help="also issue the ML-DSA-87 chain for the cnsa2 profile")
    prepare_parser.set_defaults(run=prepare)
    user_parser = commands.add_parser("user", help="create an account in the running service")
    user_parser.add_argument("name")
    user_parser.add_argument("--domain", type=dns_name, default="takbox.local")
    user_parser.set_defaults(run=user)
    ldap_parser = commands.add_parser("ldap", help="prepare the files for XMPP_AUTH=ldap")
    ldap_parser.set_defaults(run=ldap)
    password_parser = commands.add_parser(
        "ldap-password", help="give a user of the TAK directory a password")
    password_parser.add_argument("name")
    password_parser.set_defaults(run=ldap_password)
    args = parser.parse_args()
    args.run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
