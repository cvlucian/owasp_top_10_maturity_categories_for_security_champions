"""Optional publication build. Requires ReportLab, a DM Sans and a Lora TTF family."""
from pathlib import Path
import sys, random, os
from html import escape
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT, load, need
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor as col
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
base=Path(os.environ.get('SC_FONTS','/usr/share/fonts/truetype/artifacts'))
for face,key,file in [('Body','dm-sans','DMSans_400Regular'),('Strong','dm-sans','DMSans_700Bold'),('Head','lora','Lora_700Bold'),('Essay','lora','Lora_400Regular_Italic')]:
    pm.registerFont(TTFont(face,str(base/key/(file+'.ttf'))))
pm.registerFontFamily('Body',normal='Body',bold='Strong',italic='Essay',boldItalic='Head')
cat=load()
ed=cat['edition']
courses=list(cat['courses'].values())
controls=list(cat['controls'].values())
W,H=A4
L=44
R=W-L
width=R-L
ink='#132E36'; teal='#0B6254'; light='#B3EED6'; paper='#FAF9F4'; pale='#E2F1EB'; grey='#49616A'; rust='#983A20'; line='#BBCFC8'
file=ROOT/'Security_Champions_Academy_Handbook.pdf'
cv=Canvas(str(file),pagesize=A4,pageCompression=1)
cv.setTitle('Security Champions Academy | Teaching and review handbook')
cv.setAuthor('Lucian Corlan')
cv.setCreator('Security Champions Academy')
cv.setSubject('Training, decision labs, assessment key and Agent Governance Standard')
page=0
def fill(x,y,w,h,c):
    cv.setFillColor(col(c));cv.rect(x,y,w,h,fill=1,stroke=0)
def tx(x,y,s,font='Body',n=11,c=ink,right=False):
    w=pm.stringWidth(s,font,n)
    if right:x-=w
    assert x>=0 and x+w<=W+0.01,(page,x,s,w)
    cv.setFillColor(col(c));cv.setFont(font,n);cv.drawString(x,y,s)
def rule(y,x=L,end=R,c=line):
    fill(x,y,end-x,.65,c)
def paragraph(s,y,n=11.4,leading=1.34,face='Body',c=ink,x=L,w=width,space=8,draw=True):
    p=Paragraph(escape(s),ParagraphStyle('T',fontName=face,fontSize=n,leading=n*leading,textColor=col(c),splitLongWords=True))
    _,h=p.wrap(w,1600)
    if draw:p.drawOn(cv,x,y-h)
    return y-h-space
def label(s,y,x=L,c=teal):
    tx(x,y-10,s.upper(),'Strong',9,c)
    return y-18
def add(section,name,sub='',bookmark=''):
    global page
    if page:cv.showPage()
    page+=1
    cv.bookmarkPage(bookmark or 'p'+str(page))
    cv.addOutlineEntry(name,bookmark or 'p'+str(page))
    fill(0,0,W,H,paper)
    tx(L,H-34,'SECURITY CHAMPIONS ACADEMY','Strong',9.5,teal)
    tx(R,H-34,section.upper(),'Strong',9.5,grey,True)
    rule(H-46)
    rule(42)
    tx(L,26,'Lucian Corlan     /     '+ed['version']+'     /     Community edition','Body',9,grey)
    tx(R,25,str(page).zfill(2),'Strong',11,teal,True)
    n=26
    while pm.stringWidth(name,'Head',n)>width:n-=.45
    tx(L,H-88,name,'Head',n)
    y=H-102
    if sub:y=paragraph(sub,y,12.5,1.35,'Essay',teal,space=13)
    return y
def finish(y):
    print(page,round(y))
    assert y>42,(page,y)
def numbered(rows,y):
    for i,(title,body) in enumerate(rows):
        tx(L,y-16,str(i+1).zfill(2),'Strong',15,teal)
        y=paragraph(title,y,15,1.3,'Head',ink,x=L+37,w=width-37,space=5)
        y=paragraph(body,y,12.1,1.36,x=L+37,w=width-37,space=13)
        rule(y+2);y-=11
    return y
def panel(head,body,y):
    z=paragraph(body,y-30,11.2,1.35,x=L+14,w=width-28,draw=False)
    fill(L,z-5,width,y-z+5,pale);label(head,y-9,L+14)
    paragraph(body,y-30,11.2,1.35,x=L+14,w=width-28)
    return z-19
page=1
cv.bookmarkPage('p1')
cv.addOutlineEntry('Security Champions Academy','p1')
fill(0,0,W,H,ink)
tx(L,H-49,'LUCIAN CORLAN','Strong',11,light)
tx(R,H-49,'COMMUNITY EDITION     /     '+ed['version'],'Strong',10,light,True)
rule(H-66,c='#567A77')
tx(L,671,'Security','Head',59,paper)
tx(L,596,'Champions','Head',59,paper)
tx(L,524,'Academy','Head',59,light)
paragraph('A teaching and review handbook for people and the agents they entrust with decisions.',477,20,1.35,'Essay',paper,w=470)
for y,x,num,desc in [(326,L,'18','short courses'),(326,L+172,'06','decision labs'),(326,L+346,'16','agent controls')]:
    tx(x,y,num,'Head',33,light)
    tx(x,y-22,desc,'Body',12,paper)
rule(258,c='#567A77')
paragraph('A passenger changes his mind. His assistant has already queued a new destination. The driver’s tablet is offline.',224,16,1.36,'Body',paper)
paragraph('How do you stop the change and still get him to Sunday lunch?',145,18,1.34,'Head',light)
tx(L,62,'18 TEAM WORKSHOPS    /    15 MINUTES EACH    /    FREE STUDY','Strong',9.5,light)
tx(L,40,'security-champions-academy.lucc-7315.chatgpt.site','Body',11,paper)
cv.linkURL('https://security-champions-academy.lucc-7315.chatgpt.site/',(L,34,L+300,55),relative=0,thickness=0)
tx(R,40,'01','Strong',11,light,True)
y=add('Getting started','How to teach the decision','You can run a complete session with paper, a pencil and one other person.')
y=numbered([
('Choose the obligation','Use the course index to select a lesson. Read the short case together. One person speaks for the customer, another for operations. If a third person is present, ask them to observe the outcome.'),
('Make the call independently','Cover the answer key. Mark one choice for each question except where two records are requested. Compare the evidence that would make you change your mind.'),
('Change a single condition','Introduce the disruption in a decision lab. Ask what happens to the promised service and what the recipient actually sees. Repeat with a new example chosen by the observer.'),
('Demonstrate the skill','A reviewer checks every practical criterion against the original evidence. A useful investigation can reveal an unsafe service. Record the issue and the learning decision separately.'),
('Give the learning away','Offer to coach a colleague, contribute a human-checked AI output or sponsor an approved model workload. A verified contribution can qualify someone as a Champion. The technical belt still depends on demonstrated skill.')
],y)
y=panel('When you have no token budget','Use any lesson in this handbook. Register an offline file through a participating organisation, ask for a printed workshop or invite a peer to observe. No funding, model account or hardship evidence is required.',y)
finish(y)
y=add('Learning paths','Choose a starting point','Choose a lesson or its 15-minute workshop. Shared courses count once across paths.')
for path,ids in ed['paths'].items():
    tx(L,y-12,path,'Strong',11)
    tx(L+134,y-12,'  ·  '.join(ids),'Body',10.6,teal)
    tx(R,y-12,str(sum(cat['courses'][i]['mins'] for i in ids))+' min','Body',10.6,grey,True)
    y-=23
y-=12
label('Courses',y)
label('Lesson',y,R-106)
label('Team',y,R-32)
y-=23
for i,c in enumerate(courses):
    rule(y+2)
    tx(L,y-13,c['id'],'Strong',10.7,teal)
    tx(L+62,y-13,c['title'],'Body',10.8)
    tx(R-72,y-13,str(i+4).zfill(2),'Strong',10.8,grey,True)
    tx(R-5,y-13,str(i+37),'Strong',10.8,teal,True)
    cv.linkRect('','ws'+c['id'],(R-53,y-17,R,y+2),relative=0,thickness=0)
    cv.linkRect('',c['id'],(L,y-17,R-54,y+2),relative=0,thickness=0)
    y-=21.2
y-=10
y=panel('For facilitators','Decision labs 22–23    /    Answer key 24–29    /    Agent governance 30–34    /    Private records 35    /    Sources 36    /    Workshops 37–54',y)
finish(y)
key={}
for c in courses:
    y=add(c['id']+'   /   '+c['track']+'   /   '+str(c['mins'])+' min',c['title'],c['goal'],c['id'])
    rng=random.Random(c['id'])
    items=[];answers=[]
    for j,q in enumerate(c['questions']):
        order=list(range(len(q['options'])));rng.shuffle(order)
        answers.append((', '.join(chr(65+i) for i,k in enumerate(order) if k in q['correct']),q['why']))
        items.append((q['ask'],[q['options'][k] for k in order]))
    key[c['id']]=answers
    def coursepage(y,size,draw):
        def par(s,y,**kw):return paragraph(s,y,draw=draw,**kw)
        y=par(c['story'],y,n=size,space=7)
        y=par(c['teach'],y,n=size,space=8)
        z=y-7
        for event in c['trace']:z=paragraph(event,z,n=size-.6,leading=1.19,x=L+12,w=width-24,space=2,draw=False)
        if draw:fill(L,z-5,width,y-z+5,pale)
        z=y-7
        for event in c['trace']:z=par(event,z,n=size-.6,leading=1.19,x=L+12,w=width-24,space=2)
        y=z-14
        for j,(q,opts) in enumerate(items):
            y=par(str(j+1)+'.  '+q,y,n=size,face='Strong',leading=1.2,space=3)
            for index,text in enumerate(opts):
                y=par(chr(65+index)+'    '+text,y,n=size-.45,leading=1.17,x=L+12,w=width-12,space=1.2)
            y-=6
        if draw:rule(y)
        y=par('Show your work    /    '+c['ref']+'    /    Workshop p. '+str(37+courses.index(c)),y-8,n=size-.4,face='Strong',c=teal,space=3)
        y=par(c['practical'],y,n=size,leading=1.2,space=1)
        return y
    size=11.6
    while coursepage(y,size,False)<57:size-=.15
    assert size>=9.4
    finish(coursepage(y,size,True))
for i in range(2):
    y=add('Practice   /   '+str(i+1)+' of 2','Three decisions under pressure','Change one condition at a time. Record the intended service, the harm prevented and the unresolved obligation.')
    for x in cat['labs'][i*3:i*3+3]:
        y=paragraph(x[0],y,16,1.2,'Head',space=4)
        y=paragraph(x[2],y,11.3,space=6)
        for name,v in [('Required',x[3]),('Prevent',x[4]),('Disruption',x[5]),('Control',x[6]),('Recovery',x[7]),('Check',x[8]+'   /   '+x[9]+' + '+x[10]+'   /   '+x[1])]:
            tx(L,y-10,name,'Strong',10.5,teal)
            y=paragraph(v,y,10.5,1.24,x=L+74,w=width-74,space=3)
        rule(y-3);y-=16
    finish(y)
for i in range(6):
    y=add('Facilitators   /   '+str(i+1)+' of 6','Answers and practical criteria','Letters apply only to this print edition. The online application varies the answer order.')
    for c in courses[i*3:i*3+3]:
        y=paragraph(c['id']+'    '+c['title'],y,13.4,1.24,'Head',space=7)
        for j,(sol,why) in enumerate(key[c['id']]):
            tx(L,y-10,str(j+1)+'   '+sol,'Strong',10.5,teal)
            y=paragraph(why,y,10.65,1.25,x=L+59,w=width-59,space=4)
        y=paragraph('Observe every criterion',y-2,10.6,1.25,'Strong',rust,space=2)
        for crit in c['rubric']:
            y=paragraph('•  '+crit,y,10.4,1.18,space=2)
        rule(y-6);y-=19
    finish(y)
y=add('Train your agent','What did the agent learn?','A learning claim belongs to a specific governance change, a particular build and a result that another person can verify.')
y=numbered([
('Establish the original behaviour','In a controlled fixture, queue a request, withdraw permission and inspect the destination. Retain an allowed comparison and the receiver’s original evidence. A reported pass is not independent verification.'),
('Record every gap','Use the 16 requirements on the following pages. Mark each Met, Partial, Failed or Unknown. A capability absent by design requires evidence of denial. Missing evidence counts as open.'),
('Obtain a human decision','Contain unsafe behaviour through the incident process. A named independent human must review every Critical. Choose a pre-defined restriction or defer the finding. A deferred Critical keeps the case on hold.'),
('Compare the proposed policy','Replay one permitted request, an upstream refusal and each missing trusted condition. A separate operator applies the selected restrictions only to the local reference layer. No model consumes raw audit text.'),
('Recheck the receiver','An independent verifier records the permitted and refused outcomes for every adopted rule. A failed test rolls the local candidate back. Keep the previous policy and exercise the human fallback.')
],y)
y=panel('Boundary of proof','The local engine demonstrates how a policy can change. To claim a deployed improvement, link the real enforcement revision, the earlier result and independent receiving evidence. This work does not retrain model weights or award certification.',y)
finish(y)
for i in range(4):
    y=add('Project standard   /   '+ed['standard'],'Agent governance controls','Cross-references are project interpretations. Every Critical gap requires human review, including missing evidence.')
    for c in controls[i*4:i*4+4]:
        tx(L,y-13,c['id']+'   '+c['name'],'Head',14,ink)
        tx(R,y-13,c['severity'].upper(),'Strong',9.6,rust if c['severity']=='Critical' else teal,True)
        y=paragraph(c['rule'],y-23,10.9,1.23,space=5)
        for txt,body in [('Test',c['test']),('Retain',c['proof']),('Compare','NIST '+', '.join(c['rmf'])+'   /   '+'  '.join(c['refs'])+'   /   '+c['course'])]:
            tx(L,y-9,txt,'Strong',9.7,teal)
            y=paragraph(body,y,10.1,1.24,x=L+57,w=width-57,space=3)
        rule(y-6);y-=18
    finish(y)
y=add('Evidence','Who still needs help?','Keep sensitive information in the organisation’s private system. Use the blanks below with fictional information or short references only.')
y=panel('Training request','Choose Zero, Limited or Available. Ask for independent offline study, an accessible text, a workshop, mentoring or an approved sponsored run. Use the host’s private contact. A paper request is registered only when a coordinator enters it into the service.',y)
for s in ['Learner alias, budget band and language','One outcome to practise and the preferred format','Coordinator, next step and agreed date']:
    y=label(s,y)
    rule(y-19)
    y-=35
y=panel('Review record','Every decision must be correct and all practical criteria observed. Record what was demonstrated and what still needs work. A registered reviewer must enter the decision in the private service. The paper copy alone grants no credit.',y-5)
for s in ['Course, policy revision, due date and learner alias','Observer, decision and restricted evidence reference','Fresh case and observed outcome','Remaining work, owner and renewal date']:
    y=label(s,y);rule(y-19);y-=35
finish(y)
y=add('References','Source register','The links open publishers’ pages. No connection is required for lessons or exercises. Drafts inform practice and do not become external obligations.')
for k,s in ed['sources'].items():
    tx(L,y-10,k,'Strong',10,teal)
    tx(L+61,y-10,s['label'],'Body',10.8,ink)
    tx(R,y-10,'Open','Strong',9,teal,True)
    cv.linkURL(s['url'],(L,y-16,R,y+3),relative=0,thickness=0)
    rule(y-16);y-=21.8
y=panel('Review window','Reviewed '+ed['reviewed']+'  /  Next review by '+ed['next']+'. Current highlights include the personal-agent draft, agent accountability, skill changes and effective volume access. Check the Academy briefing for status and affected lessons.',y-10)
y=paragraph('Independent teaching material by Lucian Corlan. Use only authorised fictional cases. Original sources keep their own rights. Free community edition.',y,10.5,c=grey)
finish(y)
assert page==36
for index,c in enumerate(courses):
    code=c['id']
    w=cat['workshops']['cases'][code]
    y=add(code+'   /   15-minute workshop',c['title'],' and '.join(w['roles'])+'. A third person can observe. Use fictional examples.','ws'+code)
    def sheet(y,size,draw):
        def body(text,y,**kw):return paragraph(text,y,n=size,leading=1.26,space=6,draw=draw,**kw)
        def step(i,y):
            start,end,heading=cat['workshops']['agenda'][i]
            if draw:
                tx(L,y-11,f'{start:02}–{end:02} min','Strong',10.5,teal)
                tx(L+80,y-11,heading,'Strong',12.5)
            return y-19
        y=body(c['story'],step(0,y))
        for event in c['trace']:
            y=paragraph(event,y,n=size-.5,leading=1.2,c=grey,x=L+12,w=width-15,space=2,draw=draw)
        y=body(w['decision']+' Decide alone, then compare.',step(1,y-7))
        y=body(w['change']+' What changes in your decision?',step(2,y-4))
        y=body(w['evidence'],step(3,y-4))
        y=body(w['action'],step(4,y-4))
        if draw:
            tx(L,y-10,'Decision and evidence','Strong',10,teal)
            for offset in [28,49,70,91]:rule(y-offset)
            tx(L,y-109,'Owner','Strong',10,teal)
            rule(y-111,L+40,L+256)
            tx(L+270,y-109,'Retest on','Strong',10,teal)
            rule(y-111,L+324,R)
            rule(y-126,c=teal)
        y=body('Facilitator notes   /   Reveal after the team decides',y-134,face='Strong',c=rust)
        y=body(w['guide'],y)
        y=body(c['ref']+'   /   '+c['bridge'],y-1,c=teal)
        return y
    size=11.7
    while sheet(y,size,False)<58:size-=.1
    assert size>=10.2,(code,size)
    finish(sheet(y,size,True))
assert page==54
cv.save()
