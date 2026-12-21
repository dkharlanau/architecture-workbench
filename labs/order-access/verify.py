"""Optional local transport and signed-token check. No listener, issuer service or saved tokens."""
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import socket
import ssl
from tempfile import TemporaryDirectory
import time
import uuid

import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

import lab

ISSUER = "https://issuer.example.invalid"
AUDIENCE = "https://orders.example.invalid"


def key():
    return ec.generate_private_key(ec.SECP256R1())


def certificate(name, private, ca=None, signer=None):
    """Issue short-lived lab certificates under a new test root on every run."""
    now = datetime.now(timezone.utc)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    cert = (x509.CertificateBuilder().subject_name(subject).public_key(private.public_key())
            .issuer_name(ca.subject if ca else subject).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.BasicConstraints(ca=ca is None, path_length=None), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(private.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key((signer or private).public_key()),
                           critical=False))
    if ca is None:
        cert = cert.add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False),
                                  critical=True)
    else:
        purpose = ExtendedKeyUsageOID.SERVER_AUTH if name == "localhost" else ExtendedKeyUsageOID.CLIENT_AUTH
        cert = cert.add_extension(x509.ExtendedKeyUsage([purpose]), critical=False)
        cert = cert.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    return cert.sign(signer or private, hashes.SHA256())


def fingerprint(der):
    return urlsafe_b64encode(sha256(der).digest()).rstrip(b"=").decode("ascii")


def contexts(folder):
    root = key()
    ca = certificate("Workbench test CA", root)
    contexts, enrolled = {}, {}
    for name in ("localhost", *lab.CLIENTS, None):
        server = name == "localhost"
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(cadata=ca.public_bytes(serialization.Encoding.PEM).decode())
        if name:
            private = key()
            cert = certificate(name, private, ca, root)
            bundle = folder / "ephemeral.pem"
            bundle.touch(mode=0o600)
            try:
                bundle.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + private.private_bytes(
                    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
                ctx.load_cert_chain(bundle)
            finally:
                bundle.unlink()
            if not server:
                enrolled[name] = fingerprint(cert.public_bytes(serialization.Encoding.DER))
        contexts[name] = ctx
    return contexts, enrolled


def issue(case, signing, enrolled):
    """Synthetic issuer fixture. No OAuth grant or network endpoint is involved."""
    now = int(time.time())
    client = case["client"]
    claims = dict(iss=ISSUER, aud=AUDIENCE, sub=client, client_id=client, scope=case["scope"],
                  exp=now + 300, iat=now, jti=str(uuid.uuid4()), cnf={"x5t#S256": enrolled[client]})
    kind = case["token"]
    if kind == "expired":
        claims.update(iat=now - 600, exp=now - 300)
    elif kind == "wrong audience":
        claims["aud"] = "https://billing.example.invalid"
    elif kind == "wrong issuer":
        claims["iss"] = "https://other.example.invalid"
    elif kind == "missing binding":
        del claims["cnf"]
    return jwt.encode(claims, key() if kind == "untrusted signature" else signing,
                      algorithm="ES256", headers={"typ": "JWT" if kind == "wrong type" else "at+jwt"})


def validate(encoded, public, peer_cert, enrolled):
    """Verify the issuer key and token profile, then compare the actual peer certificate."""
    peer = next((name for name, thumb in enrolled.items() if thumb == peer_cert), None)
    try:
        result = jwt.decode_complete(encoded, public, algorithms=["ES256"], issuer=ISSUER, audience=AUDIENCE,
                                     options={"require": ["exp", "iat", "jti", "sub", "client_id", "cnf"]})
    except jwt.InvalidTokenError:
        return peer, None, None
    claims = result["payload"]
    client = claims["client_id"]
    if (result["header"].get("typ") not in ("at+jwt", "application/at+jwt")
            or not isinstance(client, str) or client != claims["sub"] or client not in enrolled
            or not isinstance(claims["cnf"], dict) or claims["cnf"].get("x5t#S256") != enrolled[client]):
        return peer, None, None
    # decide() requires peer == client. Both names refer to the same pinned certificate then.
    return peer, client, claims.get("scope")


def exchange(server, client, encoded, public, enrolled):
    """Two TLS endpoints on a private socket pair. Frame the one test message with a newline."""
    def receive(sock):
        with server.wrap_socket(sock, server_side=True) as tls:
            peer_cert = fingerprint(tls.getpeercert(binary_form=True))
            with tls.makefile("rb") as stream:
                token = stream.readline(8192).rstrip(b"\n")
            return validate(token, public, peer_cert, enrolled)

    with ThreadPoolExecutor(max_workers=1) as worker:
        left, right = socket.socketpair()
        with left, right:
            left.settimeout(5)
            right.settimeout(5)
            result = worker.submit(receive, left)
            try:
                with client.wrap_socket(right, server_hostname="localhost") as tls:
                    tls.sendall(encoded.encode("ascii") + b"\n")
                    return result.result(timeout=6)
            except (BrokenPipeError, ConnectionResetError):
                # A missing client certificate can close the socket before the write.
                return result.result(timeout=6)


def check():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        endpoints, enrolled = contexts(folder)
        signing = key()
        verified = {}
        for name, case in lab.CASES.items():
            try:
                verified[name] = exchange(endpoints["localhost"], endpoints[case["peer"]],
                                          issue(case, signing, enrolled), signing.public_key(), enrolled)
            except ssl.SSLError as error:
                if name != "missing" or error.reason != "PEER_DID_NOT_RETURN_A_CERTIFICATE":
                    raise
                verified[name] = (None, None, None)
            else:
                if name == "missing":
                    raise AssertionError("Missing certificate did not stop the handshake")
        for name in ("fixtures", "verified"):
            (folder / name).mkdir()
        expected = lab.simulate(folder / "fixtures")
        actual = lab.simulate(folder / "verified", verified)
        if (actual["runs"], actual["repeat"]) != (expected["runs"], expected["repeat"]):
            raise AssertionError("Transport or token results differ from the policy fixtures")
        for name in lab.CASES:
            row = next(r for r in actual["runs"] if r["case"] == name and
                       r["action"] == "release" and r["order"] == "R17")
            print(f"{name:12} {row['decision']}")
        print(f"TLS 1.3 and signed JWTs · {len(actual['runs'])} decisions matched · "
              f"repeat writes {actual['repeat']['writes']}")


if __name__ == "__main__":
    check()
