# -*- coding: utf-8 -*-

from pathlib import Path
import sys,importlib
CODE_DIR=Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:sys.path.insert(0,str(CODE_DIR))
import heat_health_workflow as hh
hh=importlib.reload(hh)

#%% for main results, heat mortality with different level risk
#%% AC all the time on qualifying risk days (M1)
hh.calculate_variant('M1')
#%% AC strictly when Tmean >26 C (M2)
hh.calculate_variant('M2')
#%% for heatwave event with average risk, sensitivity tests
hh.calculate_legacy()
