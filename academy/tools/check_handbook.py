"""Optional print check. Requires PyMuPDF. Read printed choices and compare with the original answer text."""
from pathlib import Path
import sys

import fitz

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT, load


def compact(s):
    return ' '.join(s.split())


def check():
    data = load()
    courses = list(data['courses'].values())
    count = 0
    with fitz.open(ROOT/'Security_Champions_Academy_Handbook.pdf') as pdf:
        assert len(pdf) == len(pdf.get_toc()) == 96
        assert sorted(int(link['page']) for link in pdf[2].get_links()) == list(range(4,22))+list(range(37,56))
        assert sorted(int(link['page']) for link in pdf[54].get_links()) == list(range(56,65))+list(range(68,77))+list(range(81,84))
        assert {x['uri'] for i in (35,76) for x in pdf[i].get_links()} == {v['url'] for v in data['edition']['sources'].values()}
        for i,c in enumerate(courses):
            code = c['id']
            printed = compact(pdf[i+3 if i<18 else i+37].get_text())
            sheet = compact(pdf[i+36 if i<18 else i+49].get_text())
            w = data['workshops']['cases'][code]
            for text in (c['story'], c['title'], *c['trace']):
                assert compact(text) in printed and compact(text) in sheet,(code,text)
            for text in (c['ref'],c['bridge'],*w['roles'],w['change'],w['decision'],w['guide'],w['evidence'],w['action']):
                assert compact(text) in sheet,(code,text)
            key = compact(pdf[(23 if i<18 else 58)+i//3].get_text()).split(code+' '+c['title'],1)[1]
            if i%3 != 2:
                key = key.split(courses[i+1]['id']+' ',1)[0]
            for text in c['rubric']:
                assert compact(text) in key,(code,text)
            for j,q in enumerate(c['questions'],1):
                block = printed.split(str(j)+'. '+compact(q['ask'])+' ',1)[1]
                block = block.split(str(j+1)+'. ',1)[0].split('Show your work',1)[0].strip()
                # Read each complete option, including wrapped lines, without reproducing the shuffle.
                letters = []
                for label in 'ABCDEF'[:len(q['options'])]:
                    assert block.startswith(label+' '),(code,j,label,block)
                    block = block[2:]
                    matches = [k for k,t in enumerate(q['options']) if block.startswith(compact(t))]
                    assert len(matches)==1,(code,j,block)
                    k = matches[0]
                    if k in q['correct']:
                        letters.append(label)
                    block = block[len(compact(q['options'][k])):].strip()
                assert not block,(code,j,block)
                answer = str(j)+' '+', '.join(letters)+' '+compact(q['why'])
                assert answer in key,(code,j,answer)
                count += 1
        assert count == 109
        # A cover with invisible text can still pass a plain extraction test.
        # Check the rendered text modes as well as the presence of vector marks.
        assert all(pg.get_xobjects() for pg in pdf)
        visible = ' '.join(''.join(chr(ch[0]) for ch in span['chars'])
                           for span in pdf[0].get_texttrace() if span['type'] == 0)
        for phrase in ('Practical security', 'short courses', 'Who gets in?', 'GitHub Pages'):
            assert phrase in visible, phrase
        stages=' '.join(compact(pdf[n].get_text()) for n in (77,78,79))
        for s in data['lifecycle']['stages']:
            assert compact(s['ask']) in stages and compact(s['proof']) in stages
        for n,c in enumerate(data['challenges']):
            case=compact(pdf[n+80].get_text())
            assert all(compact(q['prompt']) in case for q in c['rounds'])
            assert compact(c['final']) in compact(pdf[83].get_text())
        assert int(pdf[0].get_links()[0]['page'])==85
        for n,heading in enumerate(['Would you sell','Nine people','What changed','Who issued','The borrowed badge','The last attachment','After the green build','Can someone else'],84):
            assert heading in compact(pdf[n].get_text()),(n,heading)
        assert '138,500' in compact(pdf[92].get_text())
        assert 'Host your own edition' in compact(pdf[93].get_text())
        for p,route in [(92,'#savings'),(93,'#host')]:
            assert any(v.get('uri','').endswith(route) for v in pdf[p].get_links())
        assert 'Can your system pass' in compact(pdf[94].get_text())
        assert 'Did it remember?' in compact(pdf[95].get_text())
        assert all(s in compact(pdf[94].get_text()) for s in data['ensemble']['training']['checks'])
        assert data['ensemble']['training']['lesson'] in compact(pdf[94].get_text())
        for page in pdf:
            for word in page.get_text('words'):
                assert 0 <= word[0] < word[2] <= page.rect.width and 0 <= word[1] < word[3] <= page.rect.height,(page.number,word)
    print('96 pages, 58 index links, source URLs, 109 printed keys, 27 rubrics and workshop sheets, 33 stages and 3 challenges checked.')


if __name__=='__main__':
    check()
