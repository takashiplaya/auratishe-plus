"""Cloudflare build: fetch listed logos, keep local fallbacks, set public config."""
import concurrent.futures, json, os, pathlib, urllib.request, re, base64
root=pathlib.Path(__file__).resolve().parent; pub=root/'public'; folder=pub/'assets/tournaments'; folder.mkdir(parents=True,exist_ok=True)
manifest=json.loads((root/'logos.json').read_text())
def fetch(item):
 key,entry=item; dest=folder/entry['file']
 if dest.exists(): return key,'local'
 if 'url' not in entry: return key,'manual asset needed'
 try:
  req=urllib.request.Request(entry['url'],headers={'User-Agent':'AuratishePlusAssets/1.0 (static site logo build)'})
  with urllib.request.urlopen(req,timeout=12) as res: data=res.read(2_500_001)
  if len(data)>2_500_000: raise ValueError('size')
  if dest.suffix=='.png':
   if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('not PNG')
  elif dest.suffix=='.svg':
   if not re.search(rb'<svg[\s>]',data[:4096],re.I) or re.search(rb'<(?:script|foreignObject)\b|\bon\w+\s*=|<!ENTITY',data,re.I): raise ValueError('unexpected SVG')
  dest.write_bytes(data); return key,'downloaded'
 except Exception as e: return key,'fallback ('+type(e).__name__+')'
if os.environ.get('AURA_SKIP_LOGOS')!='1':
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
  for key,status in ex.map(fetch,manifest.items()): print(key,status)
key=os.environ.get('AURA_SUPABASE_PUBLISHABLE_KEY','').strip(); url='https://dhgbhfgzpbfhzcsezznz.supabase.co'
if key:
 if not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+',key): raise SystemExit('Only sb_publishable_ key allowed. Never use service_role or secret.')
 (pub/'public-config.js').write_text('window.AURA_PUBLIC_CONFIG = '+json.dumps({'url':url,'key':key})+';\n')
else: print('No public key provided: manual connection mode.')
