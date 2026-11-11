"""Build OFL font derivatives with inline rarity glyphs. Requires fonttools."""
from math import cos, pi, sin
from pathlib import Path

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1] / 'src/backyard_birds/fonts'
for source in sorted(root.glob('*.ttf')):
    if source.stem.startswith('Backyard'):
        continue
    font = TTFont(source)
    cap = font['glyf']['H'].yMax
    width = round(cap * 1.05)
    bearing = round(cap * .10)
    outer = [(bearing + width/2 + width/2 * sin(i*pi/5) * (1 if i%2 == 0 else .44),
              cap/2 + cap/2 * cos(i*pi/5) * (1 if i%2 == 0 else .44)) for i in range(10)]
    for code, name, outline in [(0x2606, 'backyardStarOutline', True),
                                 (0x2605, 'backyardStarSolid', False)]:
        pen = TTGlyphPen(None)
        def contour(points, pen=pen):
            pen.moveTo(tuple(round(v) for v in points[0]))
            for point in points[1:]:
                pen.lineTo(tuple(round(v) for v in point))
            pen.closePath()
        contour(outer)
        if outline:
            cx, cy = bearing+width/2, cap/2
            contour([(cx+(x-cx)*.62, cy+(y-cy)*.62) for x,y in reversed(outer)])
        font['glyf'][name] = pen.glyph()
        font['hmtx'][name] = (width+2*bearing, bearing)
        font.setGlyphOrder(list(font['glyf'].glyphOrder))
        for table in font['cmap'].tables:
            if table.isUnicode():
                table.cmap[code] = name
    family = 'Backyard ' + source.stem
    for record in font['name'].names:
        if record.nameID in {1, 3, 4, 6, 16}:
            value = family.replace(' ', '') if record.nameID == 6 else family
            record.string = value.encode(record.getEncoding())
    font.save(root / ('Backyard'+source.name))
