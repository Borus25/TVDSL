"""Actual API integration with existing HW04/ir.py; no modification of HW04."""
import importlib.util,sys,json,argparse
from pathlib import Path
from funny import pipeline
from ir import cfg

def main():
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--hw4-dir',default='../homeworks/HW04');a=p.parse_args()
    path=Path(a.hw4_dir).resolve()/'ir.py'
    spec=importlib.util.spec_from_file_location('original_hw4_ir',path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    _,_,program=pipeline(a.source);report=[]
    for fn in program['functions']:
        # HW04 CFG uses only labels, terminators and branch targets; extra tuple op is a normal instruction.
        original=m.cfg(fn);local=cfg(fn)
        key=lambda bs:[(b['start'],b['end'],b['successors']) for b in bs]
        if key(original)!=key(local):raise SystemExit('CFG mismatch: '+fn['name'])
        report.append(dict(function=fn['name'],blocks=len(original),matches=True))
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
