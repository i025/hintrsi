"""Index original object transforms and material slots from pre-render Blender queries."""
import json
from pathlib import Path
from create_samples_config import SCENES
HERE=Path(__file__).resolve().parent
records=[]
for category, source, obj, split in SCENES:
    entries=[]
    for line in (HERE/(category+'_inspection.log')).read_text().splitlines():
        if line.startswith('{'):
            value=json.loads(line)
            if value.get('name')==obj: entries.append(value)
    assert len(entries)==1
    records.append({'source_scene':source.name,'selected_object':obj,'pre_render_query':str(HERE/(category+'_inspection.log')),'original_object':entries[0]})
(HERE/'source_object_index.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps(records,indent=2))
