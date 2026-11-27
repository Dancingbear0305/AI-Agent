"""Knowledge organization, paginated search, and per-file transactional imports."""
import base64, datetime, hashlib, io, json, re, uuid, zipfile
from pathlib import Path

def init(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS categories(name VARCHAR(100) PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS knowledge_categories(knowledge_id INTEGER PRIMARY KEY REFERENCES knowledge(id), category VARCHAR(100));
    CREATE TABLE IF NOT EXISTS revision_categories(id INTEGER PRIMARY KEY, knowledge_id INTEGER REFERENCES knowledge(id), version INTEGER, category VARCHAR(100), UNIQUE(knowledge_id,version));
    CREATE TABLE IF NOT EXISTS imports(token VARCHAR(64) PRIMARY KEY, digest VARCHAR(64), filename VARCHAR(250), raw TEXT, content TEXT, image TEXT, actor TEXT, created_at TEXT, knowledge_id INTEGER REFERENCES knowledge(id));
    ''')
    for name in ['未分類','ISP知識','機房知識','維運流程']:
        if not c.execute('SELECT name FROM categories WHERE name=?',(name,)).fetchone(): c.execute('INSERT INTO categories(name) VALUES(?)',(name,))

def category(c,kid):
    r=c.execute('SELECT category FROM knowledge_categories WHERE knowledge_id=?',(kid,)).fetchone()
    return r['category'] if r else '未分類'

def enrich(c,d):
    d['category']=category(c,d['id'])
    d['files']=[{'token':r['token'],'filename':r['filename']} for r in c.execute('SELECT token,filename FROM imports WHERE knowledge_id=?',(d['id'],))]
    return d

def save(c,b,kid,version,who,f):
    name=b.get('category',category(c,kid))
    if not isinstance(name,str) or not c.execute('SELECT name FROM categories WHERE name=?',(name,)).fetchone(): raise f['Problem']('分類不存在')
    if c.execute('SELECT 1 FROM knowledge_categories WHERE knowledge_id=?',(kid,)).fetchone(): c.execute('UPDATE knowledge_categories SET category=? WHERE knowledge_id=?',(name,kid))
    else:c.execute('INSERT INTO knowledge_categories(knowledge_id,category) VALUES(?,?)',(kid,name))
    c.execute('INSERT INTO revision_categories(knowledge_id,version,category) VALUES(?,?,?)',(kid,version,name))
    token=b.get('import_token')
    if token:
        item=c.execute('SELECT * FROM imports WHERE token=?',(token,)).fetchone()
        if not item or item['actor']!=who or item['knowledge_id'] is not None: raise f['Problem']('匯入預覽已使用或不屬於目前使用者',409)
        if c.execute('SELECT 1 FROM imports WHERE digest=? AND knowledge_id IS NOT NULL',(item['digest'],)).fetchone(): raise f['Problem']('此檔案已匯入，未重複建立知識',409)
        c.execute('UPDATE imports SET knowledge_id=? WHERE token=?',(kid,token))

def preview(b,who,f):
    fail=f['Problem'];name=f['required'](b,'filename',240)
    name=Path(name.replace('\\','/')).name
    ext=Path(name).suffix.lower()
    if ext not in ('.txt','.md','.pdf','.docx','.png','.jpg','.jpeg','.webp'):raise fail('不支援此檔案格式')
    try:
        data=base64.b64decode(f['required'](b,'data',11200000),validate=True)
        if not data or len(data)>8*1024*1024:raise ValueError()
    except Exception:raise fail('檔案無效或超過 8 MB')
    digest=hashlib.sha256(data).hexdigest()
    with f['connect']() as c:
        expiry=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=7)).isoformat(timespec='seconds')
        c.execute('DELETE FROM imports WHERE knowledge_id IS NULL AND created_at<?',(expiry,))
        old=c.execute('SELECT knowledge_id FROM imports WHERE digest=? AND knowledge_id IS NOT NULL',(digest,)).fetchone()
        if old:raise fail('此檔案已匯入，知識編號 K'+str(old['knowledge_id']),409)
    image=''
    try:
        if ext in ('.txt','.md'):content=data.decode('utf-8-sig')
        elif ext=='.pdf':
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(data))
            if reader.is_encrypted or len(reader.pages)>200:raise fail('PDF 加密或超過 200 頁，請先分割或解密')
            content='\n'.join(page.extract_text() or '' for page in reader.pages)
        elif ext=='.docx':
            from docx import Document
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if len(z.infolist())>2000 or sum(i.file_size for i in z.infolist())>50*1024*1024:raise fail('Word 解壓縮內容過大')
            doc=Document(io.BytesIO(data))
            content='\n'.join([p.text for p in doc.paragraphs]+[' | '.join(cell.text for cell in row.cells) for t in doc.tables for row in t.rows])
        else:
            image=base64.b64encode(data).decode()
            f['validate_images']([image])
            content='圖片附件：'+name+'。請補充圖片內容說明，供搜尋與問答使用（本版未進行 OCR）。'
    except fail:raise
    except Exception:raise fail('檔案解析失敗；文字檔需 UTF-8，Word 請用 DOCX')
    content=content.strip()
    if not content:raise fail('沒有可擷取文字，掃描 PDF 需先做 OCR')
    if len(content)>100000:raise fail('解析結果超過 10 萬字元，請分割檔案')
    token=uuid.uuid4().hex
    with f['connect']() as c:c.execute('INSERT INTO imports(token,digest,filename,raw,content,image,actor,created_at) VALUES(?,?,?,?,?,?,?,?)',(token,digest,name,base64.b64encode(data).decode(),content,image,who,f['now']()))
    return {'token':token,'filename':name,'title':Path(name).stem[:200],'content':content,'has_image':bool(image)}

def get(path,params,f):
    fail=f['Problem']
    if path.startswith('/api/knowledge/'):
        try:kid=int(path.rsplit('/',1)[-1])
        except ValueError:raise fail('知識編號無效')
        with f['connect']() as c:
            row=c.execute('SELECT * FROM knowledge WHERE id=?',(kid,)).fetchone()
            if not row:raise fail('知識不存在',404)
            d=enrich(c,dict(row));d['images']=f['media'](c,kid,d['version']);d['revisions']=f['revisions'](c,kid)
            return d
    if path!='/api/knowledge':return None
    try:page=max(1,int(params.get('page',['1'])[0]));limit=20
    except ValueError:raise fail('頁碼無效')
    query=params.get('q',[''])[0].strip();cat=params.get('category',[''])[0]
    if len(query)>200:raise fail('搜尋文字過長')
    where=[];args=[]
    for term in query.split()[:8]:
        # Literal substring matching, not SQL wildcard injection or semantic/typo search.
        term=term.lower().replace('!','!!').replace('%','!%').replace('_','!_')
        where.append("(LOWER(k.title) LIKE ? ESCAPE '!' OR LOWER(k.tags) LIKE ? ESCAPE '!' OR LOWER(k.content) LIKE ? ESCAPE '!')");args.extend(['%'+term+'%']*3)
    if cat:where.append("COALESCE(kc.category,'未分類')=?");args.append(cat)
    clause=' WHERE '+' AND '.join(where) if where else ''
    source=' FROM knowledge k LEFT JOIN knowledge_categories kc ON kc.knowledge_id=k.id'
    with f['connect']() as c:
        total=c.execute('SELECT COUNT(*) AS n FROM knowledge').fetchone()['n']
        matched=c.execute('SELECT COUNT(*) AS n'+source+clause,args).fetchone()['n']
        docs=f['rows'](c,"SELECT k.id,k.title,k.tags,k.version,k.updated_by,k.updated_at,SUBSTR(k.content,1,240) AS summary,COALESCE(kc.category,'未分類') AS category"+source+clause+' ORDER BY k.id DESC LIMIT ? OFFSET ?',(*args,limit,(page-1)*limit))
    return {'items':docs,'total':total,'matched':matched,'page':page,'pages':max(1,(matched+limit-1)//limit)}

def post(path,b,who,f):
    if path=='/api/import/preview':return preview(b,who,f)
    if path=='/api/import/confirm':
        with f['connect']() as c:item=c.execute('SELECT * FROM imports WHERE token=?',(b.get('token'),)).fetchone()
        if not item or item['actor']!=who:raise f['Problem']('匯入預覽不存在',404)
        return f['post_api']('/api/knowledge',{'actor':who,'title':b.get('title'),'tags':b.get('tags') or '匯入','content':b.get('content'),'reason':'批量匯入：'+item['filename'],'category':b.get('category','未分類'),'import_token':item['token'],'new_images':[item['image']] if item['image'] else []})
    if path=='/api/categories':
        name=f['required'](b,'name',80)
        with f['connect']() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT name FROM categories WHERE name=?',(name,)).fetchone():c.execute('INSERT INTO categories(name) VALUES(?)',(name,))
        return {'name':name}
    return None
