"""Runs the existing HW tests without modifying fixtures or expectations."""
import argparse,sys,subprocess,json,hashlib
from pathlib import Path

def snapshot(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for d in root.glob('HW0*/tests') for p in d.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
def main():
    p=argparse.ArgumentParser();p.add_argument('--homeworks',default='../homeworks');a=p.parse_args();root=Path(a.homeworks).resolve()
    if not root.is_dir():raise SystemExit('homeworks directory not found')
    commands={'HW01':['main.py','test'],'HW02':['main.py','--test'],'HW03':['run_tests.py'],'HW04':['run_tests.py'],'HW05':['run_tests.py'],'HW06':['run_examples.py']}
    before=snapshot(root);rows=[];out=Path('generated/regression');out.mkdir(parents=True,exist_ok=True)
    for name,args in commands.items():
        d=root/name
        if not (d/args[0]).is_file():rows.append(dict(hw=name,status='missing'));continue
        result=subprocess.run([sys.executable,*args],cwd=d,text=True,capture_output=True,timeout=180)
        (out/(name+'.log')).write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
        rows.append(dict(hw=name,status='passed' if result.returncode==0 else 'failed',exit=result.returncode))
    unchanged=before==snapshot(root);report=dict(results=rows,test_inputs_unchanged=unchanged)
    (out/'results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    return 0 if unchanged and all(r['status']=='passed' for r in rows) else 1
if __name__=='__main__':raise SystemExit(main())
