from engine import *
import argparse,threading,queue,traceback
SESSION={'submit_video','submit_quiz','correct','retryable_chapter','max_score','discussion','data'}
def quiz_settings(c):
    c['retryable_chapter']=c['retryable_chapter'].strip()
    if c['retryable_chapter'] and not re.fullmatch(r'\d+(?:\.\d+)+',c['retryable_chapter']):raise ValueError('请填写一个完整章节号，例如 2.5')
    c['max_score']=float(c['max_score'] or 0)
    if not 0<=c['max_score']<float('inf'):raise ValueError('每题满分未知时填 0')
def selected(c):return Store(c['course'],c.get('group',''))
def settings():
    file=HOME/'settings.json'
    defaults=dict(DEFAULT,group='')
    saved=bank.read(file) if file.exists() else {}
    # Session authorizations are never inherited, including from older releases.
    return {k:v if k in SESSION else saved.get(k,v)
            for k,v in defaults.items()}
def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root=tk.Tk();root.title('知行  ·  学习通助手');root.geometry('860x715');root.minsize(780,665)
    root.configure(bg='#eff4f8');root.option_add('*Font',('Microsoft YaHei UI',10))
    style=ttk.Style();style.theme_use('clam')
    style.configure('.',font=('Microsoft YaHei UI',10),background='#eff4f8',foreground='#213950')
    style.configure('TButton',padding=(10,7),borderwidth=0,background='#dde8ef')
    style.configure('Go.TButton',background='#006d68',foreground='white')
    style.map('Go.TButton',background=[('active','#005752')])
    style.configure('TEntry',padding=6,fieldbackground='white')
    style.configure('TNotebook.Tab',padding=(20,9))
    cfg=settings();vars={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.StringVar(value=str(v))) for k,v in cfg.items()}
    bar=tk.Frame(root,bg='#102f44',height=80);bar.pack(fill='x')
    tk.Label(bar,text='知行',bg='#102f44',fg='#74e1c6',font=('Microsoft YaHei UI',22,'bold')).pack(side='left',padx=(24,14),pady=14)
    tk.Label(bar,text='学习通助手    /    安卓设备',bg='#102f44',fg='white').pack(side='left')
    status=tk.StringVar(value='就绪')
    tk.Label(bar,textvariable=status,bg='#102f44',fg='#99e5d3').pack(side='right',padx=24)
    tabs=ttk.Notebook(root);tabs.pack(fill='both',expand=True,padx=20,pady=(18,6))
    def tab(name):
        f=ttk.Frame(tabs,padding=14);tabs.add(f,text=name);return f
    guide=tab('使用向导');main=tab('课程');models=tab('模型与策略');lib=tab('正确答案库')
    def line(f,label,k,width=40):
        row=ttk.Frame(f);row.pack(fill='x',pady=4)
        ttk.Label(row,text=label,width=15).pack(side='left')
        entry=ttk.Entry(row,textvariable=vars[k],width=width);entry.pack(side='left',fill='x',expand=True)
        return row
    def check(f,label,k):ttk.Checkbutton(f,text=label,variable=vars[k]).pack(side='left',padx=(0,15))
    def btn(f,label,fn,go=False):
        b=ttk.Button(f,text=label,command=fn,style='Go.TButton' if go else 'TButton');b.pack(side='left',padx=(4,3));return b
    def row(f):
        r=ttk.Frame(f);r.pack(fill='x',pady=7);return r
    device=line(main,'设备序列号','serial')
    line(main,'课程全名','course')
    line(main,'班级标记','group')
    ttk.Label(main,text='在手机打开「我的课程」或课程章节目录。只有一台设备时可留空序列号。').pack(anchor='w',pady=5)
    r=row(main);check(r,'优先 2 倍速','speed');check(r,'允许移动流量','data')
    r=row(main);check(r,'提交视频弹题','submit_video');check(r,'发布讨论回复','discussion')
    check(r,'提交可重试测验','submit_quiz');check(r,'允许修正一次错题','correct')
    r=row(main)
    for label,k in [('可重试章节号','retryable_chapter'),('每题满分（未知填 0）','max_score')]:
        ttk.Label(r,text=label).pack(side='left',padx=(0,6))
        ttk.Entry(r,textvariable=vars[k],width=10).pack(side='left',padx=(0,18))
    ttk.Label(main,text='仅在已核实可重试、页面未显示次数时填写章节号（如 2.5）。仅剩一次时暂停。作业和考试请手动处理。',wraplength=715).pack(anchor='w')
    for field in ('course','group','serial'):
        vars[field].trace_add('write',lambda *_:vars['retryable_chapter'].set(''))
    r=row(main)
    ev=threading.Event();events=queue.Queue();active=[False]
    def log(s):events.put(str(s))
    def config():
        c={k:v.get() for k,v in vars.items()}
        c['course']=c['course'].strip()
        if not c['course']:raise ValueError('请填写课程全名')
        c['interval']=max(5,min(60,int(c['interval'])));c['threshold']=float(c['threshold'])
        if not 0<c['threshold']<=1:raise ValueError('阈值应大于 0 且不超过 1')
        quiz_settings(c)
        bank.save(HOME/'settings.json',{k:v for k,v in c.items() if k not in SESSION})
        return c
    def job(fn):
        if active[0]:return log('已有任务在运行')
        try:c=config()
        except Exception as ex:return log(ex)
        active[0]=True;ev.clear();status.set('运行中')
        def worker():
            try:fn(c)
            except Exception as ex:log(str(ex))
            finally:events.put(None)
        threading.Thread(target=worker,daemon=True).start()
    btn(device,'检测设备',lambda:job(lambda c:log('已授权设备  '+(', '.join(devices()) or '无'))))
    btn(r,'读取当前页',lambda:job(lambda c:Engine(c,log,ev).start(True)))
    btn(r,'开始 / 续跑',lambda:job(lambda c:Engine(c,log,ev).start()),True)
    btn(r,'停止',lambda:(ev.set(),log('正在停止，等待当前请求结束并恢复输入法')))
    btn(r,'恢复输入法',lambda:job(lambda c:(Phone(c['serial']).restore(),log('输入法恢复检查完成'))))
    btn(r,'数据目录',lambda:os.startfile(selected(config()).root))
    line(models,'DeepSeek 模型','cloud_model')
    line(models,'最低置信度','threshold');line(models,'巡检间隔（秒）','interval')
    check(row(models),'题库未命中时调用 DeepSeek 官方 API','cloud')
    ttk.Label(models,text='API Key 在使用向导第 3 步配置。选择题使用高强度推理并独立复核。').pack(anchor='w')
    r=row(models)
    btn(r,'保存设置',lambda:job(lambda c:log('已保存。提交、修正、章节号、满分和流量设置仅本次有效。')),True)
    def unlock():
        if active[0]:return log('请先停止运行')
        s=selected(config())
        keys=[k for k,v in s.db.execute('SELECT k,v FROM state') if (k=='popup' and v!='null') or (k.startswith(('exam:','discussion:')) and json.loads(v)=='pending')]
        if not keys:return log('没有待核对的提交')
        if messagebox.askyesno('核对提交',f'本课程有 {len(keys)} 条提交结果不明确。请先在手机上逐项检查。确认均未成功，并允许下次重新尝试？'):
            for k in keys:s.set(k,None)
            log('已解除待核对标记。操作记录仍保留。')
    btn(r,'核对未确认提交',unlock)
    btn(r,'导入课程资料',lambda:load_notes())
    def load_notes():
        path=filedialog.askopenfilename(filetypes=[('UTF-8 文本','*.txt')])
        if path:
            s=selected(config());notes=s.root/'课程资料.txt'
            if notes.exists() and not messagebox.askyesno('替换资料','替换当前课程资料？'):return
            notes.write_text(Path(path).read_text(encoding='utf-8-sig'),encoding='utf8')
            log('已导入资料，未命中时会将相关段落随题面发给所选模型。')
    query=tk.StringVar();f=row(lib);ttk.Entry(f,textvariable=query).pack(side='left',expand=True,fill='x')
    results=tk.Text(lib,height=7,wrap='word',relief='flat',padx=12,pady=8);results.pack(fill='both',expand=True)
    def search():
        s=selected(config());a=s.rows();results.delete('1.0','end')
        results.insert('end',f'{s.course}  ·  共 {len(a)} 道已确认题目\n')
        for q in bank.search(a,query.get(),12) if query.get().strip() else a[:12]:
            results.insert('end',q['question']+'\n'+q['answer']+'\n\n')
    btn(f,'检索',search)
    def export(ext):
        path=filedialog.asksaveasfilename(defaultextension=ext,initialfile='正确答案题库'+ext,filetypes=[(ext, '*'+ext)])
        if path:job(lambda c:(selected(c).export(path),log('已导出 '+path)))
    def load():
        path=filedialog.askopenfilename(filetypes=[('JSON','*.json')])
        if path:job(lambda c:(selected(c).import_file(path),log('已导入正确答案')))
    r=row(lib);btn(r,'导入 JSON',load)
    for ext in ('.docx','.md','.json'):btn(r,'导出 '+ext,lambda ext=ext:export(ext))
    btn(r,'查看进度',lambda:job(lambda c:log(json.dumps(selected(c).get('progress',{}),ensure_ascii=False))))
    from wizard import setup
    setup(guide,tabs,main,vars,job,events,log,config)
    out=tk.Text(root,height=6,wrap='word',bg='#142f40',foreground='#d8edf3',relief='flat',padx=14,pady=12,font=('Microsoft YaHei UI',10))
    out.pack(fill='x',padx=20,pady=(6,18))
    def refresh():
        while not events.empty():
            v=events.get()
            if callable(v):v();continue
            if v is None:active[0]=False;status.set('就绪');continue
            out.insert('end',time.strftime('%H:%M:%S  ')+v+'\n');out.see('end')
        root.after(200,refresh)
    def close():
        if active[0]:ev.set();status.set('正在收尾');root.after(400,close)
        else:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);refresh();log('先查课程题库，未命中时仅使用 DeepSeek 官方 API。');root.mainloop()
def main():
    if len(sys.argv)==1:return gui()
    parser=argparse.ArgumentParser(allow_abbrev=False);parser.add_argument('action',choices=['inspect','run','probe','export','restore','devices','replay'])
    parser.add_argument('--course');parser.add_argument('--serial');parser.add_argument('--out',required=True);parser.add_argument('--input');parser.add_argument('--submit-video',action='store_true');parser.add_argument('--discussion',action='store_true');parser.add_argument('--data',action='store_true')
    parser.add_argument('--retryable-chapter');parser.add_argument('--submit-quiz',action='store_true')
    parser.add_argument('--correct',action='store_true');parser.add_argument('--max-score',type=float)
    a=parser.parse_args();cfg=settings()
    cfg.update({k:v for k,v in vars(a).items() if k in cfg and v is not None})
    dest=Path(a.out);dest.parent.mkdir(parents=True,exist_ok=True)
    def log(s):
        with dest.open('a',encoding='utf8') as f:f.write(str(s)+'\n')
    try:
        quiz_settings(cfg)
        if a.action=='devices':log(devices())
        elif a.action=='restore':Phone(cfg['serial']).restore();log('恢复完成')
        elif a.action=='export':selected(cfg).export(dest)
        elif a.action=='replay':
            p=Page(Path(a.input).read_bytes());s=selected(cfg)
            allowed=p.video_quiz() or (p.chapter_quiz() and not p.restricted())
            log(json.dumps({'progress':p.progress(),'questions':[{'q':x['q'],'answer':s.find(x['q'])} for x in p.quiz() if allowed]},ensure_ascii=False))
        elif a.action=='probe':
            s=selected(cfg);log(solve(s,bank.read(a.input),cfg,log))
        else:Engine(cfg,log).start(a.action=='inspect')
    except Halt as ex:
        log(ex)
        if '全部任务点已完成' not in str(ex):return 2
    except Exception as ex:log(str(ex));return 1
    return 0
if __name__=='__main__':sys.exit(main())
