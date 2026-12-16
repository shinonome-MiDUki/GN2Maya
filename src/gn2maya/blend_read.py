from pathlib import Path
from typing import Literal, Any
import json

import bpy
import numpy
try:
    from maya import cmds as cmds
except:
    pass

from gn2maya.maya_commute import blender_to_maya

class BlenderOperator:
    def __init__(self):
        self.file_path: Path = None
        self.obj: bpy.types.Object = None 
        self.gn_tree: bpy.types.GeometryNodeTree = None

    def get_mesh_buffers(self):
        if self.obj is None:
            return
        
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = self.obj.evaluated_get(depsgraph=depsgraph)
        eval_mesh = eval_obj.to_mesh()

        try:
            eval_mesh.calc_loop_triangles()
            loops_count = len(eval_mesh.loops)
            tris_count = len(eval_mesh.loop_triangles)
            vert_count = len(eval_mesh.vertices)

            co = numpy.empty(vert_count * 3, numpy.float32)
            eval_mesh.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)

            loop_vidx = numpy.empty(loops_count, numpy.int32)
            eval_mesh.loops.foreach_get("vertex_index", loop_vidx)
            pos = co[loop_vidx]

            nrm = numpy.empty(loops_count * 3, numpy.float32)
            eval_mesh.corner_normals.foreach_get("vector", nrm)
            nrm = nrm.reshape(-1, 3)
            
            uv_layer = eval_mesh.uv_layers.active
            if uv_layer:
                uv = numpy.empty(loops_count * 2, numpy.float32)
                uv_layer.uv.foreach_get("vector", uv)
                uv = uv.reshape(-1, 2)
            else:
                uv = numpy.zeros((loops_count, 2), numpy.float32)

            tri_loops = numpy.empty(tris_count  * 3, numpy.int32)
            eval_mesh.loop_triangles.foreach_get("loops", tri_loops)

            interleaved = numpy.hstack([pos, nrm, uv])
            vtx_buf, inverse = numpy.unique(
                interleaved, axis=0, return_inverse=True
            )
            vtx_buf = vtx_buf.astype(numpy.float32)
            idx_buf = inverse.reshape(-1)[tri_loops].astype(numpy.uint32)

            return vtx_buf, idx_buf
        finally:
            eval_obj.to_mesh_clear()

    def get_gn2maya_params(
            self, obj_name: str, gn_name
            ) -> dict[str, dict[Literal["node", "input_idx"], Any]]:
        config_text_block = bpy.data.texts.get("GN2Maya_config").as_string()
        config_dict = json.loads(config_text_block)
        return config_dict.get("objects", {}).get(obj_name, {}).get(gn_name, {})

    def get_gn2maya_gnlist(self, obj_name: str) -> list[str]:
        config_text_block = bpy.data.texts.get("GN2Maya_config").as_string()
        config_dict = json.loads(config_text_block)
        return [x for x in config_dict.get("objects", {}).get(obj_name, {})]

    def get_gn2maya_objlist(self) -> list[str]:
        config_text_block = bpy.data.texts.get("GN2Maya_config").as_string()
        config_dict = json.loads(config_text_block)
        return [x for x in config_dict.get("objects", {})]

    def set_object(self, obj_name):
        self.obj = bpy.data.objects.get(obj_name)

    def set_gn(self, gn_name):
        if self.obj is None:
            return
        self.gn_tree = next(
            (
                mod.node_group for mod in self.obj.modifiers
                if mod.type == 'NODES' and mod.node_group and mod.node_group.name == gn_name
            ),
            None
        )

    def modify_node(self, node_name: str, param_idx: int, val_idx: int, is_out: bool, val: Any):
        val = float(val)
        if is_out:
            if val_idx == -1:
                self.gn_tree.nodes[node_name].outputs[param_idx].default_value = val
            else:
                self.gn_tree.nodes[node_name].outputs[param_idx].default_value[val_idx] = val
        else:
            if val_idx == -1:
                self.gn_tree.nodes[node_name].inputs[param_idx].default_value = val
            else:
                self.gn_tree.nodes[node_name].inputs[param_idx].default_value[val_idx] = val
        buf = self.get_mesh_buffers()
        print(len(buf[0]))
        print("----------")
        blender_to_maya(
            vtx_buf=buf[0], idx_buf=buf[1], obj_name=self.obj.name
        )

    def get_node_val(self, node_name: str, param_idx: int, is_out: bool, val_idx: int):
        if is_out:
            if val_idx == -1:
                val = self.gn_tree.nodes[node_name].outputs[param_idx].default_value
            else:
                val = self.gn_tree.nodes[node_name].outputs[param_idx].default_value[val_idx]
        else:
            if val_idx == -1:
                val = self.gn_tree.nodes[node_name].inputs[param_idx].default_value
            else:
                val = self.gn_tree.nodes[node_name].inputs[param_idx].default_value[val_idx]
        return val

    def load_blend(self, blend_file_path: Path):
        self.file_path = blend_file_path
        bpy.ops.wm.open_mainfile(filepath=str(blend_file_path))

    def save_blend(self, ):
        bpy.ops.wm.save_mainfile()