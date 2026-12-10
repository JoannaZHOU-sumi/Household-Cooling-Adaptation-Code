# -*- coding: utf-8 -*-
#%% Figure 1 sensitivity maps
from pathlib import Path
import runpy,sys
H=Path(__file__).resolve().parent
if str(H) not in sys.path:sys.path.insert(0,str(H))
runpy.run_path(str(H/'figure1_sensitivity_maps.py'),run_name='__main__')
