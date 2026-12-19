from mobile import *
import tkinter as tk
from tkinter import ttk,messagebox
import webbrowser,urllib.error
def diagnose():
    raw=run([adb(),'devices']).decode()
    ids=re.findall(r'^(\S+)\s+device\b',raw,re.M)
    if not ids:
        if 'unauthorized' in raw:raise ValueError('手机尚未授权。请解锁并点「允许 USB 调试」，再检测。')
        if 'offline' in raw:raise ValueError('手机离线。请重新插线，关闭再开启 USB 调试。')
        raise ValueError('没有检测到手机。请换用可传数据的 USB 线，选择「传输文件」并打开 USB 调试。')
    return ids
def api_test(cfg,key):
    secret=key.strip() or vault.read()
    if not secret:raise ValueError('请先粘贴密钥，或选择跳过云端。')
    if not secret.isascii() or any(c.isspace() for c in secret):raise ValueError('密钥包含空格或非英文字符，请重新复制完整密钥。')
    try:
        text=cloud('Return a JSON object with field ok set to true. No other text.',dict(cfg,_key=secret,harness=False))
        if parse(text).get('ok') is not True:raise ValueError('接口已响应，但样例格式不正确，请检查模型名称。')
    except urllib.error.HTTPError as e:
        raise ValueError({401:'密钥无效或已撤销，请在平台重新创建。',402:'账户余额不足，请检查余额。',403:'账户无权使用该模型。',429:'请求过于频繁，稍后再试。',400:'请求参数有误，请核对模型名称。',404:'找不到模型或接口，请核对模型名称。'}.get(e.code,'接口暂时不可用，请稍后再试。')) from None
    except (OSError,TimeoutError):raise ValueError('无法连接 DeepSeek，请检查网络和代理。') from None
    if key.strip():vault.save(secret)
    return 'API 验证通过。新密钥已用当前 Windows 账户加密保存。' if key.strip() else '已验证现有 API 密钥。'
def setup(frame,tabs,main,vars,job,events,log,config):
    step=tk.IntVar(value=0);msg=tk.StringVar();key=tk.StringVar()
    heading=ttk.Label(frame,font=('Microsoft YaHei UI',15,'bold'));heading.pack(anchor='w')
    box=ttk.Frame(frame);box.pack(fill='both',expand=True,pady=5)
    notice=ttk.Label(frame,textvariable=msg,foreground='#00625e',wraplength=695);notice.pack(anchor='w',pady=4)
    actions=ttk.Frame(frame);actions.pack(fill='x')
    def button(parent,text,fn,go=False):
        b=ttk.Button(parent,text=text,command=fn,style='Go.TButton' if go else 'TButton');b.pack(side='left',padx=(0,7));return b
    def line(label,var,secret=False):
        r=ttk.Frame(box);r.pack(fill='x',pady=4)
        ttk.Label(r,text=label,width=15).pack(side='left')
        e=ttk.Entry(r,textvariable=var,show='●' if secret else '');e.pack(side='left',fill='x',expand=True)
        return e
    def note(t):ttk.Label(box,text=t,wraplength=690,justify='left').pack(anchor='w',pady=4)
    def row():
        r=ttk.Frame(box);r.pack(anchor='w',pady=4);return r
    def task(fn,done):
        start=step.get();msg.set('正在检测，请稍候…')
        def work(c):
            try:
                value=fn(c)
                events.put(lambda:done(value) if start==step.get() else None)
            except Exception as ex:
                err=str(ex)[:210];events.put(lambda:msg.set(err) if start==step.get() else None);log(err)
        job(work)
    def show(i):
        step.set(i);msg.set('')
        for widget in box.winfo_children()+actions.winfo_children():widget.destroy()
        heading.config(text=f'{i+1} / 4    '+['连接安卓手机','确认课程和班级','选择答题方式','检查并开始'][i])
        if i==0:
            note('① 在手机「设置 → 关于手机」连续点击版本号 7 次，再进入「开发者选项」打开 USB 调试。\n② 用数据线连接电脑，解锁手机，在手机弹窗点「允许」。电脑不需要打开投屏。')
            note('如果没有 ADB，下载 Windows 平台工具并解压，把 platform-tools 文件夹放到 EXE 旁边。')
            r=row();button(r,'下载官方平台工具',lambda:webbrowser.open('https://developer.android.com/tools/releases/platform-tools?hl=zh-cn'))
            choice=ttk.Combobox(box,textvariable=vars['serial'],state='readonly');choice.pack(anchor='w',pady=5)
            def detected(ids):
                choice.config(values=ids);vars['serial'].set(ids[0] if len(ids)==1 else '')
                msg.set('设备已连接。点击下一步。' if len(ids)==1 else '检测到多台设备，请从下拉框选择。')
            button(r,'检测手机',lambda:task(lambda c:diagnose(),detected),True)
        elif i==1:
            note('在手机打开学习通 → 我的课程 → 目标课程 → 章节，滚到目录顶部。点击下方按钮自动填写课名。')
            line('课程全名',vars['course']);line('班级标记（可选）',vars['group'])
            note('同名课程请分别填写不同的老师或学期，确保进度分开。以后继续时保持标记一致。')
            def readcourse(c):
                p=Phone(c['serial']).page()
                if not p.app or not p.get('更多') or not p.get('章节') or not p.val('toolbar_tv_title'):raise ValueError('请在手机打开课程的章节目录后重新读取。')
                info='已结课，请换课' if any('已结课' in t for t in p.text) else '暂无章节，请换课或稍后刷新' if '暂无内容' in p.text else '进度 '+('/'.join(map(str,p.progress())) if p.progress() else '未显示，请确认已到目录顶部')
                return p.val('toolbar_tv_title'),info
            def fill(v):vars['course'].set(v[0]);msg.set(v[0]+' · '+v[1])
            button(row(),'读取手机上的课程',lambda:task(readcourse,fill),True)
        elif i==2:
            note('总是先查正确答案库。没有副机可取消第一项。没有 API Key 可关闭云端，未解决的题会暂停。')
            r=row()
            for k,t in [('local_enabled','副机优先'),('cloud','DeepSeek 回退'),('harness','无密钥时用本机 Harness')]:
                ttk.Checkbutton(r,text=t,variable=vars[k]).pack(side='left',padx=4)
            note('在 DeepSeek 开放平台登录 → API keys → 创建密钥，复制到下方。验证会发送一条小样题并可能计费。')
            line('API Key',key,True)
            r=row()
            button(r,'打开密钥管理',lambda:webbrowser.open('https://platform.deepseek.com/api_keys'))
            def test():
                value=key.get()
                def ok(t):key.set('');vars['cloud'].set(True);msg.set(t)
                task(lambda c:api_test(c,value),ok)
            button(r,'验证并加密保存',test,True)
            def forget():
                if messagebox.askyesno('删除本机密钥','只删除当前 Windows 账户保存的副本。要撤销密钥，仍需到开放平台操作。'):
                    vault.save('');key.set('');msg.set('已删除本机副本。环境变量不受影响。')
            button(r,'删除本机密钥',forget)
            def probe(c):
                try:result=parse(local('Return JSON {"ok":true}',c))
                except Exception:raise ValueError('副机不可用。请核对 SSH 别名 campus-pc、Ollama 和模型名，或取消副机优先。') from None
                return '副机模型可用' if result.get('ok') else '模型响应格式不符合预期'
            button(r,'测试副机',lambda:task(probe,msg.set))
            msg.set('已检测到加密密钥' if vault.path().exists() else '未保存密钥。可跳过此步骤。')
        else:
            note('当前课程  '+vars['course'].get()+'  '+vars['group'].get())
            note('答题顺序  题库'+(' → 副机' if vars['local_enabled'].get() else '')+(' → DeepSeek' if vars['cloud'].get() else ''))
            note('首次使用请保留默认预览。进入「课程」后点击「读取当前页」，检查名称和进度，再点「开始 / 续跑」。')
            note('预览仍会播放视频。遇到题目时只给建议并暂停。需要提交或发帖时，在课程页分别勾选。保持手机亮屏和学习通在前台。')
            note('点击「停止」后等状态恢复为就绪再拔线。题库可在「正确答案库」导出。')
        if i:button(actions,'上一步',lambda:show(i-1))
        def forward():
            if i==2 and key.get().strip():return msg.set('密钥尚未保存。请先验证并保存，或清空后跳过。')
            if i<3:show(i+1)
            else:
                try:config()
                except Exception as e:return msg.set(str(e))
                tabs.select(main);log('设置已保存。请读取当前页核对，再启动。')
        button(actions,'下一步' if i<3 else '保存并进入课程',forward,True)
    show(0)
