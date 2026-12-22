"""Optional publication build. Requires ReportLab, PyMuPDF, a DM Sans and a Lora TTF family."""
from pathlib import Path
import sys, random, os
from io import BytesIO
import fitz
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
ink='#102F36'; teal='#0B6254'; light='#B3EED6'; paper='#FAF9F4'; pale='#E2F1EB'; grey='#49616A'; rust='#983A20'; line='#BBCFC8'
file=ROOT/'Security_Champions_Academy_Handbook.pdf'
source=BytesIO()
cv=Canvas(source,pagesize=A4,pageCompression=1,invariant=1)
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
    tx(L+26,H-34,'SECURITY CHAMPIONS ACADEMY','Strong',9.5,teal)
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
# Keep the title searchable when the outlined wordmark is placed on the cover.
cv.saveState()
title=cv.beginText(L,H-290)
title.setTextRenderMode(3)
title.setFont('Head',22)
title.textLine('Security Champions Academy')
cv.drawText(title)
cv.restoreState()
def centred(x,y,text,face,size,colour):
    tx(x-pm.stringWidth(text,face,size)/2,y,text,face,size,colour)
centred(W/2,428,'Practical security for people who write specifications,','Essay',17.5,paper)
centred(W/2,403,'build with agents and review releases.','Essay',17.5,paper)
rule(363,c='#567A77')
for i,(num,desc) in enumerate([('27','short courses'),('06','decision labs'),('16','agent controls')]):
    x=L+width*(i+.5)/3
    centred(x,311,num,'Head',33,light)
    centred(x,289,desc,'Body',12,paper)
rule(258,c='#567A77')
paragraph('An AI agent reports 112 passing tests. Two people have a green light for seat D12. The curtain goes up in two minutes.',224,16,1.36,'Body',paper)
paragraph('Who gets in? Try the challenge on page 81.',145,18,1.34,'Head',light)
tx(L,62,'27 TEAM WORKSHOPS    /    15 MINUTES EACH    /    FREE STUDY','Strong',9.5,light)
tx(L,40,'Open the interactive Academy on GitHub Pages','Body',11,paper)
cv.linkURL('https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/',(L,34,L+300,55),relative=0,thickness=0)
tx(R,40,'01','Strong',11,light,True)
y=add('Getting started','How to teach the decision','You can run a complete session with paper, a pencil and one other person.')
y=numbered([
('Choose the obligation','Use the course index to select a lesson. Read the short case together. One person speaks for the customer, another for operations. If a third person is present, ask them to observe the outcome.'),
('Make the call independently','Cover the answer key. Mark one choice for each question except where two records are requested. Compare the evidence that would make you change your mind.'),
('Change a single condition','Introduce the disruption in a decision lab. Ask what happens to the promised service and what the recipient actually sees. Repeat with a new example chosen by the observer.'),
('Demonstrate the skill','A reviewer checks every practical criterion against the original evidence. A useful investigation can reveal an unsafe service. Record the issue and the learning decision separately.'),
('Give the learning away','Offer to coach a colleague, contribute a human-checked AI output or sponsor an approved model workload. A verified contribution can qualify someone as a Champion. The technical belt still depends on demonstrated skill.')
],y)
y=panel('Short on time?','Start with the five calls on pages 81–83. Run a 15-minute team session on pages 37–54 or 68–76. For spec-driven work and AWS AI-DLC v2, turn to page 55. No model account or budget is required.',y)
finish(y)
y=add('Learning paths','Choose a starting point','Choose a lesson or its 15-minute workshop. Shared courses count once across paths.')
for path,ids in list(ed['paths'].items())[:5]:
    tx(L,y-12,path,'Strong',11)
    tx(L+134,y-12,'  ·  '.join(ids),'Body',10.6,teal)
    tx(R,y-12,str(sum(cat['courses'][i]['mins'] for i in ids))+' min','Body',10.6,grey,True)
    y-=23
y-=12
label('Courses',y)
label('Lesson',y,R-106)
label('Team',y,R-32)
y-=23
for i,c in enumerate(courses[:18]):
    rule(y+2)
    tx(L,y-13,c['id'],'Strong',10.7,teal)
    tx(L+62,y-13,c['title'],'Body',10.8)
    tx(R-72,y-13,str(i+4).zfill(2),'Strong',10.8,grey,True)
    tx(R-5,y-13,str(i+37),'Strong',10.8,teal,True)
    cv.linkRect('','ws'+c['id'],(R-53,y-17,R,y+2),relative=0,thickness=0)
    cv.linkRect('',c['id'],(L,y-17,R-54,y+2),relative=0,thickness=0)
    y-=21.2
y-=10
cv.linkRect('','nativeIndex',(L,y-61,R,y),relative=0,thickness=0)
y=panel('Nine AI-native courses and challenges   /   Go to p. 55','Decision labs 22–23    /    Answer keys 24–29 and 65–67    /    Governance 30–34    /    Records 35    /    Sources 36 and 77    /    Workshops 37–54 and 68–76',y)
finish(y)
key={}
def lesson(c):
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
        y=par('Show your work    /    '+c['ref']+'    /    Workshop p. '+str(37+courses.index(c)+(13 if courses.index(c)>=18 else 0)),y-8,n=size-.4,face='Strong',c=teal,space=3)
        y=par(c['practical'],y,n=size,leading=1.2,space=1)
        return y
    size=11.6
    while coursepage(y,size,False)<57:size-=.15
    assert size>=9.4
    finish(coursepage(y,size,True))
for c in courses[:18]:lesson(c)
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
def answers(i):
    y=add('Facilitators   /   '+str(i+1)+' of 9','Answers and practical criteria','Letters apply only to this print edition. The online application varies the answer order.')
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
for i in range(6):answers(i)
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
for k,s in list(ed['sources'].items())[:22]:
    tx(L,y-10,k,'Strong',10,teal)
    tx(L+61,y-10,s['label'],'Body',10.8,ink)
    tx(R,y-10,'Open','Strong',9,teal,True)
    cv.linkURL(s['url'],(L,y-16,R,y+3),relative=0,thickness=0)
    rule(y-16);y-=21.8
y=panel('Review window','Reviewed '+ed['reviewed']+'  /  Next review by '+ed['next']+'. Current highlights include the personal-agent draft, agent accountability, skill changes and effective volume access. Check the Academy briefing for status and affected lessons.',y-10)
y=paragraph('Independent teaching material by Lucian Corlan. Use only authorised fictional cases. Original sources keep their own rights. Free community edition.',y,10.5,c=grey)
finish(y)
assert page==36
def worksheet(c):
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
for c in courses[:18]:worksheet(c)
assert page==54

# Keep page references in the original edition stable for teams with printed handouts.
y=add('AI-native engineering','From intent to release','Nine lessons take 90 minutes. Choose one of the shorter paths below or take a single decision into a 15-minute team exercise.','nativeIndex')
for path,ids in list(ed['paths'].items())[5:]:
    tx(L,y-12,path,'Strong',11)
    tx(L+150,y-12,'DLC1 to DLC9' if len(ids)>5 else '  ·  '.join(ids),'Body',10.6,teal)
    tx(R,y-12,str(sum(cat['courses'][i]['mins'] for i in ids))+' min','Body',10.6,grey,True)
    y-=25
y-=15
label('Engineering courses',y)
label('Lesson',y,R-106)
label('Team',y,R-32)
y-=24
for i,c in enumerate(courses[18:]):
    rule(y+2)
    tx(L,y-15,c['id'],'Strong',11,teal)
    tx(L+55,y-15,c['title'],'Body',11.2)
    tx(R-72,y-15,str(i+56),'Strong',11,grey,True)
    tx(R-5,y-15,str(i+68),'Strong',11,teal,True)
    cv.linkRect('','ws'+c['id'],(R-53,y-21,R,y+2),relative=0,thickness=0)
    cv.linkRect('',c['id'],(L,y-21,R-54,y+2),relative=0,thickness=0)
    y-=26
y=panel('Run a release review','Take the 33 stage checks on pages 78–80 into a change review. Use the online workflow selector for the applicable subset. Label any skipped step and record where its risk is managed. The course keys are on pages 65–67. Sources are on page 77.',y-12)
y=paragraph('Three challenges',y-4,16,1.2,'Head')
for i,c in enumerate(cat['challenges']):
    tx(L,y-10,c['name'],'Strong',11,teal)
    tx(L+168,y-10,c['headline'],'Body',11)
    tx(R,y-10,str(81+i),'Strong',11,teal,True)
    cv.linkRect('','case'+c['id'],(L,y-18,R,y+2),relative=0,thickness=0)
    y-=24
y=paragraph('Use the debrief on page 84 after the team has made its call.',y,11,c=grey)
finish(y)
for c in courses[18:]:lesson(c)
for i in range(6,9):answers(i)
for c in courses[18:]:worksheet(c)
assert page==76
data=cat['lifecycle']
y=add('Sources   /   Engineering','Sources and scope','Open the references for the exact workflow definitions. The questions, examples and proposed checks are independent teaching material.')
for k,s in list(ed['sources'].items())[22:]:
    tx(L,y-11,k,'Strong',10,teal)
    tx(L+72,y-11,s['label'],'Body',11.4,ink)
    tx(R,y-11,'Open','Strong',9,teal,True)
    cv.linkURL(s['url'],(L,y-16,R,y+3),relative=0,thickness=0)
    rule(y-18);y-=25
y=panel('Workflow baseline   /   '+data['baseline'],'The Academy uses the five phases in AWS Labs AI-DLC Workflows. The full map includes three initialisation stages. The selected workflow and the facts of the change determine which stages run. Other tools can support similar decisions with different files and names.',y-13)
y=paragraph('Make the evidence useful',y-3,16,1.2,'Head')
y=paragraph('Write the promise, its owner, the revision under review and a test that could change your decision. Compare allowed and refused results at the receiver. Decide what should happen when the facts are missing. Record a fallback and a retest owner.',y,11.5)
y=paragraph('Use approved, redacted evidence references only. The handbook and public practice records confer no release authority or certification.',y,11.5,c=teal)
finish(y)
for i in range(3):
    start=data['stages'][i*11]
    last=data['stages'][i*11+10]
    y=add('AI-DLC   /   '+str(i+1)+' of 3','Review checks   /   '+start['id']+' to '+last['id'],'Use only the applicable stages. For each, mark observed, unknown or skipped with a reason. Take unresolved decisions to the named owner.')
    for s in data['stages'][i*11:i*11+11]:
        rule(y)
        tx(L,y-14,s['id']+'   /   '+data['phases'][int(s['id'][0])]+'   /   '+s['label'],'Strong',10.8,teal)
        tx(R,y-14,s['course'],'Strong',10,grey,True)
        y=paragraph(s['ask'],y-18,10.65,1.19,space=2)
        y=paragraph('Evidence   /   '+s['proof'],y,10.3,1.2,c=grey,space=7)
    finish(y)
for c in cat['challenges']:
    y=add('Release challenge   /   '+c['stamp'],c['name'],c['brief'],'case'+c['id'])
    y=panel(c['source'].split(' · ')[0]+'   /   The promise',c['source'].split(' · ')[1]+' '+c['signal'],y)
    y=paragraph('5 minutes   /   Make five calls',y,14.5,1.25,'Head',space=5)
    for j,q in enumerate(c['rounds']):
        y=paragraph(str(j+1)+'    '+q['prompt'],y,11,1.24,space=4)
    y=paragraph('15 minutes   /   Choose two records and repair the rule',y-7,14.5,1.25,'Head',space=5)
    y=paragraph('Assign roles and cover the observations. Pick two titles before reading. '+c['decision']['prompt'],y,11,1.25)
    y=paragraph('   /   '.join(c['roles']),y,10.5,1.25,'Strong',teal)
    for name,text in c['evidence']:
        rule(y)
        tx(L,y-14,name,'Strong',10,teal)
        y=paragraph(text,y-4,10.4,1.22,x=L+104,w=width-104,space=6)
    y=paragraph('Decide together. '+' '.join(r[0].rstrip('?')+'?' for r in c['controls']),y-3,10.8,1.27,'Strong',teal)
    y=paragraph('30 minutes   /   Swap roles and challenge the decision',y-4,14.5,1.25,'Head',space=5)
    y=paragraph(c['twist']+' '+c['extra']['prompt'],y,10.9,1.25)
    y=paragraph(c['swap']+' '+c['alternate']['prompt'],y,10.9,1.25)
    y=paragraph('Record the decision, refused outcome, service preserved, owner and retest date. Compare with page 84.',y,10.5,1.25,c=grey)
    finish(y)
y=add('Facilitator key   /   Challenges','What would prove it?','Read only after committing to a decision. Ask what the receiver actually did and what new fact would reverse the decision.')
for c in cat['challenges']:
    y=paragraph(c['name']+'   /   '+c['stamp'],y,15.2,1.2,'Head',space=4)
    y=paragraph(' · '.join(q['options'][0] for q in c['rounds'])+'.',y,10.45,1.23,space=5)
    y=paragraph(c['decision']['options'][0]+'. '+c['final'],y,10.45,1.23,'Strong',teal,space=5)
    y=paragraph('Repair   /   '+' · '.join(a[1] for a in c['controls'])+'.',y,10.45,1.23,space=5)
    y=paragraph('New facts   /   '+c['extra']['options'][0]+'. '+c['alternate']['options'][0]+'.',y,10.45,1.23,space=7)
    rule(y-3);y-=13
finish(y)
assert page==84
cv.save()

# Reuse the approved SVGs as vector Form XObjects. No fonts or external image
# links are needed to display the artwork on another person's PDF reader.
def artwork(name):
    with fitz.open(ROOT/'web/brand'/name) as vector:
        return fitz.open(stream=vector.convert_to_pdf(), filetype='pdf')

with fitz.open(stream=source.getvalue(), filetype='pdf') as book, \
        artwork('SCA-Stacked-reverse.svg') as cover, artwork('SCA-Owl-primary.svg') as owl:
    book[0].show_pdf_page(fitz.Rect(W/2-209,80,W/2+209,376),cover,0)
    for n in range(1,len(book)):
        book[n].show_pdf_page(fitz.Rect(L,19,L+20,39),owl,0)
    book.save(file,garbage=4,deflate=True,no_new_id=True)
