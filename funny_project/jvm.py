"""Direct JVM class-file emitter (major version 49: no StackMapTable required)."""
import struct,re
from frontend import Error
u1=lambda n:struct.pack('>B',n)
u2=lambda n:struct.pack('>H',n)
u4=lambda n:struct.pack('>I',n)
class Pool:
    def __init__(self):self.entries=[];self.cache={}
    def add(self,key,data):
        if key not in self.cache:
            if len(self.entries)>=65534:raise Error('E_LIMIT: constant pool too large')
            self.entries.append(data);self.cache[key]=len(self.entries)
        return self.cache[key]
    def utf(self,s):
        b=s.encode('utf-8');return self.add(('utf',s),b'\1'+u2(len(b))+b)
    def cls(self,s):return self.add(('cls',s),b'\7'+u2(self.utf(s)))
    def integer(self,v):return self.add(('int',v),b'\3'+struct.pack('>i',v))
    def string(self,s):return self.add(('str',s),b'\10'+u2(self.utf(s)))
    def method(self,c,n,d):
        ci=self.cls(c);nt=self.add(('nt',n,d),b'\14'+u2(self.utf(n))+u2(self.utf(d)))
        return self.add(('method',c,n,d),b'\12'+u2(ci)+u2(nt))
    def pack(self):return u2(len(self.entries)+1)+b''.join(self.entries)
def descriptor(t):
    if isinstance(t,list):return '[I'
    try:return {'int':'I','bool':'Z','array<int>':'LImmutableIntArray;'}[t]
    except KeyError:raise Error('E_JVM_TYPE: '+str(t))
def signature(f):return '('+''.join(descriptor(t) for t in f['param_types'])+')'+(descriptor(f['return_types'][0]) if len(f['return_types'])==1 else '[I')
class Assembler:
    def __init__(self,cp):self.cp=cp;self.b=bytearray();self.labels={};self.fixups=[];self.serial=0
    def emit(self,*bs):self.b.extend(bs)
    def index(self,op,i):self.emit(op);self.b.extend(u2(i))
    def local(self,op,i):
        if i>255:raise Error('E_LIMIT: more than 256 local slots')
        self.emit(op,i)
    def const(self,v):
        v=int(v)
        if -1<=v<=5:self.emit(3+v)
        elif -128<=v<=127:self.emit(0x10,v&255)
        elif -32768<=v<=32767:self.emit(0x11);self.b.extend(struct.pack('>h',v))
        else:self.index(0x13,self.cp.integer(v))
    def mark(self,n):self.labels[n]=len(self.b)
    def fresh(self):self.serial+=1;return '#'+str(self.serial)
    def jump(self,op,n):p=len(self.b);self.emit(op,0,0);self.fixups.append((p,n))
    def call(self,c,n,d,op=0xb8):self.index(op,self.cp.method(c,n,d))
    def finish(self):
        for p,n in self.fixups:
            if n not in self.labels:raise Error('E_LABEL: '+n)
            delta=self.labels[n]-p
            if not -32768<=delta<=32767:raise Error('E_LIMIT: branch offset exceeds signed 16-bit')
            self.b[p+1:p+3]=struct.pack('>h',delta)
        if len(self.b)>65535:raise Error('E_LIMIT: method code too large')
        return bytes(self.b)
def emit_class(program,name):
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]*',name):raise Error('E_CLASSNAME: expected simple ASCII identifier')
    if name in ('ImmutableIntArray','FunnyRunner','FunnyChecks'):raise Error('E_CLASSNAME: runtime name reserved')
    cp=Pool();this=cp.cls(name);parent=cp.cls('java/lang/Object');code_name=cp.utf('Code');methods=[]
    fs={f['name']:f for f in program['functions']}
    for f in fs.values():
        if len(f['params'])>255:raise Error('E_LIMIT: too many parameters')
        a=Assembler(cp);types=f['types'];ordered=f['params']+[v for v in types if v not in f['params']];slots={v:i for i,v in enumerate(ordered)}
        if len(slots)>256:raise Error('E_LIMIT: too many locals')
        ref=lambda t:t not in ('int','bool')
        def load(o):
            if 'const' in o:a.const(o['const'])
            else:a.local(0x19 if ref(types[o['var']]) else 0x15,slots[o['var']])
        def store(n):a.local(0x3a if ref(types[n]) else 0x36,slots[n])
        for v in ordered[len(f['params']):]:
            if ref(types[v]):a.emit(0x01)
            else:a.const(0)
            store(v)
        for i in f['code']:
            op=i['op'];args=i.get('args',[])
            if op=='label':a.mark(i['label'])
            elif op=='copy':load(args[0]);store(i['dst'])
            elif op=='bin':
                for v in args:load(v)
                b=i['operator']
                if b in ('+','-','*','/'):a.emit({'+':0x60,'-':0x64,'*':0x68,'/':0x6c}[b])
                else:
                    yes,end=a.fresh(),a.fresh();a.jump({'==':0x9f,'!=':0xa0,'<':0xa1,'>=':0xa2,'>':0xa3,'<=':0xa4}[b],yes)
                    a.const(0);a.jump(0xa7,end);a.mark(yes);a.const(1);a.mark(end)
                store(i['dst'])
            elif op=='un':
                load(args[0])
                if i['operator']=='-':a.emit(0x74)
                else:a.const(1);a.emit(0x82)
                store(i['dst'])
            elif op in ('load','unpack'):
                load(args[0]);load(args[1])
                if op=='load':a.call('ImmutableIntArray','get','(I)I',0xb6)
                else:a.emit(0x2e)
                store(i['dst'])
            elif op=='call':
                callee=args[0]['func']
                for v in args[1:]:load(v)
                if callee=='length':a.call('ImmutableIntArray','length','()I',0xb6)
                elif callee=='store':a.call('ImmutableIntArray','with','(II)LImmutableIntArray;',0xb6)
                else:a.call(name,callee,signature(fs[callee]))
                store(i['dst'])
            elif op=='jump':a.jump(0xa7,i['target'])
            elif op=='branch':load(args[0]);a.jump(0x9a,i['targets'][0]);a.jump(0xa7,i['targets'][1])
            elif op=='assert':
                load(args[0]);a.index(0x13,cp.string(i['message']));a.call('FunnyChecks','check','(ZLjava/lang/String;)V')
            elif op=='return':
                if len(args)==1:
                    load(args[0]);a.emit(0xb0 if ref(types[args[0]['var']]) else 0xac)
                else:
                    a.const(len(args));a.emit(0xbc,10)
                    for j,v in enumerate(args):a.emit(0x59);a.const(j);load(v);a.emit(0x4f)
                    a.emit(0xb0)
            else:raise Error('E_OPCODE: '+op)
        bytecode=a.finish();payload=u2(512)+u2(len(slots))+u4(len(bytecode))+bytecode+u2(0)+u2(0)
        method=u2(0x0009)+u2(cp.utf(f['name']))+u2(cp.utf(signature(f)))+u2(1)+u2(code_name)+u4(len(payload))+payload
        methods.append(method)
    return b'\xca\xfe\xba\xbe'+u2(0)+u2(49)+cp.pack()+u2(0x0031)+u2(this)+u2(parent)+u2(0)+u2(0)+u2(len(methods))+b''.join(methods)+u2(0)
