"""Trellis Lead Finder: permission-aware discovery and factual website evidence."""
import csv, io, re, json, time, socket, ipaddress, hashlib
from datetime import datetime, timezone
from urllib.parse import urlsplit, urljoin, urlencode
from urllib.robotparser import RobotFileParser
from pathlib import Path
import pandas as pd
import requests, urllib3
from bs4 import BeautifulSoup

STATES=dict(x.split(':') for x in ('AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|CT:Connecticut|DE:Delaware|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|WA:Washington|WV:West Virginia|WI:Wisconsin|WY:Wyoming|DC:District of Columbia').split('|'))
CITIES={'FL':['Miami','Fort Lauderdale','West Palm Beach','Fort Myers','Cape Coral','Naples','Tampa','St. Petersburg','Orlando','Jacksonville','Sarasota'], 'TX':['Dallas','Fort Worth','Houston','Austin','San Antonio','McAllen','Frisco','Plano'], 'CA':['Los Angeles','San Diego','San Francisco','Riverside','San Bernardino','Sacramento','San Jose','Irvine'], 'NC':['Charlotte','Raleigh','Cary','Wilmington','Durham','Winston-Salem'], 'AZ':['Phoenix','Scottsdale','Tucson','Lake Havasu City','Kingman','Prescott','Yuma']}
PATTERNS={'Outdoor living design & build':r'outdoor[ -]living|backyard[ -](design|remodel|transform)', 'Swimming pools':r'pool[ -](builder|construction|design|install|remodel)|custom[ -]pools?|swimming[ -]pools?|\bpools\b', 'Landscape design':r'landscap|garden[ -]design|landscape[ -]architect', 'Pergolas':r'pergola|louv[er]+[ -]roof|shade[ -]structure|patio[ -]cover', 'Outdoor kitchens':r'outdoor[ -]kitchen', 'Decks and patios':r'\bdeck(s|ing)?\b|\bpatios?\b|porch', 'Hardscaping':r'hardscap|\bpavers?\b|retaining[ -]wall', 'Screen enclosures':r'screen[ -](enclosure|porch)|pool[ -]enclosure|\blanai\b', 'Saunas and hot tubs':r'\bsaunas?\b|hot[ -]tub'}
ALIASES={'company':['company','business name','business','name','title','company name','professional name'],'website':['website','website url','web site','url','domain','site'],'city':['city','town','locality'],'state':['state','region','province'],'niche':['niche','category','industry','service','business type','categories'],'email':['email','email address','business email'],'phone':['phone','phone number','telephone'],'source_url':['source url','listing url','houzz url','google maps url'],'do_not_contact':['do not contact','opt out','unsubscribed'],'address':['address','full address','street address'],'country':['country'],'facebook':['facebook','facebook url'],'instagram':['instagram','instagram url']}
BASE=['company','website','city','state','niche','email','phone','source_url','source_file','source_row','permission_status','permission_note','do_not_contact','address','country','facebook','instagram','source_license','discovered_at']
AGENT='TrellisLeadFinder/1.0 (limited business website research)'
BLOCKED=('houzz.com','houzz.in','google.com','google.co.in','googleapis.com','gstatic.com','facebook.com','instagram.com','linkedin.com','yelp.com','pinterest.com','tiktok.com','youtube.com','x.com','twitter.com','maps.app.goo.gl')

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def norm(s): return ''.join(c for c in str(s).lower() if c.isalnum())
def state_code(s):
    s=str(s).strip(); return next((k for k,v in STATES.items() if s.upper()==k or norm(s)==norm(v)),s)
def yes(s): return str(s).strip().lower() in ('1','yes','true','y','opted out','unsubscribed')
def categories(text): return [k for k,p in PATTERNS.items() if re.search(p,str(text),re.I)]
def meta_link(company): return 'https://www.facebook.com/ads/library/?'+urlencode({'active_status':'active','ad_type':'all','country':'US','q':company,'search_type':'keyword_unordered'})
def search_link(company,city,state): return 'https://www.google.com/search?'+urlencode({'q':f'{company} {city} {state} official website'})
def website_url(s):
    s=str(s).strip(); return s if '://' in s else ('https://'+s if s else '')
def host(s):
    try: return (urlsplit(website_url(s)).hostname or '').lower().removeprefix('www.')
    except ValueError: return ''
def import_file(data, filename, permission_note, default_source=''):
    if not permission_note.strip(): raise ValueError('A documented reuse basis is required.')
    if filename.lower().endswith('.xlsx'):
        sheets=pd.read_excel(io.BytesIO(data),sheet_name=None,dtype=str,engine='openpyxl').items()
    elif filename.lower().endswith('.csv'):
        sheets=[('',pd.read_csv(io.BytesIO(data),dtype=str,encoding='utf-8-sig'))]
    else: raise ValueError('Use CSV or XLSX.')
    rows=[]
    for sheet,df in sheets:
        if len(df)>50000: raise ValueError('Maximum 50,000 rows per sheet.')
        for i,raw in enumerate(df.fillna('').to_dict('records'),2):
            c={norm(k):str(v).strip() for k,v in raw.items()}; r={k:'' for k in BASE}
            for key,aliases in ALIASES.items(): r[key]=next((c[norm(a)] for a in aliases if c.get(norm(a))), '')
            if not r['company']: continue
            r.update(state=state_code(r['state']),website=website_url(r['website']),source_file=filename+(':'+sheet if sheet else ''),source_row=str(i),source_url=r['source_url'] or default_source,permission_note=permission_note,discovered_at=now())
            r['permission_status']='APPROVED' if host(r['source_url']) and r['source_url'].startswith(('https://','http://')) else 'UNKNOWN'
            rows.append(r)
    return rows

def dedup(rows):
    result={}
    for r0 in rows:
        r=dict(r0); key=(norm(r.get('company','')),norm(r.get('city','')),state_code(r.get('state','')))
        if not key[0]: continue
        if key not in result: result[key]=r; continue
        a=result[key]
        # preserve suppression, and provenance of all sources; do not copy fields from unapproved records
        a['do_not_contact']='yes' if yes(a.get('do_not_contact')) or yes(r.get('do_not_contact')) else a.get('do_not_contact','')
        a['duplicate_sources']='; '.join(dict.fromkeys(filter(None,[a.get('duplicate_sources'),a.get('source_url'),r.get('source_url')])))
        if a.get('permission_status')==r.get('permission_status')=='APPROVED':
            for k in BASE:
                if k not in ('source_url','source_file','source_row','permission_note','source_license') and not a.get(k): a[k]=r.get(k,'')
        if r.get('source_license') and r['source_license'] not in a.get('source_license',''): a['source_license']='; '.join(filter(None,[a.get('source_license'),r['source_license']]))
    # suppress known exact business/domain opt-outs across locations, conservatively
    suppressed={host(r.get('website','')) for r in result.values() if yes(r.get('do_not_contact')) and host(r.get('website',''))}
    for r in result.values():
        if host(r.get('website','')) in suppressed: r['do_not_contact']='yes'
    return list(result.values())

def filter_rows(rows,state,city,selected):
    matched=[]; holds=[]
    for r in rows:
        if r.get('permission_status')!='APPROVED' or yes(r.get('do_not_contact')): continue
        if not r.get('state') or not r.get('city') or not r.get('niche'): holds.append(r); continue
        if r.get('country') and norm(r['country']) not in ('us','usa','unitedstates','unitedstatesofamerica'): continue
        if state_code(r['state'])!=state or norm(r['city'])!=norm(city): continue
        if set(categories(r['niche']+' '+r['company'])) & set(selected) or r['niche'] in selected: matched.append(r)
        else: holds.append(r)
    return matched,holds

def osm_query(state,city,selected):
    if state not in STATES or not city.strip() or len(city)>80: raise ValueError('Invalid market')
    # state and city boundary, not unbounded text search; escape literals via JSON
    terms={'Outdoor living design & build':'outdoor living|backyard design','Swimming pools':'pool builder|pool construction|custom pools|swimming pool|pools','Landscape design':'landscap|garden design','Pergolas':'pergola|patio cover|louver','Outdoor kitchens':'outdoor kitchen','Decks and patios':'deck|patio|porch','Hardscaping':'hardscap|pavers','Screen enclosures':'screen enclosure|lanai','Saunas and hot tubs':'sauna|hot tub'}
    regex='|'.join(terms[k] for k in selected if k in terms)
    if not regex: raise ValueError('Select at least one category')
    clauses=[f'nwr["name"~{json.dumps(regex)},i](area.c);']
    if 'Landscape design' in selected: clauses.append('nwr["craft"="gardener"]["name"](area.c);')
    return f'[out:json][timeout:35];area["ISO3166-2"="US-{state}"]["boundary"="administrative"]->.s;rel(area.s)["boundary"="administrative"]["name"={json.dumps(city)}]["admin_level"~"^(6|7|8|9|10)$"];map_to_area->.c;('+''.join(clauses)+');out tags 500;'

def parse_osm(payload,state,city):
    if payload.get('remark'): raise RuntimeError('Overpass returned a warning/partial result: '+str(payload['remark'])[:300])
    rows=[]
    for el in payload.get('elements',[]):
        t=el.get('tags',{}); name=t.get('name',''); cats=categories(name+' '+t.get('description','')+' '+('landscape design' if t.get('craft')=='gardener' else ''))
        if not name or not cats: continue
        if t.get('leisure') in ('swimming_pool','water_park','sports_centre','park') or t.get('amenity') in ('school','university','restaurant','public_bath') or t.get('tourism') in ('hotel','motel','resort'): continue
        # A name match alone is only a candidate, never proof of contracting services.
        r={k:'' for k in BASE}; r.update(company=name,city=city,state=state,niche='; '.join(cats),website=website_url(t.get('website') or t.get('contact:website','')),email=t.get('contact:email',t.get('email','')),phone=t.get('contact:phone',t.get('phone','')),source_url=f'https://www.openstreetmap.org/{el["type"]}/{el["id"]}',source_license='© OpenStreetMap contributors; ODbL 1.0; https://www.openstreetmap.org/copyright',permission_status='APPROVED',permission_note='OpenStreetMap ODbL; attribution and applicable share-alike required',country='USA',discovered_at=now(),address=' '.join(filter(None,[t.get('addr:housenumber'),t.get('addr:street')])))
        rows.append(r)
    return dedup(rows)

def discover(state,city,selected):
    q=osm_query(state,city,selected)
    with requests.post('https://overpass-api.de/api/interpreter',data={'data':q},headers={'User-Agent':AGENT},timeout=(10,55),stream=True) as resp:
        resp.raise_for_status(); body=bytearray()
        for chunk in resp.iter_content(65536):
            body.extend(chunk)
            if len(body)>3_000_000: raise RuntimeError('Response exceeds size limit')
    return parse_osm(json.loads(body),state,city)

# Website access: pin validated public IP, preserve TLS hostname, no cross-domain redirects.
def checked_target(url):
    p=urlsplit(url); h=p.hostname or ''
    if p.scheme not in ('https','http') or p.username or p.password or not h or p.port not in (None,80 if p.scheme=='http' else 443): raise ValueError('Unsupported URL')
    h=h.lower().rstrip('.')
    if any(h==b or h.endswith('.'+b) for b in BLOCKED) or re.search(r'(^|\.)(google|houzz)\.',h): raise ValueError('Restricted source; use manual link instead')
    ips={a[4][0] for a in socket.getaddrinfo(h,p.port or (443 if p.scheme=='https' else 80),type=socket.SOCK_STREAM)}
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips): raise ValueError('Non-public network target blocked')
    return p,h,sorted(ips)[0]

def get_page(url):
    p,h,ip=checked_target(url); port=p.port or (443 if p.scheme=='https' else 80)
    pool=(urllib3.HTTPSConnectionPool(ip,port,assert_hostname=h,server_hostname=h,cert_reqs='CERT_REQUIRED') if p.scheme=='https' else urllib3.HTTPConnectionPool(ip,port))
    path=(p.path or '/')+('?' +p.query if p.query else '')
    resp=None
    try:
        resp=pool.request('GET',path,headers={'Host':h,'User-Agent':AGENT,'Accept':'text/html,text/plain','Accept-Encoding':'identity'},timeout=urllib3.Timeout(connect=5,read=8,total=15),retries=False,redirect=False,preload_content=False)
        status=resp.status; headers=dict(resp.headers); content=resp.read(800001,decode_content=False)
        if len(content)>800000: raise ValueError('Page exceeds size limit')
        return status,headers,content.decode('utf-8','replace')
    finally:
        if resp: resp.close()
        pool.close()

def allowed_by_robots(base):
    u=urljoin(base,'/robots.txt'); status,headers,body=get_page(u)
    rp=RobotFileParser(); rp.set_url(u)
    if status in (404,410): rp.parse(['User-agent: *','Disallow:'])
    elif status==200 and not body.lstrip().lower().startswith(('<!doctype','<html')): rp.parse(body.splitlines())
    else: raise RuntimeError(f'robots.txt unavailable ({status}); no pages fetched')
    return rp

def parse_html(html,url):
    soup=BeautifulSoup(html,'html.parser'); title=soup.title.get_text(' ',strip=True) if soup.title else ''
    for x in soup(['script','style','noscript','svg']): x.decompose()
    text=soup.get_text(' ',strip=True)[:40000]; emails=set(); phones=set(); socials={}; portfolio=[]; contact=[]; candidates=[]
    for a in soup.find_all('a',href=True):
        href=a['href'].strip(); label=a.get_text(' ',strip=True); dest=urljoin(url,href)
        if href.lower().startswith('mailto:'):
            value=href[7:].split('?')[0];
            if re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value): emails.add(value)
        elif href.lower().startswith('tel:'): phones.add(href[4:].split('?')[0])
        elif dest.startswith(('http://','https://')):
            dh=host(dest)
            for plat,domain in [('facebook','facebook.com'),('instagram','instagram.com'),('youtube','youtube.com'),('linkedin','linkedin.com')]:
                if dh==domain and not re.search(r'/share|/sharer|/intent|/dialog',dest,re.I): socials.setdefault(plat,dest)
            if dh==host(url) and urlsplit(dest).scheme in ('https','http'):
                dest=dest.split('#')[0]; hint=label+' '+urlsplit(dest).path
                if re.search(r'portfolio|gallery|projects|our work',hint,re.I): portfolio.append(dest); candidates.append(dest)
                elif re.search(r'contact|about|services',hint,re.I): contact.append(dest); candidates.append(dest)
    return {'title':title,'service_signals':categories(title+' '+text),'emails':sorted(emails),'phones':sorted(phones),'socials':socials,'portfolio':list(dict.fromkeys(portfolio))[:10],'contact':list(dict.fromkeys(contact))[:10],'candidates':list(dict.fromkeys(candidates)),'image_elements':len(soup.find_all('img'))}

def audit_website(url):
    url=website_url(url); p,h,ip=checked_target(url); root=f'{p.scheme}://{p.netloc}/'; robot=allowed_by_robots(root); delay=max(2,robot.crawl_delay(AGENT) or robot.crawl_delay('*') or 2)
    if delay>15: raise RuntimeError('Requested crawl delay exceeds interactive limit; manual review required')
    pages=[]; findings=[]; queue=[url]; seen=set(); errors=[]
    while queue and len(seen)<3:
        u=queue.pop(0)
        if u in seen or host(u)!=host(root): continue
        seen.add(u)
        # only exact origin; www changes must be opened manually
        if urlsplit(u).netloc.lower()!=p.netloc.lower() or urlsplit(u).scheme!=p.scheme: continue
        if not robot.can_fetch(AGENT,u): errors.append('Robots denied: '+u); continue
        time.sleep(delay)
        try:
            status,headers,html=get_page(u)
            if status!=200: errors.append(f'HTTP {status}: {u}'); continue
            if 'html' not in headers.get('Content-Type',headers.get('content-type','')).lower(): errors.append('Not HTML: '+u); continue
            data=parse_html(html,u); findings.append(data); pages.append(u)
            if len(seen)==1: queue.extend(data['contact'][:1]+data['portfolio'][:1]+data['candidates'][:3])
        except Exception as e: errors.append(str(e)[:200])
    if not pages: raise RuntimeError('; '.join(errors) or 'No permitted pages found')
    out={'website_checked_at':now(),'website_audit_status':'PARTIAL' if errors else 'FETCHED','website_evidence_urls':' | '.join(pages),'website_title':findings[0]['title'],'service_signals':'; '.join(sorted({x for f in findings for x in f['service_signals']})),'website_emails':'; '.join(sorted({x for f in findings for x in f['emails']})),'website_phones':'; '.join(sorted({x for f in findings for x in f['phones']})),'portfolio_urls':' | '.join(dict.fromkeys(x for f in findings for x in f['portfolio'])),'contact_urls':' | '.join(dict.fromkeys(x for f in findings for x in f['contact'])),'image_elements':sum(f['image_elements'] for f in findings),'website_errors':' | '.join(errors)}
    for f in findings:
        for k,v in f['socials'].items(): out.setdefault(k+'_found',v)
    return out

def export_v2(rows):
    with (Path(__file__).parent/'v2_schema.csv').open(encoding='utf-8') as f: schema=next(csv.reader(f))
    out=[]
    for row in rows:
        r={k:row.get(k,'') for k in schema}; r['lead_id']='TL-'+hashlib.sha256((norm(r['company'])+'|'+norm(r['city'])+'|'+r['state']).encode()).hexdigest()[:16]; r['identity_status']='UNVERIFIED'; r['ad_status']='NOT_CHECKED'; r['notes']='Website extraction is a research lead, not verified quality/financial fit. '+str(row.get('website_evidence_urls',''))+' | '+str(row.get('portfolio_urls',''))+' | '+str(row.get('source_license',''))+' | '+str(row.get('manual_creative_notes',''))+' | '+str(row.get('manual_commercial_notes','')); out.append(r)
    return out,schema

def csv_bytes(rows,fields=None):
    # Protect spreadsheet consumers from formula injection.
    fields=fields or list(dict.fromkeys(k for r in rows for k in r)) or BASE
    s=io.StringIO(); w=csv.DictWriter(s,fieldnames=fields,extrasaction='ignore'); w.writeheader()
    for r in rows:
        clean={k:("'"+str(v) if str(v).lstrip().startswith(('=','+','-','@')) else v) for k,v in r.items()}; w.writerow(clean)
    return s.getvalue().encode('utf-8-sig')
