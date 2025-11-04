# utils/maps.py
def embed_map(lat, lon, title):
    if lat is None or lon is None:
        return ""
    return f'<iframe width="100%" height="360" style="border:0" loading="lazy" \
src="https://www.openstreetmap.org/export/embed.html?bbox={lon-0.01}%2C{lat-0.01}%2C{lon+0.01}%2C{lat+0.01}&layer=mapnik&marker={lat}%2C{lon}" \
title="{title}"></iframe>'
