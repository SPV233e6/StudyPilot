import tkinter as tk
import app
real=tk.Tk
class Hidden(real):
    def __init__(self):
        super().__init__()
        self.withdraw()
    def mainloop(self):
        self.update_idletasks()
        def descendants(w):
            for c in w.winfo_children():
                yield c
                yield from descendants(c)
        buttons=[w for w in descendants(self) if w.winfo_class()=='TButton']
        print(len(buttons),'buttons')
        assert any(b.cget('text')=='开始 / 续跑' for b in buttons)
        assert not any('作业' in b.cget('text') for b in buttons)
        toggles=[w.cget('text') for w in descendants(self) if w.winfo_class()=='TCheckbutton']
        assert '提交视频弹题' in toggles
        assert not any('测验' in t or '修正' in t for t in toggles)
        for expected in ['读取手机上的课程','验证并加密保存','保存并进入课程']:
            next(w for w in descendants(self) if w.winfo_class()=='TButton' and w.cget('text')=='下一步').invoke()
            self.update_idletasks()
            assert any(w.winfo_class()=='TButton' and w.cget('text')==expected for w in descendants(self))
        print('PASS: hidden window initialization')
        self.destroy()
tk.Tk=Hidden
app.gui()
