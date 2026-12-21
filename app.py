import os, re, json, sqlite3, hashlib, time
from pathlib import Path
from contextlib import contextmanager
from typing import Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
DB = Path(os.getenv('DATABASE_PATH', str(ROOT / 'eduassist.db')))
MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')
app = FastAPI(title='EduAssist AI', version='2.0.0', description='Inclusive student assistance platform powered by Gemini and grounded document retrieval.')
app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')

STARTER_DOCS = [
('Attendance Policy', 'Students must maintain at least 75% attendance in each course to be eligible for regular examination. Medical or exceptional cases should be submitted to the department office with supporting documents. Final decisions are made by the institute.'),
('Examination Form', 'Students should complete the examination form through the student portal before the published deadline. Keep your enrollment number, latest fee receipt and a passport-size photograph ready. Contact the examination cell if the portal shows an error.'),
('Scholarship Support', 'Students should check the official state and national scholarship portals for current schemes. Eligibility may depend on domicile, family income, category, academic performance and course. Never pay an agent to submit a scholarship application. Verify deadlines and criteria on the official portal.'),
('Fee Support', 'Students facing financial difficulty can contact the student welfare office to ask about fee instalments or institutional assistance. Availability and approval depend on institute policy and supporting documents.'),
('Library Services', 'Students can access the library using their valid institute identity card. For book renewals, availability and digital resources, contact the library desk or use the library catalogue.'),
('Student Grievance', 'Students can submit an academic or administrative grievance to the student support desk. Include your name, enrollment number, department, a clear description and relevant evidence. Keep the ticket reference to track progress.'),
('Common Documents', 'Commonly requested documents include institute identity card, admission confirmation, fee receipt, previous marksheets, government identity proof, bank account details and income or domicile certificates where applicable. Requirements vary by application; follow the official checklist.')]
SCHOLARSHIPS = [
{'name':'MahaDBT – Maharashtra scholarships','type':'Maharashtra government portal','states':['Maharashtra'],'levels':['Diploma','Undergraduate','Postgraduate'],'eligibility':'Scheme-specific rules may include domicile, family income, category, course and academic performance.','url':'https://mahadbt.maharashtra.gov.in/','action':'Check official schemes'},
{'name':'National Scholarship Portal (NSP)','type':'Government of India portal','states':['All'],'levels':['Diploma','Undergraduate','Postgraduate'],'eligibility':'Eligibility differs by scheme. Review income, course, category, institution and academic requirements.','url':'https://scholarships.gov.in/','action':'Explore central schemes'},
{'name':'AICTE Pragati / Saksham','type':'AICTE','states':['All'],'levels':['Diploma','Undergraduate'],'eligibility':'Specific eligibility and institute approval requirements apply. Verify the current official notification.','url':'https://www.aicte-india.org/','action':'Verify current notification'}]

@contextmanager
def db():
    con=sqlite3.connect(DB, timeout=20)
    con.row_factory=sqlite3.Row
    try: yield con; con.commit()
    finally: con.close()

def init_db():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL, category TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL DEFAULT "Open", created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, content TEXT NOT NULL, checksum TEXT UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
        # Migrate the v1 demo database without losing existing support tickets.
        ticket_columns={row['name'] for row in c.execute('PRAGMA table_info(tickets)').fetchall()}
        if 'created_at' not in ticket_columns: c.execute('ALTER TABLE tickets ADD COLUMN created_at TEXT')
        for title, content in STARTER_DOCS:
            c.execute('INSERT OR IGNORE INTO documents(title,content,checksum) VALUES(?,?,?)',(title,content,hashlib.sha256((title+content).encode()).hexdigest()))
init_db()

class ChatIn(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    language: str = 'English'
    student_context: dict = Field(default_factory=dict)
class ChecklistIn(BaseModel):
    process: str
    student_type: str = 'College student'
    language: str = 'English'
class TicketIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=200)
    category: str = Field(min_length=2, max_length=60)
    message: str = Field(min_length=8, max_length=3000)
class OpportunityIn(BaseModel):
    state: str = 'Maharashtra'
    level: str = 'Undergraduate'
    category: str = ''
    annual_income: Optional[int] = None
    gender: Optional[str] = None

@app.get('/', response_class=HTMLResponse)
def home(): return (ROOT/'static'/'index.html').read_text(encoding='utf-8')
@app.get('/api/health')
def health():
    with db() as c:
        docs=c.execute('SELECT COUNT(*) n FROM documents').fetchone()['n']; tickets=c.execute('SELECT COUNT(*) n FROM tickets').fetchone()['n']
    return {'status':'ok','service':'EduAssist AI','version':'2.0.0','ai_provider':'Google Gemini','gemini_enabled':bool(os.getenv('GEMINI_API_KEY')),'model':MODEL if os.getenv('GEMINI_API_KEY') else None,'documents_indexed':docs,'support_tickets':tickets}

STOP=set('what when where which how can could should would does do is are the and for from with about tell me please explain'.split())
def chunks(text, size=900, overlap=140):
    text=re.sub(r'\s+',' ',text).strip(); out=[]; start=0
    while start<len(text):
        end=min(len(text),start+size); out.append(text[start:end])
        if end==len(text): break
        start=end-overlap
    return out

def retrieve(q, limit=5):
    terms=[w for w in re.findall(r'[a-z0-9]{2,}',q.lower()) if w not in STOP]
    with db() as c: docs=c.execute('SELECT title,content FROM documents').fetchall()
    ranked=[]
    for d in docs:
        for i,part in enumerate(chunks(d['content'])):
            low=(d['title']+' '+part).lower(); score=sum(low.count(t) for t in terms)
            if score: ranked.append((score,d['title'],part,i))
    ranked.sort(key=lambda x:x[0],reverse=True)
    unique=[]; seen=set()
    for score,title,part,i in ranked:
        if title not in seen:
            unique.append({'title':title,'text':part,'score':score,'chunk':i}); seen.add(title)
        if len(unique)>=limit: break
    return unique

def gemini_generate(prompt):
    key=os.getenv('GEMINI_API_KEY')
    if not key: return None
    try:
        from google import genai
        from google.genai.types import HttpOptions
        client=genai.Client(api_key=key, http_options=HttpOptions(api_version="v1"))
        for attempt in range(3):
            try:
                result=client.models.generate_content(model=MODEL, contents=prompt)
                return getattr(result,'text',None)
            except Exception as e:
                if attempt==2: raise e
                time.sleep(1.5*(attempt+1))
    except Exception as e:
        print('Gemini request failed:', type(e).__name__, str(e)[:300])
        return None

@app.post('/api/chat')
def chat(body:ChatIn):
    docs=retrieve(body.question)
    sources='\n\n'.join(f"SOURCE [{d['title']}]: {d['text']}" for d in docs)
    prompt=f'''You are EduAssist, an inclusive student-support assistant. Reply in {body.language}. Use simple, respectful language.\nRules: Treat the supplied documents as the only authority for institution-specific rules, dates, fees, and eligibility. Never invent a deadline, policy, or eligibility decision. If sources do not contain the answer, clearly say that the available documents do not confirm it and recommend the relevant office or official portal. Cite each factual institutional statement with [Source: exact title]. You may give general process guidance but label it general. Student context (unverified): {json.dumps(body.student_context,ensure_ascii=False)}\nDOCUMENT EXCERPTS:\n{sources or 'No matching institutional source found.'}\nQUESTION: {body.question}'''
    answer=gemini_generate(prompt)
    mode='Gemini' if answer else 'Grounded local retrieval'
    if not answer:
        if docs: answer='I found these relevant institute document excerpts. Please confirm current dates and decisions with your college office.\n\n'+'\n\n'.join(f"**{d['title']}**\n{d['text']}" for d in docs)
        else: answer="I couldn't find a reliable answer in the uploaded or sample institute documents. I don't want to guess. Please check the official notice or raise a human support request."
    return {'answer':answer,'sources':[d['title'] for d in docs],'confidence':'grounded' if docs else 'needs_review','ai_mode':mode,'model':MODEL if mode=='Gemini' else None}

@app.get('/api/scholarships')
def scholarships(): return {'items':SCHOLARSHIPS,'note':'Discovery links only. Eligibility and application windows change; confirm every condition on the official scheme portal.'}
@app.post('/api/opportunities')
def opportunities(p:OpportunityIn):
    matches=[]
    for s in SCHOLARSHIPS:
        score=0
        if 'All' in s['states'] or p.state in s['states']: score+=2
        if p.level in s['levels']: score+=2
        # Avoid asserting eligibility based on incomplete profile data.
        matches.append({**s,'match_score':score,'match_label':'Potential match' if score>=2 else 'Explore manually','verification_required':True})
    matches.sort(key=lambda x:x['match_score'],reverse=True)
    return {'profile_received':{'state':p.state,'level':p.level},'items':matches,'disclaimer':'This is a shortlist, not an eligibility determination. No personal data is sent to scholarship portals.'}

@app.post('/api/checklist')
def checklist(body:ChecklistIn):
    p=body.process.lower()
    base=['Open the official institute notice or portal and confirm the latest instructions.','Keep your institute ID and enrollment details ready.','Collect the latest fee receipt and relevant marksheets.','Prepare scheme-specific certificates only if the official notice asks for them.','Review every field and document before submitting.','Save the acknowledgement or application reference number.']
    if 'exam' in p: base=['Open the official examination portal and confirm the deadline.','Keep enrollment number and login details ready.','Check subjects and personal details carefully.','Pay only through the authorised portal.','Download and save the submitted form and receipt.','Contact the examination cell if a discrepancy appears.']
    elif 'scholar' in p: base=['Identify the exact scholarship scheme.','Read its current official eligibility criteria and deadline.','Prepare income, domicile or category certificates if required.','Keep bank details, marksheets and admission proof ready.','Upload clear, valid documents in the required format.','Submit and save the application ID; track verification status.']
    elif 'fee' in p: base=['Contact the student welfare or accounts office.','Ask whether instalments, concessions or emergency assistance are available.','Request the current written policy and application form.','Prepare a fee receipt and supporting documents requested by the office.','Submit through the official channel and keep acknowledgement.','Track the request and note any payment deadline confirmed by the office.']
    if body.language!='English':
        translated=gemini_generate('Translate each checklist item into '+body.language+'. Return only a JSON array of strings, preserve meaning and numbering order. Items: '+json.dumps(base))
        if translated:
            try: base=json.loads(re.search(r'\[.*\]',translated,re.S).group(0))
            except Exception: pass
    return {'process':body.process,'checklist':base,'disclaimer':'Planning aid only, not an official document list. Follow the latest institutional notice.'}

@app.post('/api/tickets')
def create_ticket(body:TicketIn):
    with db() as c:
        cur=c.execute('INSERT INTO tickets(name,email,category,message) VALUES(?,?,?,?)',(body.name,body.email,body.category,body.message)); tid=cur.lastrowid
    return {'id':f'EDU-{tid:05d}','status':'Open','message':'Your request has been recorded. Keep this ticket ID to track it.'}
@app.get('/api/tickets/{ticket_id}')
def get_ticket(ticket_id:str):
    m=re.fullmatch(r'EDU-(\d+)',ticket_id.upper())
    if not m: raise HTTPException(404,'Ticket not found')
    with db() as c: row=c.execute('SELECT id,name,category,message,status,created_at FROM tickets WHERE id=?',(int(m.group(1)),)).fetchone()
    if not row: raise HTTPException(404,'Ticket not found')
    return {'id':f'EDU-{row["id"]:05d}','category':row['category'],'status':row['status'],'created_at':row['created_at'],'privacy_note':'Ticket lookup intentionally hides personal details.'}

@app.post('/api/documents')
async def upload_document(file:UploadFile=File(...)):
    name=Path(file.filename or 'document').name
    if not name.lower().endswith(('.txt','.md','.pdf')): raise HTTPException(400,'Upload a PDF, TXT or MD file.')
    raw=await file.read()
    if len(raw)>8*1024*1024: raise HTTPException(413,'Maximum file size is 8 MB.')
    if name.lower().endswith('.pdf'):
        try:
            from pypdf import PdfReader
            import io
            content='\n'.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(raw)).pages)
        except Exception: raise HTTPException(400,'Could not read this PDF. Try a text-based PDF.')
    else: content=raw.decode('utf-8','ignore')
    content=content[:250000].strip()
    if not content: raise HTTPException(400,'No readable text found in this file.')
    checksum=hashlib.sha256((name+content).encode()).hexdigest()
    with db() as c:
        c.execute('INSERT OR IGNORE INTO documents(title,content,checksum) VALUES(?,?,?)',(name,content,checksum))
        count=c.execute('SELECT COUNT(*) n FROM documents').fetchone()['n']
    return {'filename':name,'characters_indexed':len(content),'chunks_indexed':len(chunks(content)),'documents_indexed':count,'message':'Document saved and indexed for grounded retrieval.'}

@app.get('/api/documents')
def list_documents():
    with db() as c: rows=c.execute('SELECT title, length(content) characters, created_at FROM documents ORDER BY id DESC').fetchall()
    return {'items':[dict(r) for r in rows]}
