#!/usr/bin/env python3
"""AES-256 in Galois/Counter Mode (AES-256-GCM), encryption only. Standard library only.

This is the published standard, written out plainly so the tracker needs nothing installed:
AES from FIPS 197 and GCM from NIST SP 800-38D. Nothing here is a new design. It is used in one
place: locking the admin page before it is written into a website folder. The browser unlocks
that page with its own built-in AES-GCM, so the two have to agree bit for bit.

Check it against the specification's own test cases at any time:

    python3 gcm.py

Every line should say "ok". crm.py runs the same check before it locks anything and refuses to
write a page if a single case fails.
"""
import sys

# ---------------------------------------------------------------- AES (FIPS 197)

def _rotl8(x, n):
    return ((x << n) | (x >> (8 - n))) & 0xFF


def _build_sbox():
    """The AES substitution table: the inverse in GF(2^8), then the affine step (FIPS 197, 5.1.1)."""
    box = [0] * 256
    p = q = 1
    while True:
        p = (p ^ (p << 1) ^ (0x1B if p & 0x80 else 0)) & 0xFF      # p times 3
        q ^= q << 1                                                 # q divided by 3
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        box[p] = q ^ _rotl8(q, 1) ^ _rotl8(q, 2) ^ _rotl8(q, 3) ^ _rotl8(q, 4) ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box


def _xtime(a):
    """Multiply by x in GF(2^8)."""
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


SBOX = _build_sbox()

# One round of SubBytes, ShiftRows and MixColumns as four lookup tables (the usual fast form).
_T0 = [(_xtime(s) << 24) | (s << 16) | (s << 8) | (_xtime(s) ^ s) for s in SBOX]
_T1 = [((t >> 8) | (t << 24)) & 0xFFFFFFFF for t in _T0]
_T2 = [((t >> 16) | (t << 16)) & 0xFFFFFFFF for t in _T0]
_T3 = [((t >> 24) | (t << 8)) & 0xFFFFFFFF for t in _T0]


def _sub_word(w):
    return (SBOX[w >> 24] << 24) | (SBOX[(w >> 16) & 255] << 16) | (SBOX[(w >> 8) & 255] << 8) | SBOX[w & 255]


def expand_key(key):
    """The 60 round-key words for a 256-bit key (FIPS 197, 5.2)."""
    if len(key) != 32:
        raise ValueError("the key must be 32 bytes")
    w = [int.from_bytes(key[i:i + 4], "big") for i in range(0, 32, 4)]
    rcon = 1
    for i in range(8, 60):
        t = w[i - 1]
        if i % 8 == 0:
            t = _sub_word(((t << 8) | (t >> 24)) & 0xFFFFFFFF) ^ (rcon << 24)
            rcon = _xtime(rcon)
        elif i % 8 == 4:
            t = _sub_word(t)
        w.append(w[i - 8] ^ t)
    return w


def encrypt_block(rk, block):
    """Encrypt one 16-byte block with the round keys from expand_key. Returns it as one big number."""
    s0 = int.from_bytes(block[0:4], "big") ^ rk[0]
    s1 = int.from_bytes(block[4:8], "big") ^ rk[1]
    s2 = int.from_bytes(block[8:12], "big") ^ rk[2]
    s3 = int.from_bytes(block[12:16], "big") ^ rk[3]
    T0, T1, T2, T3 = _T0, _T1, _T2, _T3
    for r in range(4, 56, 4):                                       # rounds 1 to 13
        t0 = T0[s0 >> 24] ^ T1[(s1 >> 16) & 255] ^ T2[(s2 >> 8) & 255] ^ T3[s3 & 255] ^ rk[r]
        t1 = T0[s1 >> 24] ^ T1[(s2 >> 16) & 255] ^ T2[(s3 >> 8) & 255] ^ T3[s0 & 255] ^ rk[r + 1]
        t2 = T0[s2 >> 24] ^ T1[(s3 >> 16) & 255] ^ T2[(s0 >> 8) & 255] ^ T3[s1 & 255] ^ rk[r + 2]
        t3 = T0[s3 >> 24] ^ T1[(s0 >> 16) & 255] ^ T2[(s1 >> 8) & 255] ^ T3[s2 & 255] ^ rk[r + 3]
        s0, s1, s2, s3 = t0, t1, t2, t3
    S = SBOX                                                        # round 14 has no MixColumns
    o0 = ((S[s0 >> 24] << 24) | (S[(s1 >> 16) & 255] << 16) | (S[(s2 >> 8) & 255] << 8) | S[s3 & 255]) ^ rk[56]
    o1 = ((S[s1 >> 24] << 24) | (S[(s2 >> 16) & 255] << 16) | (S[(s3 >> 8) & 255] << 8) | S[s0 & 255]) ^ rk[57]
    o2 = ((S[s2 >> 24] << 24) | (S[(s3 >> 16) & 255] << 16) | (S[(s0 >> 8) & 255] << 8) | S[s1 & 255]) ^ rk[58]
    o3 = ((S[s3 >> 24] << 24) | (S[(s0 >> 16) & 255] << 16) | (S[(s1 >> 8) & 255] << 8) | S[s2 & 255]) ^ rk[59]
    return (o0 << 96) | (o1 << 64) | (o2 << 32) | o3


# ---------------------------------------------------------------- GCM (NIST SP 800-38D)

_R = 0xE1 << 120


def _gf_mul(x, y):
    """Multiply two 128-bit blocks in GF(2^128), bits numbered the way the standard does (6.3)."""
    z, v = 0, y
    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v
        v = (v >> 1) ^ _R if v & 1 else v >> 1
    return z


def _ghash(h, aad, ct):
    y = 0
    for data in (aad, ct):
        for i in range(0, len(data), 16):
            y = _gf_mul(y ^ int.from_bytes(data[i:i + 16].ljust(16, b"\x00"), "big"), h)
    return _gf_mul(y ^ ((len(aad) * 8) << 64) ^ (len(ct) * 8), h)


def encrypt(key, nonce, plaintext, aad=b""):
    """AES-256-GCM. Returns the ciphertext with the 16-byte tag on the end, the layout a browser's
    built-in decrypt expects. The key is 32 bytes and the nonce 12 bytes, and a nonce must never be
    used twice with the same key."""
    if len(nonce) != 12:
        raise ValueError("the nonce must be 12 bytes")
    if len(plaintext) > 2 ** 30:
        raise ValueError("too much to lock in one go")
    rk = expand_key(key)
    h = encrypt_block(rk, bytes(16))
    out = bytearray()
    counter = 2                                                     # block 1 is kept for the tag
    for i in range(0, len(plaintext), 16):
        chunk = plaintext[i:i + 16]
        stream = encrypt_block(rk, nonce + counter.to_bytes(4, "big")) >> (8 * (16 - len(chunk)))
        out += (int.from_bytes(chunk, "big") ^ stream).to_bytes(len(chunk), "big")
        counter += 1
    tag = _ghash(h, aad, bytes(out)) ^ encrypt_block(rk, nonce + b"\x00\x00\x00\x01")
    return bytes(out) + tag.to_bytes(16, "big")


# ---------------------------------------------------------------- the specification's test cases

_K = "feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308"
_P = ("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
      "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255")
_C = ("522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa"
      "8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662898015ad")

# The 256-bit cases from the GCM specification (McGrew and Viega, test cases 13 to 16), which are
# the ones NIST's GCM documents reuse: (name, key, nonce, plaintext, extra data, ciphertext, tag).
GCM_CASES = [
    ("GCM test case 13, nothing to encrypt", "00" * 32, "00" * 12, "", "", "",
     "530f8afbc74536b9a963b4f1c4cb738b"),
    ("GCM test case 14, one block", "00" * 32, "00" * 12, "00" * 16, "",
     "cea7403d4d606b6e074ec5d3baf39d18", "d0d1c8a799996bf0265b98b5d48ab919"),
    ("GCM test case 15, four blocks", _K, "cafebabefacedbaddecaf888", _P, "", _C,
     "b094dac5d93471bdec1a502270e3cc6c"),
    ("GCM test case 16, part block with extra data", _K, "cafebabefacedbaddecaf888", _P[:120],
     "feedfacedeadbeeffeedfacedeadbeefabaddad2", _C[:120], "76fc6ece0f4e1768cddf8853bb2d551b"),
]


def self_test(report=None):
    """True when every published case matches. report, if given, is called with (name, passed)."""
    results = []
    # FIPS 197 appendix C.3: one AES-256 block.
    block = encrypt_block(expand_key(bytes(range(32))), bytes.fromhex("00112233445566778899aabbccddeeff"))
    results.append(("FIPS 197 C.3, AES-256 block", block.to_bytes(16, "big").hex() == "8ea2b7ca516745bfeafc49904b496089"))
    results.append(("AES substitution table", (SBOX[0x00], SBOX[0x01], SBOX[0x53], SBOX[0xFF]) == (0x63, 0x7C, 0xED, 0x16)))
    for name, key, nonce, plain, aad, cipher, tag in GCM_CASES:
        got = encrypt(bytes.fromhex(key), bytes.fromhex(nonce), bytes.fromhex(plain), bytes.fromhex(aad))
        results.append((name, got.hex() == cipher + tag))
    for name, passed in results:
        if report:
            report(name, passed)
    return all(passed for _, passed in results)


if __name__ == "__main__":
    good = self_test(lambda name, passed: print("%s  %s" % ("ok    " if passed else "FAILED", name)))
    print("All cases match the published answers." if good else "Something does not match. Do not use this file.")
    sys.exit(0 if good else 1)
