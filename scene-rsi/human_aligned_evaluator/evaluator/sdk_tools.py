"""Small fixed tool registration in the existing Claude Agent SDK loop."""
import base64
import json
from pathlib import Path
import anyio
from claude_agent_sdk import tool,create_sdk_mcp_server
from tools import execute,load

SCHEMAS={
 'inspect_scene':{'limit':{'type':'integer','minimum':1,'maximum':120},'name_contains':{'type':'string'}},
 'inspect_object':{'object_id':{'type':'string'},'object_ids':{'type':'array','items':{'type':'string'}}},
 'inspect_material':{'object_id':{'type':'string'},'material_id':{'type':'string'}},
 'render_view':{'view':{'enum':['original','overall','front','side','top']},'object_ids':{'type':'array','items':{'type':'string'}},'hide_object_ids':{'type':'array','items':{'type':'string'}},'isolate':{'type':'boolean'}},
 'render_closeup':{'object_ids':{'type':'array','minItems':1,'items':{'type':'string'}},'isolate':{'type':'boolean'},'hide_object_ids':{'type':'array','items':{'type':'string'}}},
 'measure_relation':{'object_a':{'type':'string'},'object_b':{'type':'string'}}}
DESCRIPTIONS={
 'inspect_scene':'Inspect current immutable Student scene overview, stable object IDs, instances, visibility, materials, cameras and lights; name filter/pagination limit avoid dumping all geometry.',
 'inspect_object':'Inspect evaluated object or caller-proposed object group transforms, local/world bounding dimensions, evaluated geometry and modifiers. Not semantic furniture dimensions.',
 'inspect_material':'Inspect actual bindings, node connections, image/procedural textures and important parameters. Missing files explicit; actual image needed for appearance.',
 'render_view':'Generate a real original or temporary diagnostic view and return its PNG as model-visible image content. Objects/occluders remain unless explicitly requested. At most4 extra views.',
 'render_closeup':'Generate a real closeup of specified stable object IDs, preserving material/lighting; optional isolation is explicitly disclosed. Returns image content.',
 'measure_relation':'Measure origins and world-axis bounding volumes of two stable IDs. Bounding overlap is not penetration, separation not exact surface contact; semantic relation remains unknown.'}

def make_server():
    tools=[]
    for operation,properties in SCHEMAS.items():
        schema={'type':'object','properties':properties,'additionalProperties':False}
        if operation=='measure_relation':schema['required']=['object_a','object_b']
        if operation=='render_closeup':schema['required']=['object_ids']
        def handler_for(name):
            async def handler(arguments):
                context=load('/inputs/evaluator_context.json')
                record=await anyio.to_thread.run_sync(lambda:execute(name,arguments,context))
                content=[{'type':'text','text':json.dumps({'evidence_id':record['id'],'status':record['status'],'result':record['result'],'files':record['files']},ensure_ascii=False)}]
                if record['image_path']:
                    content.append({'type':'image','data':base64.b64encode(Path(record['image_path']).read_bytes()).decode(),'mimeType':'image/png'})
                return {'content':content,'is_error':record['status'] in ['failed','timeout','budget_exhausted']}
            return handler
        tools.append(tool(operation,DESCRIPTIONS[operation],schema)(handler_for(operation)))
    return create_sdk_mcp_server(name='checks',version='0.1.0',tools=tools)
