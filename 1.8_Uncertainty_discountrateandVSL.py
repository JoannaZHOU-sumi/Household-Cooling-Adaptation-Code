# -*- coding: utf-8 -*-

from pathlib import Path
import sys,importlib
CODE_DIR=Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:sys.path.insert(0,str(CODE_DIR))
import heat_health_workflow as hh
hh=importlib.reload(hh)


for CASE in ['M1','M2','S1']:
    hh.save(hh.get_table(CASE,'supplement_cost_VSL_sensitivity'),f'{CASE}/discount_VSL_inputs.csv')
