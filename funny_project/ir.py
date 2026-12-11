"""TAC generator, basic blocks, safe local optimization. Values have explicit tags."""
import copy,json
from frontend import Error,fail
V=lambda n:{'var':n}
C=lambda n:{'const':n}
def i32(n):return (n+2**31)%2**32-2**31
def calc(op,a,b):
    if op=='+':return i32(a+b)
    if op=='-':return i32(a-b)
    if op=='*':return i32(a*b)
    if op=='/':
        if b==0:raise ZeroDivisionError()
        return i32((abs(a)//abs(b))*(-1 if (a<0)!=(b<0) else 1))
    return {'==':lambda:a==b,'!=':lambda:a!=b,'<':lambda:a<b,'<=':lambda:a<=b,'>':lambda:a>b,'>=':lambda:a>=b}[op]()
class Generator:
    def __init__(self,p,checks=False):self.p=p;self.checks=checks;self.forms={f['name']:f for f in p['formulas']};self.expanding=[]
    def emit(self,op,**kw):self.code.append(dict(op=op,**kw))
    def temp(self,t):
        u='t'+str(len(self.types));self.types[u]=t;return u
    def label(self):self.l+=1;return 'L'+str(self.l)
    def expr(self,n,subst=None):
        subst=subst or {};k=n['k'];ty=n['ty']
        if k in ('int','bool'):return C(n['value'])
        if k=='id':return subst[n['name']] if n['name'] in subst else V(n['u'])
        if k=='quant':fail(n,'E_RUNTIME_QUANTIFIER: runtime checks cannot execute unbounded quantifiers; compile without --runtime-asserts')
        if k=='un':
            a=self.expr(n['a'],subst);t=self.temp(ty);self.emit('un',dst=t,args=[a],operator=n['op']);return V(t)
        if k=='bin':
            op=n['op'];a=self.expr(n['a'],subst);t=self.temp(ty)
            if op in ('and','or','->','→'):
                right,skip,end=self.label(),self.label(),self.label()
                targets=[right,skip] if op=='and' else [skip,right] if op=='or' else [right,skip]
                self.emit('branch',args=[a],targets=targets)
                self.emit('label',label=skip);self.emit('copy',dst=t,args=[C(op!='and')]);self.emit('jump',target=end)
                self.emit('label',label=right);b=self.expr(n['b'],subst);self.emit('copy',dst=t,args=[b]);self.emit('label',label=end)
            else:
                b=self.expr(n['b'],subst);self.emit('bin',dst=t,args=[a,b],operator=op)
            return V(t)
        if k=='load':
            a=self.expr(n['a'],subst);i=self.expr(n['i'],subst);t=self.temp('int');self.emit('load',dst=t,args=[a,i]);return V(t)
        if k=='call':
            args=[self.expr(a,subst) for a in n['args']];name=n['name']
            if name in self.forms:
                if name in self.expanding:fail(n,'E_RECURSIVE_FORMULA: runtime expansion cycle')
                f=self.forms[name];self.expanding.append(name)
                try:return self.expr(f['expr'],dict(zip([a[0] for a in f['params']],args)))
                finally:self.expanding.pop()
            t=self.temp(ty);self.emit('call',dst=t,args=[{'func':name}]+args);return V(t)
        fail(n,'E_CODEGEN: unsupported expression')
    def check(self,n):
        if n is not None and self.checks:self.emit('assert',args=[self.expr(n)],message=n['pos'])
    def stmt(self,n):
        k=n['k']
        if k=='block':
            for s in n['ss']:self.stmt(s)
        elif k=='decl':
            if n['value'] is not None:self.emit('copy',dst=n['u'],args=[self.expr(n['value'])])
        elif k=='assign':
            value=self.expr(n['value'])
            if isinstance(n['value']['ty'],list):
                for i,lhs in enumerate(n['lhs']):self.emit('unpack',dst=lhs['u'],args=[value,C(i)])
            else:
                lhs=n['lhs'][0]
                if lhs['k']=='id':self.emit('copy',dst=lhs['u'],args=[value])
                else:
                    idx=self.expr(lhs['i']);base=lhs['a']['u'];t=self.temp('array<int>')
                    self.emit('call',dst=t,args=[{'func':'store'},V(base),idx,value]);self.emit('copy',dst=base,args=[V(t)])
        elif k=='if':
            a,b,end=self.label(),self.label(),self.label();c=self.expr(n['cond']);self.emit('branch',args=[c],targets=[a,b])
            self.emit('label',label=a);self.stmt(n['yes']);self.emit('jump',target=end)
            self.emit('label',label=b);self.stmt(n['no']);self.emit('label',label=end)
        elif k=='while':
            head,body,end=self.label(),self.label(),self.label();self.emit('label',label=head);self.check(n['invariant'])
            c=self.expr(n['cond']);self.emit('branch',args=[c],targets=[body,end]);self.emit('label',label=body)
            self.stmt(n['body']);self.emit('jump',target=head);self.emit('label',label=end)
        elif k in ('assert','assume'):self.check(n['a'])
    def build(self):
        out=[]
        for f in self.p['functions']:
            self.types=copy.deepcopy(f['types']);self.code=[];self.l=0
            self.check(f['requires']);self.stmt(f['body']);self.check(f['ensures']);self.emit('return',args=[V(u) for u in f['ru']])
            out.append(dict(name=f['name'],params=f['pu'],param_types=[t for _,t,_ in f['params']],
                            return_types=[t for _,t,_ in f['returns']],types=self.types,code=self.code))
        return dict(format='funny-project-ir/1',functions=out)
def cfg(fn):
    c=fn['code'];starts={0}
    for p,i in enumerate(c):
        if i['op']=='label':starts.add(p)
        if i['op'] in ('return','jump','branch') and p+1<len(c):starts.add(p+1)
    starts=sorted(starts);blocks=[];owner={}
    for j,start in enumerate(starts):
        end=starts[j+1] if j+1<len(starts) else len(c);blocks.append(dict(id=j,start=start,end=end))
        for p in range(start,end):owner[p]=j
    labels={i['label']:owner[p] for p,i in enumerate(c) if i['op']=='label'}
    for j,b in enumerate(blocks):
        i=c[b['end']-1];op=i['op']
        b['successors']=([labels[t] for t in i['targets']] if op=='branch' else [labels[i['target']]] if op=='jump' else [] if op=='return' else [j+1] if j+1<len(blocks) else [])
    return blocks
def optimize(fn):
    f=copy.deepcopy(fn)
    for b in cfg(f):
        known={}
        for p in range(b['start'],b['end']):
            ins=f['code'][p];args=[copy.deepcopy(known.get(a.get('var'),a)) for a in ins.get('args',[])]
            ins['args']=args
            if ins['op']=='bin' and all('const' in a for a in args):
                try:ins={'op':'copy','dst':ins['dst'],'args':[C(calc(ins['operator'],*[a['const'] for a in args]))]}
                except ZeroDivisionError:pass
            if 'dst' in ins:
                known.pop(ins['dst'],None)
                if ins['op']=='copy' and 'const' in ins['args'][0]:known[ins['dst']]=ins['args'][0]
            f['code'][p]=ins
    # Local DCE with global conservative use set; preserve calls, loads and division (exceptions).
    while True:
        used={a['var'] for i in f['code'] for a in i.get('args',[]) if 'var' in a}
        old=len(f['code']);f['code']=[i for i in f['code'] if not ('dst' in i and i['dst'] not in used and (i['op'] in ('copy','un') or i['op']=='bin' and i['operator']!='/'))]
        if len(f['code'])==old:return f

def dot(fn):
    lines=['digraph CFG {','node [shape=box];']
    for b in cfg(fn):
        label='B'+str(b['id'])+'\n'+'\n'.join(json.dumps(i,ensure_ascii=False) for i in fn['code'][b['start']:b['end']])
        lines.append('B%d [label=%s];'%(b['id'],json.dumps(label)))
        lines += ['B%d -> B%d;'%(b['id'],s) for s in b['successors']]
    return '\n'.join(lines+['}'])
