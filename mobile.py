from core import *
from xml.etree import ElementTree as ET
import shutil,uuid,io
from PIL import Image,ImageChops
PKG='com.chaoxing.mobile'
IME='com.android.adbkeyboard/.AdbIME'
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
    def chapters(self):
        return [n for n in self.nodes if re.match(r'^\d+(?:\.\d+)+',n.t) and '章节任务点' in n.t and n.on and n.b-n.y>55]
    def tasks(self):
        done=False
        for n in self.nodes:
            if n.t in ('任务点','任务点已完成'):done=n.t.endswith('已完成')
            if n.t in ('播放','手机端讨论','章节测验'):yield n,done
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
