"""Persistent local window. One Tk interpreter, ordered private pipe and a closed reply vocabulary."""
import json
import os
from pathlib import Path
import queue
import runpy
import secrets
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

view=runpy.run_path(str(Path(__file__).with_name('panel_view.py')))
STAGES=tuple(view['LABELS'])
REASONS={'USER_CANCEL','WINDOW_CLOSED','TIMEOUT','CLOCK_ANOMALY','PROCESS_EXIT','PANEL_ERROR'}
WAIT={
    'D':'正在核对本次数据范围。下一步核对本地隔离实例。',
    'H0a':'正在建立本地隔离实例。下一步核对第 1–9 笔计划。',
    'H0b-1':'正在处理已授权的本地第 1–9 笔。下一步核对估值资料。',
    'H0b-2':'正在处理第 10 笔估值。下一步核对锁定申请。',
    'H1':'正在核对第 11 笔和写入权限。请留在本窗口。',
    'AGENT':'Agent 正在读取资料并准备候选。请等待 H2 核对页。',
    'H2':'本人已作出选择。正在等待验签及结果复核。请保持窗口打开。'
}

def read_frames(stream,inbox,stopped):
    try:
        while True:
            data=stream.readline(262145)
            if not data:
                stopped.set()
                return
            if len(data)>262144 or not data.endswith(b'\n'):
                raise ValueError()
            inbox.put_nowait(json.loads(data))
    except Exception:
        try: inbox.put_nowait(None)
        except queue.Full: stopped.set()
        return

def emit(stage,event):
    if stage not in (*STAGES,'AGENT') or event not in REASONS|{'OPEN','FINAL_PAGE','CONFIRMED','FINAL_CONFIRMED','WAITING'}:
        raise ValueError()
    print(stage+' '+event,flush=True)

def generate():
    return ''.join(secrets.choice(view['D_ALPHABET']) for _ in range(6))

class PanelSession:
    def __init__(self,root,inbox,stopped):
        self.root=root
        self.inbox=inbox
        self.stopped=stopped
        self.stage='D'
        self.index=0
        self.ui=None
        self.ended=False
        self.agent=False
        self.deadline=self.total=None
        self.sent=set()
        self.waiting=False
        self.opened=time.time()
        self.tick=time.monotonic()
        root.withdraw()
        root.report_callback_exception=lambda *_:self.stop('PANEL_ERROR')
        root.after(0,self.pump)

    def clear(self):
        self.waiting=False
        self.root.unbind('<Escape>')
        for child in self.root.winfo_children():
            child.destroy()
        self.ui=None

    def stop(self,why):
        if self.ended:return
        self.ended=True
        try:
            if not self.stopped.is_set():
                emit(self.stage,why if why in REASONS else 'PANEL_ERROR')
        finally:
            self.root.destroy()

    def check_clock(self):
        wall=time.time()
        elapsed=time.monotonic()-self.tick
        if self.stopped.is_set():return 'PROCESS_EXIT'
        if elapsed<0 or abs(wall-self.opened-elapsed)>=2:return 'CLOCK_ANOMALY'
        if self.deadline is not None and max(wall,self.opened+elapsed)>=self.deadline:return 'TIMEOUT'
        return None

    def displayed(self,ui,event):
        if self.ended or self.ui is not ui or self.stage!=ui.stage:
            raise ValueError()
        if (issue:=self.check_clock()):
            self.stop(issue)
            return
        emit(self.stage,event)

    def wait_page(self):
        self.clear()
        self.waiting=True
        root=self.root
        root.title('IFTE0007  |  1337 LOCAL ONLY  |  '+self.stage+'  |  等待处理')
        root.columnconfigure(0,weight=1)
        root.rowconfigure(1,weight=1)
        root.configure(bg='#f3f6f8')
        root.protocol('WM_DELETE_WINDOW',lambda:self.stop('WINDOW_CLOSED'))
        root.bind('<Escape>',lambda _:self.stop('USER_CANCEL'))
        bar=tk.Frame(root,bg='#f3f6f8')
        bar.grid(row=0,column=0,sticky='ew',padx=22,pady=18)
        tk.Label(bar,text=self.stage+'   ·   等待处理',bg=bar['bg'],fg='#142c40',
                 font=('Helvetica',17,'bold')).pack(side='left')
        self.clock=tk.Label(bar,bg=bar['bg'],fg='#142c40',font=('Helvetica',12,'bold'))
        self.clock.pack(side='right')
        sheet=tk.Frame(root,bg='white',highlightthickness=1,highlightbackground='#c1d0d9')
        sheet.grid(row=1,column=0,sticky='nsew',padx=22)
        tk.Label(sheet,text='请保留本窗口，下一步会在这里显示' if self.stage!='H2' else '等待本次复核结束',
            bg='white',fg='#006855',font=('Helvetica',18,'bold')).pack(anchor='w',padx=22,pady=(30,12))
        tk.Label(sheet,text=WAIT[self.stage],justify='left',wraplength=565,bg='white',
            fg='#142c40',font=('Helvetica',15)).pack(anchor='w',padx=22)
        foot=tk.Frame(root,bg='#f3f6f8')
        foot.grid(row=2,column=0,sticky='ew',padx=22,pady=17)
        tk.Label(foot,text='无需输入。中止不会撤销已执行的操作。',bg=foot['bg'],fg='#405869',
            font=('Helvetica',13)).pack(side='left')
        ttk.Button(foot,text='终止本次运行',default='disabled',
            command=lambda:self.stop('USER_CANCEL')).pack(side='right')
        self.update_wait()

    def update_wait(self):
        now=time.time()
        label='Agent 总剩余' if self.agent else '准备总剩余'
        timer=view['remaining']
        self.clock.configure(text=f'本步 {timer(self.deadline-now)}   ·   {label} {timer(self.total-now)}',
                             fg='#944800' if self.deadline-now<=30 else '#142c40')

    def finish(self,ui):
        if self.ended:return
        if self.ui is not ui or self.stage!=ui.stage:raise ValueError()
        if (issue:=self.check_clock()):return self.stop(issue)
        if not ui.accepted:return self.stop(ui.reason)
        if ui.reason!=('FINAL_CONFIRMED' if self.stage=='H2' else 'CONFIRMED'):raise ValueError()
        self.index+=1
        if self.stage!='H2':self.deadline=self.total
        self.wait_page()
        emit(self.stage,ui.reason)

    def receive(self,spec):
        if self.ui is not None or type(spec) is not dict:raise ValueError()
        stage=spec['stage']
        deadline=spec['deadlineMs']/1000
        total=spec['totalMs']/1000
        if not (0<deadline<=total and total<=time.time()+902):raise ValueError()
        if stage=='AGENT':
            if self.index!=5 or not self.waiting or set(spec)!={'stage','deadlineMs','totalMs'}:raise ValueError()
            if self.agent and (total!=self.total or deadline>self.deadline):raise ValueError()
            self.agent=True
            self.stage='AGENT'
            self.deadline,self.total=deadline,total
            if (issue:=self.check_clock()):return self.stop(issue)
            self.wait_page()
            emit(stage,'WAITING')
            return
        if set(spec)!={'stage','display','deadlineMs','totalMs','limit'}:raise ValueError()
        if self.index>=len(STAGES) or stage!=STAGES[self.index] or (stage=='H2')!=self.agent:
            raise ValueError()
        if self.total is not None and total!=self.total:raise ValueError()
        if self.agent and deadline>self.deadline:raise ValueError()
        self.stage=stage
        self.deadline,self.total=deadline,total
        if (issue:=self.check_clock()):return self.stop(issue)
        self.clear()
        code=generate()
        while code in self.sent:code=generate()
        self.sent.add(code)
        self.ui=view['StageWindow'](self.root,stage,spec['display'],code,deadline,total,
            self.stopped,limit=spec['limit'],on_finish=self.finish,on_visible=self.displayed)
        self.root.deiconify()

    def pump(self):
        if self.ended:return
        if (issue:=self.check_clock()):return self.stop(issue)
        try:spec=self.inbox.get_nowait()
        except queue.Empty:pass
        else:self.receive(spec)
        if not self.ended:
            if self.waiting:self.update_wait()
            self.root.after(40,self.pump)

def main():
    inbox=queue.Queue(4)
    stopped=threading.Event()
    threading.Thread(target=read_frames,args=(sys.stdin.buffer,inbox,stopped),daemon=True).start()
    root=tk.Tk()
    session=PanelSession(root,inbox,stopped)
    root.mainloop()
    return 0 if session.ended else 2

if __name__=='__main__':
    if len(sys.argv)!=1 or sys.stdin.isatty():
        raise SystemExit(2)
    try:result=main()
    except Exception:result=2
    os._exit(result)
