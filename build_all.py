"""Open landing from "ЖК и девелопмент.pdf". Run: python3 build_all.py  (needs internet once, for Vimeo aspect ratios)"""
import json, os, re, time, urllib.parse, urllib.request
import pymupdf as fitz

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(BASE, '..')

N_PAGES = 178
ORDER = [('p', n) for n in range(1, N_PAGES + 1)]
SRC = {'p': fitz.open(os.path.join(ROOT, 'ЖК и девелопмент.pdf'))}

# (menu title, first slide id, last slide id, [(slide id, number, label)])
MENU = [
    ('Об агентстве', 'p3', 'p8', []),
    ('Айдентика', 'p9', 'p116', [('p11', '01', 'Кутузов Сити'), ('p31', '02', 'ПЛАТО'), ('p41', '03', 'Mantera Supreme'),
        ('p61', '04', 'Hive'), ('p75', '05', 'ЖК Утесов'), ('p87', '06', 'Анаполис'),
        ('p96', '07', 'Красная площадь'), ('p105', '08', 'Волгино')]),
    ('Креатив', 'p117', 'p177', [('p119', '01', 'Armani/Casa Moscow Residences'), ('p139', '02', 'А101: Живые квартиры 2020'),
        ('p151', '03', 'А101: Живые квартиры 2019'), ('p156', '04', 'А101: Живые районы'), ('p165', '05', 'Доброград')]),
]
GAP_BEFORE = None

ids = [f'{k}{n}' for k, n in ORDER]
pos = {i: x for x, i in enumerate(ids)}

def chapter_of(sid):
    for k, (_, a, b, _) in enumerate(MENU):
        if pos[a] <= pos[sid] <= pos[b]:
            return k
    return -1

def canon(uri):
    m = re.search(r'vimeo\.com/(?:manage/videos/)?(\d+)(?:/([a-f0-9]+))?', uri)
    if m: return ('vimeo', m.group(1), m.group(2))
    m = re.search(r'(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]+)', uri)
    if m: return ('youtube', m.group(1), None)
    return ('link', uri, None)

aspect_cache = {}
def vimeo_aspect(vid, h):
    key = (vid, h)
    if key in aspect_cache: return aspect_cache[key]
    url = f'https://vimeo.com/{vid}' + (f'/{h}' if h else '')
    try:
        api = 'https://vimeo.com/api/oembed.json?width=1920&url=' + urllib.parse.quote(url, safe='')
        d = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={'User-Agent': 'Mozilla/5.0'}), timeout=10).read())
        a = round(d['width'] / d['height'], 4)
    except Exception as e:
        print('  no aspect for', url, '->', e); a = None
    aspect_cache[key] = a; time.sleep(0.15)
    return a

sections, report = [], []
for src, n in ORDER:
    sid = f'{src}{n}'
    page = SRC[src][n - 1]
    dst = os.path.join(BASE, 'img', f'{sid}.jpg')
    if not os.path.exists(dst):
        page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False).save(dst, jpg_quality=88)
    groups = {}
    for l in page.get_links():
        u = l.get('uri')
        if not u: continue
        r = fitz.Rect(l['from']); g = groups.setdefault(canon(u), {'rect': r, 'uri': u})
        g['rect'] |= r
    hot, has_video = '', ''
    for (kind, vid, h), g in sorted(groups.items(), key=lambda kv: -(kv[1]['rect'].width * kv[1]['rect'].height)):
        r = g['rect']
        style = f'left:{r.x0/1920*100:.4f}%;top:{r.y0/1080*100:.4f}%;width:{r.width/1920*100:.4f}%;height:{r.height/1080*100:.4f}%;'
        if kind == 'link':
            if 'tutkovbudkov' in g['uri'].lower():
                continue
            hot += (f'\n      <a class="hotspot hotspot-link" style="{style}" href="{g["uri"]}" target="_blank" '
                    f'rel="noopener noreferrer" aria-label="Открыть ссылку"></a>')
            continue
        if kind == 'vimeo':
            embed = f'https://player.vimeo.com/video/{vid}?' + (f'h={h}&' if h else '') + 'autoplay=1&title=0&byline=0&portrait=0'
            a = vimeo_aspect(vid, h); asp = f' data-aspect="{a}"' if a else ''
        else:
            embed, asp = f'https://www.youtube.com/embed/{vid}?autoplay=1&rel=0', ''
        hot += (f'\n      <button class="hotspot hotspot-video" style="{style}" data-embed="{embed}"{asp} '
                f'aria-label="Смотреть видео"></button>')
        has_video = ' has-video'; report.append((sid, kind, vid, h))
    sections.append(f'    <section class="slide{has_video}" id="{sid}" data-page="{sid}" data-chapter="{chapter_of(sid)}">\n'
                    f'      <img src="img/{sid}.jpg" alt="Слайд {len(sections) + 1}" loading="lazy" draggable="false">{hot}\n    </section>')

nav = []
for k, (title, first, _, items) in enumerate(MENU):
    cls = 'chapter-item chapter-gap' if k == GAP_BEFORE else 'chapter-item'
    link = f'<a href="#{first}" class="chapter-link" data-chapter-idx="{k}">{title}</a>'
    if not items:
        nav.append(f'<div class="{cls}">{link}</div>'); continue
    subs = '\n          '.join(f'<a href="#{sid}" class="chapter-sub-link"><span class="chapter-sub-client">{num}</span> {name}</a>' for sid, num, name in items)
    nav.append(f'<div class="{cls}">\n      {link}\n      <div class="chapter-dropdown">\n        <div class="chapter-dropdown-inner">\n          {subs}\n        </div>\n      </div>\n    </div>')

tpl = open(os.path.join(ROOT, 'project_fin', 'index.html'), encoding='utf-8').read()
CSS = re.search(r'<style>(.*?)</style>', tpl, re.S).group(1)
JS = re.search(r'<script>(.*?)</script>', tpl, re.S).group(1)
JS = JS.replace("  function playInline(btn) {", """  var vimeoApi;
  function withVimeoApi(cb) {
    if (window.Vimeo) { cb(); return; }
    if (!vimeoApi) {
      vimeoApi = document.createElement('script');
      vimeoApi.src = 'https://player.vimeo.com/api/player.js';
      document.head.appendChild(vimeoApi);
    }
    vimeoApi.addEventListener('load', cb);
  }

  function playInline(btn) {""", 1)
assert 'withVimeoApi' in JS
JS = JS.replace("    section.appendChild(closeBtn);\n  }", """    section.appendChild(closeBtn);
    if (/player\\.vimeo\\.com/.test(iframe.src)) {
      withVimeoApi(function () {
        try { new Vimeo.Player(iframe).on('ended', function () { closeBtn.click(); }); } catch (e) {}
      });
    }
  }""", 1)
assert "on('ended'" in JS
total = len(sections)
html = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>ЖК и девелопмент</title>
<meta name="description" content="Портфолио: айдентика и креатив для жилых комплексов и девелоперов.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta property="og:title" content="ЖК и девелопмент">
<meta property="og:description" content="Портфолио: айдентика и креатив для жилых комплексов и девелоперов.">
<link rel="icon" href="data:,">
<style>{CSS}
  .chapternav {{ gap: 4px 20px; }}
  .chapter-sub-link {{ white-space: normal; max-width: 340px; }}
  .chapter-gap {{ margin-left: 22px; padding-left: 26px; border-left: 1px solid rgba(255,255,255,0.22); }}
  @media (max-width: 700px) {{ .chapter-gap {{ margin-left: 0; padding-left: 0; border-left: 0; }} }}
</style>
</head>
<body>

<div class="topbar"><div class="topbar-fill" id="topbarFill"></div></div>

<nav class="chapternav">
  {chr(10).join("  " + x for x in nav).lstrip()}
</nav>

<div class="scroller">
<div class="deck">
{chr(10).join(sections)}
</div>
</div>

<div class="slidenav" id="slidenav">
  <button id="prevSlide" aria-label="Предыдущий слайд">&#8249;</button>
  <span class="slide-counter" id="slideCounter">1 / {total}</span>
  <button id="nextSlide" aria-label="Следующий слайд">&#8250;</button>
</div>

<script>{JS}</script>

</body>
</html>
'''
open(os.path.join(BASE, 'index.html'), 'w', encoding='utf-8').write(html)
open(os.path.join(BASE, 'robots.txt'), 'w').write('User-agent: *\nDisallow: /\n')
found = set(re.findall(r'id="([pa]\d+)"', html))
print(total, 'slides | videos:', len(report), '| broken menu links:', [l for l in re.findall(r'href="#([pa]\d+)"', html) if l not in found])
