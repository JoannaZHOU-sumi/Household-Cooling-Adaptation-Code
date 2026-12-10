"""Muted operation palettes; finer percentage bins from 60% to 100%."""
from matplotlib import colors

BENEFIT_BOUNDS=[0.,.2,.4,.6,.7,.8,.9,1.]
STRICT_COLORS=['#C5A5A2','#D5BFB4','#E3DDCA','#C6CFB9','#A5B8A9','#7D9D93','#4F7A72']
ALLRISK_COLORS=['#E7EBEE','#D6DFE4','#BECED6','#A0BBC8','#779EAF','#4B8097','#285E78']
STRICT_CMAP=colors.ListedColormap(STRICT_COLORS,name='muted_strict26')
ALLRISK_CMAP=colors.ListedColormap(ALLRISK_COLORS,name='muted_allrisk')
BENEFIT_NORM=colors.BoundaryNorm(BENEFIT_BOUNDS,7,clip=True)
SD_BOUNDS=[0,1,2.5,5,10,20,30,50,75]
SD_CMAP=colors.ListedColormap(['#F7F7F5','#E7EBEB','#D2DCDE','#B4C6CB',
    '#8DA7B2','#6C8A9A','#4C6A7D','#2E4D62'],name='county_model_SD')
SD_NORM=colors.BoundaryNorm(SD_BOUNDS,8,clip=True)
