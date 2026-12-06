"""QR-код телеграм-канала ИИнсайда (t.me/iinside_news): тёмные скруглённые модули на светлом, кубик в центре."""
import functools, pathlib
import numpy as np
import qrcode
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
URL = "https://t.me/iinside_news"


@functools.lru_cache(4)
def qr_rgba(size, ink=(28, 12, 40), paper=(255, 246, 250)):
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=2, box_size=1)
    q.add_data(URL); q.make(fit=True)
    M = np.array(q.get_matrix(), bool)
    n = M.shape[0]
    S = 3
    cell = size * S / n
    img = Image.new("RGBA", (size * S, size * S), paper + (255,))
    d = ImageDraw.Draw(img)
    for y in range(n):
        for x in range(n):
            if M[y, x]:
                d.rounded_rectangle([x * cell + 0.5, y * cell + 0.5, (x + 1) * cell - 0.5, (y + 1) * cell - 0.5],
                                    cell * 0.3, fill=ink + (255,))
    # кубик-аватарка канала в центре (ошибкоустойчивость H держит до ~30 %)
    a = int(size * S * 0.24)
    ava = Image.open(HERE / "assets" / "tg-avatar.jpg").convert("RGB").resize((a, a), Image.LANCZOS)
    m = Image.new("L", (a, a), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, a - 1, a - 1], a * 0.22, fill=255)
    c = (size * S - a) // 2
    pad = int(cell * 0.8)
    d.rounded_rectangle([c - pad, c - pad, c + a + pad, c + a + pad], a * 0.26, fill=paper + (255,))
    img.paste(ava, (c, c), m)
    mk = Image.new("L", img.size, 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1], size * S * 0.06, fill=255)
    img.putalpha(mk)
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


if __name__ == "__main__":
    import cv2
    for s in (200, 260, 340):
        rgb = (qr_rgba(s)[..., :3] * 255).astype(np.uint8)
        big = np.full((s + 80, s + 80, 3), 30, np.uint8); big[40:40 + s, 40:40 + s] = rgb
        val, *_ = cv2.QRCodeDetector().detectAndDecode(big)
        print(s, repr(val))
    Image.fromarray((qr_rgba(340) * 255).astype(np.uint8)).save("/tmp/qr.png")
