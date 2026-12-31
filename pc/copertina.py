"""Prepara la copertina per lo schermo: 160x160 punti e 256 colori scelti per quell'immagine."""
import base64
import io

LATO = 160


def ritaglia(im):
    """Spotify passa a Windows la copertina dentro una cornice 300x300 con il suo logo sotto."""
    if im.size == (300, 300):
        r, g, b = im.crop((0, 0, 30, 300)).getextrema()
        if max(x[1] - x[0] for x in (r, g, b)) <= 6:
            return im.crop((33, 0, 267, 234))
    lato = min(im.size)
    x, y = (im.width - lato) // 2, (im.height - lato) // 2
    return im.crop((x, y, x + lato, y + lato))


def prepara(dati):
    """Le righe da inviare allo schermo. Solleva un'eccezione se non e' un'immagine."""
    from PIL import Image
    im = Image.open(io.BytesIO(dati))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im)
    im = ritaglia(im.convert("RGB")).resize((LATO, LATO), Image.LANCZOS)
    im = im.quantize(256, method=Image.Quantize.MEDIANCUT)
    p = (im.getpalette() or [])[:768]
    p += [0] * (768 - len(p))
    colori = b"".join(((p[i] >> 3) << 11 | (p[i + 1] >> 2) << 5 | p[i + 2] >> 3).to_bytes(2, "little") for i in range(0, 768, 3))
    punti = im.tobytes()

    def testo(b):
        return base64.b64encode(b).decode()
    return (["ART 1"] + [f"ARTP {n} {testo(colori[n * 2:n * 2 + 128])}" for n in range(0, 256, 64)]
            + [f"ARTR {y} {testo(punti[y * LATO:(y + 1) * LATO])}" for y in range(LATO)])
