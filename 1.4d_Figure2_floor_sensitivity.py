# -*- coding: utf-8 -*-
#%% Figure 2b. Sensitivity to the temperature floor
from pathlib import Path
import sys
CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))
from figure2_floor_sensitivity import main
main()
