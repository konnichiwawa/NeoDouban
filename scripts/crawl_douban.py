"""Fetch a small, robots-allowed public sample; never bypass blocking."""
import argparse,json,time,re
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1]
BASE='https://movie.douban.com'
AGENT='NeoDoubanCourseProject/1.0 (educational small sample)'
def parse_subject(html,url):
    soup=BeautifulSoup(html,'html.parser')
    def val(sel):
        v=soup.select_one(sel)
        return v.get_text(' ',strip=True) if v else ''
    reviews=[]
    for c in soup.select('#hot-comments .comment-item, #comments-section .comment-item')[:3]:
        txt=c.select_one('.short')
        stars=c.select_one('[class*="allstar"]')
        match=re.search(r'allstar([1-5])0', ' '.join(stars.get('class',[]))) if stars else None
        if txt and txt.get_text(strip=True):
            reviews.append({'excerpt':txt.get_text(' ',strip=True)[:24], 'stars':int(match.group(1)) if match else None})
    year=re.search(r'\d{4}',val('span.year'))
    rating=val('[property="v:average"]')
    return {'source_subject_id':re.search(r'/subject/(\d+)/',url).group(1),'source_url':url,
            'source_fetched_at':datetime.now(timezone.utc).isoformat(),'title':val('[property="v:itemreviewed"]'),
            'release_year':int(year.group()) if year else None,
            'director': ' / '.join(x.get_text(' ',strip=True) for x in soup.select('a[rel="v:directedBy"]')),
            'tags': [x.get_text(' ',strip=True) for x in soup.select('[property="v:genre"]')],
            'synopsis': val('[property="v:summary"]')[:100], 'source_rating':float(rating) if rating else None,
            'reviews':reviews}
def crawl(limit,out):
    session=requests.Session(); session.headers['User-Agent']=AGENT
    def get(url):
        resp=session.get(url,timeout=20,allow_redirects=False)
        resp.raise_for_status()
        if resp.status_code!=200: raise RuntimeError(f'redirect or block: {resp.status_code}')
        return resp.text
    robots=RobotFileParser(); robots.parse(get(BASE+'/robots.txt').splitlines())
    delay=max(5,robots.crawl_delay(AGENT) or 0,robots.crawl_delay('*') or 0)
    def fetch(url):
        if not robots.can_fetch(AGENT,url): raise RuntimeError('robots disallow '+url)
        time.sleep(delay)
        return get(url)
    soup=BeautifulSoup(fetch(BASE+'/top250'),'html.parser')
    urls=list(dict.fromkeys(a['href'] for a in soup.select('.item .hd a[href]') if re.fullmatch(r'https://movie\.douban\.com/subject/\d+/',a['href'])))
    if not urls: raise RuntimeError('no public subject links; stop')
    out.parent.mkdir(parents=True,exist_ok=True)
    results=[]
    for url in urls[:limit]:
        try:
            rec=parse_subject(fetch(url),url)
            if not rec['title'] or not rec['tags'] or not rec['reviews']: raise RuntimeError('incomplete public page')
            results.append(rec)
            out.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
            print('Fetched:',rec['title'],len(rec['reviews']),flush=True)
        except (requests.RequestException,RuntimeError) as exc:
            print('Stopped without bypass:',exc,flush=True); break
    if not results: raise RuntimeError('no records fetched')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--limit',type=int,default=8); p.add_argument('--out',type=Path,default=ROOT/'data/raw/douban.json')
    args=p.parse_args()
    if not 1<=args.limit<=20: p.error('limit must be 1..20')
    crawl(args.limit,args.out)
