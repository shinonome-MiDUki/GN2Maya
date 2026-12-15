import bpy
import numpy
try:
    import maya.api.OpenMaya as om
    from maya import cmds as cmds
except:
    pass


def get_mesh_buffers(obj: bpy.types.Object):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph=depsgraph)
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

def blender_to_maya(vtx_buf, idx_buf):
    def vec_convert_b2m(vec):
        return numpy.stack(
            [vec[:, 0],
            vec[:, 2],
            -vec[:, 1]],
            axis=1
        )
    pos = vec_convert_b2m(vtx_buf[:, 0:3])
    nrm = vec_convert_b2m(vtx_buf[:, 3:6])
    uv = vtx_buf[:, 6:8]

    upos, pinv = numpy.unique(
        numpy.round(pos, 5), axis=0, return_inverse=True
    )
    pinv = pinv.reshape(-1)
    conn = pinv[idx_buf]
    tris_count = len(idx_buf) // 3

    upos4 = numpy.hstack(
        [upos, numpy.ones((len(upos), 1), numpy.float32)]
    )
    pts = om.MFloatPointArray(upos4.tolist())
    counts = om.MIntArray([3] * tris_count)
    connects = om.MIntArray(conn.tolist())
    fn = om.MFnMesh()
    node = fn.create(pts, counts, connects)

    fn.setUVs(
        om.MFloatArray(uv[:, 0].tolist()),
        om.MFloatArray(uv[:, 1].tolist())
    )
    fn.assignUVs(counts, om.MIntArray(idx_buf.tolist()))

    fnorm = om.MFloatVectorArray(
        [om.MFloatVector(*n) for n in nrm[idx_buf].tolist()]
    )
    face_ids = om.MIntArray(
        numpy.repeat(numpy.arange(tris_count), 3).tolist()
    )
    fn.setFaceVertexNormals(fnorm, face_ids, connects)

    existing = cmds.ls("Test", long=True, type="transform")
    if existing:
        cmds.delete(existing)

    pth = om.MFnDagNode(node).fullPathName()
    if cmds.nodeType(pth) == "mesh":
        pth = cmds.listRelatives(pth, parent=True, fullPath=True)[0]
    tr_name = cmds.rename(pth, "Test")
    shape = cmds.listRelatives(tr_name, shapes=True, fullPath=True)[0]
    cmds.rename(shape, tr_name + "Shape")

    cmds.sets(
        tr_name,
        e=True,
        forceElement="initialShadingGroup"
    )
    cmds.refresh(force=True) 
    print(f"Created : {tr_name}")


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath="/Users/shiinaayame/Documents/GN2Maya/test.blend")

    obj = bpy.data.objects.get("Cubic")

    if obj:
        for mod in obj.modifiers:
            if mod.type == 'NODES':
                node_group = mod.node_group
                print(f"modifier name: {mod.name}")
                print(f"node gp name: {node_group.name if node_group else 'Unspec'}")
            else:
                print("Not found")
                exit()

    do_continue = input("Continue?") in ["Y", "y"]
    while do_continue:
        c = node_group.nodes["Grid"].inputs[1].default_value
        node_group.nodes["Grid"].inputs[0].default_value = c + 2
        node_group.nodes["Grid"].inputs[1].default_value = c + 2
        buf = get_mesh_buffers(obj=obj)
        print(len(buf[0]))
        print("added !")
        blender_to_maya(
            vtx_buf=buf[0],
            idx_buf=buf[1]
        )
        do_continue = input("Continue?") in ["Y", "y"]
    # bpy.data.node_groups["Geometry Nodes"].nodes["Grid"].inputs[1].default_value = 10

    bpy.ops.wm.save_mainfile()

    # obj = bpy.context.active_object