import csv, queue, re, threading, time, tkinter as tk
from tkinter import ttk, messagebox, filedialog
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

class Studio:
    def __init__(self, root):
        self.root=root; root.title('Mini-CPU Studio | Hardware Lab'); root.geometry('1080x740')
        self.ser=None; self.q=queue.Queue(); self.regs={f'R{i}':0 for i in range(4)}; self.pc=0; self.program=[]; self.running=False; self.tests=[]; self.test_running=False; self.trace=[]
        self.port=tk.StringVar(); self.status=tk.StringVar(value='Disconnected'); self.op=tk.StringVar(value='ADD'); self.a=tk.StringVar(value='5'); self.b=tk.StringVar(value='3'); self.info=tk.StringVar(value='Ready — connect the ESP32.')
        self.ui(); self.refresh(); root.after(80,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
    def ui(self):
        base=ttk.Frame(self.root,padding=10); base.pack(fill='both',expand=True)
        ttk.Label(base,text='MINI-CPU STUDIO',font=('Segoe UI',19,'bold')).pack(anchor='w')
        bar=ttk.LabelFrame(base,text='Hardware connection',padding=6); bar.pack(fill='x',pady=6)
        self.ports=ttk.Combobox(bar,textvariable=self.port,width=15,state='readonly'); self.ports.pack(side='left')
        ttk.Button(bar,text='Refresh',command=self.refresh).pack(side='left',padx=3); ttk.Button(bar,text='Connect',command=self.connect).pack(side='left'); ttk.Button(bar,text='Disconnect',command=self.disconnect).pack(side='left',padx=3); ttk.Label(bar,textvariable=self.status).pack(side='left',padx=10)
        panes=ttk.Panedwindow(base,orient='horizontal'); panes.pack(fill='both',expand=True); left=ttk.Frame(panes,padding=4); right=ttk.Frame(panes,padding=4); panes.add(left,weight=1); panes.add(right,weight=1)
        regs=ttk.LabelFrame(left,text='CPU State Dashboard',padding=6); regs.pack(fill='x',pady=4); self.rlabels={}
        for i in range(4):
            f=ttk.Frame(regs,relief='ridge',padding=5); f.grid(row=0,column=i,sticky='ew',padx=2); ttk.Label(f,text=f'R{i}',font=('Segoe UI',10,'bold')).pack(); lab=ttk.Label(f,text='0 | 0000',font=('Consolas',10)); lab.pack(); self.rlabels[f'R{i}']=lab; regs.columnconfigure(i,weight=1)
        self.pclabel=ttk.Label(regs,text='PC: 0',font=('Consolas',11,'bold')); self.pclabel.grid(row=1,column=0,columnspan=4,sticky='w',pady=4)
        pf=ttk.LabelFrame(left,text='Instruction Memory',padding=6); pf.pack(fill='both',expand=True,pady=4); ttk.Label(pf,text='One instruction per line; JMP uses a zero-based index.').pack(anchor='w')
        self.editor=tk.Text(pf,height=10,font=('Consolas',10)); self.editor.pack(fill='both',expand=True,pady=4); self.editor.insert('1.0','LOAD R0, 5\nLOAD R1, 3\nADD R2, R0, R1\nHALT\n'); self.editor.tag_configure('current',background='#d8edff')
        b=ttk.Frame(pf); b.pack(fill='x')
        for t,fn in [('Load',self.load),('Step',self.step),('Run',self.run),('Stop',self.stop),('Reset',self.reset)]: ttk.Button(b,text=t,command=fn).pack(side='left',padx=2)
        af=ttk.LabelFrame(left,text='ALU Console',padding=6); af.pack(fill='x',pady=4)
        ttk.Combobox(af,textvariable=self.op,values=('ADD','SUB','MUL','DIV','AND','OR','XOR'),width=6,state='readonly').grid(row=0,column=0); ttk.Entry(af,textvariable=self.a,width=5).grid(row=0,column=1,padx=3); ttk.Entry(af,textvariable=self.b,width=5).grid(row=0,column=2,padx=3); ttk.Button(af,text='Execute',command=self.execute).grid(row=0,column=3)
        ttk.Label(af,text='Only ADD is physical; other operations are software references.',wraplength=400).grid(row=1,column=0,columnspan=4,sticky='w',pady=4)
        tf=ttk.LabelFrame(right,text='Live Bit-by-Bit Hardware Trace',padding=6); tf.pack(fill='x',pady=4); ttk.Label(tf,text='Actual Sum/Carry readings from the ESP32').pack(anchor='w')
        self.trace_tree=ttk.Treeview(tf,columns=('bit','a','b','cin','sum','carry','check'),show='headings',height=4)
        for c,t,w in [('bit','Bit',35),('a','A',30),('b','B',30),('cin','Cin',40),('sum','Sum',40),('carry','Carry',50),('check','Check',55)]: self.trace_tree.heading(c,text=t); self.trace_tree.column(c,width=w,anchor='center')
        self.trace_tree.pack(fill='x',pady=4); self.trace_tree.tag_configure('pass',background='#e2f5e8'); self.trace_tree.tag_configure('fail',background='#ffe1e1'); self.trace_status=ttk.Label(tf,text='No trace yet.',font=('Segoe UI',10,'bold')); self.trace_status.pack(anchor='w')
        self.canvas=tk.Canvas(tf,height=75,background='white'); self.canvas.pack(fill='x',pady=4); self.canvas.bind('<Configure>',lambda e:self.draw())
        vf=ttk.LabelFrame(right,text='Hardware Verification Lab',padding=6); vf.pack(fill='both',expand=True,pady=4); buttons=ttk.Frame(vf); buttons.pack(fill='x')
        for t,fn in [('8 Core Cases',self.core),('All 256 Cases',self.all_cases),('Export CSV',self.csv),('Export Summary',self.summary)]: ttk.Button(buttons,text=t,command=fn).pack(side='left',padx=2)
        self.progress=ttk.Progressbar(vf,maximum=256); self.progress.pack(fill='x',pady=4); self.test_label=ttk.Label(vf,text='No tests run yet.'); self.test_label.pack(anchor='w')
        self.test_tree=ttk.Treeview(vf,columns=('a','b','expected','actual','result'),show='headings',height=8)
        for c,t,w in [('a','A',30),('b','B',30),('expected','Expected',65),('actual','Hardware',70),('result','Result',55)]: self.test_tree.heading(c,text=t); self.test_tree.column(c,width=w,anchor='center')
        self.test_tree.pack(fill='both',expand=True,pady=4); self.test_tree.tag_configure('pass',background='#e2f5e8'); self.test_tree.tag_configure('fail',background='#ffe1e1')
        ttk.Label(base,textvariable=self.info,relief='sunken',padding=5).pack(fill='x',pady=(5,0))
    def refresh(self):
        if list_ports is None: return
        ports=[p.device for p in list_ports.comports()]; self.ports['values']=ports
        if ports and self.port.get() not in ports:self.port.set('COM7' if 'COM7' in ports else ports[0])
    def connect(self):
        if serial is None: messagebox.showerror('Missing pyserial','Run: python -m pip install pyserial'); return
        self.disconnect()
        try:self.ser=serial.Serial(self.port.get(),115200,timeout=.15,write_timeout=1);time.sleep(1.2);self.ser.reset_input_buffer();self.status.set('Connected: '+self.port.get());self.info.set('Connected. Close Arduino Serial Monitor first.')
        except Exception as e:messagebox.showerror('Connection failed',str(e))
    def disconnect(self):
        if self.ser:
            try:self.ser.close()
            except Exception:pass
        self.ser=None;self.status.set('Disconnected')
    def command(self,cmd,timeout=4):
        if not self.ser or not self.ser.is_open:raise RuntimeError('Connect to the ESP32 first.')
        self.ser.reset_input_buffer();self.ser.write((cmd+'\n').encode());self.ser.flush();deadline=time.time()+timeout;lines=[]
        while time.time()<deadline:
            raw=self.ser.readline()
            if not raw:continue
            line=raw.decode(errors='replace').strip()
            if not line:continue
            lines.append(line)
            if line.startswith('ERROR'):raise RuntimeError(line)
            if re.match(r'^(ADD|TRACE) \d+ \d+ = \d+$',line):return int(line.rsplit('=',1)[1]),lines
        raise TimeoutError('No complete ESP32 response. Upload mini_cpu_studio.ino. '+ ' | '.join(lines[-3:]))
    def hwadd(self,a,b,trace=False):
        r,lines=self.command(('TRACE' if trace else 'ADD')+f' {a} {b}'); rows=[]
        for line in lines:
            m=re.match(r'^BIT (\d+) A=(\d+) B=(\d+) CIN=(\d+) SUM=(\d+) COUT=(\d+)$',line)
            if m:
                bit,av,bv,ci,s,co=map(int,m.groups()); rows.append({'bit':bit,'a':av,'b':bv,'cin':ci,'sum':s,'carry':co,'ok':s==(av^bv^ci) and co==((av&bv)|(av&ci)|(bv&ci))})
        if trace and len(rows)!=4:raise RuntimeError('No 4-bit trace received. Upload the new firmware.')
        return r,rows
    def pair(self):
        a,b=int(self.a.get()),int(self.b.get())
        if not(0<=a<=15 and 0<=b<=15):raise ValueError('A and B must be 0..15.')
        return a,b
    def execute(self):
        try:
            a,b=self.pair();op=self.op.get()
            if op=='ADD':r,rows=self.hwadd(a,b,True);self.showtrace(a,b,r,rows);self.info.set(f'PHYSICAL ADD: {a}+{b}={r}')
            else:
                if op=='DIV' and b==0:raise ZeroDivisionError('Cannot divide by zero.')
                r={'SUB':a-b,'MUL':a*b,'DIV':a//b,'AND':a&b,'OR':a|b,'XOR':a^b}[op];self.trace_status.config(text=f'SOFTWARE {op}: {a} {op} {b} = {r}');self.info.set('Software reference only; not a physical ALU result.')
        except Exception as e:messagebox.showerror('ALU error',str(e))
    def showtrace(self,a,b,r,rows):
        self.trace=rows
        for x in self.trace_tree.get_children():self.trace_tree.delete(x)
        for x in rows:self.trace_tree.insert('','end',values=(x['bit'],x['a'],x['b'],x['cin'],x['sum'],x['carry'],'PASS' if x['ok'] else 'FAIL'),tags=('pass' if x['ok'] else 'fail'))
        self.trace_status.config(text=f"{'PASS' if r==a+b and all(x['ok'] for x in rows) else 'FAIL'} | hardware={r} expected={a+b}");self.draw();self.animate(0)
    def draw(self,active=-1):
        c=self.canvas;c.delete('all');w=max(c.winfo_width(),280);gap=5;bw=(w-15-gap*3)/4;c.create_text(8,8,anchor='w',text='ONE PHYSICAL FULL ADDER REUSED FOUR TIMES',font=('Segoe UI',9,'bold'))
        for i in range(4):
            x=8+i*(bw+gap);c.create_rectangle(x,26,x+bw,65,fill='#d8edff' if i==active else '#eee',outline='#777');c.create_text(x+bw/2,36,text=f'BIT {i}',font=('Segoe UI',9,'bold'))
            if i<len(self.trace):
                r=self.trace[i];c.create_text(x+bw/2,52,text=f"{r['a']}{r['b']}{r['cin']}→{r['sum']}/{r['carry']}",font=('Consolas',8))
    def animate(self,i):
        if i>=len(self.trace):self.draw();return
        self.draw(self.trace[i]['bit']);kids=self.trace_tree.get_children()
        if i<len(kids):self.trace_tree.selection_set(kids[i]);self.trace_tree.see(kids[i])
        self.root.after(350,lambda:self.animate(i+1))
    def load(self):
        self.program=[s.split('#')[0].strip() for s in self.editor.get('1.0','end').splitlines() if s.split('#')[0].strip()];self.pc=0;self.highlight();self.info.set(f'Loaded {len(self.program)} instructions.')
    def highlight(self):
        self.editor.tag_remove('current','1.0','end');idx=-1
        for n,line in enumerate(self.editor.get('1.0','end').splitlines(),1):
            if line.split('#')[0].strip():
                idx+=1
                if idx==self.pc:self.editor.tag_add('current',f'{n}.0',f'{n}.end');self.editor.see(f'{n}.0');break
        self.pclabel.config(text=f'PC: {self.pc} / {len(self.program)}')
    def state(self,log):
        for k,v in self.regs.items():self.rlabels[k].config(text=f'{v} | {format(v & 65535,"016b" if v<0 or v>15 else "04b")}')
        self.pclabel.config(text=f'PC: {self.pc} / {len(self.program)}');self.highlight();self.info.set(log)
    def reset(self):self.stop();self.regs={f'R{i}':0 for i in range(4)};self.pc=0;self.state('CPU reset.')
    def step(self):
        if not self.program:self.load()
        self.instruction()
    def run(self):
        if self.running:return
        if not self.program:self.load()
        self.running=True;threading.Thread(target=self.loop,daemon=True).start()
    def stop(self):self.running=False
    def loop(self):
        try:
            while self.running and self.pc<len(self.program):self.instruction();time.sleep(.25)
        except Exception as e:self.q.put(('error',str(e)))
        self.running=False;self.q.put(('info','Program finished or halted.'))
    def instruction(self):
        if not(0<=self.pc<len(self.program)):self.running=False;return
        line=self.program[self.pc];p=re.split(r'[\s,]+',line);op=p[0].upper();nxt=self.pc+1
        def get(x):
            if x.upper() not in self.regs:raise ValueError('Unknown register '+x)
            return self.regs[x.upper()]
        if op=='HALT':self.pc=len(self.program);self.q.put(('state',dict(self.regs),self.pc,'HALT'));self.running=False;return
        if op=='LOAD' and len(p)==3:self.regs[p[1].upper()]=int(p[2],0);log=f'LOAD {p[1]} ← {p[2]}'
        elif op=='MOV' and len(p)==3:self.regs[p[1].upper()]=get(p[2]);log=f'MOV {p[1]} ← {p[2]}'
        elif op in ('ADD','SUB','MUL','DIV','AND','OR','XOR') and len(p)==4:
            dst,ra,rb=p[1].upper(),p[2],p[3];a,b=get(ra),get(rb)
            if op=='ADD':
                if not(0<=a<=15 and 0<=b<=15):raise ValueError('Physical ADD operands must be 0..15.')
                r,rows=self.hwadd(a,b,True);self.q.put(('trace',a,b,r,rows));log=f'ADD [PHYSICAL] {dst}={a}+{b}={r} '+('PASS' if r==a+b else 'FAIL')
                if r!=a+b:raise RuntimeError('Hardware result mismatch.')
            else:
                if op=='DIV' and b==0:raise ZeroDivisionError('Divide by zero.')
                r={'SUB':a-b,'MUL':a*b,'DIV':a//b,'AND':a&b,'OR':a|b,'XOR':a^b}[op];log=f'{op} [SOFTWARE] {dst}={r}'
            self.regs[dst]=r
        elif op=='JMP' and len(p)==2:nxt=int(p[1],0);log=f'JMP → {nxt}'
        else:raise ValueError(f'Invalid instruction at PC {self.pc}: {line}')
        self.pc=nxt;self.q.put(('state',dict(self.regs),self.pc,log))
    def core(self):self.starttests([(0,0),(0,1),(1,0),(1,1),(5,3),(7,8),(15,1),(15,15)])
    def all_cases(self):self.starttests([(a,b) for a in range(16) for b in range(16)])
    def starttests(self,cases):
        if self.test_running:return
        if not self.ser or not self.ser.is_open:messagebox.showwarning('Connect first','Connect ESP32 before testing.');return
        self.tests=[];self.test_running=True
        for x in self.test_tree.get_children():self.test_tree.delete(x)
        self.progress.config(maximum=len(cases),value=0);threading.Thread(target=self.testloop,args=(cases,),daemon=True).start()
    def testloop(self,cases):
        passed=0
        for i,(a,b) in enumerate(cases,1):
            try:r,_=self.hwadd(a,b);row={'a':a,'b':b,'expected':a+b,'actual':r,'result':'PASS' if r==a+b else 'FAIL'};passed+=row['result']=='PASS'
            except Exception as e:row={'a':a,'b':b,'expected':a+b,'actual':str(e),'result':'ERROR'}
            self.tests.append(row);self.q.put(('testrow',row,i,len(cases)))
        self.q.put(('testdone',passed,len(cases)))
    def csv(self):
        if not self.tests:messagebox.showinfo('No data','Run tests first.');return
        p=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='mini_cpu_tests.csv')
        if p:
            with open(p,'w',newline='',encoding='utf8') as f:w=csv.DictWriter(f,fieldnames=['a','b','expected','actual','result']);w.writeheader();w.writerows(self.tests)
            self.info.set('CSV exported: '+p)
    def summary(self):
        if not self.tests:messagebox.showinfo('No data','Run tests first.');return
        p=filedialog.asksaveasfilename(defaultextension='.txt',filetypes=[('Text','*.txt')],initialfile='mini_cpu_summary.txt')
        if p:
            passed=sum(x['result']=='PASS' for x in self.tests);n=len(self.tests)
            with open(p,'w',encoding='utf8') as f:
                f.write(f'MINI-CPU STUDIO HARDWARE VERIFICATION\nTests: {n}\nPassed: {passed}\nFailed: {n-passed}\nPass rate: {passed/n*100:.1f}%\n\n')
                for x in self.tests:f.write(f"A={x['a']} B={x['b']} expected={x['expected']} actual={x['actual']} {x['result']}\n")
                f.write('\nPhysical ADD reuses one 1-bit full adder four times. Other ALU operations are software references.\n')
            self.info.set('Summary exported: '+p)
    def poll(self):
        try:
            while True:
                x=self.q.get_nowait();k=x[0]
                if k=='state':self.regs,self.pc=x[1],x[2];self.state(x[3])
                elif k=='trace':self.showtrace(*x[1:])
                elif k=='error':messagebox.showerror('Execution error',x[1]);self.info.set(x[1])
                elif k=='info':self.info.set(x[1])
                elif k=='testrow':
                    r,i,n=x[1:];self.test_tree.insert('','end',values=(r['a'],r['b'],r['expected'],r['actual'],r['result']),tags=('pass' if r['result']=='PASS' else 'fail'));self.progress.config(value=i);self.test_label.config(text=f'Testing {i}/{n}…')
                elif k=='testdone':self.test_running=False;self.test_label.config(text=f'{x[1]}/{x[2]} passed');self.info.set(f'Hardware verification: {x[1]}/{x[2]} passed.')
        except queue.Empty:pass
        self.root.after(80,self.poll)
    def close(self):self.running=False;self.disconnect();self.root.destroy()

def main():
    root=tk.Tk();Studio(root);root.mainloop()
if __name__=='__main__':main()
