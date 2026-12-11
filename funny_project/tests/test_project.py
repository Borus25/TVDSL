import sys,unittest,struct,copy,json,shutil,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(HERE))
from frontend import Parser,Check,Error,lex
from ir import Generator,optimize,calc,cfg
from jvm import emit_class

def build(s,checks=False):return Generator(Check(Parser(s).program()).run(),checks).build()
def execute(p,name,args,depth=0):
    if depth>100:raise RuntimeError('depth')
    f=next(f for f in p['functions'] if f['name']==name);env={n:None if t=='array<int>' or isinstance(t,list) else 0 for n,t in f['types'].items()};env.update(zip(f['params'],args))
    code=f['code'];labels={i['label']:n for n,i in enumerate(code) if i['op']=='label'};pc=steps=0
    def get(a):return a['const'] if 'const' in a else env[a['var']]
    while True:
        steps+=1
        if steps>100000:raise RuntimeError('steps')
        i=code[pc];pc+=1;op=i['op'];xs=[get(a) for a in i.get('args',[]) if 'func' not in a]
        if op=='copy':env[i['dst']]=xs[0]
        elif op=='bin':env[i['dst']]=calc(i['operator'],*xs)
        elif op=='un':env[i['dst']]=calc('-',0,xs[0]) if i['operator']=='-' else not xs[0]
        elif op in ('load','unpack'):
            if not 0<=xs[1]<len(xs[0]):raise IndexError()
            env[i['dst']]=xs[0][xs[1]]
        elif op=='call':
            callee=i['args'][0]['func']
            if callee=='length':v=len(xs[0])
            elif callee=='store':
                if not 0<=xs[1]<len(xs[0]):raise IndexError()
                v=xs[0].copy();v[xs[1]]=xs[2]
            else:v=execute(p,callee,xs,depth+1)
            env[i['dst']]=v
        elif op=='branch':pc=labels[i['targets'][0 if xs[0] else 1]]
        elif op=='jump':pc=labels[i['target']]
        elif op=='return':return xs[0] if len(xs)==1 else xs
        elif op=='assert' and not xs[0]:raise AssertionError(i['message'])

def cases():
    return [('shortcircuit.funny','main',[],1),('demo.funny','main',[0],0),('demo.funny','main',[20],4),('arrays.funny','main',[[7,8]],7099),('tuple.funny','main',[17,5],302),
            ('tuple.funny','divide',[17,5],[3,2]),('factorial.funny','fact',[6],720),
            ('hw6.funny','count',[[2,1,2],2],2),('hw6.funny','minimum',[[3,-4,2]],-4),
            ('hw6.funny','copyPos',[[0,4,-2,7],[0,0,0,0]],[4,7,0,0]),('hw6.funny','max3',[3,7,5],7)]

class FrontendTests(unittest.TestCase):
    def test_golden(self):
        data=json.loads((HERE/'tests/golden.json').read_text())
        self.assertEqual([x.__dict__ for x in lex(data['source'])],data['tokens'])
        self.assertEqual(json.loads(json.dumps(Check(Parser(data['source']).program()).run())),data['ast'])
    def test_examples(self):
        for file,fn,args,expected in cases():
            with self.subTest(file=file,fn=fn):
                p=build((HERE/'examples'/file).read_text());q=copy.deepcopy(p);q['functions']=[optimize(f) for f in p['functions']]
                self.assertEqual(execute(p,fn,args),expected);self.assertEqual(execute(q,fn,args),expected)
                self.assertEqual(emit_class(q,'Demo')[:8],bytes.fromhex('cafebabe00000031'))
    def test_negatives(self):
        bad=[('bad_type.funny','E_TYPE'),('bad_parameter.funny','E_READONLY')]
        for f,msg in bad:
            with self.assertRaisesRegex(Error,msg):build((HERE/'examples'/f).read_text())
    def test_syntax(self):
        with self.assertRaisesRegex(Error,'E_PARSE'):build('main() returns r:int { r=; }')
    def test_arity(self):
        with self.assertRaisesRegex(Error,'E_TYPE'):build('f(n:int) returns r:int {r=n;} main() returns r:int {r=f();}')
    def test_tuple(self):
        with self.assertRaisesRegex(Error,'E_TUPLE'):build('f() returns a:int,b:int {a=1;b=2;} main() returns r:int {r=f();}')
    def test_immutable_scalar(self):
        with self.assertRaisesRegex(Error,'E_READONLY'):build('main(n:int) returns r:int {n=1;r=n;}')
    def test_inference(self):self.assertEqual(execute(build('main() returns r:int {a=2; a=a+3; r=a;}'),'main',[]),5)
    def test_shortcircuit(self):
        for cond in ['false and 1/0>0','true or 1/0>0','false -> 1/0>0']:
            p=build('main() returns r:int {if ('+cond+') r=1; else r=2;}');execute(p,'main',[])
    def test_division_sign(self):self.assertEqual(calc('/',-7,3),-2)
    def test_overflow(self):self.assertEqual(calc('+',2147483647,1),-2147483648)
    def test_min_literal(self):self.assertEqual(execute(build('main() returns r:int {r=-2147483648;}'),'main',[]),-2147483648)
    def test_cfg(self):
        for f in build((HERE/'examples/demo.funny').read_text())['functions']:
            bs=cfg(f);self.assertTrue(all(0<=s<len(bs) for b in bs for s in b['successors']))
    def test_assert(self):
        text=(HERE/'examples/bad_assert.funny').read_text();self.assertEqual(execute(build(text),'main',[-1]),-1)
        with self.assertRaises(AssertionError):execute(build(text,True),'main',[-1])
    def test_quantifier(self):
        s='main(a:int[]) returns r:int ensures forall(k:int | k<0 or k>=length(a) or a[k]>=r) {r=0;}'
        build(s)
        with self.assertRaisesRegex(Error,'E_RUNTIME_QUANTIFIER'):build(s,True)
    def test_formula(self):
        s='positive(x:int) => x>0 main(n:int) requires positive(n) returns r:int {r=n;}'
        self.assertEqual(execute(build(s,True),'main',[1]),1)
        with self.assertRaises(AssertionError):execute(build(s,True),'main',[-1])
    def test_cp_structure(self):
        b=emit_class(build((HERE/'examples/tuple.funny').read_text()),'Demo');p=10;count=struct.unpack_from('>H',b,8)[0];refs=[]
        for index in range(1,count):
            tag=b[p];p+=1
            if tag==1:n=struct.unpack_from('>H',b,p)[0];p+=2+n
            elif tag==3:p+=4
            elif tag in (7,8):refs.append(struct.unpack_from('>H',b,p)[0]);p+=2
            elif tag in (10,12):refs.extend(struct.unpack_from('>HH',b,p));p+=4
            else:self.fail('bad constant tag '+str(tag))
        self.assertTrue(all(0<i<count for i in refs));self.assertEqual(struct.unpack_from('>H',b,p)[0],0x31)

@unittest.skipUnless(shutil.which('java') and shutil.which('javac'),'JDK unavailable: JVM NOT TESTED')
class JVMTests(unittest.TestCase):
    def run_cli(self,file,fn,args,extra=()):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        return subprocess.run([sys.executable,str(HERE/'funny.py'),'run',str(HERE/'examples'/file),'--out',d.name,'--function',fn,'--args',json.dumps(args),*extra],text=True,capture_output=True,timeout=90)
    def test_positive(self):
        for file,fn,args,want in cases():
            for extra in [(),('--no-opt',)]:
                with self.subTest(file=file,fn=fn,extra=extra):
                    p=self.run_cli(file,fn,args,extra);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout),want)
    def test_exceptions(self):
        for file,args,exc in [('divzero.funny',[0],'ArithmeticException'),('bounds.funny',[[1]],'ArrayIndexOutOfBoundsException')]:
            for extra in [(),('--no-opt',)]:
                p=self.run_cli(file,'main',args,extra);self.assertNotEqual(p.returncode,0);self.assertIn(exc,p.stderr)
    def test_runtime_asserts(self):
        a=self.run_cli('bad_assert.funny','main',[-1]);self.assertEqual(a.returncode,0,a.stderr)
        b=self.run_cli('bad_assert.funny','main',[-1],('--runtime-asserts',));self.assertNotEqual(b.returncode,0);self.assertIn('AssertionError',b.stderr)
if __name__=='__main__':unittest.main(verbosity=2)
