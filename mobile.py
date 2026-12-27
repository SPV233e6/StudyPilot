from core import *
from xml.etree import ElementTree as ET
import shutil,uuid,io
from PIL import Image,ImageChops
PKG='com.chaoxing.mobile'
IME='com.android.adbkeyboard/.AdbIME'
FORMAL=re.compile(r'作业|考试|试卷|考核|考卷|答题卡|限时答题|交卷|exam\b|homework|assignment',re.I)
PRACTICE=re.compile(r'测验|测试|测评|随堂练习|章节练习|课后练习|quiz',re.I)
LIMIT=re.compile(r'限时作答|开始计时|倒计时|最后[一1]次|不得重|(?:不允许|不能|不支持|不可|无法|禁止).{0,6}(?:重|再|修改)|(?:提交|作答)后.{0,6}(?:不可|不能|不允许)|(?:仅|只|限|最多|剩余|还有|剩|可|共|允许|机会|次数).{0,8}(?<![\d十])[零一01]次|(?<![\d十])[01一零]次(?:机会|作答|提交|答题)|(?:作答|答题|提交|重试|剩余|尝试)次数[:为]?[01一零](?![\d十])|(?:次数|机会)[:为]?\d+/1(?!\d)')
def compact(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t))
def chapter_number(t):
    m=re.match(r'^\s*(\d+(?:\.\d+)+)(?![\d.])',t)
    return m[1] if m else ''
def retry_status(texts):
    """Only instructions and status labels count. A total allowance isn't a remaining count."""
    allowed=False
    for text in texts:
        t=compact(text)
        if LIMIT.search(t):return 'blocked'
        if re.search(r'次数不限|不限次数|无限次|不限次|可(?:以)?(?:多次|重复|重新)(?:提交|作答|答题|练习)|可重做|允许重试|允许重做|可重试',t):allowed=True
        for m in re.finditer(r'(?:剩余|还可|还有|剩)(?:可)?(?:答题|提交|作答|重试|尝试)?(?:次数)?[:为]?(\d+|[零一二两三四五六七八九十])(?:次|$)',t):
            if m[1] in ('0','1','一','零'):return 'blocked'
            allowed=True
    return 'allowed' if allowed else 'unknown'
def assessment_name(name):
    return bool(FORMAL.search(compact(name)) or PRACTICE.search(compact(name)))
def skip_row(name,confirmed=''):
    t=compact(name)
    if FORMAL.search(t) or LIMIT.search(t):return True
    return bool(PRACTICE.search(t) and retry_status([t])!='allowed' and not (confirmed and chapter_number(name)==confirmed))
def adb():
    for p in (os.getenv('ADB'),shutil.which('adb'),Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe',Path(sys.executable).parent/'platform-tools/adb.exe',ASSET/'adb.exe'):
        if p and Path(p).is_file():return p
    raise RuntimeError('请安装 Android platform-tools 或设置 ADB 路径')
def devices():
    return re.findall(r'^(\S+)\s+device\b',run([adb(),'devices']).decode(),re.M)
class Node:
    def __init__(self,n):
        self.n=n
        self.t=(n.get('text') or n.get('content-desc') or '').strip()
        self.id=n.get('resource-id','').split('/')[-1]
        self.x,self.y,self.r,self.b=map(int,re.findall(r'-?\d+',n.get('bounds','[0,0][0,0]')))
        self.on=self.r>self.x>=0 and self.b>self.y>=0
        self.chosen=any(n.get(k)=='true' for k in ['selected','checked'])
    def __bool__(self):return True
class Page:
    def __init__(self,xml):
        self.xml=xml
        self.all=[Node(n) for n in ET.fromstring(xml).iter('node')]
        self.nodes=[n for n in self.all if n.t]
        self.text=[n.t for n in self.nodes]
        self.w=max((n.r for n in self.all),default=0);self.h=max((n.b for n in self.all),default=0)
        self.app=any(n.n.get('package')==PKG for n in self.all)
    def id(self,s):return next((n for n in self.all if n.id==s),None)
    def val(self,s):
        n=self.id(s);return n.t if n else ''
    def get(self,s):return next((n for n in self.nodes if n.t==s and n.on),None)
    def progress(self):
        m=re.search(r'已完成任务点数\s*(\d+)\s*总任务点数\s*(\d+)',' '.join(self.text))
        if m:return [int(x) for x in m.groups()]
        if self.val('tv_job_total_count'):return [int(re.search(r'\d+',self.val(k))[0]) for k in ('tv_job_unfinish_count','tv_job_total_count')]
    def chapters(self,confirmed=''):
        return [n for n in self.pending_rows() if not skip_row(n.t,confirmed)]
    def pending_rows(self):
        return [n for n in self.nodes if re.match(r'^\d+(?:\.\d+)+',n.t) and '章节任务点' in n.t and n.on and n.b-n.y>55]
    def chapter_quiz(self):
        name=self.val('tv_chapter_name')
        if not self.app or not name or self.val('toolbar_tv_title')!='章节' or '章节测验' not in self.text:return False
        if self.id('cvPlayer') or FORMAL.search(compact(name)):return False
        if any(t in ('开始答题','继续答题','考试须知','作业详情','作业报告','提交试卷','开始考试') or t.startswith('答题卡') for t in self.text):return False
        return bool(self.quiz() and ('由此作答' in self.text or '已批阅' in self.text))
    def quiz_status(self):
        # Don't infer permission from the question stem or an answer option.
        header=[]
        for t in self.text:
            if re.fullmatch(r'\d+\.',t):break
            header.append(t)
        if self.restricted():return 'blocked'
        return retry_status(header)
    def restricted(self):
        if self.id('tv_sub_index') or self.progress():return False
        titles=(self.val('toolbar_tv_title'),self.val('tv_chapter_name'),self.val('title'))
        if any(FORMAL.search(compact(t)) for t in titles):return True
        if any(LIMIT.search(compact(t)) for t in self.text):return True
        if self.chapter_quiz():return False
        if PRACTICE.search(compact(self.val('tv_chapter_name'))) and self.get('播放'):return True
        if any(PRACTICE.search(compact(t)) for t in titles) and not self.id('tv_chapter_name') and not self.id('cvPlayer'):return True
        if any(re.fullmatch(r'(?:开始答题|继续答题|开始考试|答题卡.*|章节测验|章节测试|由此作答|确认提交[吗？?]*|.*交卷[吗？?]*|提交试卷|作业报告|作业详情|修改答案|考试须知|共\d+题第\d+题)',re.sub(r'\s+','',t)) for t in self.text):return True
        if not self.id('cvPlayer') and any(t in ('提交','交卷','作业','考试','测验') for t in self.text):return True
        return False
    def video_quiz(self):
        if self.restricted() or not self.app:return False
        player=self.id('cvPlayer')
        if not player or not player.on or not self.id('land_start'):return False
        controls=[n for n in self.all if n.on and n.id in ('videoquiz-submit','videoquiz-continue')]
        return (len(controls)==1 and all(n.n.get('package')==PKG for n in (player,self.id('land_start'),controls[0]))
                and controls[0].n.get('enabled')=='true' and len(self.quiz())==1)
    def tasks(self):
        done=False
        for n in self.nodes:
            if n.t in ('任务点','任务点已完成'):done=n.t.endswith('已完成')
            if n.t in ('播放','手机端讨论'):yield n,done
    def quiz(self):
        a=self.nodes
        heads=[i for i,n in enumerate(a) if re.fullmatch(r'\[(单选题|多选题|判断题|简答题|填空题)\]',n.t)]
        out=[]
        for j,i in enumerate(heads):
            block=a[i+1:heads[j+1]-1 if j+1<len(heads) else len(a)]
            if not block:continue
            opts={};chosen=set();stem=[];answer=score=official='';reading=True
            for k,n in enumerate(block):
                t=n.t
                if re.match('我的答案[:：]',t):answer=t[5:];reading=False;continue
                if re.match('正确答案[:：]',t):official=t[5:];continue
                if t.startswith('得分：'):score=t;continue
                if t in ('提交','保存','继续学习','知识点回看','下一节','上一节','返回按钮') or t.startswith(('已输入','恭喜','真遗憾')):break
                if m:=re.match(r'选项([A-Z]);.*;已选择',t):
                    chosen.add(m[1]);reading=False;continue
                if m:=re.fullmatch(r'([A-Z])(?:[、.．](.*))?',t,re.S):
                    c=m[1];value=m[2] or (block[k+1].t if k+1<len(block) else '')
                    if c==chr(65+len(opts)) and value:
                        opts[c]=(value,n);reading=False
                        if n.chosen:chosen.add(c)
                        continue
                if reading:stem.append(t)
            q=dict(type=a[i].t.strip('[]'),question='\n'.join(stem),options=[c+'.'+v[0] for c,v in opts.items()],chapter=self.val('tv_chapter_name') or self.val('title'),time=self.val('land_current_time'))
            out.append(dict(q=q,options={c:v[1] for c,v in opts.items()},chosen=chosen,answer=answer,score=score,official=official,head=a[i],last=block[0]))
        return out
class Phone:
    def __init__(self,serial=''):
        ids=devices()
        if not serial and len(ids)==1:serial=ids[0]
        if serial not in ids:raise RuntimeError('请连接并授权手机，多台设备时指定序列号')
        self.serial=serial;self.base=[adb(),'-s',serial]
        self.restorefile=HOME/('ime-'+hashlib.sha256(serial.encode()).hexdigest()[:12]+'.json')
    def sh(self,*args):return run(self.base+['shell',*args]).decode('utf8','replace').strip()
    def page(self):
        name='/sdcard/studypilot-'+uuid.uuid4().hex+'.xml'
        try:
            self.sh('uiautomator','dump',name)
            return Page(run(self.base+['exec-out','cat',name]))
        finally:self.sh('rm','-f',name)
    def png(self):
        b=run(self.base+['exec-out','screencap','-p'])
        if not b.startswith(b'\x89PNG'):raise RuntimeError('截图失败')
        return b
    def guard(self):
        if not re.search(r'mCurrentFocus=.*com\.chaoxing\.mobile/',self.sh('dumpsys','window','windows')+'\n'): 
            if not re.search(r'mCurrentFocus=.*com\.chaoxing\.mobile/',self.sh('dumpsys','window')):raise RuntimeError('学习通不在前台，已暂停')
    def tap(self,n):
        if not n or not n.on:raise RuntimeError('找不到可点击控件')
        self.xy((n.x+n.r)//2,(n.y+n.b)//2)
    def xy(self,x,y):
        self.guard();self.sh('input','tap',int(x),int(y))
    def scroll(self,p,reverse=False):
        self.guard();x=p.w//2;y=int(p.h*.77);z=int(p.h*.39)
        self.sh('input','swipe',x,z if reverse else y,x,y if reverse else z,450)
    def back(self):
        self.guard();self.sh('input','keyevent',4)
    def ime(self):return self.sh('settings','get','secure','default_input_method')
    def type(self,text):
        self.guard()
        if not self.restorefile.exists():
            original=self.ime()
            if '/' not in original:raise RuntimeError('无法确认原输入法')
            installed=bool(self.sh('pm','path','com.android.adbkeyboard'))
            bank.save(self.restorefile,dict(original=original,temporary=not installed,enabled=IME in self.sh('ime','list','-s')))
            if not installed:run(self.base+['install',ASSET/'ADBKeyboard.apk'],timeout=90)
        self.sh('ime','enable',IME);self.sh('ime','set',IME)
        if self.ime()!=IME:raise RuntimeError('无法切换中文输入法')
        self.guard();self.sh('am','broadcast','-a','ADB_INPUT_B64','--es','msg',base64.b64encode(text.encode()).decode())
    def restore(self):
        if self.restorefile.exists():
            d=bank.read(self.restorefile)
            self.sh('ime','set',d['original'])
            if self.ime()!=d['original']:raise RuntimeError('请重新连接手机恢复输入法')
            if d['temporary'] and self.sh('pm','path','com.android.adbkeyboard'):
                run(self.base+['uninstall','com.android.adbkeyboard'])
                if self.sh('pm','path','com.android.adbkeyboard'):raise RuntimeError('临时键盘卸载失败')
            elif not d['enabled'] and not d['temporary']:self.sh('ime','disable',IME)
            self.restorefile.unlink()
