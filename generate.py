import json, mimetypes, re, sys
from datetime import datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
import requests
from bs4 import BeautifulSoup

BASE = 'https://www.staderochelais.com'
SOURCE = BASE + '/actualites/news/actualites'
PARIS = ZoneInfo('Europe/Paris')
DATE = re.compile(r'\b(\d{2})\.(\d{2})\.(\d{4})\b')
MEDIA = 'http://search.yahoo.com/mrss/'
ET.register_namespace('media', MEDIA)
SESSION = requests.Session()
SESSION.headers['User-Agent'] = 'StadeRochelaisRSS/1.0 (personal news reader)'

def fetch(url):
    r = SESSION.get(url, timeout=30); r.raise_for_status()
    return BeautifulSoup(r.content, 'html.parser')

def clean(s): return ' '.join((s or '').split())
def absolute(s):
    if not s: return ''
    u = urljoin(BASE, s.strip()); return u if urlsplit(u).scheme in ('http','https') else ''
def article_url(s):
    u = absolute(s)
    p = urlsplit(u)
    if p.hostname not in ('www.staderochelais.com','staderochelais.com'): return ''
    path = p.path.rstrip('/')
    if not re.fullmatch(r'/actualites/news/[^/]+', path): return ''
    if path.rsplit('/',1)[-1] in ('actualites','breves','rss.xml'): return ''
    return urlunsplit(('https','www.staderochelais.com',path,'',''))
def parse_date(s):
    if not s: return None
    m = DATE.search(s)
    if m:
        d,mn,y = map(int,m.groups())
        try: return datetime.combine(datetime(y,mn,d).date(),time(),PARIS)
        except ValueError: return None
    try:
        d = datetime.fromisoformat(s.strip().replace('Z','+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError: return None

def valid_image(s):
    u = absolute(s)
    if not u or re.search(r'(?:logo|placeholder|sprite|favicon|pixel|\.svg(?:\?|$))',u,re.I): return ''
    return u

def image_from(node):
    for img in node.select('img, source'):
        for attr in ('data-srcset','srcset','data-src','data-lazy-src','data-original','src'):
            raw = img.get(attr,'')
            if not raw: continue
            if attr.endswith('srcset'): raw = raw.split(',')[-1].strip().split()[0]
            u = valid_image(raw)
            if u: return u
    for el in [node,*node.select('[data-background-image], [data-background], [style]')]:
        raw = el.get('data-background-image') or el.get('data-background') or ''
        if not raw:
            m = re.search(r'url\([\'\"]?([^\)\'\"]+)', el.get('style',''))
            raw = m.group(1) if m else ''
        u = valid_image(raw)
        if u: return u
    return ''

def meta(soup,*keys):
    for key in keys:
        el = soup.find('meta', attrs={'property':key}) or soup.find('meta',attrs={'name':key}) or soup.find('meta',attrs={'itemprop':key})
        if el and el.get('content'): return clean(el['content'])
    return ''

def listing(soup):
    out = {}
    for a in soup.select('a[href]'):
        u = article_url(a['href'])
        if not u: continue
        for card in [a,*list(a.parents)[:5]]:
            if card.name in ('html','body','main','[document]'): break
            urls = {article_url(x.get('href')) for x in card.select('a[href]')} - {''}
            if urls - {u}: break
            date = parse_date(clean(card.get_text(' ',strip=True)))
            if not date: continue
            heading = card.select_one('h1,h2,h3,h4,.title,.news-title')
            title = clean(heading.get_text(' ',strip=True)) if heading else ''
            p = card.select_one('p')
            candidate = {'url':u,'date':date,'title':title,'image':image_from(card),'summary':clean(p.get_text(' ',strip=True)) if p else ''}
            old = out.get(u)
            if old:
                for k,v in candidate.items():
                    if v and not old.get(k): old[k] = v
            else: out[u] = candidate
            if title and candidate['image']: break
    return list(out.values())

def json_articles(soup):
    def walk(v):
        if isinstance(v,list):
            for x in v: yield from walk(x)
        elif isinstance(v,dict):
            typ = v.get('@type',[]); typ = [typ] if isinstance(typ,str) else typ
            if any(t in ('Article','NewsArticle','BlogPosting','ReportageNewsArticle') for t in (typ or [])): yield v
            for x in v.values():
                if isinstance(x,(dict,list)): yield from walk(x)
    for el in soup.select('script[type="application/ld+json"]'):
        try: yield from walk(json.loads(el.string or el.get_text()))
        except (ValueError,TypeError): continue

def enrich(item,soup):
    data = next(json_articles(soup),{})
    heading = soup.select_one('h1')
    title = meta(soup,'og:title','twitter:title') or data.get('headline') or (clean(heading.get_text(' ',strip=True)) if heading else '') or item['title']
    title = re.sub(r'\s*[|–-]\s*Stade Rochelais\s*$','',title,flags=re.I)
    if title.lower() in ('stade rochelais','actualités'): title = item['title']
    item['title'] = title
    date = parse_date(meta(soup,'article:published_time','datePublished','date') or data.get('datePublished'))
    if date: item['date'] = date
    img = data.get('image','')
    if isinstance(img,list): img = img[0] if img else ''
    if isinstance(img,dict): img = img.get('url') or img.get('contentUrl') or ''
    # Prefer listing cover if available; avoid unrelated inline photos/logos.
    item['image'] = item['image'] or valid_image(meta(soup,'og:image:secure_url','og:image','twitter:image')) or valid_image(img)
    item['summary'] = item['summary'] or meta(soup,'og:description','description') or ''
    return item

def build(items):
    root = ET.Element('rss',version='2.0'); channel = ET.SubElement(root,'channel')
    def add(parent,tag,value): ET.SubElement(parent,tag).text = value
    add(channel,'title','Stade Rochelais – Actualités'); add(channel,'link',SOURCE); add(channel,'description','Actualités du site officiel du Stade Rochelais. Flux non officiel.'); add(channel,'language','fr-FR'); add(channel,'ttl','15')
    add(channel,'lastBuildDate',format_datetime(datetime.now(timezone.utc)))
    for item in sorted(items,key=lambda i:i['date'],reverse=True):
        el = ET.SubElement(channel,'item'); add(el,'title',item['title']); add(el,'link',item['url']); ET.SubElement(el,'guid',isPermaLink='true').text = item['url']; add(el,'pubDate',format_datetime(item['date']))
        if item['summary']: add(el,'description',item['summary'])
        if item['image']:
            ET.SubElement(el,f'{{{MEDIA}}}content',url=item['image'],medium='image'); ET.SubElement(el,f'{{{MEDIA}}}thumbnail',url=item['image'])
            mime = mimetypes.guess_type(urlsplit(item['image']).path)[0]
            if mime and mime.startswith('image/'): ET.SubElement(el,'enclosure',url=item['image'],length='0',type=mime)
    ET.indent(root); return ET.tostring(root,encoding='utf-8',xml_declaration=True)

def main():
    items = listing(fetch(SOURCE))
    if not items: raise RuntimeError('Aucune actualité datée trouvée : le flux précédent est conservé.')
    # Keep previously discovered metadata in case an article temporarily fails.
    old = {}
    target = Path('feed.xml')
    if target.exists():
        try:
            for el in ET.parse(target).findall('./channel/item'):
                from email.utils import parsedate_to_datetime
                media = el.find(f'{{{MEDIA}}}content')
                old[el.findtext('link')] = {'url':el.findtext('link'),'title':el.findtext('title'),'date':parsedate_to_datetime(el.findtext('pubDate')),'summary':el.findtext('description') or '', 'image':media.get('url','') if media is not None else ''}
        except (ET.ParseError,ValueError,TypeError): pass
    for i in items:
        prior = old.get(i['url'],{})
        for k in ('title','summary','image'):
            if not i[k]: i[k] = prior.get(k,'')
        if prior.get('date') and prior['date'].date() == i['date'].date(): i['date'] = prior['date']
        # Fetch article whenever metadata is incomplete or this is a new entry.
        if i['url'] not in old or not i['image'] or not i['title']:
            try: enrich(i,fetch(i['url']))
            except (requests.RequestException,ValueError,TypeError) as exc: print(f'Article inaccessible {i["url"]}: {exc}',file=sys.stderr)
        if i['title']: old[i['url']] = i
    if not old or not any(i['title'] for i in items): raise RuntimeError('Aucun titre récupéré sur la page courante ; flux précédent conservé.')
    result = sorted(old.values(),key=lambda i:i['date'],reverse=True)[:100]
    tmp = target.with_suffix('.tmp'); tmp.write_bytes(build(result)); tmp.replace(target)
    print(f'{len(result)} actualités, {sum(bool(i["image"]) for i in result)} avec photo.')

if __name__ == '__main__': main()
