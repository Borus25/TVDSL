"""Reproducible defense, no shell-specific quoting; stops at the first unexpected result."""
import sys,subprocess,json,argparse,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--python-only',action='store_true');a=ap.parse_args()
    py=sys.executable;source='examples/demo.funny';out='build/demo'
    def run(args,success=True,contains=None):
        print('\n$ '+' '.join(str(x) for x in args),flush=True)
        p=subprocess.run(args,cwd=HERE,text=True,capture_output=True,timeout=120)
        print(p.stdout,end='');print(p.stderr,end='',file=sys.stderr)
        if (p.returncode==0)!=success:raise SystemExit('Unexpected exit '+str(p.returncode))
        if contains and contains not in p.stderr:raise SystemExit('Missing expected diagnostic: '+contains)
    for stage in ['tokens','ast','tac','cfg','opt','compile']:
        run([py,'funny.py',stage,source,'--out',out,'--class-name','Demo'])
    run([py,'funny.py','ast','examples/bad_type.funny'],False,'E_TYPE')
    run([py,'funny.py','ast','examples/bad_parameter.funny'],False,'E_READONLY')
    if a.python_only:
        print('JVM stages NOT RUN (--python-only). Not final acceptance.');return
    if not shutil.which('java') or not shutil.which('javac'):raise SystemExit('JDK required: no JVM demonstration was performed')
    run([py,'funny.py','run',source,'--out',out,'--class-name','Demo','--args','[20]','--runtime-asserts'])
    run(['javap','-c','-classpath',out,'Demo'])
    for file,args in [('arrays','[[7,8]]'),('tuple','[17,5]'),('factorial','[6]')]:
        run([py,'funny.py','run','examples/'+file+'.funny','--args',args,'--function','fact' if file=='factorial' else 'main'])
    for file,args,exc in [('divzero','[0]','ArithmeticException'),('bounds','[[1]]','ArrayIndexOutOfBoundsException')]:
        run([py,'funny.py','run','examples/'+file+'.funny','--args',args],False,exc)
    run([py,'funny.py','run','examples/bad_assert.funny','--args','[-1]'])
    run([py,'funny.py','run','examples/bad_assert.funny','--args','[-1]','--runtime-asserts'],False,'AssertionError')
if __name__=='__main__':main()
