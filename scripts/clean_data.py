"""Validate, normalize and deduplicate retrieved records; preserve provenance."""
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def clean(records,allow_partial=False):
    items={}
    for r in records:
        ident=str(r.get('source_subject_id',''))
        if not re.fullmatch(r'\d+',ident): raise ValueError('invalid source ID')
        url=f'https://movie.douban.com/subject/{ident}/'
        if r.get('source_url')!=url: raise ValueError('invalid source URL')
        title=' '.join(r.get('title','').split())
        if not title: raise ValueError('missing title')
        year=r.get('release_year'); score=r.get('source_rating')
        if type(year) is not int or not 1880<=year<=2200: raise ValueError('invalid year')
        if type(score) not in (int,float) or not 0<=score<=10: raise ValueError('invalid rating')
        tags=sorted(set(' '.join(t.split()) for t in r.get('tags',[]) if t.strip()))
        director=' '.join(r.get('director','').split())
        synopsis=' '.join(r.get('synopsis','').split())
        reviews={}
        for review in r.get('reviews',[]):
            content=' '.join(review.get('excerpt','').split())
            stars=review.get('stars')
            if stars is not None and (type(stars) is not int or not 1<=stars<=5): raise ValueError('invalid review star')
            if content: reviews[(content,stars)]={'excerpt':content,'stars':stars}
        missing=[name for name,v in [('director',director),('tags',tags),('synopsis',synopsis),('reviews',reviews)] if not v]
        if missing and not allow_partial: raise ValueError(f'{ident}: missing {missing}; use --allow-partial only for development')
        items[ident]=dict(source_subject_id=ident,title=title,release_year=year,director=director,tags=tags,synopsis=synopsis,source_rating=score,source_url=url,source_fetched_at=r['source_fetched_at'],reviews=list(reviews.values()),missing=missing,source_listing_url=r.get('source_listing_url'))
    return list(items.values())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=ROOT/'data/raw/douban.json');p.add_argument('--output',type=Path,default=ROOT/'data/processed/movies.json');p.add_argument('--allow-partial',action='store_true')
    a=p.parse_args(); cleaned=clean(json.loads(a.input.read_text(encoding='utf-8')),a.allow_partial)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(cleaned,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Cleaned: {len(cleaned)} films, {sum(bool(r["missing"]) for r in cleaned)} incomplete')
