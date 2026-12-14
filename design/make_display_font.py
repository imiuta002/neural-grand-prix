"""Subset the OFL Noto Sans SC variable master, if rebuilding the poster lettering."""
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from pathlib import Path
import os
f=TTFont(os.getenv('SC_FONT','build/SC.ttf'))
chars=''.join(set(q for q in Path('design/poster.html').read_text() if ord(q)>127))
sub=subset.Subsetter();sub.populate(text=chars);sub.subset(f)
instantiateVariableFont(f,{'wght':900},inplace=True)
f.flavor='woff2';f.save('design/print.woff2')
