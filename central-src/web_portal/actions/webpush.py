"""v139: Web Push (RFC 8030 + تشفير aes128gcm RFC 8291 + VAPID RFC 8292) بمكتبة cryptography فقط (بدون pywebpush). دوال نقية: التشفير والتوقيع بلا شبكة؛ الإرسال الوحيد `send()` (urllib، مهلة قصيرة).
أمان: endpoint لازم https وعلى نطاقات خدمات الدفع المعروفة فقط (منع SSRF)، والحمولة نص قصير بلا أي بيانات حسّاسة."""
import base64, json, os, re, struct, time, urllib.error, urllib.parse, urllib.request
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ENDPOINT_RE = re.compile(r"^https://([a-z0-9-]+\.)*(googleapis\.com|push\.apple\.com|push\.services\.mozilla\.com|notify\.windows\.com)/[\x21-\x7e]{1,500}$")
B64_RE = re.compile(r"^[A-Za-z0-9_-]{16,200}$")
VAPID_SUB = "https://app.mohammedai.tech"


def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64u(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def valid_sub(endpoint, p256dh, auth):
    try: return bool(ENDPOINT_RE.fullmatch(endpoint or "")) and len(unb64u(p256dh)) == 65 and len(unb64u(auth)) == 16 and bool(B64_RE.fullmatch(p256dh)) and bool(B64_RE.fullmatch(auth))
    except Exception: return False


def new_vapid():
    """زوج مفاتيح VAPID جديد: (private_b64u 32 بايت، public_b64u 65 بايت غير مضغوط)."""
    k = ec.generate_private_key(ec.SECP256R1()); n = k.private_numbers()
    pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return b64u(n.private_value.to_bytes(32, "big")), b64u(pub)


def _priv(priv_b64u): return ec.derive_private_key(int.from_bytes(unb64u(priv_b64u), "big"), ec.SECP256R1())


def encrypt(data, p256dh, auth, as_private=None, salt=None):
    """aes128gcm (RFC 8291) لسجل واحد. as_private/salt للاختبار بمتجه RFC فقط؛ الإنتاج عشوائي."""
    ua_pub = unb64u(p256dh); secret = unb64u(auth)
    k = as_private or ec.generate_private_key(ec.SECP256R1())
    as_pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub))
    ikm = HKDF(hashes.SHA256(), 32, secret, b"WebPush: info\x00" + ua_pub + as_pub).derive(shared)
    salt = salt or os.urandom(16)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    if len(data) > 3500: raise ValueError("payload_too_large")
    return salt + struct.pack(">IB", 4096, 65) + as_pub + AESGCM(cek).encrypt(nonce, data + b"\x02", None)


def vapid_auth(endpoint, priv_b64u, pub_b64u, now=None, sub=VAPID_SUB):
    u = urllib.parse.urlsplit(endpoint); aud = "%s://%s" % (u.scheme, u.netloc)
    seg = lambda o: b64u(json.dumps(o, separators=(",", ":")).encode())
    signing = (seg({"typ": "JWT", "alg": "ES256"}) + "." + seg({"aud": aud, "exp": int(now or time.time()) + 12 * 3600, "sub": sub})).encode()
    r, s = decode_dss_signature(_priv(priv_b64u).sign(signing, ec.ECDSA(hashes.SHA256())))
    return "vapid t=%s.%s, k=%s" % (signing.decode(), b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big")), pub_b64u)


def build(sub, payload, priv, pub, now=None):
    """(endpoint, headers, body) جاهز للـPOST. payload dict → JSON UTF-8."""
    if not valid_sub(sub.get("endpoint"), sub.get("p256dh"), sub.get("auth")): raise ValueError("bad_subscription")
    body = encrypt(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), sub["p256dh"], sub["auth"])
    return sub["endpoint"], {"Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "TTL": "86400", "Urgency": "high", "Authorization": vapid_auth(sub["endpoint"], priv, pub, now)}, body


def send(sub, payload, priv, pub, timeout=10):
    """يرجع (status, gone): gone=True لو الاشتراك انتهى (404/410) ← نحذفه. أي خطأ شبكة = (0, False)."""
    ep, h, body = build(sub, payload, priv, pub)
    try:
        with urllib.request.urlopen(urllib.request.Request(ep, data=body, headers=h, method="POST"), timeout=timeout) as r: return r.status, False
    except urllib.error.HTTPError as e: return e.code, e.code in (404, 410)
    except Exception: return 0, False
