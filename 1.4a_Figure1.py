# -*- coding: utf-8 -*-
#%% Figure 1. Heat-related mortality and AC protection
from pathlib import Path
import runpy,sys
H=Path(__file__).resolve().parent
if str(H) not in sys.path:sys.path.insert(0,str(H))
runpy.run_path(str(H/'figure1_plotting.py'),run_name='__main__')
