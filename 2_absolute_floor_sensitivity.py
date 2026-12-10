# -*- coding: utf-8 -*-
#%% Repeat the analysis with temperature floors of 21°C and 23°C
from pathlib import Path
import os,sys,subprocess
H=Path(__file__).resolve().parent;B=H.parent
for floor in [21,23]:
    env=os.environ.copy();env['HEAT_HEALTH_FLOOR_C']=str(floor)
    env['HEAT_HEALTH_OUTPUT_ROOT']=str(B/'results'/f'sensitivity_floor{floor}')
    subprocess.run([sys.executable,'-X','utf8','-u',str(H/'1.4_deaths.py')],env=env,check=True)
