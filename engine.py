from mobile import *
from threading import Event
class Halt(Exception):pass
def seconds(t):
    a=0
    for part in t.split(':'):a=a*60+int(part)
    return a
def grade(p,store,proof):
    count=0
    for item in p.quiz():
        q=item['q'];a=item['answer'].replace('、','').strip()
        score=item['score'];v=None
        if kind(q)=='判断题' and a in ('对','错','正确','错误','√','×'):
            a='A' if a in ('对','正确','√') else 'B'
        if kind(q)=='简答题' and '待批阅' in p.text:score='待批阅 '+score
        if item['official'] and valid(q,item['official']):
            a=item['official'];v=dict(kind='official_answer',text=a,evidence=proof[0])
        elif (m:=re.search(r'得分：([\d.]+)\s*分\s*[/／]\s*([\d.]+)',score)) and '待批阅' not in score:
            v=dict(kind='full_score',score=float(m[1]),max_score=float(m[2]))
        if not v and '待批阅' not in score and (m:=re.search(r'得分：([\d.]+)分',score)):
            maxscore=store.get('max:'+q['chapter'])
            if maxscore:v=dict(kind='full_score',score=float(m[1]),max_score=maxscore)
        if a:
            store.record(q,a,'批阅页',score,v,proof);count+=1
            if values(q) and not item['official'] and re.fullmatch('得分：0(?:[.]0+)?分',score):
                bad=store.get('wrong:'+key(q),[])
                if a not in bad:store.set('wrong:'+key(q),bad+[a])
    return count
class Engine:
    def __init__(self,cfg,log,stop=None):
        self.log=log;self.stop=stop or Event();self.cfg=dict(cfg,_stop=self.stop)
        self.d=Phone(cfg['serial']);self.s=Store(cfg['course'],cfg.get('group',''))
        self.chapter=self.s.get('chapter','');self.last='';self.stuck=0;self.attempted=set()
        self.speed=False;self.video=False;self.seen=set();self.lastclock=None
        self.blanks=0;self.stalls=0;self.menu_tries=0;self.rechecking=False
    def wait(self,n=.65):
        if self.stop.wait(n):raise Halt('已停止')
    def read(self):
        self.wait();p=self.d.page()
        if not p.app:raise Halt('请保持学习通在前台，检查是否锁屏')
        self.check_page(p)
        return p
    def check_page(self,p):
        if p.restricted():raise Halt('已暂停。作业、考试和仅剩一次的任务请手动处理。')
        if p.chapter_quiz():return
        if not p.video_quiz() and (p.quiz() or p.id('videoquiz-submit') or p.id('videoquiz-continue') or any('已答对' in t for t in p.text)):
            raise Halt('未能确认是播放器内的视频弹题，已暂停。')
    def snap(self,p):
        root=self.s.root/'evidence';root.mkdir(exist_ok=True)
        stem=root/str(time.time_ns());stem.with_suffix('.xml').write_bytes(p.xml)
        stem.with_suffix('.png').write_bytes(self.d.png())
        return [str(stem.with_suffix(ext).relative_to(self.s.root)) for ext in ('.xml','.png')]
    def save(self,**extra):
        state=self.s.get('progress',{})
        state.update(course=self.s.course,chapter=self.chapter,time=time.strftime('%Y-%m-%d %H:%M:%S'),**extra)
        self.s.set('progress',state);bank.save(self.s.root/'progress.json',state)
    def act(self,n):
        self.wait(.05);self.d.tap(n)
    def enter(self,p):
        if p.get('课程') and (self.cfg.get('group') or p.text.count(self.s.course)>1):
            raise Halt('请在手机上手动打开对应班级的章节目录，并在向导填写班级标记。')
        if p.val('toolbar_tv_title')==self.s.course and p.get('章节') and p.get('更多'):
            if not p.id('tv_sub_index') and not p.progress():self.act(p.get('章节'));return True
            return False
        if p.get('我的课程'):self.act(p.get('我的课程'));return True
        if p.get('课程') and p.get(self.s.course):self.act(p.get(self.s.course));return True
        return False
    def catalog(self,p):
        if p.val('toolbar_tv_title')!=self.s.course:raise Halt('课程名称不匹配')
        self.video=False;self.speed=False
        if pr:=p.progress():
            self.save(completed=pr[0],total=pr[1],percent=p.val('tv_job_percent'))
            self.log(f'目录核验 {pr[0]}/{pr[1]}  '+p.val('tv_job_percent'))
            if pr[0]==pr[1] and pr[1]>0:
                self.save(proof=self.snap(p));raise Halt('全部任务点已完成')
        for n in p.pending_rows():
            if skip_row(n.t,self.cfg.get("retryable_chapter","")):
                if n.t not in self.seen:self.log('跳过，需手动处理 '+n.t);self.seen.add(n.t)
                continue
            name=n.t.split('，章节任务点')[0]
            if name not in self.seen:
                self.seen.add(name);self.chapter=name;self.s.set('chapter',name)
                self.save();self.log('进入 '+name);self.act(n);return
        if self.stuck>=2:
            if self.rechecking:raise Halt('已检查可处理的章节。未确认可重试的测验已跳过，剩余进度以课程目录为准。')
            self.rechecking=True
            for _ in range(40):
                if p.progress():break
                self.d.scroll(p,True);p=self.read()
                if not p.id('tv_sub_index') and not p.progress():raise Halt('已离开目录')
            self.stuck=0
            return
        self.d.scroll(p)
    def ask(self,q,p):
        q['chapter']=self.chapter or q['chapter']
        proof=self.snap(p);img=None
        if not q['question'] or (kind(q) in ('单选题','判断题','多选题') and len(q['options'])<2):
            raise Halt('题面不完整，已保留截图，请手动核对')
        if re.search('下图|如图|图中|下表|见图|如下图|下面给出图像',q['question']) and not re.search(r'\d+\s+\d+\s+\d+',q['question']):
            img=(self.s.root/proof[1]).read_bytes()
            q.update(images=[proof[1]],image_hash=hashlib.sha256(img).hexdigest())
        bad=self.s.get('wrong:'+key(q),[])
        if len(bad)>=2:raise Halt('同一题两次未通过，请核对题面')
        self.s.record(q,'','题面','已提取',evidence=proof)
        a,source=solve(self.s,q,self.cfg,self.log,bad,img)
        self.s.record(q,a,source,'待验证',evidence=proof)
        self.log(f'{source} · {q["question"][:32]} → {a[:55]}')
        self.wait(.05)
        return a,source
    def popup(self,p):
        if not p.video_quiz():raise Halt('未确认视频弹题，已暂停')
        item=p.quiz()[0];q=item['q'];q['chapter']=self.chapter or q['chapter']
        pending=self.s.get('popup')
        if p.id('videoquiz-continue') and p.id('videoquiz-continue').on:
            if pending and norm(pending['q']['question'])==norm(q['question']):
                q=pending['q'];a=pending['a'];feedback=next((t for t in p.text if '恭喜你，答对了' in t or '真遗憾' in t),'')
                v=dict(kind='correct_message',text='恭喜你，答对了！') if feedback.startswith('恭喜你，答对了') else None
                self.s.record(q,a,pending['source'],feedback,v,self.snap(p))
                if '遗憾' in feedback:self.s.set('wrong:'+key(q),self.s.get('wrong:'+key(q),[])+[a])
                self.s.set('popup',None)
            self.act(p.id('knowledgeBack') or p.id('videoquiz-continue'));return
        if not p.id('videoquiz-submit') or not p.id('videoquiz-submit').on:raise Halt('弹题按钮不可见')
        if pending:raise Halt('上次弹题提交状态不明确，请检查后恢复')
        a,src=self.ask(q,p)
        if not self.cfg['submit_video']:raise Halt('预览模式，答案已记录')
        def same_popup():
            now=self.read()
            if not now.video_quiz() or not now.id('videoquiz-submit') or not now.id('videoquiz-submit').on:
                raise Halt('播放器或弹题控件已变化，已暂停')
            if key(now.quiz()[0]['q'])!=key(q):raise Halt('题面已变化')
            return now
        now=same_popup()
        for c in sorted(set(a)^now.quiz()[0]['chosen']):
            n=now.quiz()[0]['options'][c]
            if not n.on:raise Halt('弹题选项不可见')
            box=(max(0,n.x-95),n.y,n.r,n.b)
            crop=lambda: Image.open(io.BytesIO(self.d.png())).convert('RGB').crop(box)
            before=crop();self.act(n);self.wait(.4)
            if not ImageChops.difference(before,crop()).getbbox():raise Halt('未检测到选项变化，已暂停')
            now=same_popup()
        now=same_popup()
        self.s.set('popup',dict(q=q,a=a,source=src))
        self.act(now.id('videoquiz-submit'))
    def player(self,p):
        self.video=True
        if p.id('rvSpeed') and (p.get('2x') or p.get('2.0x')):
            if not self.speed:self.act(p.get('2x') or p.get('2.0x'));self.speed=True;self.log('已选择 2×');self.wait(2)
            else:self.d.xy(p.w*.35,p.h*.5)
            return
        if not p.val('land_total_time'):
            if p.id('cvPlayer') and not p.quiz():
                self.d.xy(p.w*.5,p.h*.055);self.wait(.3)
                if self.cfg['speed'] and not self.speed and self.menu_tries<2 and (p.w,p.h)==(2400,1080):
                    # Calibrated control-bar detection for the tested device.
                    im=Image.open(io.BytesIO(self.d.png())).convert('RGB')
                    if sum(min(im.getpixel((x,890)))>185 for x in range(310,2090,10))>40:
                        self.menu_tries+=1;self.d.xy(2260,1000);self.wait(.7);return
                p=self.d.page()
                self.check_page(p)
            if p.quiz():return
            if not p.val('land_total_time'):
                self.blanks+=1
                if self.blanks>5:self.snap(p);raise Halt('播放器未显示时间，已保存现场')
                self.wait(4);return
        self.blanks=0
        t,total=map(seconds,[p.val('land_current_time'),p.val('land_total_time')])
        self.log('视频 '+p.val('land_current_time')+' / '+p.val('land_total_time'))
        self.save(video=p.val('title'),position=t,duration=total)
        if total and t>=total:
            self.s.set('video:'+self.chapter,True);self.video=False;self.d.back();return
        if self.cfg['speed'] and not self.speed and self.menu_tries<2 and p.id('speed'):
            self.menu_tries+=1;self.act(p.id('speed'));return
        self.stalls=self.stalls+1 if t==self.lastclock else 0
        if self.stalls>=3:self.snap(p);raise Halt('播放时间连续未推进，检查网络或弹层')
        if p.val('land_start')=='播放':self.act(p.id('land_start'))
        self.lastclock=t;self.wait(min(self.cfg['interval'],max(3,(total-t)/(2 if self.speed else 1)+1)))
    def discuss(self,p):
        title=p.val('tvTitle');body=p.val('tvContent')
        q=dict(type='讨论',question=(title+'\n'+body).strip(),chapter=self.chapter,options=[])
        tag='discussion:'+key(q)
        if self.s.get(tag)=='done':self.s.set('posted:'+self.chapter,True);self.d.back();return
        if self.s.get(tag):raise Halt('讨论已尝试发布，请先核对本人回复')
        a,src=self.ask(q,p)
        if not self.cfg['discussion']:raise Halt('已生成讨论草稿，未发布')
        now=self.read()
        if not now.id('tvReplyCount') or now.val('toolbar_tv_title')!=self.s.course or now.val('tvTitle')!=title or now.val('etReplyText') not in ('评论主贴','评论'):raise Halt('讨论页变化或已有草稿')
        self.act(now.id('etReplyText'));self.wait(1);self.d.type(a);now=self.read()
        if now.val('toolbar_tv_title')!=self.s.course or now.val('tvTitle')!=title or now.val('btnSubmit')!='完成' or norm(now.val('etReplyText'))!=norm(a):raise Halt('输入核对失败')
        self.s.set(tag,'pending');self.act(now.id('btnSubmit'));self.wait(1.5);now=self.read()
        if not any(n.id=='tvReplyContent' and norm(n.t)==norm(a) for n in now.nodes):raise Halt('未看到本人回复，不重复发布')
        self.s.record(q,a,src,'已发布，未验证',evidence=self.snap(now));self.s.set(tag,'done');self.s.set('posted:'+self.chapter,True);self.d.back()

    def may_retry(self,p):
        status=p.quiz_status()
        confirmed=self.cfg.get('retryable_chapter','')
        return status!='blocked' and (status=='allowed' or bool(confirmed and chapter_number(p.val('tv_chapter_name'))==confirmed))

    def chapter_test(self,p):
        title=p.val('tv_chapter_name')
        tag='exam:'+title
        if not p.chapter_quiz() or p.quiz_status()=='blocked':
            raise Halt('测验不允许重试或已到最后一次，已暂停')
        items=p.quiz()
        if '已批阅' in p.text:
            count=grade(p,self.s,self.snap(p))
            self.log(f'已读取 {count} 道批阅反馈')
            self.s.set(tag,'done')
            wrong=any(values(x['q']) and re.fullmatch(r'得分：0(?:[.]0+)?分',x['score']) for x in items)
            if (wrong and self.cfg['submit_quiz'] and self.cfg['correct'] and self.may_retry(p)
                    and p.get('修改答案') and not self.s.get('revised:'+title)):
                self.s.set('revised:'+title,True)
                self.act(p.get('修改答案'))
                self.s.set(tag,None)
                return
            self.d.back()
            return
        if self.s.get(tag):raise Halt('这份测验已有提交记录，请核对成绩页')
        if not self.may_retry(p):
            raise Halt('页面未明确可重试。请先核实规则，确认后填写本次可重试章节号。')
        if not items or '提交' not in p.text:raise Halt('测验未完全加载')
        plan=[]
        for item in items:
            q=item['q']
            if not item['options'] and self.s.get('revised:'+title) and any(t.startswith('已输入') for t in p.text):
                plan.append((q,None))
                continue
            a,_=self.ask(q,p)
            plan.append((q,a))
        if not self.cfg['submit_quiz']:raise Halt('可重试测验预览已完成，未提交')
        signature=[key(q) for q,_ in plan]
        def reread():
            page=self.read()
            if not page.chapter_quiz() or page.val('tv_chapter_name')!=title or '已批阅' in page.text or not self.may_retry(page):
                raise Halt('测验页面或剩余机会已变化，暂停操作')
            questions=page.quiz()
            if [key(x['q']) for x in questions]!=signature:raise Halt('测验题面变化')
            return page,questions
        for j,(q,a) in enumerate(plan):
            if a is None:continue
            for _ in range(25):
                now,questions=reread()
                x=questions[j]
                if x['options']:
                    diff=set(a)^x['chosen']
                    if not diff:break
                    c=sorted(diff)[0] if kind(q)=='多选题' else a
                    n=x['options'][c]
                    if not n.on or n.b-n.y<35:
                        self.d.scroll(now,any(k>c and z.on for k,z in x['options'].items()));continue
                    self.act(n)
                    _,check=reread()
                    if (c in check[j]['chosen'])!=(c in a):raise Halt('选项状态未确认')
                else:
                    if any(t.startswith('已输入') for t in now.text):raise Halt('检测到已有简答内容，请核对')
                    n=x['last']
                    box=next((v for v in now.all if v.on and n.on and v.y>=n.b and v.b-v.y>160 and v.r-v.x>now.w*.65 and v.n.get('class')=='android.view.View'),None)
                    if not box:self.d.scroll(now);continue
                    self.act(box);self.wait(1);reread();self.d.type(a);check,_=reread()
                    if not any(norm(a)==norm(t) or re.fullmatch(r'已输入\s*'+str(len(a))+r'\s*字',t) for t in check.text):raise Halt('简答输入未确认')
                    break
            else:raise Halt('无法定位测验选项')
        for _ in range(14):
            now,qs=reread()
            if any(x['options'] and x['chosen']!=set(z[1]) for x,z in zip(qs,plan)):raise Halt('交卷前核对失败')
            buttons=[n for n in now.nodes if n.on and n.t=='提交' and n.n.get('class')=='android.widget.Button' and n.n.get('clickable')=='true' and n.n.get('package')==PKG]
            if not buttons:self.d.scroll(now);continue
            if len(buttons)!=1:raise Halt('测验提交按钮不唯一')
            self.s.set('max:'+title,self.cfg.get('max_score',0))
            self.s.set(tag,'pending')
            self.act(buttons[0])
            self.wait(.9)
            dialog=self.d.page()
            if (dialog.app and dialog.text==['确认提交吗？','取消','确定'] and dialog.val('tvMessage')=='确认提交吗？'
                    and dialog.val('btnOk')=='确定' and dialog.val('btnCancel')=='取消' and dialog.id('btnOk').n.get('package')==PKG):
                self.act(dialog.id('btnOk'))
            elif not dialog.chapter_quiz() or '已批阅' not in dialog.text:
                raise Halt('未确认交卷状态，请在手机核对，不重复提交')
            self.wait(1.5);result=self.read()
            if not result.chapter_quiz() or result.val('tv_chapter_name')!=title or '已批阅' not in result.text:
                raise Halt('未读到对应批阅结果，不重复提交')
            return self.chapter_test(result)
        raise Halt('找不到测验提交按钮')

    def step(self,p):
        self.check_page(p)
        if any('本课程已结课' in t for t in p.text):raise Halt('课程已结束，不能提交或完成任务点。请换一门进行中的课程。')
        if '暂无内容' in p.text and p.get('章节') and p.get('更多'):
            if self.stuck==0:self.act(p.get('章节'));return
            if self.stuck>=2:raise Halt('章节暂无内容，请检查网络或更换有任务点的课程。')
            self.wait(1);return
        if p.val('tv_chapter_name'):
            self.chapter=p.val('tv_chapter_name');self.s.set('chapter',self.chapter)
        if p.chapter_quiz():return self.chapter_test(p)
        if '非WiFi' in p.val('tvMessage'):
            if not self.cfg['data']:raise Halt('等待 Wi-Fi 或启用移动流量')
            self.act(p.get('继续'));return
        if p.video_quiz():
            self.popup(p);return
        if p.id('cvPlayer'):self.player(p);return
        if p.id('etReplyText') and p.id('tvReplyCount') and p.val('tvTitle') and p.val('toolbar_tv_title')==self.s.course:self.discuss(p);return
        if p.id('tv_sub_index') or p.progress():self.catalog(p);return
        if self.enter(p):return
        if p.val('tv_chapter_name'):
            tasks=list(p.tasks())
            for n,done in tasks:
                if done:continue
                if n.t=='播放' and self.s.get('video:'+self.chapter):continue
                if n.t=='手机端讨论' and self.s.get('posted:'+self.chapter):continue
                if not n.on:self.d.scroll(p);return
                if n.t=='播放':self.speed=False;self.lastclock=None;self.menu_tries=0
                self.act(n);return
            if tasks:self.d.back();return
        if p.get('课堂笔记'):raise Halt('当前为笔记页，请返回课程')
        self.wait(1)
    def start(self,inspect=False):
        try:
            if not inspect:self.d.restore()
            while True:
                p=self.read()
                if inspect:
                    data={'标题':p.val('toolbar_tv_title') or p.val('title'),'章节':p.val('tv_chapter_name'),'进度':p.progress(),'题数':len(p.quiz()),'待完成':[n.t for n in p.chapters(self.cfg.get('retryable_chapter',''))]}
                    if p.progress() and data['标题']==self.s.course:self.save(completed=p.progress()[0],total=p.progress()[1],proof=self.snap(p))
                    self.log(json.dumps(data,ensure_ascii=False));return data
                stamp=(tuple(p.text),p.val('land_current_time'))
                self.stuck=self.stuck+1 if stamp==self.last else 0;self.last=stamp
                if self.stuck>=5 and not p.id('cvPlayer'):
                    self.snap(p);raise Halt('界面无进展，已保存现场。请检查目录、网络或剩余任务')
                self.step(p)
        finally:
            if not inspect:self.d.restore()
