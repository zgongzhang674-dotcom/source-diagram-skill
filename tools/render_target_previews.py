"""Render scientific PDFs at 96 dpi for a small-size screen inspection.

Physical print dimensions are checked from PDF points; screen calibration varies.
"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'submission/scripts'))
from common import pdf_module
for path in (ROOT/'drafts/conditional-mechanism/figure.pdf',ROOT/'drafts/paper-redraw/figure.pdf'):
    with pdf_module().open(path) as pdf:
        pdf[0].get_pixmap(dpi=96).save(path.with_name('figure-96dpi-preview.png'))
