# -*- coding: utf-8 -*-

from pathlib import Path
import sys,subprocess
H=Path(__file__).resolve().parent
SCRIPTS=['1.1._final_heatwave_calculation_0615.py', '1.2_dataset_for_heat_exposure.py', '1.3_AC_prob.py', '1.4_deaths.py', '1.5_ACquantity.py', '1.6_TSCandVSL.py', '1.6_TSCandVSLwithProv.py', '1.7_JustTryforAdjustedVSL.py', '1.8_Uncertainty_ACprotectionrate.py', '1.8_Uncertainty_discountrateandVSL.py']
for script in SCRIPTS:
    print('RUN',script,flush=True)
    subprocess.run([sys.executable,'-X','utf8','-u',str(H/script)],check=True,cwd=H)
print('All local calculation stages finished.',flush=True)
