"""Read-only posthoc check of a saved controlled scene."""
import bpy
import json
import os
images=[]
for image in bpy.data.images:
    if image.source == 'FILE' and image.filepath and not image.packed_file:
        path=bpy.path.abspath(image.filepath, library=image.library)
        images.append({'path':path,'exists':os.path.exists(path)})
print('CHECK_SCENE_JSON '+json.dumps({'object_count':len(bpy.data.objects),'camera':bpy.context.scene.camera.name if bpy.context.scene.camera else None,'external_images':images}))
