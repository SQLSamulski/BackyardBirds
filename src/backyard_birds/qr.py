"""Integer-scale QR with a four-module quiet zone."""

import qrcode
from PIL import Image
from qrcode.exceptions import DataOverflowError


def make_qr(target: str, available: int = 140, *, correction: str = "M") -> Image.Image:
    levels = {"M": qrcode.constants.ERROR_CORRECT_M, "L": qrcode.constants.ERROR_CORRECT_L}
    code = qrcode.QRCode(error_correction=levels[correction], border=4)
    code.add_data(target)
    try:
        code.make(fit=True)
    except DataOverflowError as exc:
        raise ValueError("QR URL is too long for this screen") from exc
    code.box_size = available // (code.modules_count + 8)
    if code.box_size < 3:
        raise ValueError("QR URL is too long for readable three-pixel modules")
    return code.make_image(fill_color="black", back_color="white").get_image().convert("1")
