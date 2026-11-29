"""Run the offline regression suites with explicit UTF-8."""
import argparse, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--browser',action='store_true');a=p.parse_args()
cmd=[sys.executable,'-X','utf8','-m','unittest','-v','test_telegram_offline','test_mission_control_offline','test_diagnostics_offline','test_operational_intelligence','test_quality_assurance']
rc=subprocess.call(cmd,cwd=ROOT)
if rc==0 and a.browser: rc=subprocess.call([sys.executable,'-X','utf8','test_executive_browser_offline.py'],cwd=ROOT)
if rc==0: print('QA OFFLINE OK'+(' + BROWSER' if a.browser else ' (browser nao executado)'))
sys.exit(rc)
