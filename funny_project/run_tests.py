"""Strict acceptance runner: missing JDK is NOT a successful final acceptance."""
import argparse,json,unittest,shutil,sys,io
from pathlib import Path
HERE=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser();p.add_argument('--allow-no-java',action='store_true');a=p.parse_args()
    suite=unittest.defaultTestLoader.discover(str(HERE/'tests'));buf=io.StringIO()
    result=unittest.TextTestRunner(stream=buf,verbosity=2).run(suite);log=buf.getvalue();sys.stdout.write(log)
    has_jdk=bool(shutil.which('java') and shutil.which('javac'))
    report={'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),
            'jvm_status':'passed' if has_jdk and result.wasSuccessful() else 'failed' if has_jdk else 'not_run',
            'acceptance_passed':bool(has_jdk and result.wasSuccessful()),'python_tests_ok':result.wasSuccessful()}
    out=HERE/'generated';out.mkdir(exist_ok=True);(out/'tests.json').write_text(json.dumps(report,indent=2)+'\n');(out/'tests.log').write_text(log)
    if not result.wasSuccessful():return 1
    if not has_jdk and not a.allow_no_java:return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
