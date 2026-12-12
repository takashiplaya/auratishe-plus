"""Cloudflare Pages build. Local assets first, verified types, graceful fallback."""
import concurrent.futures, html, json, os, pathlib, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
root=pathlib.Path(__file__).resolve().parent
pub=root/'public'; assets=pub/'assets'; assets.mkdir(parents=True,exist_ok=True)
manifest=json.loads((root/'logos.json').read_text())
MAX=2_500_000

def request(url,limit=MAX):
    if urllib.parse.urlparse(url).scheme!='https': raise ValueError('HTTPS only')
    req=urllib.request.Request(url,headers={'User-Agent':'AuratishePlusAssets/1.1 (static site assets)'})
    with urllib.request.urlopen(req,timeout=10) as res:
        data=res.read(limit+1)
    if len(data)>limit: raise ValueError('size')
    return data

def image_type(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return '.png'
    if data.startswith(b'\xff\xd8\xff'): return '.jpg'
    if data[:4]==b'RIFF' and data[8:12]==b'WEBP': return '.webp'
    if re.search(rb'<svg[\s>]',data[:4096],re.I):
        if re.search(rb'<!ENTITY|<!DOCTYPE[^>]*\[|<\?xml-stylesheet',data,re.I): raise ValueError('unsafe SVG')
        node=ET.fromstring(data)
        for el in node.iter():
            tag=el.tag.split('}')[-1].lower()
            if tag in {'script','foreignobject','iframe','object','embed'}: raise ValueError('unsafe SVG')
            for k,v in el.attrib.items():
                k=k.split('}')[-1].lower()
                if k.startswith('on') or (k=='href' and not v.startswith('#')): raise ValueError('unsafe SVG link')
        return '.svg'
    raise ValueError('not an image')

def espn_logo(slug):
    api='https://site.api.espn.com/apis/site/v2/sports/soccer/'+slug+'/scoreboard'
    j=json.loads(request(api,8_000_000))
    for league in j.get('leagues',[]):
        if league.get('slug')!=slug: continue
        for logo in league.get('logos',[]):
            url=logo.get('href','')
            if urllib.parse.urlparse(url).hostname=='a.espncdn.com': yield url

def fetch(task):
    group,key,e=task; folder=assets/('tournaments' if group=='logos' else 'sports');folder.mkdir(exist_ok=True)
    # Never substitute a different competition. Local file names are explicit.
    candidates=[folder/e['file']]+([] if e.get('skip_legacy_local') else [folder/(key+ext) for ext in ('.svg','.png','.jpg','.webp')])
    for p in candidates:
        if p.is_file():
            try:
                if p.stat().st_size>MAX or image_type(p.read_bytes())!=p.suffix: continue
                if group=='photos' and p.suffix=='.svg': continue
                return group,key,str(p.relative_to(pub)).replace('\\','/'),'local',e.get('source','')
            except Exception: pass
    if os.environ.get('AURA_SKIP_LOGOS')=='1': return group,key,None,'skipped',None
    errors=[]
    def attempt(url):
        data=request(url); ext=image_type(data)
        if group=='photos' and ext=='.svg': raise ValueError('photo expected')
        dest=folder/(pathlib.Path(e['file']).stem+ext);dest.write_bytes(data)
        return group,key,str(dest.relative_to(pub)).replace('\\','/'),'downloaded',url
    for url in [e.get('url')]+e.get('alternates',[]):
        if not url: continue
        try: return attempt(url)
        except Exception as err: errors.append(type(err).__name__)
    if e.get('espn'):
        try:
            for url in espn_logo(e['espn']):
                try: return attempt(url)
                except Exception as err: errors.append(type(err).__name__)
        except Exception as err: errors.append(type(err).__name__)
    return group,key,None,'fallback ('+', '.join(errors)+')' if errors else 'manual asset needed',None

out={'logos':{},'photos':{}}; credits=[]
tasks=[(group,key,e) for group,entries in manifest.items() for key,e in entries.items()]
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for group,key,path,status,actual in pool.map(fetch,tasks):
        print(group,key,status,flush=True)
        if path:
            out[group][key]=path
            e=manifest[group][key]
            credits.append((group,key,e,actual))
(assets/'catalog-assets.js').write_text('window.AURA_ASSETS = '+json.dumps(out,ensure_ascii=True)+';\n',encoding='utf-8')
print('Assets ready:',len(out['logos']),'logos,',len(out['photos']),'photos',flush=True)
parts=['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Источники | аура тише+</title><style>body{background:#101827;color:#e4ecfc;font:16px/1.6 system-ui;max-width:780px;padding:24px;margin:auto}a{color:#aac6ff}li{margin:8px 0}</style><h1>Источники изображений и эмблем</h1><p>Независимый аналитический проект. Эмблемы принадлежат соответствующим правообладателям; отображение не означает партнёрства. Версии и условия использования подлежат проверке.</p>']
for group,title in [('photos','Фотографии'),('logos','Эмблемы')]:
    parts.append('<h2>'+title+'</h2><ul>')
    for g,key,e,actual in credits:
        if g!=group: continue
        name=e.get('author') or e.get('aliases',[key])[0].split('|')[-1]
        source=e.get('source') or actual
        link='<a href="'+html.escape(source,quote=True)+'">'+html.escape(name)+'</a>' if source else html.escape(name)
        extra=' · <a href="https://unsplash.com/license">Unsplash License</a>' if group=='photos' else ''
        if actual and actual!=source: extra+=' · <a href="'+html.escape(actual,quote=True)+'">Файл</a>'
        parts.append('<li>'+link+extra+'</li>')
    parts.append('</ul>')
parts.append('<a href="../">На главную</a></html>');(assets/'credits.html').write_text(''.join(parts),encoding='utf-8')
key=os.environ.get('AURA_SUPABASE_PUBLISHABLE_KEY','').strip();url='https://dhgbhfgzpbfhzcsezznz.supabase.co'
if key:
    if not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+',key): raise SystemExit('Only sb_publishable_ key allowed. Never use service_role or secret.')
    (pub/'public-config.js').write_text('window.AURA_PUBLIC_CONFIG = '+json.dumps({'url':url,'key':key})+';\n')
else:
    (pub/'public-config.js').write_text('window.AURA_PUBLIC_CONFIG = null;\n')
    print('No public key provided: manual connection mode.')
