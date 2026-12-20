"""NeoDouban: original Flask JSON API + local single-page interface."""
import os
import secrets
from functools import wraps
from flask import Flask, jsonify, render_template, request, session, g
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash, check_password_hash
from .config import database_url, ROOT
from dotenv import load_dotenv

class ApiError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message,status

def create_app(engine=None, test_config=None):
    load_dotenv(ROOT / ".env")
    app=Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      MAX_CONTENT_LENGTH=32*1024, JSON_SORT_KEYS=False)
    if test_config: app.config.update(test_config)
    if engine is None: engine=create_engine(database_url(),pool_pre_ping=True)
    app.extensions['db_engine']=engine
    app.json.ensure_ascii=False
    def sql(statement,**p): return g.conn.execute(text(statement),p)
    def rows(statement,**p): return [dict(r) for r in sql(statement,**p).mappings()]
    def one(statement,**p):
        r=sql(statement,**p).mappings().first()
        return dict(r) if r else None
    def require_row(statement,**p):
        r=one(statement,**p)
        if r is None: raise ApiError('资源不存在',404)
        return r
    def uid():
        if not session.get('uid'): raise ApiError('请先登录',401)
        return session['uid']
    def payload():
        data=request.get_json(silent=True)
        if not isinstance(data,dict): raise ApiError('需要 JSON 对象')
        return data
    def field(data,key,maxlen,required=True):
        s=data.get(key,'')
        if not isinstance(s,str): raise ApiError(key+' 必须为字符串')
        s=s.strip()
        if (required and not s) or len(s)>maxlen: raise ApiError(key+' 长度不合法')
        return s
    def integer(value,name):
        if type(value) is not int or value<=0: raise ApiError(name+' 必须为正整数')
        return value
    def movie(mid): return require_row('SELECT id FROM movies WHERE id=:mid',mid=mid)
    def collection(cid,owner=False):
        r=require_row('SELECT * FROM collections WHERE id=:cid',cid=cid)
        if owner and r['user_id']!=uid(): raise ApiError('仅片单创建者可修改',403)
        return r
    @app.errorhandler(ApiError)
    def api_error(e): return jsonify(error=e.message), e.status
    @app.errorhandler(IntegrityError)
    def integrity(e): return jsonify(error='记录重复或违反数据库约束'),409
    @app.errorhandler(SQLAlchemyError)
    def db_error(e):
        app.logger.warning('Database error: %s',type(e).__name__)
        return jsonify(error='数据库不可用或操作失败，请检查本地配置'),503
    def api(rule,methods=('GET',),login=False):
        def decorator(fn):
            @wraps(fn)
            def wrapped(*args,**kwargs):
                if login: uid()
                if request.method not in ('GET','HEAD','OPTIONS'):
                    token=session.get('csrf')
                    provided=request.headers.get('X-CSRF-Token','')
                    if not token or not secrets.compare_digest(token,provided):
                        raise ApiError('CSRF 校验失败，请刷新页面',403)
                with engine.begin() as conn:
                    g.conn=conn
                    return fn(*args,**kwargs)
            app.add_url_rule('/api'+rule,fn.__name__,wrapped,methods=list(methods))
            return wrapped
        return decorator
    @app.get('/')
    def home(): return render_template('index.html')
    @app.get('/api/session')
    def get_session():
        if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
        with engine.connect() as conn:
            user=None
            if session.get('uid'):
                r=conn.execute(text('SELECT id,username,nickname FROM users WHERE id=:id AND NOT is_imported'),{'id':session['uid']}).mappings().first()
                if r: user=dict(r)
                else: session.pop('uid',None)
        return jsonify(user=user,csrf=session['csrf'])
    @api('/health')
    def health():
        return jsonify(status='ok',database=sql('SELECT current_database()').scalar_one(),movies=sql('SELECT count(*) FROM movie_rating_stats').scalar_one())
    @api('/register',('POST',))
    def register():
        d=payload(); username=field(d,'username',64); nickname=field(d,'nickname',80)
        password=d.get('password')
        if username.startswith('import_'): raise ApiError('用户名使用了保留前缀')
        if not isinstance(password,str) or not 8<=len(password)<=128: raise ApiError('密码长度须为 8–128 个字符')
        user=one('INSERT INTO users(username,nickname,password_hash) VALUES(:u,:n,:p) RETURNING id,username,nickname',u=username,n=nickname,p=generate_password_hash(password))
        return jsonify(user),201
    @api('/login',('POST',))
    def login():
        d=payload(); username=field(d,'username',64); password=d.get('password')
        if not isinstance(password,str) or len(password)>128: raise ApiError('密码无效')
        r=one('SELECT id,username,nickname,password_hash FROM users WHERE username=:u AND NOT is_imported',u=username)
        if not r or not check_password_hash(r['password_hash'],password): raise ApiError('用户名或密码错误',401)
        session.clear(); session['uid']=r['id']; session['csrf']=secrets.token_hex(24)
        r.pop('password_hash')
        return jsonify(user=r,csrf=session['csrf'])
    @api('/logout',('POST',),True)
    def logout():
        session.clear(); session['csrf']=secrets.token_hex(24)
        return jsonify(user=None,csrf=session['csrf'])
    @api('/tags')
    def tags(): return jsonify(rows('SELECT * FROM tags ORDER BY name'))
    @api('/movies')
    def movies():
        q=request.args.get('q','').strip()[:120]
        tag=request.args.get('tag',type=int)
        page=min(100000,max(1,request.args.get('page',1,type=int)))
        # Escape wildcard characters so users search literal title substrings.
        pattern='%'+q.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
        return jsonify(rows("""SELECT m.id,m.title,m.release_year,m.director,m.source_rating,s.average_rating,s.rating_count
          FROM movies m JOIN movie_rating_stats s ON s.movie_id=m.id
          WHERE m.title ILIKE :q ESCAPE '!' AND (CAST(:tag AS bigint) IS NULL OR EXISTS
            (SELECT 1 FROM movie_tags mt WHERE mt.movie_id=m.id AND mt.tag_id=:tag))
          ORDER BY m.id LIMIT 30 OFFSET :offset""",q=pattern,tag=tag,offset=(page-1)*30))
    @api('/ranking')
    def ranking():
        return jsonify(rows("""SELECT m.id,m.title,s.* FROM movie_rating_stats s JOIN movies m ON m.id=s.movie_id
            WHERE rating_count>0 ORDER BY average_rating DESC,rating_count DESC,m.id LIMIT 100"""))
    @api('/movies/<int:mid>')
    def detail(mid):
        m=require_row('SELECT m.*,s.average_rating,s.rating_count,s.stars_1,s.stars_2,s.stars_3,s.stars_4,s.stars_5 FROM movies m JOIN movie_rating_stats s ON s.movie_id=m.id WHERE m.id=:mid',mid=mid)
        me=session.get('uid')
        return jsonify(movie=m,tags=rows('SELECT t.* FROM tags t JOIN movie_tags mt ON mt.tag_id=t.id WHERE mt.movie_id=:mid ORDER BY t.name',mid=mid),
          reviews=rows("""SELECT r.*,u.nickname,u.is_imported,s.like_count,
             EXISTS(SELECT 1 FROM review_likes l WHERE l.review_id=r.id AND l.user_id=:me) AS liked
             FROM reviews r JOIN users u ON u.id=r.user_id JOIN review_like_stats s ON s.review_id=r.id
             WHERE r.movie_id=:mid ORDER BY r.created_at DESC,r.id DESC""",mid=mid,me=me),
          my_rating=one('SELECT stars FROM ratings WHERE user_id=:me AND movie_id=:mid',me=me,mid=mid),
          my_status=one('SELECT status FROM watch_status WHERE user_id=:me AND movie_id=:mid',me=me,mid=mid))
    @api('/movies/<int:mid>/rating',('PUT','DELETE'),True)
    def rating(mid):
        movie(mid); me=uid()
        if request.method=='DELETE': sql('DELETE FROM ratings WHERE user_id=:me AND movie_id=:mid',me=me,mid=mid)
        else:
            stars=payload().get('stars')
            if type(stars) is not int or not 1<=stars<=5: raise ApiError('评分必须为 1–5 星整数')
            sql('INSERT INTO ratings(user_id,movie_id,stars) VALUES(:me,:mid,:s) ON CONFLICT(user_id,movie_id) DO UPDATE SET stars=excluded.stars,updated_at=now()',me=me,mid=mid,s=stars)
        return jsonify(require_row('SELECT * FROM movie_rating_stats WHERE movie_id=:mid',mid=mid))
    @api('/movies/<int:mid>/review',('PUT','DELETE'),True)
    def review(mid):
        movie(mid); me=uid()
        if request.method=='DELETE': sql('DELETE FROM reviews WHERE user_id=:me AND movie_id=:mid',me=me,mid=mid)
        else:
            content=field(payload(),'content',2000)
            sql('INSERT INTO reviews(user_id,movie_id,content) VALUES(:me,:mid,:c) ON CONFLICT(user_id,movie_id) DO UPDATE SET content=excluded.content,updated_at=now()',me=me,mid=mid,c=content)
        return jsonify(ok=True)
    @api('/movies/<int:mid>/status',('PUT','DELETE'),True)
    def status(mid):
        movie(mid); me=uid()
        if request.method=='DELETE': sql('DELETE FROM watch_status WHERE user_id=:me AND movie_id=:mid',me=me,mid=mid)
        else:
            s=payload().get('status')
            if s not in ('want','watching','watched'): raise ApiError('状态不合法')
            sql('INSERT INTO watch_status(user_id,movie_id,status) VALUES(:me,:mid,:s) ON CONFLICT(user_id,movie_id) DO UPDATE SET status=excluded.status,updated_at=now()',me=me,mid=mid,s=s)
        return jsonify(ok=True)
    @api('/reviews/<int:rid>/like',('PUT','DELETE'),True)
    def like(rid):
        r=require_row('SELECT user_id FROM reviews WHERE id=:rid',rid=rid); me=uid()
        if r['user_id']==me: raise ApiError('不能给自己的短评点赞')
        if request.method=='PUT': sql('INSERT INTO review_likes(user_id,review_id) VALUES(:me,:rid) ON CONFLICT DO NOTHING',me=me,rid=rid)
        else: sql('DELETE FROM review_likes WHERE user_id=:me AND review_id=:rid',me=me,rid=rid)
        return jsonify(require_row('SELECT * FROM review_like_stats WHERE review_id=:rid',rid=rid))
    @api('/collections',('GET','POST'))
    def collections():
        if request.method=='POST':
            me=uid(); d=payload()
            return jsonify(one('INSERT INTO collections(user_id,title,description) VALUES(:me,:t,:d) RETURNING *',me=me,t=field(d,'title',120),d=field(d,'description',2000,False))),201
        return jsonify(rows("""SELECT c.*,u.nickname,(SELECT count(*) FROM collection_items i WHERE i.collection_id=c.id) AS item_count
            FROM collections c JOIN users u ON u.id=c.user_id ORDER BY c.created_at DESC,c.id DESC"""))
    @api('/collections/<int:cid>',('GET','DELETE'))
    def collection_detail(cid):
        if request.method=='DELETE':
            collection(cid,True); sql('DELETE FROM collections WHERE id=:cid',cid=cid); return jsonify(ok=True)
        c=collection(cid)
        return jsonify(collection=c,items=rows('SELECT i.*,m.title,m.release_year FROM collection_items i JOIN movies m ON m.id=i.movie_id WHERE i.collection_id=:cid ORDER BY i.added_at,i.movie_id',cid=cid))
    @api('/collections/<int:cid>/items/<int:mid>',('PUT','DELETE'),True)
    def item(cid,mid):
        collection(cid,True); movie(mid)
        if request.method=='DELETE': sql('DELETE FROM collection_items WHERE collection_id=:cid AND movie_id=:mid',cid=cid,mid=mid)
        else: sql('INSERT INTO collection_items(collection_id,movie_id,recommendation) VALUES(:cid,:mid,:r) ON CONFLICT(collection_id,movie_id) DO UPDATE SET recommendation=excluded.recommendation',cid=cid,mid=mid,r=field(payload(),'recommendation',2000,False))
        return jsonify(ok=True)
    @api('/users')
    def users():
        me=session.get('uid')
        return jsonify(rows("""SELECT u.id,u.username,u.nickname,u.created_at,
          EXISTS(SELECT 1 FROM follows f WHERE f.follower_id=:me AND f.followed_id=u.id) AS followed
          FROM users u WHERE NOT is_imported ORDER BY u.id""",me=me))
    @api('/users/<int:other>/follow',('PUT','DELETE'),True)
    def follow(other):
        me=uid()
        if other==me: raise ApiError('不能关注自己')
        require_row('SELECT id FROM users WHERE id=:other AND NOT is_imported',other=other)
        if request.method=='PUT': sql('INSERT INTO follows(follower_id,followed_id) VALUES(:me,:other) ON CONFLICT DO NOTHING',me=me,other=other)
        else: sql('DELETE FROM follows WHERE follower_id=:me AND followed_id=:other',me=me,other=other)
        return jsonify(ok=True)
    @api('/me',login=True)
    def profile():
        me=uid()
        return jsonify(user=require_row('SELECT id,username,nickname,created_at FROM users WHERE id=:me',me=me),
          statuses=rows('SELECT w.*,m.title FROM watch_status w JOIN movies m ON m.id=w.movie_id WHERE w.user_id=:me ORDER BY w.updated_at DESC',me=me),
          ratings=rows('SELECT r.*,m.title FROM ratings r JOIN movies m ON m.id=r.movie_id WHERE r.user_id=:me ORDER BY r.updated_at DESC',me=me),
          reviews=rows('SELECT r.*,m.title FROM reviews r JOIN movies m ON m.id=r.movie_id WHERE r.user_id=:me ORDER BY r.updated_at DESC',me=me),
          collections=rows('SELECT * FROM collections WHERE user_id=:me ORDER BY created_at DESC',me=me),
          following=rows('SELECT u.id,u.nickname FROM follows f JOIN users u ON u.id=f.followed_id WHERE f.follower_id=:me ORDER BY f.created_at DESC',me=me),
          followers=rows('SELECT u.id,u.nickname FROM follows f JOIN users u ON u.id=f.follower_id WHERE f.followed_id=:me ORDER BY f.created_at DESC',me=me))
    @api('/feed',login=True)
    def feed():
        return jsonify(rows("""SELECT a.*,u.nickname,m.title FROM (
          SELECT r.user_id,r.movie_id,'rating' AS kind,r.stars,CAST(NULL AS text) AS content,r.updated_at AS event_at FROM ratings r
          UNION ALL SELECT r.user_id,r.movie_id,'review',NULL,r.content,r.updated_at FROM reviews r
          ) a JOIN follows f ON f.followed_id=a.user_id JOIN users u ON u.id=a.user_id JOIN movies m ON m.id=a.movie_id
          WHERE f.follower_id=:me ORDER BY a.event_at DESC,a.user_id,a.movie_id,a.kind LIMIT 100""",me=uid()))
    return app
