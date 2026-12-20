"""Partial fallback: save actual public Top250 list metadata, never invented reviews."""
import json,time,re
from datetime import datetime,timezone
from pathlib import Path
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from scripts.crawl_douban import BASE,AGENT,ROOT
def main():
    s=requests.Session();s.headers['User-Agent']=AGENT
    r=s.get(BASE+'/robots.txt',timeout=20,allow_redirects=False);r.raise_for_status()
    if r.status_code!=200: raise RuntimeError('robots unavailable')
    robots=RobotFileParser();robots.parse(r.text.splitlines())
    url=BASE+'/top250'
    if not robots.can_fetch(AGENT,url): raise RuntimeError('robots disallow listing')
    time.sleep(5)
    r=s.get(url,timeout=20,allow_redirects=False);r.raise_for_status()
    if r.status_code!=200: raise RuntimeError('listing blocked')
    soup=BeautifulSoup(r.text,'html.parser')
    result=[]
    for item in soup.select('.item')[:10]:
        a=item.select_one('.hd a');bd=item.select_one('.bd p')
        title=item.select_one('.hd .title'); rating=item.select_one('.rating_num')
        if not all((a,bd,title,rating)): continue
        u=a['href']; ident=re.search(r'/subject/(\d+)/',u)
        text=bd.get_text(' ',strip=True); year=re.search(r'\b(\d{4})\s*/',text)
        director=re.search(r'导演:\s*(.*?)(?:主演:|\d{4}\s*/|$)',text)
        parts=text.split('/')
        tags=parts[-1].strip().split() if len(parts)>=3 else []
        if not ident or not year or not director or not tags: continue
        result.append(dict(source_subject_id=ident.group(1),source_url=u,source_listing_url=url,source_fetched_at=datetime.now(timezone.utc).isoformat(),title=title.get_text(strip=True),release_year=int(year.group(1)),director=director.group(1).strip(),tags=tags,source_rating=float(rating.get_text()),synopsis='',reviews=[],data_quality='listing_only'))
    if not result: raise RuntimeError('no list records')
    (ROOT/'data/raw/douban_listing.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Collected public listing records:',len(result))
if __name__=='__main__': main()
