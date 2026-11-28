"""Record objective properties of existing outputs, not human quality judgments."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
rows=json.loads((HERE/'render_manifest.json').read_text())
report=[]
for row in rows:
    out=Path(row['output'])
    image=out/'render.png'
    blend=out/'scene.blend'
    base=out.parent/'base'/'render.png'
    info={'scene':row['scene'],'variant':row['variant'],'returncode':row['status'],'image_exists':image.is_file(),'blend_exists':blend.is_file(),'metadata_exists':(out/'metadata.json').is_file()}
    if image.exists() and base.exists():
        a=np.asarray(Image.open(image).convert('RGB'),dtype=np.int16)
        b=np.asarray(Image.open(base).convert('RGB'),dtype=np.int16)
        d=np.abs(a-b)
        info.update({'resolution':[int(a.shape[1]),int(a.shape[0])], 'mean_abs_rgb_difference_vs_base_0_255':round(float(d.mean()),4),'fraction_pixels_rgb_max_difference_over_8':round(float(np.any(d>8,axis=2).mean()),6)})
    report.append(info)
(HERE/'sample_audit.json').write_text(json.dumps({'note':'Pixel differences describe rendered files, not fidelity or quality judgments.','samples':report},indent=2)+'\n')
print(json.dumps(report,indent=2))
