import os,tempfile
from pathlib import Path
from unittest.mock import patch
import json
tmp=tempfile.TemporaryDirectory()
os.environ['STUDYPILOT_HOME']=tmp.name
from engine import *
s=Store('人工智能导论')
size=len(bank.read(ASSET/'seed-bank.json'))
assert len(s.rows())==size and all(s.find(q) for q in s.rows())
q=dict(type='判断题',question='灰度图像中的灰度值，最小值为0(白)，最大值为255(黑)。( )',options=['A.错','B.对'])
with patch('core.cloud',side_effect=AssertionError):
    assert solve(s,q,DEFAULT,print)==('A','题库')
q['question']='未见样题'
def vote(answer,ambiguous=False):
    return json.dumps(dict(answer=answer,confidence=.96,ambiguous=ambiguous))
with patch('core.cloud',side_effect=[vote('A'),vote('B')]):
    assert solve(s,q,DEFAULT,print)==('A','DeepSeek')
for replies in ([vote('A'),vote('A')],[vote('A',True),vote('B',True)]):
    with patch('core.cloud',side_effect=replies):
        try:solve(s,q,DEFAULT,print)
        except RuntimeError:pass
        else:raise AssertionError('Unresolved disagreement or ambiguity accepted')
calc=dict(type='单选题',question='共200个样本，预测为正类的样本有80个，真正是正类的有20个，精确率是',options=['A.10%','B.25%','C.40%'])
assert metric_check(calc)=='B' and metric_check(dict(calc,question=calc['question'].replace('精确率','召回率'))) is None
with patch('core.cloud',side_effect=[vote('A'),vote('C')]):
    try:solve(s,calc,DEFAULT,print)
    except RuntimeError:pass
    else:raise AssertionError('Wrong denominator accepted twice')
s.record(q,'B','模拟','待批阅');assert not s.find(q)
mixed=dict(type='单选题',question='下列描述正确的是',options=['A.默认均匀分配权重','B.参数越大越容易欠拟合'])
with patch('core.cloud',return_value=vote('B',True)) as reviewer:
    try:solve(s,mixed,DEFAULT,print)
    except RuntimeError:pass
    else:raise AssertionError('Ambiguous single choice not stopped')
    assert reviewer.called
s.record(q,'B','模拟','真遗憾');assert not s.find(q)
s.record(q,'A','模拟','答对',dict(kind='correct_message',text='恭喜你，答对了！'));assert s.find(q)=='A'
assert len(s.rows())==size+1
files=sorted(Path('../学习通题库/界面记录').glob('*.xml'))
if files:
    pages=[Page(x.read_bytes()) for x in files]
    qs={key(x['q']):x['q'] for p in pages for x in p.quiz() if not x['answer']}
    print('pages',len(pages),'distinct',len(qs),'known',sum(bool(s.find(q)) for q in qs.values()))
    assert len(pages)==965 and len(qs)==97 and sum(bool(s.find(q)) for q in qs.values())==94
    assert pages[53].progress()==[5,84] and len(pages[53].chapters())>1
    assert pages[341].quiz()[2]['chosen']==set('ABD')
    assert pages[243].quiz()[2]['options']['A'].on==False
    assert pages[197].val('tvTitle') and pages[197].val('etReplyText')=='评论主贴'
    test=Store('评分测试')
    grade(pages[343],test,['sample.xml'])
    assert not test.rows()
    test.set('max:'+pages[343].val('tv_chapter_name'),2)
    grade(pages[343],test,['sample.xml'])
    assert len(test.rows())==5
    grade(pages[250],test,['sample.xml'])
    assert len(test.rows())==5
    print('PASS: verified-only promotion, reordered choices, low-confidence fallback, archived pages, partial visibility and scoring')
    test.db.close()
s.db.close()
tmp.cleanup()
