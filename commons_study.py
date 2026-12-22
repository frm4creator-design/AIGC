"""Measure licensed Commons copies with explicit source or alternate-version links."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

def measure(path, model):
    from clip_meter import measure as analyze
    return analyze(path, model)

PLATFORMS = {
    'TikTok': r'https://(?:(?:(?:www\.)?tiktok\.com/@[a-zA-Z0-9._]{1,32}/video/\d{15,22})|(?:v[tm]\.tiktok\.com/[A-Za-z0-9]{5,20}))/?',
    'Instagram Reels': r'https://(?:www\.)?instagram\.com/reels?/[A-Za-z0-9_-]{6,18}/?'
}
LICENSES = {'CC0', 'CC BY 4.0', 'CC BY-SA 4.0', 'CC BY 3.0', 'CC BY-SA 3.0', 'Public domain'}
PREFERRED = {'TikTok':172779670,'Instagram Reels':172774494}
API = 'https://commons.wikimedia.org/w/api.php?'
LIMIT = 16_000_000


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('No redirects')


def get(url,limit):
    req = Request(url,headers={'User-Agent':'AIGC429Study/1.0 (https://github.com/frm4creator-design/AIGC)'})
    with build_opener(RejectRedirects()).open(req,timeout=16) as r:
        data = r.read(limit+1)
    if len(data)>limit:
        raise ValueError('Oversize')
    return data


def query(**kw):
    params = dict(action='query',format='json',prop='revisions|imageinfo',rvprop='content',rvslots='main',
                  iiprop='url|size|mime|extmetadata',iiextmetadatafilter='LicenseShortName|Restrictions')
    result = json.loads(get(API+urlencode(dict(params,**kw)),1_500_000))
    return list(result['query']['pages'].values())


def eligible(p,site):
    i = p['imageinfo'][0]
    meta = i['extmetadata']
    license_name = meta['LicenseShortName']['value']
    if (license_name not in LICENSES or meta.get('Restrictions',{}).get('value')
            or i['mime'] not in ('video/webm','video/ogg','application/ogg')
            or not 1<=i['duration']<=90 or not 0<i['size']<=LIMIT
            or not 0<i['width']<=i['height']<=2160):
        return
    url = i['url'].split('?')[0]
    if not re.fullmatch(r'https://upload\.wikimedia\.org/wikipedia/commons/[0-9a-f]/[0-9a-f]{2}/[^/?#\\]+\.(?:webm|ogv|ogg)',url,re.I):
        return
    raw = p['revisions'][0]['slots']['main']['*']
    if re.search(r'unknown (?:source|author)|original creator is unknown|deletion request|possible copyvio|no permission|fair use',raw,re.I):
        return
    # A citation to a song or unrelated site in the description is insufficient.
    fields = re.findall(r'^[ \t]*\|[ \t]*(?:source|other versions)[ \t]*=(.*?)(?=\n[ \t]*(?:\||\}\})|\Z)',raw,re.I|re.M|re.S)
    posts = {u.split('?')[0] for f in fields for u in re.findall(r'https://[^\s\]|}<>"]+',f)
             if re.fullmatch(PLATFORMS[site],u.split('?')[0])}
    if len(posts)!=1:
        return
    pid = int(p['pageid'])
    return dict(platform=site,page=pid,credit='https://commons.wikimedia.org/?curid='+str(pid),
                license=license_name,post=posts.pop(),_url=url,_size=i['size'])


def candidates(site,picks,day,seen_pages=()):
    term = 'tiktok.com' if site=='TikTok' else 'instagram.com/reel'
    search = 'filetype:video insource:"'+term+'"'
    # Try exact chart IDs before unrelated production references.
    wanted = [r['id'] for r in picks if re.fullmatch('[A-Za-z0-9_-]{6,22}',r.get('id',''))][:2]
    attempts = []
    if wanted:
        attempts.append(dict(generator='search',gsrnamespace=6,gsrlimit=5,
                             gsrsearch=search+' ('+' OR '.join('insource:"'+key+'"' for key in wanted)+')'))
    if PREFERRED[site] not in seen_pages:
        attempts.append(dict(pageids=str(PREFERRED[site])))
    # Check the most recent pool before a rotating older page. Older pages can be empty.
    for offset in (0,42+(day.toordinal()%3)*30):
        attempts.append(dict(generator='search',gsrnamespace=6,gsrlimit=42 if not offset else 30,
                             gsrsort='create_timestamp_desc',gsroffset=offset,
                             gsrsearch=search+' -insource:realdonaldtrump -insource:whitehouse'))
    for params in attempts:
        try:
            pages = query(**params)
        except Exception:
            continue
        def rank(page):
            label = page.get('title','').casefold()
            craft = any(word in label for word in ('story','tutorial','teach','workflow','edit','animation','video art','history'))
            return (not craft,page.get('index',0))
        for p in sorted(pages,key=rank):
            try:
                candidate = eligible(p,site)
                if candidate:
                    candidate['onChart'] = any(urlsplit(x['url']).path.strip('/')==
                        urlsplit(candidate['post']).path.strip('/') for x in picks)
                    if not candidate['onChart']:
                        if any(key in params.get('gsrsearch','') for key in wanted):
                            continue
                        if re.search(r'/@(?:jd|cabinet|whitehouse|realdonaldtrump)/',candidate['post'],re.I):
                            continue
                    yield candidate
            except (ValueError,KeyError,IndexError,TypeError):
                continue


def collect(state,charts,day,model):
    if state.get('date')==day.isoformat():
        return state
    past = state.get('lessons',[])[-8:]
    seen = state.get('seen',[])[-80:]
    report = dict(schema='429-public-v1',date=day.isoformat(),status={},lessons=past,seen=seen)
    for site in PLATFORMS:
        picks = charts.get(site,{}).get('picks',[])[:2]
        report['status'][site] = 'no_new_eligible_copy'
        for item in candidates(site,picks,day,seen):
            if item['page'] in seen or any(item['post']==x['post'] for x in past):
                continue
            seen.append(item['page'])
            try:
                data = get(item.pop('_url'),LIMIT)
                if len(data)!=item.pop('_size'):
                    raise ValueError('Size mismatch')
                digest = hashlib.sha256(data).hexdigest()
                if any(x['digest']==digest for x in past):
                    report['status'][site] = 'duplicate'
                    break
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp)/'copy'
                    path.write_bytes(data)
                    metrics = measure(path,model)
                past.append(dict(item,date=day.isoformat(),digest=digest,metrics=metrics))
                report['status'][site] = metrics['audio']['status']
            except Exception:
                report['status'][site] = 'media_unavailable'
            break
    report['lessons'] = past[-8:]
    return report


if __name__=='__main__':
    path = Path('notes/pulse.json')
    old = json.loads(path.read_text()) if path.exists() else {}
    day = datetime.now(timezone(timedelta(hours=8))).date()
    study = json.loads(Path('notes/study.json').read_text())
    charts = study.get('creator',{}).get('shortForm',{}).get('platforms',{}) if study.get('day')==str(day) else {}
    report = collect(old,charts,day,Path('yamnet.tflite'))
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'])
