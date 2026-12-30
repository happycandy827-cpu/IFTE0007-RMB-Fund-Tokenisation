"""Native private decision window. No wallet, web view, network, command parser or secret key."""
import json
import time
import tkinter as tk
from tkinter import ttk

LABELS = {
    'D': ('实验数据接收范围', '仅确认本次数据范围'),
    'H0a': ('新建本机隔离实例', '仅创建一次性身份与本机实例'),
    'H0b-1': ('本地虚拟交易 1–9', '仅授权本机第 1–9 笔'),
    'H0b-2': ('本地估值交易 10', '仅授权本机第 10 笔'),
    'H1': ('锁定 1,000 份并接入本会话', '仅授权本机第 11 笔及接入'),
    'H2': ('一次链下拒绝 · 不解锁 · 不支付', '查看最终拒绝消息'),
}

import math

D_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'

def d_format(display):
    """Render every field. Unknown fields remain visible, even if the schema grows."""
    def value(x):
        if type(x) is str and not any(ord(c)<32 for c in x):
            return x
        return json.dumps(x, ensure_ascii=False, separators=(', ', ': '))
    if type(display) is not dict or type(display.get('scope')) is not dict:
        return [('本次接收范围', value(display))]
    scope=display['scope']
    parts=[]
    if 'notice' in display:
        parts.append(('请先核对',value(display['notice'])))
    labels={'recipient':'接收方','transport':'传输途径',
            'progress':'阶段通知（含 D 打开时）· 仅阶段、固定状态、UTC 时间','content':'接收内容','excluded':'排除内容',
            'limits':'可见性限制','lifetime':'有效范围','kind':'通道类型','protocol':'通道字段'}
    for key,label in labels.items():
        if key in scope:
            parts.append((label+'  /  '+key,value(scope[key])))
    if 'inventory' in scope:
        inventory=scope['inventory']
        if isinstance(inventory,list):
            parts.extend((f'工具清单  {i:02d} / {len(inventory):02d}',value(row))
                         for i,row in enumerate(inventory,1))
            if not inventory:
                parts.append(('工具清单','[]'))
        else:
            parts.append(('工具清单',value(inventory)))
    for key,v in scope.items():
        if key not in labels and key!='inventory':
            parts.append((key,value(v)))
    for key,v in display.items():
        if key not in ('notice','scope'):
            parts.append((key,value(v)))
    return parts

def lines(display,stage,final=False):
    if stage=='D':
        return d_format(display)
    def value(x):
        if isinstance(x,str):
            return x
        return json.dumps(x,ensure_ascii=False,separators=(', ',': '))
    parts=[]
    if stage=='H2':
        obj=display['signedObject']
        if (obj['primaryType']!='ReviewDecision' or obj['domain']['name']!='HKRMBHumanReview'
            or display['fields']['Action']!='REJECT_REDEMPTION_V2'
            or set(obj['message'])!={'intentDigest','requestId','nonce','action','expiry'}):
            raise ValueError('REVIEW_FORMAT')
        parts.append(('仅链下拒绝  /  REJECT_REDEMPTION_V2',
                      '签后申请仍为 Pending，份额继续锁定。不支付、不销毁、不解锁，不签发 Gate。费用为 0。'))
        f=display['fields']
        units,frac=divmod(int(f['Share base units']),1000000)
        yuan,fen=divmod(int(f['Quote in fen']),100)
        quantity=f'{units:,}.'+f'{frac:06d}'
        parts.append(('核对赎回数量和金额',f"{quantity.rstrip('0').rstrip('.')} 份   ·   人民币 {yuan:,}.{fen:02d} 元（仅报价）"))
        if final:
            parts.extend([('请求与收款人',f"#{f['Request']}   ·   {f['Recipient']}"),
                ('份额最小单位 / 报价（分） / 估值版本',f"{f['Share base units']}  /  {f['Quote in fen']}  /  {f['Valuation version']}"),
                ('审批人',value(f['Human approver'])),('独占截止时间 UTC',value(f['Exclusive expiry UTC'])),
                ('消息摘要',value(f['Review digest'])),('完整拒绝消息  /  ReviewDecision',json.dumps(obj,ensure_ascii=False,indent=2))])
            return parts
    for k,v in display.items():
        if k=='rows' and isinstance(v,list) and v:
            for row in v:
                parts.append((f"交易 {row['step']:02d}  /  {row.get('role','')}",value(row)))
        elif k=='receipts' and isinstance(v,list) and v:
            for row in v: parts.append((f"回执 {row['step']:02d}",value(row)))
        elif k in ('fields','instance','docs','opening','artifacts') and isinstance(v,dict) and v:
            parts.extend([(k+'  /  '+name,value(item)) for name,item in v.items()])
        elif k=='signedObject':
            parts.append(('待签对象  /  ReviewDecision',json.dumps(v,ensure_ascii=False,indent=2)))
        else:
            parts.append((k,value(v)))
    return parts

def remaining(seconds):
    seconds=max(0,math.ceil(seconds))
    return f'{seconds//60:02d}:{seconds%60:02d}'

class StageWindow:
    def __init__(self, root, stage, display, code, deadline, total, stopped, *, demo=False, limit="STAGE_TIMEOUT", on_finish=None, on_visible=None):
        if len(code)!=6 or any(c not in D_ALPHABET for c in code) or not math.isfinite(deadline):
            raise ValueError('FORMAT')
        if not math.isfinite(total) or deadline>total or stage not in LABELS:
            raise ValueError('LIMIT')
        self.stage=stage
        self.display=display
        self.total=total
        self.limit=limit
        self.final=False
        self.reflow=False
        self.root=root
        self.stopped=stopped
        self.code=code
        self.deadline=deadline
        self.opened=time.time()
        self.tick=time.monotonic()
        self.accepted=False
        self.closed=False
        self.reason='unfinished'
        self.pending=None
        self.alarm=None
        self.shown=False
        self.demo=demo
        self.on_finish=on_finish
        self.on_visible=on_visible
        self.painted=on_visible is None
        self.read_complete=False
        self.visible_task=None
        root.title(('练习  |  无授权效力  |  ' if demo else 'IFTE0007  |  1337 LOCAL ONLY  |  ')+stage+'  |  '+LABELS[stage][0])
        w,h=root.winfo_screenwidth(),root.winfo_screenheight()
        width,height=min(906,w-40),min(714,h-90)
        if not root.winfo_ismapped():
            root.geometry(f'{width}x{height}')
        root.minsize(min(704,width),min(512,height))
        self.ink='#142c40'
        self.muted='#405869'
        self.green='#006855'
        self.amber='#944800'
        paper='#f3f6f8'
        root.configure(bg=paper)
        root.columnconfigure(0,weight=1)
        root.rowconfigure(1,weight=1)
        def label(parent,text,size,color,*,bold=False,**kw):
            return tk.Label(parent,text=text,bg=parent['bg'],fg=color,anchor='w',
                            font=('Helvetica',size,'bold' if bold else 'normal'),**kw)
        header=tk.Frame(root,bg=paper)
        header.grid(row=0,column=0,sticky='ew',padx=20,pady=(14,8))
        header.columnconfigure(0,weight=1)
        step=list(LABELS).index(stage)+1
        self.title=label(header,f'{step}/6   {stage}   {LABELS[stage][0]}',17,self.ink,bold=True)
        self.title.grid(row=0,column=0,sticky='w')
        self.clock=label(header,'',12,self.ink,bold=True)
        self.clock.grid(row=0,column=1,sticky='e')
        info=('练习 · 固定合成资料，无账户、交易、签名或授权。' if demo else '仅限本人操作。Sepolia HOLD。')
        info+=(' 仅查看后再决定，关闭或取消没有拒绝效力。' if stage=='H2' else
               (' 本步只练习当前操作。' if demo else ' 单击仅放行本阶段，取消即终止。'))
        info+=' '+{'PREP_TIMEOUT':'受准备总时限约束。','AGENT_TIMEOUT':'受 Agent 时限约束。',
             'REVIEW_EXPIRED':'受拒绝消息有效期约束。','VALUATION_LIMIT':'受估值时限约束。',
             'ANCHOR_LIMIT':'受锚点时限约束。'}.get(limit,'')
        self.notice=label(header,info,13,self.green if demo else self.muted,justify='left',wraplength=630)
        self.notice.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(4,0))
        sheet=tk.Frame(root,bg='white',highlightthickness=1,highlightbackground='#c1d0d9')
        sheet.grid(row=1,column=0,padx=20,sticky='nsew')
        sheet.columnconfigure(0,weight=1)
        sheet.rowconfigure(0,weight=1)
        self.box=b=tk.Text(sheet,wrap='char',padx=15,pady=10,relief='flat',height=5,width=20,
                           bg='white',fg=self.ink,font=('Menlo',12),spacing2=2,takefocus=1,
                           highlightthickness=1,highlightbackground='white',highlightcolor='#2473ab')
        self.scroll=ttk.Scrollbar(sheet,orient='vertical',command=b.yview)
        b.grid(row=0,column=0,sticky='nsew')
        self.scroll.grid(row=0,column=1,sticky='ns')
        b.tag_configure('heading',font=('Helvetica',13,'bold'),foreground=self.green,spacing1=8,spacing3=3)
        for title,body in lines(display,stage):
            b.insert('end',title+'\n','heading')
            b.insert('end',body+'\n')
        b.insert('end','清单结束  ·  请核对下方六位字符','heading')
        b.configure(state='disabled',yscrollcommand=self.on_scroll)
        self.panel=tk.Frame(root,bg=paper)
        self.panel.grid(row=2,column=0,padx=20,pady=(8,14),sticky='ew')
        self.panel.columnconfigure(0,weight=1)
        self.position=label(self.panel,'正在显示清单',13,self.muted,bold=True)
        self.position.grid(row=0,column=0,sticky='w')
        self.form=form=tk.Frame(self.panel,bg=paper)
        form.grid(row=1,column=0,sticky='ew',pady=(6,4))
        label(form,'核对码',14,self.ink).pack(side='left')
        self.challenge=label(form,code,17,self.ink,bold=True,padx=10)
        self.challenge.configure(font=('Menlo',18,'bold'))
        self.challenge.pack(side='left',padx=(0,8))
        self.typed=tk.StringVar(root,value='')
        self.entry=ttk.Entry(form,width=10,font=('Menlo',16),textvariable=self.typed)
        self.entry.pack(side='left')
        label(form,'只输入左侧六位，大小写均可，不加前缀或空格',12,self.muted,
              wraplength=310,justify='left').pack(side='left',padx=10)
        self.feedback=label(self.panel,'',13,self.muted)
        self.feedback.grid(row=2,column=0,sticky='w',pady=(0,5))
        self.actions=actions=tk.Frame(self.panel,bg=paper)
        actions.grid(row=3,column=0,sticky='ew')
        action=('练习 · 查看最终拒绝消息' if stage=='H2' else '练习 · 进入 '+list(LABELS)[step]) if demo else LABELS[stage][1]
        self.button=ttk.Button(actions,text=action,
                               command=self.confirm,state='disabled',default='disabled')
        self.button.pack(side='right')
        self.cancel=ttk.Button(actions,text='停止练习' if demo else '取消并终止',
                               command=lambda:self.finish('USER_CANCEL'))
        self.cancel.pack(side='right',padx=(0,10))
        self.privacy=label(actions,'核对码仅在本机使用，请勿发送。',12,self.muted)
        self.privacy.pack(side='left')
        self.trace=self.typed.trace_add('write',self.changed)
        self.entry.bind('<FocusIn>',self.schedule)
        self.entry.bind('<FocusOut>',self.schedule)
        self.focus_hook=root.bind('<FocusIn>',self.on_activation,add='+')
        b.bind('<Configure>',self.schedule)
        b.bind('<Map>',self.schedule)
        b.bind('<Tab>',lambda ev:self.focus_entry())
        for key,n in [('<Next>',1),('<Prior>',-1)]:
            self.entry.bind(key,lambda ev,n=n:self.page(n))
        root.protocol('WM_DELETE_WINDOW',lambda:self.finish('WINDOW_CLOSED'))
        root.bind('<Escape>',lambda ev:self.finish('USER_CANCEL'))
        root.after_idle(self.reveal)
        self.refresh()

    def fault(self):
        wall=time.time()
        elapsed=time.monotonic()-self.tick
        if elapsed<0 or abs(wall-self.opened-elapsed)>=2:
            return 'CLOCK_ANOMALY'
        if wall>=self.deadline or elapsed>=self.deadline-self.opened:
            return 'TIMEOUT'
        if self.stopped.is_set():
            return 'PROCESS_EXIT'
        return None

    def valid(self):
        return self.fault() is None

    def reveal(self):
        if self.closed:
            return
        if not self.demo:
            self.root.deiconify()
            self.root.lift()
        self.entry.focus_set()
        self.shown=True
        self.schedule()
        self.announce('OPEN')

    def announce(self,event):
        self.visible_task=None
        if self.closed or not self.on_visible:
            return
        if not self.valid():
            self.refresh()
            return
        if (not self.root.winfo_ismapped() or not self.box.winfo_viewable()
            or self.box.winfo_height()<30 or self.reflow):
            self.visible_task=self.root.after(30,lambda:self.announce(event))
            return
        self.on_visible(self,event)
        self.painted=True
        self.changed()

    def on_activation(self,event):
        # One focus request only within our own window. Leave user-selected widgets alone.
        if self.closed or not self.focus_hook:
            return
        self.root.unbind('<FocusIn>',self.focus_hook)
        self.focus_hook=None
        if event.widget is self.root:
            self.root.after_idle(self.on_first_focus)

    def on_first_focus(self):
        if not self.closed and self.root.focus_get() is self.root:
            self.entry.focus_set()

    def focus_entry(self):
        self.entry.focus_set()
        return 'break'

    def page(self,n):
        self.box.yview_scroll(n,'pages')
        return 'break'

    def on_scroll(self,first,last):
        self.scroll.set(first,last)
        self.schedule()

    def schedule(self,*_):
        if not self.closed and self.pending is None:
            self.pending=self.root.after_idle(self.redraw)

    def redraw(self):
        self.pending=None
        if not self.closed:
            self.changed()

    def at_end(self):
        b=self.box
        return (not self.reflow and self.shown and b.winfo_ismapped() and b.winfo_height()>30 and
                b.yview()[1]>=1.0 and b.dlineinfo('end-1c') is not None)

    def matches(self):
        text=self.typed.get()
        return len(text)==6 and text.isascii() and text.upper()==self.code

    def changed(self,*_):
        if self.closed:
            return
        end=self.at_end()
        text=self.typed.get()
        good=self.matches()
        ready=self.painted and end and (self.read_complete if self.final else good) and self.valid()
        self.button.state(['!disabled'] if ready else ['disabled'])
        self.position.configure(text='已显示清单末行' if end else '请向下滚动至清单末行',
                                fg=self.green if end else self.muted)
        if self.final:
            self.feedback.configure(text=('练习 · 最终按钮只结束练习，不签署任何内容。' if self.demo else
                '只签一次链下拒绝。取消或关闭不会作出决定。'),fg=self.amber)
            return
        if not text:
            tip=('输入框已选中，请输入左侧六位核对码。' if self.entry.focus_get() is self.entry
                 else '请先点击核对码旁的空白输入框，再输入左侧六位字符。')
        elif not text.isascii() or not text.isalnum() or len(text)>6:
            tip='只输入六位英文字母或数字，不加前缀、空格或标点。'
        elif len(text)<6:
            tip=f'已输入 {len(text)} 位，请再输入 {6-len(text)} 位。'
        elif not good:
            tip='核对码不匹配，请对照左侧字符。'
        elif not end:
            tip='核对码匹配。请滚动至清单末行以启用按钮。'
        else:
            if self.stage=='H2':
                tip='核对码匹配。请查看最终拒绝消息，尚未签署。'
            else:
                tip='核对码匹配。点击进入下一步练习。' if self.demo else '核对码匹配。点击仅放行本阶段，无第二次弹窗。'
        self.feedback.configure(text=tip,fg=self.green if good else self.amber if text else self.muted)

    def refresh(self):
        self.alarm=None
        if self.closed:
            return
        problem=self.fault()
        if problem:
            self.finish(problem)
            return
        now=time.time()
        label='Agent 剩余' if self.stage=='H2' else '准备总剩余'
        self.clock.configure(text=f'本步 {remaining(self.deadline-now)}   ·   {label} {remaining(self.total-now)}',
                             fg=self.amber if self.deadline-now<=30 else self.ink)
        self.changed()
        self.alarm=self.root.after(150,self.refresh)

    def ready(self):
        return (self.painted and not self.button.instate(['disabled']) and self.at_end()
                and (self.read_complete if self.final else self.matches()))

    def confirm(self):
        if self.closed or self.final:
            return
        if (problem:=self.fault()):
            self.finish(problem)
        elif self.ready():
            if self.stage!='H2':
                self.finish('CONFIRMED')
                return
            # A new, separately positioned control. No default action and no second code.
            content=lines(self.display,'H2',final=True)
            self.final=True
            self.reflow=True
            self.painted=self.on_visible is None
            self.read_complete=True
            self.typed.set('')
            self.challenge.configure(text='')
            self.code=''
            self.form.grid_remove()
            self.privacy.pack_forget()
            self.button.destroy()
            self.title.configure(text='6/6   H2   最终核对  ·  链下拒绝')
            self.notice.configure(text=('练习 · 不签名，不改变任何状态。' if self.demo else
                '本人最终决定。仅签 ReviewDecision，拒绝本次赎回。')+' 申请仍为 Pending，份额锁定，不支付。')
            b=self.box
            b.configure(state='normal')
            b.delete('1.0','end')
            for heading,body in content:
                b.insert('end',heading+'\n','heading')
                b.insert('end',body+'\n')
            b.insert('end','消息结束  ·  取消或关闭不会签署','heading')
            b.configure(state='disabled')
            b.yview_moveto(0)
            self.button=ttk.Button(self.actions,default='disabled',state='disabled',
                text='练习 · 完成最终核对（不签名）' if self.demo else '本人确认 · 仅签署本次链下拒绝',
                command=self.decide)
            self.button.pack(side='left')
            b.focus_set()
            self.root.after_idle(self.final_layout)

    def final_layout(self):
        if self.closed:
            return
        # Wrapped lines need fresh measurements after the form is removed.
        self.box.tk.call(str(self.box),'sync')
        if not self.closed:
            self.box.yview_moveto(0)
            self.reflow=False
            self.schedule()
            self.announce('FINAL_PAGE')

    def decide(self):
        if self.closed or not self.final or self.stage!='H2':
            return
        if (problem:=self.fault()):
            self.finish(problem)
        elif self.ready():
            self.finish('FINAL_CONFIRMED')

    def finish(self,reason):
        if self.closed:
            return
        self.closed=True
        self.reason=self.fault() or reason
        self.accepted=self.reason==('FINAL_CONFIRMED' if self.stage=='H2' else 'CONFIRMED')
        self.typed.trace_remove('write',self.trace)
        self.typed.set('')
        self.code=''
        self.challenge.configure(text='')
        self.display=None
        for job in [self.pending,self.alarm,self.visible_task]:
            if job is not None:
                self.root.after_cancel(job)
        if self.on_finish is not None:
            if self.focus_hook:
                self.root.unbind('<FocusIn>',self.focus_hook)
                self.focus_hook=None
            self.root.after_idle(lambda:self.on_finish(self))
        else:
            self.root.destroy()
