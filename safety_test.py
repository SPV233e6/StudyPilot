"""Offline behavior checks. No device connection, real submission or model calls."""
import os
import tempfile
import unittest
from unittest.mock import Mock,patch
from xml.etree import ElementTree as ET
from pathlib import Path

import app
from engine import Engine,Halt,DEFAULT
from mobile import Page,PKG

def screen(*nodes):
    tree=ET.Element('hierarchy')
    for i,(name,text) in enumerate(nodes):
        ET.SubElement(tree,'node',{'text':text,'resource-id':name,'package':PKG,'enabled':'true',
            'bounds':f'[10,{i*90}][480,{i*90+85}]'})
    return Page(ET.tostring(tree))

CONTROLS=[('cvPlayer',''),('land_start','暂停')]
QUESTION=[('', '共 1 题，已答对 0 题'),('', '[判断题]'),('','这是视频弹题吗？'),('','A、'),('','对'),('','B、'),('','错')]
VIDEO=screen(*CONTROLS,*QUESTION,('videoquiz-submit','提交'))
EXAM=screen(('toolbar_tv_title','考试'),*QUESTION,('','提交'))

class Boundaries(unittest.TestCase):
    def setUp(self):
        with patch('engine.Phone'),patch('engine.Store'):
            self.e=Engine(dict(DEFAULT,submit_video=True,discussion=True,data=True),lambda _:None)
        self.e.s.course=DEFAULT['course']
        self.e.s.get.return_value=None
        self.e.wait=Mock()
        self.e.ask=Mock(side_effect=AssertionError('unexpected question handling'))
        self.e.save=Mock()
        self.e.snap=Mock()

    def blocked(self,p):
        with self.assertRaises(Halt):self.e.step(p)
        self.assertFalse(self.e.d.method_calls)
        self.e.ask.assert_not_called()
        self.e.snap.assert_not_called()

    def test_no_generic_submit(self):
        for p in [EXAM,screen(*QUESTION,('','提交')),screen(*CONTROLS,*QUESTION,('','提交')),
                  screen(*QUESTION,('videoquiz-submit','提交')),screen(('', '确认提交？'),('', '确定')),
                  screen(('toolbar_tv_title','作业'),('', '开始答题')),
                  screen(('tv_chapter_name','3.2 章节测验'),('','播放')),
                  screen(*CONTROLS,*QUESTION,('videoquiz-submit','提交'),('','本题仅有一次作答机会')),
                  screen(*CONTROLS,*QUESTION,('videoquiz-submit','提交'),('','剩余提交次数：1'))]:
            self.blocked(p)

    def test_catalog(self):
        page=screen(('toolbar_tv_title',DEFAULT['course']),('tv_sub_index','1.1'),
            ('','1.1课后作业，章节任务点1个'),('','1.2章节测验，章节任务点1个'),
            ('','1.3期末考试，章节任务点1个'),('','1.4神经网络，章节任务点1个'))
        self.e.step(page)
        self.e.d.tap.assert_called_once_with(page.nodes[-1])

    def test_page_switch_during_solve(self):
        self.e.ask=Mock(return_value=('A','题库'))
        self.e.d.page.return_value=EXAM
        with self.assertRaises(Halt):self.e.step(VIDEO)
        self.e.d.tap.assert_not_called()

    def test_video_submit_and_last_second_navigation(self):
        from PIL import Image
        import io
        def frame(c):
            b=io.BytesIO();Image.new('RGB',(500,900),c).save(b,'PNG');return b.getvalue()
        for last in (EXAM,VIDEO):
            self.e.ask=Mock(return_value=('A','题库'))
            self.e.d.reset_mock()
            self.e.d.page.side_effect=[VIDEO,VIDEO,last]
            self.e.d.png.side_effect=[frame('white'),frame('blue')]
            if last is EXAM:
                with self.assertRaises(Halt):self.e.step(VIDEO)
                self.assertEqual(self.e.d.tap.call_count,1)
            else:
                self.e.step(VIDEO)
                self.assertEqual(self.e.d.tap.call_count,2)
                self.e.d.tap.assert_called_with(VIDEO.id('videoquiz-submit'))

    def test_upgrade(self):
        with tempfile.TemporaryDirectory() as d,patch.object(app,'HOME',Path(d)):
            app.bank.save(Path(d)/'settings.json',dict(submit=True,submit_video=True,discussion=True,correct=True,max_score=2))
            cfg=app.settings()
            self.assertFalse(cfg['submit_video'] or cfg['discussion'])
            self.assertNotIn('submit',cfg)
            self.assertFalse(cfg['submit_quiz'] or cfg['correct'] or cfg['max_score'] or cfg['retryable_chapter'])

if __name__=='__main__':unittest.main()
