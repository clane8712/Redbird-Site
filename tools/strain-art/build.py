"""Strain art build (runs on GitHub, see .github/workflows/strain-art.yml).

Input  (sent by the Redbird Website Apps Script, ArtSync.gs):
  art-src/manifest.json   {"strains": {"<name>": {"type": "Indica", "beta": false, "art": "<id>", "file": "<Drive file>"}}}
  art-src/<id>.jpg        new or changed strain art

Output (committed back, then published with the site):
  img/<id>.jpg            website picture          } assets/site.js IMG/EXT lists and email-art.json are updated,
  img/e/<id>.png          small drop-alert copy    } so the site and the alerts use the new art right away
  img/t/<version>/<Strain>_<version>.png   Cultivera strain thumbnails (3.5g, 7g, 14g, 28g, General, Flower, Pre-Roll, Infused, Micro)
  img/t/index.json        every thumbnail + a fingerprint (the Apps Script copies new/changed ones into Drive)
"""
import base64, hashlib, json, os, re, sys
from PIL import Image, ImageOps

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = 'tile-v1'          # bump to rebuild every thumbnail after a design change
TYPES = {'Hybrid': ('HYBRID', '#BDDBB5', '#A6C19E'), 'Indica': ('INDICA', '#B599C3', '#9F86AA'), 'Sativa': ('SATIVA', '#E796A5', '#CB8491')}
VERSIONS = ['3.5g', '7g', '14g', '28g', 'General', 'Flower', 'Pre-Roll', 'Infused', 'Micro']
PILL = {'Flower': 'FLOWER', 'Pre-Roll': 'PRE-ROLL', 'Infused': 'INFUSED', 'Micro': 'MICRO'}


def p(*a): return os.path.join(ROOT, *a)
def slug(n): return re.sub(r'\s+', '-', re.sub(r'[^A-Za-z0-9 \-]', '', n.replace(' & ', ' and ').replace('&', 'and')).strip())
def sha(path): return hashlib.sha1(open(path, 'rb').read()).hexdigest()


# ---------------------------------------------------------------- website + email copies
def site_lists():
    js = open(p('assets', 'site.js'), encoding='utf-8').read()
    img = json.loads(re.search(r'var IMG = (\{.*?\});', js).group(1))
    ext = json.loads(re.search(r'EXT = (\{[^}]*\})', js).group(1))
    return js, img, ext


def save_site_lists(js, img, ext):
    js = re.sub(r'var IMG = \{.*?\};', lambda m: 'var IMG = ' + json.dumps(img, ensure_ascii=False) + ';', js, count=1)
    js = re.sub(r'EXT = \{[^}]*\}', lambda m: 'EXT = ' + json.dumps(ext), js, count=1)
    open(p('assets', 'site.js'), 'w', encoding='utf-8').write(js)


def publish_art(manifest):
    js, img, ext = site_lists()
    ea = json.load(open(p('email-art.json')))
    ids = set(ea.get('ids', []))
    changed = []
    for name, e in manifest['strains'].items():
        aid = e.get('art')
        src = p('art-src', (aid or '') + '.jpg')
        if not aid or not os.path.exists(src):
            continue
        cur = (img.get(name) or [''])[0]
        if cur == '/_blob/' + aid and os.path.exists(p('img', aid + '.jpg')) and aid in ids:
            continue
        im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
        im.thumbnail((1400, 1400), Image.LANCZOS)
        im.save(p('img', aid + '.jpg'), quality=86, optimize=True)
        sm = im.copy(); sm.thumbnail((140, 140), Image.LANCZOS)
        os.makedirs(p('img', 'e'), exist_ok=True)
        sm.save(p('img', 'e', aid + '.png'), optimize=True)
        img[name] = ['/_blob/' + aid, 'art']
        ext[aid] = '.jpg'
        ids.add(aid)
        changed.append(name)
    if changed:
        save_site_lists(js, img, ext)
        ea['ids'] = sorted(ids)
        json.dump(ea, open(p('email-art.json'), 'w'), indent=0)
    return img, ext, changed


# ---------------------------------------------------------------- thumbnails
def crop_art(path):
    """Grayscale, trimmed to the drawing with a little margin, as a PNG data URL."""
    im = ImageOps.exif_transpose(Image.open(path)).convert('L')
    w, h = im.size; b = int(min(w, h) * 0.015)
    im = im.crop((b, b, w - b, h - b))
    box = im.point(lambda v: 255 if v < 170 else 0).getbbox()
    if box:
        x0, y0, x1, y1 = box; pad = int(max(x1 - x0, y1 - y0) * 0.04)
        im = im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad)))
    im.thumbnail((900, 900), Image.LANCZOS)
    from io import BytesIO
    buf = BytesIO(); im.save(buf, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


LEAF = 'M0,-4 C1.2,-2 1.2,0 0,1.5 C-1.2,0 -1.2,-2 0,-4 Z M0,1.5 L0,3.2'


def wordmark():
    return 'data:image/svg+xml;base64,' + base64.b64encode(open(p('img', 'wordmark-red.svg'), 'rb').read()).decode()


def tile_svg(type_, version, art):
    label, c, d = TYPES[type_]
    gen = version == 'General'
    if gen:
        pill = ''
    else:
        txt = PILL.get(version, version)
        fs = 35 if len(txt) <= 4 else 21
        tl = ' textLength="106" lengthAdjust="spacingAndGlyphs"' if len(txt) > 4 and len(txt) * 0.74 * fs > 106 else ''
        pill = (f'<rect x="46" y="120" width="126" height="50" rx="25" fill="#fff" stroke="#1a1a1a" stroke-width="1.8"/>'
                f'<text x="109" y="{145 + fs * 0.36:.1f}" text-anchor="middle" font-family="M" font-weight="900" font-style="italic" font-size="{fs}" fill="#111"{tl}>{txt}</text>')
    leaves = ''.join(f'<path d="{LEAF}" transform="translate({a * 22 + (b % 2) * 11 + 8},{b * 22 + 10}) rotate({(a * 37 + b * 53) % 360})" fill="none" stroke="#000" stroke-width=".6" opacity=".07"/>'
                     for a in range(9) for b in range(9))
    if art == 'PLAIN':                                     # no art yet: the Redbird wordmark in the box
        inner = f'<image href="{wordmark()}" x="58" y="{70 if gen else 45}" width="100" height="40" preserveAspectRatio="xMidYMid meet"/>'
    elif art:
        inner = f'<image href="{art}" x="51" y="15" width="114" height="{150 if gen else 90}" preserveAspectRatio="xMidYMid meet"/>'
    else:
        inner = (f'<text x="108" y="{122 if gen else 92}" text-anchor="middle" font-family="DejaVu Sans" font-weight="700" font-style="oblique" '
                 f'font-size="80" fill="#111" stroke="#111" stroke-width="2.2" stroke-linejoin="round">β</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180" width="600" height="600">'
            f'<defs><clipPath id="c"><rect width="180" height="180" rx="10"/></clipPath></defs>'
            f'<g clip-path="url(#c)"><rect width="180" height="180" fill="{c}"/>{leaves}<polygon points="180,96 180,180 96,180" fill="{d}" opacity=".85"/></g>'
            f'<rect x=".75" y=".75" width="178.5" height="178.5" rx="9.5" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="1.5"/>'
            f'<rect x="46" y="10" width="124" height="{160 if gen else 100}" rx="4" fill="#fff" stroke="#1a1a1a" stroke-width="1.6"/>{inner}{pill}'
            f'<text transform="translate(41,169) rotate(-90)" font-family="M" font-weight="900" font-style="italic" font-size="40" fill="#111" textLength="157" lengthAdjust="spacingAndGlyphs">{label}</text></svg>')


def build_thumbs(manifest, img, ext):
    idx_path = p('img', 't', 'index.json')
    old = json.load(open(idx_path)) if os.path.exists(idx_path) else {'strains': {}}
    jobs, strains = [], {}
    todo = [(n, e) for n, e in manifest['strains'].items() if e.get('type') in TYPES]
    todo += [('Beta ' + t, {'type': t, 'beta': True, 'generic': True}) for t in TYPES]          # Beta-Indica etc. for new strains
    for name, e in todo:
        art_path = ''
        rec = img.get(name)
        if rec and rec[1] == 'art':
            aid = rec[0].split('/')[-1]
            cand = p('img', aid + ext.get(aid, '.jpg'))
            if os.path.exists(cand): art_path = cand
        if not art_path and not e.get('beta'):
            continue                                       # not Beta and no art yet: nothing to show
        fp = hashlib.sha1((TEMPLATE + e['type'] + str(bool(e.get('beta'))) + (sha(art_path) if art_path else 'beta')).encode()).hexdigest()[:16]
        s = 'Beta-' + e['type'] if e.get('generic') else slug(name)
        files = [{'path': f'img/t/{v}/{s}_{v}.png', 'version': v, 'hash': fp} for v in VERSIONS]
        strains[name] = {'type': e['type'], 'beta': bool(e.get('beta')), 'hash': fp, 'files': [f['path'] for f in files]}
        if (old['strains'].get(name) or {}).get('hash') == fp and all(os.path.exists(p(f['path'])) for f in files):
            continue
        art = crop_art(art_path) if art_path else None
        for f in files: jobs.append((f['path'], tile_svg(e['type'], f['version'], art)))
    # Dec 10: the portal and emails always show a tile, never a pill. So every strain with art also gets its General
    # tile in all three type colours (used when the menu's type differs from the website's, or the website has none),
    # and there's a plain tile per type for strains with no art yet. These stay on the website (not copied to Drive).
    variants, plain, vh = {}, {}, {}
    oldvh = old.get('variantHash') or {}
    names = set(manifest['strains']) | {n for n, r in img.items() if r[1] == 'art'}
    for name in sorted(names):
        rec = img.get(name)
        if not (rec and rec[1] == 'art'): continue
        aid = rec[0].split('/')[-1]
        art_path = p('img', aid + ext.get(aid, '.jpg'))
        if not os.path.exists(art_path): continue
        variants[name], art = {}, None
        for t in TYPES:
            path = f'img/t/any/{t}/{slug(name)}.png'
            vh[path] = hashlib.sha1((TEMPLATE + 'any' + t + sha(art_path)).encode()).hexdigest()[:16]
            variants[name][t] = path
            if oldvh.get(path) == vh[path] and os.path.exists(p(path)): continue
            if art is None: art = crop_art(art_path)
            jobs.append((path, tile_svg(t, 'General', art)))
    for t in TYPES:
        path = f'img/t/any/{t}/Plain-Redbird.png'
        vh[path] = hashlib.sha1((TEMPLATE + 'plain' + t + sha(p('img', 'wordmark-red.svg'))).encode()).hexdigest()[:16]
        plain[t] = path
        if oldvh.get(path) != vh[path] or not os.path.exists(p(path)):
            jobs.append((path, tile_svg(t, 'General', 'PLAIN')))
    if jobs:
        render(jobs)
    out = {'template': TEMPLATE, 'strains': strains, 'variants': variants, 'plain': plain, 'variantHash': vh,
           'files': [{'path': f, 'version': f.split('/')[2], 'hash': v['hash']} for v in strains.values() for f in v['files']]}
    os.makedirs(os.path.dirname(idx_path), exist_ok=True)
    json.dump(out, open(idx_path, 'w'), indent=0)
    return len(jobs)


def render(jobs):
    from playwright.sync_api import sync_playwright
    font = base64.b64encode(open(os.path.join(HERE, 'montserrat-latin-900-italic.woff2'), 'rb').read()).decode()
    css = f"@font-face{{font-family:M;font-weight:900;font-style:italic;src:url(data:font/woff2;base64,{font})}}body{{margin:0;background:transparent}}svg{{display:block}}"
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
        pg = b.new_page(viewport={'width': 600, 'height': 600})
        for path, svg in jobs:
            os.makedirs(os.path.dirname(p(path)), exist_ok=True)
            pg.set_content(f'<html><head><style>{css}</style></head><body>{svg}</body></html>')
            pg.evaluate('document.fonts.ready')
            pg.locator('svg').screenshot(path=p(path), omit_background=True)
        b.close()


def main():
    mp = p('art-src', 'manifest.json')
    if not os.path.exists(mp):
        print('No art-src/manifest.json yet; nothing to do.'); return
    manifest = json.load(open(mp))
    img, ext, changed = publish_art(manifest)
    print('Website/email art updated:', ', '.join(changed) or 'none')
    print('Thumbnails rendered:', build_thumbs(manifest, img, ext))


if __name__ == '__main__':
    main()
