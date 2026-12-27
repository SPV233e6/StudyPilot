"""Chapter quiz replay with no ADB, credentials or model access."""
import unittest
from unittest.mock import Mock,patch
from safety_test import screen,QUESTION,EXAM
from mobile import Page,PKG,ET,skip_row
from engine import Engine,DEFAULT,Halt

def page(status='',selected=True,graded=False):
    fields=[('toolbar_tv_title','章节'),('tv_chapter_name','2.5 第三章测试'),('','章节测验'),
            ('','已批阅' if graded else '由此作答'),('',status),('','1.'),*QUESTION[1:3]]
    if graded:
        fields.extend([('','我的答案：对'),('','得分：0.0分'),('','修改答案')])
    else:
        if selected:fields.append(('', '选项A;对;已选择'))
        fields.extend([('','A'),('','对'),('','B'),('','错'),('','提交')])
    p=screen(*fields)
    if not graded:p.get('提交').n.attrib.update({'clickable':'true','class':'android.widget.Button'})
    return p

class Retry(unittest.TestCase):
    def setUp(self):
        with patch('engine.Phone'),patch('engine.Store'):
            self.e=Engine(dict(DEFAULT,submit_quiz=True,retryable_chapter='2.5'),lambda _:None)
        self.e.wait=Mock()
        self.e.snap=Mock(return_value=['local.xml'])
        self.e.ask=Mock(return_value=('A','题库'))
        self.e.s.get.side_effect=lambda k,d=None:d
    def test_negative_beats_permission(self):
        for status in ('仅有一次机会','剩余次数：1','剩余1次','不限次数，最后一次','不允许重试','不可重做','答题次数：0/1','本次提交后不可修改','倒计时'):
            with self.assertRaises(Halt,msg=status):self.e.step(page(status))
        self.e.ask.assert_not_called()
        self.e.d.tap.assert_not_called()
        self.assertTrue(skip_row('2.5章节测验 仅限一次','2.5'))
        self.assertTrue(skip_row('2.5作业 可重试','2.5'))
        self.assertTrue(skip_row('2.50章节测验','2.5'))
        self.assertFalse(skip_row('2.5章节测验','2.5'))
    def test_preview_and_unknown(self):
        self.e.cfg.update(submit_quiz=False,retryable_chapter='')
        with self.assertRaises(Halt):self.e.step(page('待完成'))
        self.e.ask.assert_not_called()
        for status in ('可重复作答','剩余2次','不限次数','剩余作答次数：3'):
            with self.assertRaisesRegex(Halt,'预览'):self.e.step(page(status))
        self.assertEqual(self.e.ask.call_count,4)
        self.e.d.tap.assert_not_called()
    def test_last_attempt_or_switched_page(self):
        for changed in (page('最后一次机会'),EXAM):
            self.e.d.page.return_value=changed
            with self.assertRaises(Halt):self.e.step(page('可重做'))
        self.e.d.tap.assert_not_called()
    def test_replay_submission(self):
        p=page();dialog=screen(('tvMessage','确认提交吗？'),('btnCancel','取消'),('btnOk','确定'))
        self.e.d.page.side_effect=[p,p,dialog,page(graded=True)]
        self.e.step(p)
        self.assertEqual([c.args[0].t for c in self.e.d.tap.call_args_list],['提交','确定'])
        self.e.d.back.assert_called_once()
        self.e.s.record.assert_called_once()
    def test_revise(self):
        self.e.cfg['correct']=True
        self.e.step(page(graded=True))
        self.assertEqual(self.e.d.tap.call_args.args[0].t,'修改答案')
    def test_unexpected_confirmation(self):
        p=page()
        self.e.d.page.side_effect=[p,p,screen(('', '确认提交吗？'),('', '确定'))]
        with self.assertRaises(Halt):self.e.step(p)
        self.assertEqual(self.e.d.tap.call_count,1)
if __name__=='__main__':unittest.main()
