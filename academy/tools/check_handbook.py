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
        assert len(pdf) == len(pdf.get_toc()) == 54
        assert sorted(int(link['page']) for link in pdf[2].get_links()) == list(range(4,22))+list(range(37,55))
        assert {x['uri'] for x in pdf[35].get_links()} == {v['url'] for v in data['edition']['sources'].values()}
        for i,c in enumerate(courses):
            code = c['id']
            printed = compact(pdf[i+3].get_text())
            sheet = compact(pdf[i+36].get_text())
            w = data['workshops']['cases'][code]
            for text in (c['story'], c['title'], *c['trace']):
                assert compact(text) in printed and compact(text) in sheet,(code,text)
            for text in (c['ref'],c['bridge'],*w['roles'],w['change'],w['decision'],w['guide'],w['evidence'],w['action']):
                assert compact(text) in sheet,(code,text)
            key = compact(pdf[23+i//3].get_text()).split(code+' '+c['title'],1)[1]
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
        assert count == 73
        for page in pdf:
            for word in page.get_text('words'):
                assert 0 <= word[0] < word[2] <= page.rect.width and 0 <= word[1] < word[3] <= page.rect.height,(page.number,word)
    print('54 pages, 36 index links, source URLs, 73 printed keys, 18 rubrics and 18 workshop sheets checked.')


if __name__=='__main__':
    check()
