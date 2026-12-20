"""Parse public pages normally accessible to the user and saved as <subject_id>.html.
Do not use this to work around access control; save only freely accessible pages."""
import argparse,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.crawl_douban import parse_subject
from bs4 import BeautifulSoup
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--out',type=Path,default=ROOT/'data/raw/douban.json')
    args=p.parse_args();records=[]
    for file in sorted(args.directory.glob('*.html')):
        if not re.fullmatch(r'\d+',file.stem):continue
        html=file.read_text(encoding='utf-8')
        url=f'https://movie.douban.com/subject/{file.stem}/'
        soup=BeautifulSoup(html,'html.parser')
        canonical=soup.select_one('link[rel=canonical]')
        if canonical and canonical.get('href','').rstrip('/')!=url.rstrip('/'):raise ValueError('canonical URL mismatch: '+file.name)
        record=parse_subject(html,url);record['collection_method']='user_saved_public_html'
        if not record['title'] or not record['reviews']:raise ValueError('not a complete public subject page: '+file.name)
        records.append(record)
    if not records:raise ValueError('No named public subject HTML files found')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Parsed {len(records)} saved pages')
