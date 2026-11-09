"""Server-side Spectra 6 conversion and verified 4bpp export; no device writes."""

import struct
from array import array
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance

# Seeed_GFX dither.cpp E6 RGB simulation and raw codes, not measured panel colors.
PALETTE = ((255, 255, 255), (29, 185, 84), (229, 57, 53),
           (255, 216, 0), (0, 76, 255), (0, 0, 0))
CODES = (0x0, 0x2, 0x6, 0xB, 0xD, 0xF)
METHODS = ("none", "bayer8", "floyd-steinberg", "jarvis", "atkinson")
KERNELS = {
    "floyd-steinberg": ((1, 0, 7, 16), (-1, 1, 3, 16), (0, 1, 5, 16), (1, 1, 1, 16)),
    "jarvis": ((1, 0, 7, 48), (2, 0, 5, 48), (-2, 1, 3, 48), (-1, 1, 5, 48),
               (0, 1, 7, 48), (1, 1, 5, 48), (2, 1, 3, 48), (-2, 2, 1, 48),
               (-1, 2, 3, 48), (0, 2, 5, 48), (1, 2, 3, 48), (2, 2, 1, 48)),
    "atkinson": ((1, 0, 1, 8), (2, 0, 1, 8), (-1, 1, 1, 8),
                 (0, 1, 1, 8), (1, 1, 1, 8), (0, 2, 1, 8)),
}


def bayer_matrix(size: int = 8) -> tuple[tuple[int, ...], ...]:
    matrix = [[0]]
    while len(matrix) < size:
        n = len(matrix)
        matrix = [[4*matrix[y % n][x % n] + ((0, 3), (2, 1))[y//n][x//n]
                   for x in range(n*2)] for y in range(n*2)]
    return tuple(tuple(row) for row in matrix)


BAYER = bayer_matrix()


@dataclass(frozen=True)
class ColorSettings:
    method: str = "floyd-steinberg"
    brightness: float = 1.0
    gamma: float = 1.0
    saturation: float = 1.0
    contrast: float = 1.0
    white_point: int = 245
    strength: float = 1.0
    protect_neutrals: bool = True
    neutral_chroma: int = 36
    seeed_compatible: bool = False

    def validate(self) -> None:
        if (type(self.protect_neutrals) is not bool or type(self.seeed_compatible) is not bool
                or self.method not in METHODS or not 0.25 <= self.gamma <= 4
                or not all(0 <= value <= 2 for value in
                           (self.brightness, self.saturation, self.contrast))
                or not 128 <= self.white_point <= 255 or not 0 <= self.strength <= 1
                or not 0 <= self.neutral_chroma <= 80):
            raise ValueError("Invalid bounded Spectra 6 settings")


DEFAULT_COLORS = ColorSettings()


def indexed_image(codes: bytes, size: tuple[int, int]) -> Image.Image:
    if len(codes) != size[0]*size[1] or not set(codes) <= set(CODES):
        raise ValueError("Invalid Spectra pixel codes")
    palette = [255]*768
    for code, color in zip(CODES, PALETTE, strict=True):
        palette[code*3:code*3+3] = color
    image = Image.frombytes("P", size, codes)
    image.putpalette(palette)
    return image


def adjust(image: Image.Image, settings: ColorSettings) -> Image.Image:
    settings.validate()
    source = image.convert("RGB")
    source = ImageEnhance.Brightness(source).enhance(settings.brightness)
    source = ImageEnhance.Contrast(source).enhance(settings.contrast)
    source = ImageEnhance.Color(source).enhance(settings.saturation)
    lut = [min(255, int((i/255)**(1/settings.gamma)*255+0.5)) for i in range(256)]
    return source.point(lut*3)


def quantize(image: Image.Image, settings: ColorSettings = DEFAULT_COLORS, *,
             protect: Image.Image | None = None) -> Image.Image:
    """True pixel conversion; neutral/paper/text protection is optional and explicit.

    Compatible mode matches Seeed E6's unweighted RGB distance, integer clamped error
    updates, palette order and Bayer spread. Its E6 code ignores gamma; require identity
    adjustments so the fallback does not silently claim different behavior.
    """
    settings.validate()
    if settings.seeed_compatible and (settings.gamma != 1 or settings.brightness != 1
                                     or settings.contrast != 1 or settings.saturation != 1
                                     or settings.strength != 1):
        raise ValueError("Seeed-compatible fallback requires identity adjustments")
    original_image = image.convert("RGB")
    source = adjust(original_image, settings)
    width, height = source.size
    if width*height > 16_000_000:
        raise ValueError("Spectra source exceeds server image bounds")
    if protect is not None and protect.size != source.size:
        raise ValueError("Protection mask must match image dimensions")
    protected = protect.convert("L").tobytes() if protect is not None else None
    raw = source.tobytes()
    or_, og, ob = original_image.split()
    paper_mask = ImageChops.darker(ImageChops.darker(or_, og), ob).point(
        lambda value: 255 if value >= settings.white_point else 0)
    paper_bits = paper_mask.tobytes()
    original_gray = original_image.convert("L")
    r, g, b = source.split()
    chroma = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b),
                                ImageChops.darker(ImageChops.darker(r, g), b))
    if (not settings.seeed_compatible and settings.method == "floyd-steinberg"
            and settings.strength == 1):
        # Pillow's optimized RGB diffusion is the enhanced default. The explicit
        # compatible path below retains Seeed's integer/clamped algorithm for comparison.
        palette_image = indexed_image(bytes([0]), (1, 1))
        result = source.quantize(palette=palette_image, dither=Image.Dither.FLOYDSTEINBERG)
        actual_palette = result.getpalette()
        lookup = {color: code for code, color in zip(CODES, PALETTE, strict=True)}
        remap = [lookup[tuple(actual_palette[i*3:i*3+3])] for i in range(256)]
        result = indexed_image(result.point(remap).tobytes(), source.size)
        gray = source.convert("L").point(
            lambda value: 255 if value >= settings.white_point else value)
        bw = gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG).convert("L")
        if settings.protect_neutrals:
            neutral = indexed_image(bytes(0 if value else 15 for value in bw.tobytes()),
                                     source.size)
            result.paste(neutral, (0, 0), chroma.point(
                lambda value: 255 if value <= settings.neutral_chroma else 0))
        result.paste(0, (0, 0, width, height), paper_mask)
        if protect is not None:
            ink = indexed_image(bytes(0 if value >= 180 else 15 for value in
                                      original_gray.tobytes()), source.size)
            result.paste(ink, (0, 0), protect)
        return result
    original_gray_bytes = original_gray.tobytes()
    work = array("h", (value for value in raw)) if settings.method in KERNELS else None
    output = bytearray(width*height)
    kernel = KERNELS.get(settings.method, ())
    for y in range(height):
        for x in range(width):
            pixel = y*width+x
            offset = pixel*3
            original = raw[offset:offset+3]
            if protected is not None and protected[pixel]:
                output[pixel] = 0 if original_gray_bytes[pixel] >= 180 else 15
                continue
            if not settings.seeed_compatible and paper_bits[pixel]:
                output[pixel] = 0
                continue  # Do not diffuse art errors into clean paper.
            values = [max(0, min(255, work[offset+c])) if work is not None else original[c]
                      for c in range(3)]
            if settings.method == "bayer8":
                delta = int((BAYER[y % 8][x % 8]-32)*settings.strength)
                values = [max(0, min(255, value+delta)) for value in values]
            choices = range(6)
            if (settings.protect_neutrals and not settings.seeed_compatible
                    and max(original)-min(original) <= settings.neutral_chroma):
                choices = (0, 5)
            nearest = min(choices, key=lambda index: sum(
                (values[c]-PALETTE[index][c])**2 for c in range(3)))
            output[pixel] = CODES[nearest]
            if work is not None:
                error = [values[c]-PALETTE[nearest][c] for c in range(3)]
                for dx, dy, numerator, denominator in kernel:
                    nx, ny = x+dx, y+dy
                    if 0 <= nx < width and ny < height:
                        target = (ny*width+nx)*3
                        for c in range(3):
                            delta = int(error[c]*numerator/denominator*settings.strength)
                            work[target+c] = max(0, min(255, work[target+c]+delta))
    return indexed_image(bytes(output), source.size)


def packed_pixels(image: Image.Image) -> bytes:
    if image.mode != "P" or image.width % 2 or not set(image.tobytes()) <= set(CODES):
        raise ValueError("Packed E6 output requires even width and valid raw-code indices")
    palette = image.getpalette()
    if any(tuple(palette[code*3:code*3+3]) != color for code, color in
           zip(CODES, PALETTE, strict=True)):
        raise ValueError("PNG indices must map to the verified E6 code palette")
    raw = image.tobytes()
    return bytes((raw[i] << 4) | raw[i+1] for i in range(0, len(raw), 2))


def write_bmp4(image: Image.Image, path: Path) -> None:
    """Windows 4bpp BI_RGB, 16-entry RGBQUAD table, bottom-up padded scanlines."""
    packed = packed_pixels(image)
    width, height = image.size
    row_bytes = width//2
    stride = (row_bytes+3)//4*4
    offset = 14+40+16*4
    pixel_bytes = stride*height
    header = struct.pack("<2sIHHI", b"BM", offset+pixel_bytes, 0, 0, offset)
    header += struct.pack("<IiiHHIIiiII", 40, width, height, 1, 4, 0, pixel_bytes,
                          2835, 2835, 16, 0)
    palette = bytearray(b"\xff\xff\xff\x00"*16)
    for code, (red, green, blue) in zip(CODES, PALETTE, strict=True):
        palette[code*4:code*4+4] = bytes((blue, green, red, 0))
    rows = b"".join(packed[y*row_bytes:(y+1)*row_bytes]+b"\x00"*(stride-row_bytes)
                    for y in range(height-1, -1, -1))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header+palette+rows)


def coverage(image: Image.Image) -> dict:
    raw = image.tobytes()
    return {name: round(raw.count(code)/len(raw), 6) for name, code in
            zip(("white", "green", "red", "yellow", "blue", "black"), CODES, strict=True)}
