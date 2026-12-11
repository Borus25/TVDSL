"""Project frontend: both course syntax and the HW03 function/var spelling."""
import re
from dataclasses import dataclass
class Error(ValueError): pass
@dataclass
class Token:
    text:str
    line:int
    col:int
    def fail(self,msg): raise Error(f'{self.line}:{self.col}: {msg}')
def lex(s):
    out=[];line=col=1
    pat=re.compile(r'//[^\n]*|\s+|\d+|[A-Za-z][A-Za-z0-9_]*|=>|->|==|!=|<=|>=|[{}()\[\],:;|+*/<>=-]|→')
    p=0
    while p<len(s):
        m=pat.match(s,p)
        if not m: Token(s[p],line,col).fail('E_LEX: invalid character')
        t=m[0]
        if not t.isspace() and not t.startswith('//'):out.append(Token(t,line,col))
        if '\n' in t: line+=t.count('\n');col=len(t.rsplit('\n',1)[1])+1
        else:col+=len(t)
        p=m.end()
    return out+[Token('<eof>',line,col)]
def node(k,t,**kw):return dict(k=k,pos=f'{t.line}:{t.col}',**kw)
class Parser:
    precedence={'->':1,'→':1,'or':2,'and':3,'==':4,'!=':4,'<':4,'<=':4,'>':4,'>=':4,'+':5,'-':5,'*':6,'/':6}
    def __init__(self,s):self.ts=lex(s);self.i=0
    @property
    def t(self):return self.ts[self.i]
    def take(self,v=None):
        t=self.t
        if v is not None and t.text!=v:t.fail(f'E_PARSE: expected {v!r}, got {t.text!r}')
        self.i+=1;return t
    def accept(self,v):
        if self.t.text==v:return self.take()
    def ident(self):
        t=self.take()
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]*',t.text):t.fail('E_PARSE: identifier expected')
        return t
    def typ(self):
        t=self.take()
        if t.text=='array':self.take('<');self.take('int');self.take('>');return 'array<int>'
        if t.text not in ('int','bool'):t.fail('E_TYPE: expected int, bool or array<int>')
        if self.accept('['):self.take(']');return 'array<int>'
        return t.text
    def defs(self):
        out=[]
        while True:
            t=self.ident();self.take(':');out.append((t.text,self.typ(),f'{t.line}:{t.col}'))
            if not self.accept(','):return out
    def program(self):
        fs=[];forms=[]
        while self.t.text!='<eof>':
            self.accept('function');t=self.ident();self.take('(')
            args=[] if self.t.text==')' else self.defs();self.take(')')
            if self.accept('=>'):
                forms.append(node('formula',t,name=t.text,params=args,expr=self.expr()));self.accept(';');continue
            req=self.expr() if self.accept('requires') else None
            self.take('returns');ret=self.defs()
            if req is None and self.accept('requires'):req=self.expr()
            ens=self.expr() if self.accept('ensures') else None
            uses=self.defs() if self.accept('uses') else []
            fs.append(node('function',t,name=t.text,params=args,returns=ret,requires=req,ensures=ens,uses=uses,body=self.stmt()))
        return dict(functions=fs,formulas=forms)
    def expr(self,minp=0):
        t=self.take();v=t.text
        if v.isdigit():e=node('int',t,value=int(v))
        elif v in ('true','false'):e=node('bool',t,value=v=='true')
        elif v in ('-','not'):e=node('un',t,op=v,a=self.expr(7 if v=='-' else 4))
        elif v=='(' : e=self.expr();self.take(')')
        elif v in ('forall','exists'):
            self.take('(');n=self.ident();self.take(':');ty=self.typ();self.take('|');b=self.expr();self.take(')')
            e=node('quant',t,op=v,name=n.text,ty=ty,a=b)
        elif re.fullmatch('[A-Za-z][A-Za-z0-9_]*',v):e=node('id',t,name=v)
        else:t.fail('E_PARSE: expression expected')
        while True:
            if self.t.text=='(' and e['k']=='id':
                self.take();args=[]
                if self.t.text!=')':
                    args.append(self.expr())
                    while self.accept(','):args.append(self.expr())
                self.take(')');e=node('call',t,name=e['name'],args=args);continue
            if self.accept('['):
                idx=self.expr();self.take(']');e=node('load',t,a=e,i=idx);continue
            op=self.t.text;p=self.precedence.get(op,-1)
            if p<minp:break
            ot=self.take();e=node('bin',ot,op=op,a=e,b=self.expr(p if op in ('->','→') else p+1))
        return e
    def stmt(self):
        t=self.t
        if self.accept('{'):
            ss=[]
            while self.t.text!='}':
                if self.t.text=='<eof>':self.t.fail('E_PARSE: unterminated block')
                ss.append(self.stmt())
            self.take('}');return node('block',t,ss=ss)
        if self.accept('if'):
            self.take('(');b=self.expr();self.take(')');a=self.stmt();c=self.stmt() if self.accept('else') else node('block',t,ss=[])
            return node('if',t,cond=b,yes=a,no=c)
        if self.accept('while'):
            self.take('(');b=self.expr();self.take(')');inv=self.expr() if self.accept('invariant') else None
            return node('while',t,cond=b,invariant=inv,body=self.stmt())
        if self.accept('var'):
            n=self.ident();ty=self.typ() if self.accept(':') else None;v=self.expr() if self.accept('=') else None;self.take(';')
            return node('decl',t,name=n.text,ty=ty,value=v)
        if self.t.text in ('assert','assume'):
            self.take();e=self.expr();self.take(';');return node(t.text,t,a=e)
        lhs=[self.expr()]
        while self.accept(','):lhs.append(self.expr())
        self.take('=');v=self.expr();self.take(';');return node('assign',t,lhs=lhs,value=v)
def fail(n,msg):raise Error(f'{n["pos"]}: {msg}')
class Check:
    def __init__(self,p):
        self.p=p;self.sigs={};self.formulas={}
        for f in p['functions']+p['formulas']:
            if f['name'] in self.sigs or f['name'] in self.formulas or f['name'] in ('length','store'):fail(f,'E_DUPLICATE: function/formula')
            if f['k']=='formula':self.formulas[f['name']]=f
            else:
                rt=[t for _,t,_ in f['returns']]
                if len(rt)>1 and any(t!='int' for t in rt):fail(f,'E_ABI: multiple returns must all be int')
                self.sigs[f['name']]=([t for _,t,_ in f['params']],rt[0] if len(rt)==1 else rt)
    def expect(self,n,a,b):
        if a!=b:fail(n,f'E_TYPE: expected {b}, got {a}')
    def add(self,n,name,ty):
        if name in self.scopes[-1]:fail(n,'E_DUPLICATE: '+name)
        self.counter+=1;u='v'+str(self.counter);self.scopes[-1][name]=u;self.types[u]=ty;return u
    def resolve(self,n,name):
        for sc in reversed(self.scopes):
            if name in sc:return sc[name]
        fail(n,'E_NAME: '+name)
    def expr(self,n,annotations=False):
        k=n['k']
        if k in ('int','bool'):
            ty=k
            if k=='int' and n['value']>2147483647:fail(n,'E_RANGE: literal outside signed int32')
        elif k=='id':n['u']=self.resolve(n,n['name']);ty=self.types[n['u']]
        elif k=='un':
            ty='int' if n['op']=='-' else 'bool'
            if n['op']=='-' and n['a']['k']=='int' and n['a']['value']==2147483648:
                n.clear();n.update(k='int',pos='0:0',value=-2147483648);ty='int'
            else:self.expect(n,self.expr(n['a'],annotations),ty)
        elif k=='bin':
            op=n['op'];a=self.expr(n['a'],annotations);b=self.expr(n['b'],annotations)
            wanted='bool' if op in ('and','or','->','→') else 'int'
            if op in ('==','!='):
                if a not in ('int','bool'):fail(n,'E_TYPE: equality supports int/bool only')
                self.expect(n,b,a)
            else:self.expect(n,a,wanted);self.expect(n,b,wanted)
            ty='int' if op in ('+','-','*','/') else 'bool'
        elif k=='load':
            self.expect(n,self.expr(n['a'],annotations),'array<int>');self.expect(n,self.expr(n['i'],annotations),'int');ty='int'
        elif k=='quant':
            if not annotations:fail(n,'E_TYPE: quantifier only in annotations')
            self.scopes.append({});self.add(n,n['name'],n['ty']);self.expect(n,self.expr(n['a'],True),'bool');self.scopes.pop();ty='bool'
        elif k=='call':
            name=n['name'];args=[self.expr(a,annotations) for a in n['args']]
            if name=='length':pars,ty=['array<int>'],'int'
            elif name=='store':pars,ty=['array<int>','int','int'],'array<int>'
            elif name in self.sigs:pars,ty=self.sigs[name]
            elif annotations and name in self.formulas:
                f=self.formulas[name];pars=[t for _,t,_ in f['params']];ty='bool'
            else:fail(n,'E_CALL: unknown function '+name)
            self.expect(n,args,pars)
        else:fail(n,'E_INTERNAL: unknown expression')
        if ty is None:fail(n,'E_INFER: variable read before type inferred')
        n['ty']=ty;return ty
    def stmt(self,n,top=False):
        k=n['k']
        if k=='block':
            if not top:self.scopes.append({})
            for s in n['ss']:self.stmt(s)
            if not top:self.scopes.pop()
        elif k=='decl':
            ty=self.expr(n['value']) if n['value'] is not None else None
            if n['ty'] is not None and ty is not None:self.expect(n,ty,n['ty'])
            n['u']=self.add(n,n['name'],n['ty'] or ty)
        elif k=='assign':
            ty=self.expr(n['value']);vals=ty if isinstance(ty,list) else [ty]
            if len(vals)!=len(n['lhs']):fail(n,'E_TUPLE: arity mismatch')
            seen=set()
            for lhs,t in zip(n['lhs'],vals):
                if lhs['k']=='id':
                    name=lhs['name']
                    try:u=self.resolve(lhs,name)
                    except Error:u=self.add(lhs,name,t)
                    if u in self.params:fail(lhs,'E_READONLY: cannot assign parameter '+name)
                    if u in seen:fail(lhs,'E_TUPLE: duplicate destination')
                    seen.add(u)
                    if self.types[u] is None:self.types[u]=t
                    self.expect(lhs,t,self.types[u]);lhs.update(u=u,ty=t)
                elif lhs['k']=='load' and lhs['a']['k']=='id' and len(vals)==1:
                    self.expect(lhs,self.expr(lhs),'int');self.expect(lhs,t,'int')
                    if lhs['a']['u'] in self.params:fail(lhs,'E_READONLY: cannot update parameter array')
                else:fail(lhs,'E_ASSIGN: invalid destination')
        elif k in ('if','while'):
            self.expect(n,self.expr(n['cond']),'bool')
            if k=='if':self.stmt(n['yes']);self.stmt(n['no'])
            else:
                if n['invariant'] is not None:self.expect(n,self.expr(n['invariant'],True),'bool')
                self.stmt(n['body'])
        elif k in ('assert','assume'):self.expect(n,self.expr(n['a'],True),'bool')
        else:fail(n,'E_INTERNAL: unknown statement')
    def run(self):
        for f in self.p['formulas']:
            self.scopes=[{}];self.types={};self.counter=0
            for n,t,_ in f['params']:self.add(f,n,t)
            self.expect(f,self.expr(f['expr'],True),'bool')
        for f in self.p['functions']:
            self.counter=0;self.scopes=[{}];self.types={};self.params=set()
            f['pu']=[];f['ru']=[]
            for n,t,_ in f['params']:
                u=self.add(f,n,t);self.params.add(u);f['pu'].append(u)
            if f['requires'] is not None:self.expect(f,self.expr(f['requires'],True),'bool')
            for n,t,_ in f['returns']:f['ru'].append(self.add(f,n,t))
            if f['ensures'] is not None:self.expect(f,self.expr(f['ensures'],True),'bool')
            for n,t,_ in f['uses']:self.add(f,n,t)
            self.stmt(f['body'],True)
            if any(t is None for t in self.types.values()):fail(f,'E_INFER: cannot infer local type')
            f['types']=dict(self.types)
        return self.p
