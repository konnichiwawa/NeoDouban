import json
from pathlib import Path
import pytest
from sqlalchemy.exc import IntegrityError
from scripts.clean_data import clean
from scripts.import_data import import_data
ROOT=Path(__file__).resolve().parents[1]
def call(c,method,path,body=None,code=200):
    headers={'X-CSRF-Token':c.get('/api/session').json['csrf']}
    r=c.open('/api'+path,method=method,json=body,headers=headers)
    assert r.status_code==code, (path,r.status_code,r.json)
    return r.json
def account(app,name):
    c=app.test_client(); u=call(c,'POST','/register',{'username':name,'nickname':name,'password':'testPass123'},201)
    call(c,'POST','/login',{'username':name,'password':'testPass123'})
    return c,u['id']
def query(db,s):
    with db.connect() as c:return c.exec_driver_sql(s).scalar_one()
def insert_fail(db,s):
    with pytest.raises(IntegrityError):
        with db.begin() as c:c.exec_driver_sql(s)
def test_auth_lifecycle(app):
    c,uid=account(app,'alice')
    assert c.get('/api/session').json['user']['id']==uid
    call(c,'POST','/logout')
    assert c.get('/api/session').json['user'] is None
def test_duplicate_user(app):
    c,_=account(app,'alice');call(c,'POST','/register',{'username':'alice','nickname':'x','password':'testPass123'},409)
def test_wrong_password(app):
    c,_=account(app,'alice');call(c,'POST','/logout');call(c,'POST','/login',{'username':'alice','password':'wrong'},401)
def test_password_hash(app,db):
    account(app,'alice');assert query(db,"SELECT password_hash FROM users")!='testPass123'
def test_csrf(app):
    c=app.test_client();assert c.post('/api/register',json={'username':'a'}).status_code==403
def test_guest(client):
    assert client.get('/api/movies').status_code==200
    assert client.put('/api/movies/1/rating',json={'stars':5}).status_code==401
def test_health(client):
    assert client.get('/api/health').json['movies']==2
def test_search(client):
    assert [x['id'] for x in client.get('/api/movies?q=甲').json]==[1]
def test_filter(client):
    assert [x['id'] for x in client.get('/api/movies?tag=2').json]==[2]
def test_search_literal(client):
    assert client.get('/api/movies?q=%25').json==[]
def test_search_injection(client):
    assert client.get('/api/movies',query_string={'q':"' OR 1=1 --"}).json==[]
def test_detail(client):
    d=client.get('/api/movies/1').json;assert d['tags'][0]['name']=='剧情';assert d['movie']['rating_count']==0;assert d['movie']['average_rating'] is None
def test_missing(client):
    assert client.get('/api/movies/99').status_code==404
def test_rating_lifecycle(app,db):
    a,_=account(app,'alice')
    assert call(a,'PUT','/movies/1/rating',{'stars':5})['rating_count']==1
    assert float(call(a,'PUT','/movies/1/rating',{'stars':2})['average_rating'])==2
    assert query(db,'SELECT count(*) FROM ratings')==1
    assert call(a,'DELETE','/movies/1/rating')['rating_count']==0
@pytest.mark.parametrize('bad',[0,6,1.2,True,'5'])
def test_invalid_stars(app,bad):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/rating',{'stars':bad},400)
def test_rating_constraints(app,db):
    a,uid=account(app,'alice');call(a,'PUT','/movies/1/rating',{'stars':5})
    insert_fail(db,f'INSERT INTO ratings(user_id,movie_id,stars) VALUES({uid},1,3)')
    insert_fail(db,f'INSERT INTO ratings(user_id,movie_id,stars) VALUES({uid},2,6)')
def test_stats(app):
    a,_=account(app,'alice');b,_=account(app,'bob');c,_=account(app,'charlie')
    call(a,'PUT','/movies/1/rating',{'stars':5});call(b,'PUT','/movies/1/rating',{'stars':4})
    r=call(c,'PUT','/movies/1/rating',{'stars':3});assert float(r['average_rating'])==4 and r['rating_count']==3 and r['stars_3']==1
    r=call(b,'PUT','/movies/1/rating',{'stars':5});assert float(r['average_rating'])==4.33 and r['stars_5']==2 and r['stars_4']==0
    r=call(c,'DELETE','/movies/1/rating');assert float(r['average_rating'])==5 and r['rating_count']==2
def test_ranking(app):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/rating',{'stars':3});call(a,'PUT','/movies/2/rating',{'stars':5})
    assert [r['id'] for r in a.get('/api/ranking').json]==[2,1]
def test_review_lifecycle(app):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/review',{'content':'初始'})
    call(a,'PUT','/movies/1/review',{'content':'更新'});assert a.get('/api/movies/1').json['reviews'][0]['content']=='更新'
    call(a,'DELETE','/movies/1/review');assert a.get('/api/movies/1').json['reviews']==[]
def test_review_owned(app):
    a,_=account(app,'alice');b,_=account(app,'bob');call(a,'PUT','/movies/1/review',{'content':'A'})
    call(b,'DELETE','/movies/1/review');assert a.get('/api/movies/1').json['reviews'][0]['content']=='A'
def test_status(app):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/status',{'status':'want'});call(a,'PUT','/movies/1/status',{'status':'watched'})
    assert a.get('/api/me').json['statuses'][0]['status']=='watched';call(a,'DELETE','/movies/1/status');assert not a.get('/api/me').json['statuses']
def test_bad_status(app):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/status',{'status':'bad'},400)
def test_collection(app):
    a,_=account(app,'alice');b,_=account(app,'bob');c=call(a,'POST','/collections',{'title':'精选','description':'简介'},201)['id']
    call(a,'PUT',f'/collections/{c}/items/1',{'recommendation':'推荐'});call(a,'PUT',f'/collections/{c}/items/2',{'recommendation':'另一个'})
    assert len(b.get(f'/api/collections/{c}').json['items'])==2
    call(a,'DELETE',f'/collections/{c}/items/1');assert len(a.get(f'/api/collections/{c}').json['items'])==1
    call(a,'DELETE',f'/collections/{c}');assert a.get(f'/api/collections/{c}').status_code==404
def test_collection_permission(app):
    a,_=account(app,'alice');b,_=account(app,'bob');c=call(a,'POST','/collections',{'title':'A'},201)['id']
    call(b,'PUT',f'/collections/{c}/items/1',{'recommendation':'越权'},403);call(b,'DELETE',f'/collections/{c}',None,403)
def test_collection_dedup(app,db):
    a,_=account(app,'alice');c=call(a,'POST','/collections',{'title':'A'},201)['id']
    call(a,'PUT',f'/collections/{c}/items/1',{'recommendation':'A'});call(a,'PUT',f'/collections/{c}/items/1',{'recommendation':'B'})
    assert query(db,'SELECT count(*) FROM collection_items')==1
def test_like(app,db):
    a,aid=account(app,'alice');b,bid=account(app,'bob');call(a,'PUT','/movies/1/review',{'content':'好'})
    rid=a.get('/api/movies/1').json['reviews'][0]['id']
    assert call(b,'PUT',f'/reviews/{rid}/like')['like_count']==1
    assert call(b,'PUT',f'/reviews/{rid}/like')['like_count']==1
    insert_fail(db,f'INSERT INTO review_likes VALUES({bid},{rid},now())')
    assert call(b,'DELETE',f'/reviews/{rid}/like')['like_count']==0
    call(a,'PUT',f'/reviews/{rid}/like',None,400);insert_fail(db,f'INSERT INTO review_likes VALUES({aid},{rid},now())')
def test_follow(app,db):
    a,aid=account(app,'alice');b,bid=account(app,'bob')
    call(a,'PUT',f'/users/{bid}/follow');call(a,'PUT',f'/users/{bid}/follow')
    assert len(a.get('/api/me').json['following'])==1 and len(b.get('/api/me').json['followers'])==1
    insert_fail(db,f'INSERT INTO follows VALUES({aid},{bid},now())');insert_fail(db,f'INSERT INTO follows VALUES({aid},{aid},now())')
    call(a,'PUT',f'/users/{aid}/follow',None,400);call(a,'DELETE',f'/users/{bid}/follow');assert not a.get('/api/me').json['following']
def test_feed(app):
    a,_=account(app,'alice');b,bid=account(app,'bob');c,_=account(app,'charlie')
    call(a,'PUT',f'/users/{bid}/follow');call(b,'PUT','/movies/1/rating',{'stars':4});call(b,'PUT','/movies/1/review',{'content':'B'})
    call(c,'PUT','/movies/1/review',{'content':'C'})
    feed=a.get('/api/feed').json;assert len(feed)==2 and {r['kind'] for r in feed}=={'rating','review'} and all(r['user_id']==bid for r in feed)
def test_transaction_rollback(db):
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.exec_driver_sql("INSERT INTO tags(name) VALUES('rollback')")
            c.exec_driver_sql("INSERT INTO tags(name) VALUES('rollback')")
    assert query(db,"SELECT count(*) FROM tags WHERE name='rollback'")==0
def test_fk(db):
    insert_fail(db,'INSERT INTO movie_tags VALUES(99,1)')
def test_cascade(app,db):
    a,aid=account(app,'alice');b,_=account(app,'bob');call(a,'PUT','/movies/1/review',{'content':'A'})
    rid=a.get('/api/movies/1').json['reviews'][0]['id'];call(b,'PUT',f'/reviews/{rid}/like')
    call(a,'DELETE','/movies/1/review');assert query(db,'SELECT count(*) FROM review_likes')==0
def test_concurrent_like(app,db):
    from concurrent.futures import ThreadPoolExecutor
    a,_=account(app,'alice');b,bid=account(app,'bob');call(a,'PUT','/movies/1/review',{'content':'A'})
    rid=a.get('/api/movies/1').json['reviews'][0]['id']
    def add(_):
        with db.begin() as c:c.exec_driver_sql(f'INSERT INTO review_likes(user_id,review_id) VALUES({bid},{rid}) ON CONFLICT DO NOTHING')
    with ThreadPoolExecutor(2) as p:list(p.map(add,range(2)))
    assert query(db,'SELECT count(*) FROM review_likes')==1
def test_import_idempotent(db):
    path=ROOT/'data/processed/movies.json'
    if not path.exists(): pytest.skip('No retrieved public sample')
    data=json.loads(path.read_text(encoding='utf-8'))
    a=import_data(db,data);b=import_data(db,data)
    assert a==b and a['movies']==len(data)+2
def test_clean_partial():
    r=dict(source_subject_id='123',source_url='https://movie.douban.com/subject/123/',source_fetched_at='2026-12-18T00:00:00+00:00',title='测试电影',release_year=2020,source_rating=8.0,tags=['剧情','剧情'],director='导演',synopsis='',reviews=[])
    with pytest.raises(ValueError):clean([r])
    assert clean([r,r],True)[0]['tags']==['剧情']
def test_import_sample_review(db):
    # Explicit synthetic fixture to exercise rating imports, never shipped as real data.
    r=dict(source_subject_id='123',source_url='https://movie.douban.com/subject/123/',source_fetched_at='2026-12-18T00:00:00+00:00',title='测试电影',release_year=2020,source_rating=8.0,tags=['剧情'],director='导演',synopsis='测试简介',reviews=[{'excerpt':'测试短评','stars':4}])
    data=clean([r]);a=import_data(db,data);assert a['reviews']==1 and a['ratings']==1;assert import_data(db,data)==a
def test_ui(client):
    assert b'NeoDouban' in client.get('/').data
    assert client.get('/static/app.js').status_code==200

def test_short_password(client):
    call(client,'POST','/register',{'username':'x','nickname':'x','password':'123'},400)
def test_reserved_name(client):
    call(client,'POST','/register',{'username':'import_x','nickname':'x','password':'12345678'},400)
def test_blank_review(app):
    a,_=account(app,'alice');call(a,'PUT','/movies/1/review',{'content':'   '},400)
def test_review_uniqueness(app,db):
    a,aid=account(app,'alice');call(a,'PUT','/movies/1/review',{'content':'A'})
    insert_fail(db,f"INSERT INTO reviews(user_id,movie_id,content) VALUES({aid},1,'B')")
def test_status_constraint(app,db):
    a,aid=account(app,'alice');insert_fail(db,f"INSERT INTO watch_status(user_id,movie_id,status) VALUES({aid},1,'invalid')")
def test_tag_uniqueness(db):
    insert_fail(db,"INSERT INTO tags(name) VALUES('剧情')")
def test_imported_no_login(app,db):
    with db.begin() as c:c.exec_driver_sql("INSERT INTO users(username,nickname,password_hash,is_imported) VALUES('import_test','匿名','!disabled',true)")
    call(app.test_client(),'POST','/login',{'username':'import_test','password':'anything'},401)
def test_rating_identity(app,db):
    a,aid=account(app,'alice');b,bid=account(app,'bob')
    call(a,'PUT','/movies/1/rating',{'stars':5,'user_id':bid})
    assert query(db,'SELECT user_id FROM ratings')==aid
def test_collection_constraint(app,db):
    a,_=account(app,'alice');cid=call(a,'POST','/collections',{'title':'A'},201)['id']
    call(a,'PUT',f'/collections/{cid}/items/1',{'recommendation':'A'})
    insert_fail(db,f"INSERT INTO collection_items(collection_id,movie_id) VALUES({cid},1)")
def test_feed_unfollow(app):
    a,_=account(app,'alice');b,bid=account(app,'bob')
    call(a,'PUT',f'/users/{bid}/follow');call(b,'PUT','/movies/1/rating',{'stars':5})
    assert len(a.get('/api/feed').json)==1
    call(a,'DELETE',f'/users/{bid}/follow');assert not a.get('/api/feed').json
