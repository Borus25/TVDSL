"""CLI stages: tokens, ast, tac, cfg, opt, compile, run. All paths relative to caller."""
import argparse,json,sys,subprocess,shutil,copy,os
from pathlib import Path
from frontend import Parser,Check,Error,lex
from ir import Generator,optimize,dot
from jvm import emit_class
HERE=Path(__file__).resolve().parent
def runtime(out):
    if not shutil.which('javac'):raise Error('E_TOOL: JDK javac not found; install JDK 8+ and add bin to PATH')
    p=subprocess.run(['javac','-encoding','UTF-8','-source','8','-target','8','-d',str(out)]+[str(p) for p in sorted((HERE/'runtime').glob('*.java'))],text=True,capture_output=True,timeout=60)
    if p.returncode:raise Error('E_JAVAC: '+p.stderr)
def pipeline(path,checks=False):
    src=Path(path).read_text(encoding='utf-8-sig');p=Check(Parser(src).program()).run();return src,p,Generator(p,checks).build()
def main(argv=None):
    ap=argparse.ArgumentParser(description='Funny compiler: direct class-file generation')
    ap.add_argument('stage',choices=['tokens','ast','tac','cfg','opt','compile','run'])
    ap.add_argument('source');ap.add_argument('--out',default='build');ap.add_argument('--class-name',default='FunnyModule')
    ap.add_argument('--function',default='main');ap.add_argument('--args',default='[]');ap.add_argument('--no-opt',action='store_true')
    ap.add_argument('--runtime-asserts',action='store_true');a=ap.parse_args(argv)
    try:
        src=Path(a.source).read_text(encoding='utf-8-sig')
        if a.stage=='tokens':print(json.dumps([t.__dict__ for t in lex(src)],indent=2));return 0
        p=Check(Parser(src).program()).run()
        if a.stage=='ast':print(json.dumps(p,indent=2,ensure_ascii=False));return 0
        ir=Generator(p,a.runtime_asserts).build()
        if a.stage=='tac':print(json.dumps(ir,indent=2));return 0
        if a.stage=='cfg':
            for f in ir['functions']:print(dot(f))
            return 0
        opt=copy.deepcopy(ir);opt['functions']=[optimize(f) for f in ir['functions']]
        if a.stage=='opt':print(json.dumps(opt,indent=2));return 0
        bytecode=emit_class(ir if a.no_opt else opt,a.class_name)
        out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
        (out/(a.class_name+'.class')).write_bytes(bytecode)
        for name,obj in [('ast',p),('ir_before',ir),('ir_after',opt)]:
            (out/(name+'.json')).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        for i,f in enumerate(opt['functions']):(out/f'cfg_{i}.dot').write_text(dot(f),encoding='utf-8')
        if a.stage=='compile':print(str(out/(a.class_name+'.class')));return 0
        if not shutil.which('java'):raise Error('E_TOOL: java not found; install JDK 8+')
        runtime(out)
        p=subprocess.run(['java','-Xverify:all','-cp',str(out),'FunnyRunner',a.class_name,a.function,a.args],timeout=30)
        return p.returncode
    except (Error,OSError,ValueError,RecursionError,subprocess.TimeoutExpired) as e:
        print(str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
