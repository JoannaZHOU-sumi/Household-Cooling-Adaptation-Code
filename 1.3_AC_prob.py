# -*- coding: utf-8 -*-

from pathlib import Path
import sys,importlib
CODE_DIR=Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:sys.path.insert(0,str(CODE_DIR))
import heat_health_workflow as hh
hh=importlib.reload(hh)


q=hh.prepare_counties()
hh.save(q[['SSP','mcode','P_2014','P_2060']],'inputs/AC_parameters.csv')
