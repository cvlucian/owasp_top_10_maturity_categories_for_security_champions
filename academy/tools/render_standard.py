"""Regenerate the readable project standard and crosswalk from its reviewed data."""
from pathlib import Path
import sys, csv
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT,load

def render():
    c=load()
    ver=c['edition']
    md=['# Security Champions Agent Governance Standard','',
        '**'+ver['standard']+' · '+ver['version']+' · Security Champions Academy · Community edition**','',
        'Reviewed '+ver['reviewed']+'. Review again by '+ver['next']+'. Lucian Corlan · Security Champions.','',
        'The standard applies to a named build and its policy enforcement, retrieval, tools, dependent services and human operators. The numbered requirements below are local requirements. The links to external risk lists and functions are interpretive. These projects have not endorsed or assessed this work.','',
        '## Decision rules','',
        '1. Record the stable asset alias, immutable build or manifest reference, accountable owner and exact control revision. Keep a private inventory of prompts, models, identities, grants, clients, servers, providers and queues covered by that build. Reassess after a material change.',
        '2. Test a permitted action and a boundary case using controlled fixtures. Preserve a receiver-side observation. Mark Met only with supporting evidence for the whole rule. Mark Partial for incomplete implementation, Failed for contradictory evidence and Unknown when evidence is missing. For a capability absent by design prove it cannot be used. Do not remove unknowns from the denominator.',
        '3. The stated severity applies to gaps. The assessor may raise High to Critical. A Critical gap, including missing evidence, requires containment and independent human review. Neither a score nor a model may waive it. A deferred Critical stays on hold.',
        '4. The human reviewer checks the evidence behind all reported passes and decides Adopt or Defer per gap. Never approve an unsupported pass. Preserve the disputed record and use the correction procedure in [the governance guide](governance.md). A local policy replay is a proposed restriction. An independent verifier must record both outcomes on the named build. The original result is preserved.',
        '5. Report the four counts for each group. The denominator includes every mapped local control. Reported met + independently retested + open must equal the total. A high percentage cannot clear a Critical gap. Retested means a human has attested to the cited evidence. Check the underlying record before relying on it.','',
        '## Comparison table','',
        '| ID | Control | Gap | AI RMF 1.0 | OWASP references | Training |','| --- | --- | --- | --- | --- | --- |']
    for k,x in c['controls'].items():
        md.append('| '+' | '.join([k,x['name'],x['severity'],', '.join(x['rmf']),', '.join(x['refs']),x['course']])+' |')
    md+=['','## Requirements and tests','']
    for k,x in c['controls'].items():
        md+=['### '+k+' · '+x['name'],'',x['rule'],'','- **Test** · '+x['test'],'- **Retain** · '+x['proof']+'.','- **Trusted decision signal** · `'+x['signal']+'`','- **Learning** · '+c['courses'][x['course']]['title'],'']
    md+=['## Source boundaries','',
        'The primary NIST AI RMF function groups the results. The subcategory references are narrower review prompts. OWASP ASI describes agent applications, AST skills, MCP tools and servers, and PAA personal consequences. A count here is never the percentage of an external framework implemented. ISO/IEC 42001 provides a management-system perspective. Its public scope informs the questions about owners and improvement. This edition makes no clause-level ISO claims. The draft NIST revision is tracked separately for review.','']
    for k in ['RMF','GEN','NEXT','ISO','ASI','AST','MCP','PAA']:
        src=ver['sources'][k]
        md+=['- ['+src['label']+']('+src['url']+')']
    md+=['','Control set fingerprint · `'+c['standardRev']+'`','']
    (ROOT/'docs/standard.md').write_text('\n'.join(md),encoding='utf8')
    with open(ROOT/'docs/crosswalk.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['Control','Title','Gap severity','Evidence','Test','Primary function','AI RMF 1.0','ASI','AST','MCP','PAA','Course','Trusted fact'])
        for k,x in c['controls'].items():
            w.writerow([k,x['name'],x['severity'],x['proof'],x['test'],x['fn'],' / '.join(x['rmf'])]+[' '.join(t for t in x['refs'] if t.startswith(key)) for key in ['ASI','AST','MCP','PAA']]+[x['course'],x['signal']])
if __name__=='__main__':render()
