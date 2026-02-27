import re
import numpy as np

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")

def local_embed(text: str, dim: int = 256) -> np.ndarray:
    v = np.zeros(dim, dtype=np.float32)
    toks = [t.lower() for t in TOKEN_RE.findall(text or "")][:5000]
    if not toks:
        return v
    for tok in toks:
        h = hash(tok)
        idx = h % dim
        v[idx] += 1.0 if (h & 1) == 0 else -1.0
    n = float(np.linalg.norm(v))
    if n > 0:
        v /= n
    return v