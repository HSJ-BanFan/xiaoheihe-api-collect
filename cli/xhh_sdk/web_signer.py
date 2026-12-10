"""Pure-Python Web signer for Xiaoheihe (Heybox) Web/Creator platform.

Completely independent of Android SO, Java, JAR, or Unidbg.
Reconstructed from Xiaoheihe Creator SPA bundle (index-BQ64EhAG.js, plus
_rnd v16 AES-256-GCM from index-D08NEs77.js / index-Txloz8Vn.js).

Provides:
- Web lightweight quadruple generation (_time, nonce, hkey, _rnd)
- Tencent COS V5 upload authorization
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import random
import re
import struct
import time

R_CHARSET = "AB45STUVWZEFGJ6CH01D237IXYPQRKLMN89"
RND_KEY = "Z7mFG4tQp9Ws2LxB8H"
RND16_KEY = base64.b64decode("HFFSTsqmvG3uGxPNXDQW+1VARfqgG4nT6LS1PX7F8NQ=")
RND16_AAD = b"heybox-rnd:v16"
V16_RND_ROUTES = frozenset({"/bbs/app/api/link/post", "/bbs/app/api/video-link/post"})
NONCE_CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

_AES_SBOX = (
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
)
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _xtime(a: int) -> int:
    return ((a << 1) ^ 0x1B) & 0xFF if (a & 0x80) else (a << 1)


def _aes256_expand(key: bytes) -> list[bytes]:
    rk = list(key)
    i = 8
    while len(rk) < 240:
        t = rk[-4:]
        if i % 8 == 0:
            t = [_AES_SBOX[t[1]] ^ _AES_RCON[i // 8 - 1], _AES_SBOX[t[2]], _AES_SBOX[t[3]], _AES_SBOX[t[0]]]
        elif i % 8 == 4:
            t = [_AES_SBOX[b] for b in t]
        for j in range(4):
            rk.append(rk[-32] ^ t[j])
        i += 1
    return [bytes(rk[k:k + 16]) for k in range(0, 240, 16)]


def _aes256_block(block: bytes, rks: list[bytes]) -> bytes:
    s = [block[i] ^ rks[0][i] for i in range(16)]
    for rnd in range(1, 15):
        s = [_AES_SBOX[b] for b in s]
        s = [
            s[0], s[5], s[10], s[15],
            s[4], s[9], s[14], s[3],
            s[8], s[13], s[2], s[7],
            s[12], s[1], s[6], s[11],
        ]
        if rnd < 14:
            ns = [0] * 16
            for c in range(4):
                a0, a1, a2, a3 = s[4 * c:4 * c + 4]
                t = a0 ^ a1 ^ a2 ^ a3
                ns[4 * c] = a0 ^ t ^ _xtime(a0 ^ a1)
                ns[4 * c + 1] = a1 ^ t ^ _xtime(a1 ^ a2)
                ns[4 * c + 2] = a2 ^ t ^ _xtime(a2 ^ a3)
                ns[4 * c + 3] = a3 ^ t ^ _xtime(a3 ^ a0)
            s = ns
        rk = rks[rnd]
        s = [s[i] ^ rk[i] for i in range(16)]
    return bytes(s)


def _gf_mul(x: int, y: int) -> int:
    z = 0
    v = y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= v
        v = ((v >> 1) ^ (0xE1 << 120)) if (v & 1) else (v >> 1)
    return z


def _ghash(h: int, aad: bytes, ct: bytes) -> bytes:
    y = 0
    for data in (aad, ct):
        for off in range(0, len(data), 16):
            blk = data[off:off + 16].ljust(16, b"\x00")
            y = _gf_mul(y ^ int.from_bytes(blk, "big"), h)
    lengths = struct.pack(">QQ", len(aad) * 8, len(ct) * 8)
    y = _gf_mul(y ^ int.from_bytes(lengths, "big"), h)
    return y.to_bytes(16, "big")


def _aes256_gcm_encrypt(key: bytes, iv: bytes, plaintext: bytes, aad: bytes) -> bytes:
    """Pure-Python AES-256-GCM (NIST SP 800-38D) with zero external dependencies."""
    rks = _aes256_expand(key)
    h = int.from_bytes(_aes256_block(b"\x00" * 16, rks), "big")
    j0 = iv + b"\x00\x00\x00\x01"
    ctr = 2
    ct = bytearray()
    for off in range(0, len(plaintext), 16):
        ks = _aes256_block(iv + struct.pack(">I", ctr), rks)
        ct.extend(a ^ b for a, b in zip(plaintext[off:off + 16], ks))
        ctr += 1
    ct_bytes = bytes(ct)
    s_tag = _aes256_block(j0, rks)
    tag = bytes(a ^ b for a, b in zip(_ghash(h, aad, ct_bytes), s_tag))
    return ct_bytes + tag


def _ty(e: int) -> int:
    return ((e << 1) ^ 27) & 255 if (e & 128) else (e << 1)


def _da(e: int) -> int:
    return _ty(e) ^ e


def _vs(e: int) -> int:
    return _da(_ty(e))


def _dol_c(e: int) -> int:
    return _vs(_da(_ty(e)))


def _dl(e: int) -> int:
    return _dol_c(e) ^ _vs(e) ^ _da(e)


def _mix_columns(e: list[int]) -> list[int]:
    t = [0, 0, 0, 0]
    t[0] = _dl(e[0]) ^ _dol_c(e[1]) ^ _vs(e[2]) ^ _da(e[3])
    t[1] = _da(e[0]) ^ _dl(e[1]) ^ _dol_c(e[2]) ^ _vs(e[3])
    t[2] = _vs(e[0]) ^ _da(e[1]) ^ _dl(e[2]) ^ _dol_c(e[3])
    t[3] = _dol_c(e[0]) ^ _vs(e[1]) ^ _da(e[2]) ^ _dl(e[3])
    e[0], e[1], e[2], e[3] = t[0], t[1], t[2], t[3]
    return e


def _tw(s: str, charset: str, n: int) -> str:
    sub = charset[:n]
    return "".join(sub[ord(ch) % len(sub)] for ch in s)


def _rw(s: str, charset: str) -> str:
    return "".join(charset[ord(ch) % len(charset)] for ch in s)


def _interleave(arr: list[str]) -> str:
    max_len = max(len(s) for s in arr)
    out = []
    for i in range(max_len):
        for s in arr:
            if i < len(s):
                out.append(s[i])
    return "".join(out)


def calc_hkey(path: str, timestamp: int, nonce: str) -> str:
    """Compute web hkey according to Creator SPA Ow.g logic."""
    clean_path = "/" + "/".join(p for p in path.split("/") if p) + "/"
    t_val = timestamp + 1  # Ow.g uses t + 1
    part_t = _tw(str(t_val), R_CHARSET, -2)
    part_path = _rw(clean_path, R_CHARSET)
    part_nonce = _rw(nonce, R_CHARSET)
    interleaved = _interleave([part_t, part_path, part_nonce])[:20]
    digest = hashlib.md5(interleaved.encode("utf-8")).hexdigest()

    last6 = [ord(ch) for ch in digest[-6:]]
    transformed = _mix_columns(last6)
    u_val = sum(transformed) % 100
    u_str = f"{u_val:02d}"
    l_str = _tw(digest[:5], R_CHARSET, -4)
    return l_str + u_str


def calc_rnd(nonce: str, timestamp: int) -> str:
    """Compute web _rnd (HMAC-SHA256 with fixed secret key)."""
    time_nonce = f"{timestamp}:{nonce}"
    msg = (RND_KEY + nonce + time_nonce).encode("utf-8")
    sig = hmac.new(RND_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return "15:" + sig


def _normalize_pathname(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    return "/" + "/".join(parts) + ("/" if parts else "")


def calc_rnd_v16(timestamp: int, nonce: str, pathname: str, *, iv: bytes | None = None) -> str:
    """Compute web _rnd v16 (AES-256-GCM over [time, nonce, pathname/]) from Creator SPA B$."""
    clean_path = _normalize_pathname(pathname)
    if not re.fullmatch(r"[0-9A-F]{32}", nonce):
        raise ValueError("RND16 nonce must be 32 uppercase hex characters")
    nonce_iv = os.urandom(12) if iv is None else iv
    if len(nonce_iv) != 12:
        raise ValueError("RND16 IV must be 12 bytes")
    plaintext = json.dumps([str(timestamp), nonce, clean_path], separators=(",", ":")).encode("utf-8")
    ct_tag = _aes256_gcm_encrypt(RND16_KEY, nonce_iv, plaintext, RND16_AAD)
    encoded = base64.urlsafe_b64encode(nonce_iv + ct_tag).decode("ascii").rstrip("=")
    return "16:" + encoded


def generate_nonce(length: int = 32) -> str:
    return "".join(random.choice(NONCE_CHARS) for _ in range(length))


def generate_hex_nonce() -> str:
    return os.urandom(16).hex().upper()


def sign_web_request(path: str, timestamp: int | None = None, nonce: str | None = None) -> dict[str, str]:
    """Produce the pure Web quadruple dict: _time, nonce, hkey, _rnd, version."""
    now = int(timestamp if timestamp is not None else time.time())
    clean_route = "/" + "/".join(p for p in path.split("/") if p)
    is_v16 = clean_route in V16_RND_ROUTES
    rnd_nonce = nonce or (generate_hex_nonce() if is_v16 else generate_nonce())
    hkey = calc_hkey(path, now, rnd_nonce)
    rnd = calc_rnd_v16(now, rnd_nonce, path) if is_v16 else calc_rnd(rnd_nonce, now)
    return {
        "_time": str(now),
        "nonce": rnd_nonce,
        "hkey": hkey,
        "_rnd": rnd,
        "version": "999.0.4",
    }
