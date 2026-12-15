import numpy
try:
    import maya.api.OpenMaya as om
    from maya import cmds as cmds
except:
    pass

def blender_to_maya(vtx_buf, idx_buf, obj_name: str):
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

    existing = cmds.ls(obj_name, long=True, type="transform")
    if existing:
        cmds.delete(existing)

    pth = om.MFnDagNode(node).fullPathName()
    if cmds.nodeType(pth) == "mesh":
        pth = cmds.listRelatives(pth, parent=True, fullPath=True)[0]
    tr_name = cmds.rename(pth, obj_name)
    shape = cmds.listRelatives(tr_name, shapes=True, fullPath=True)[0]
    cmds.rename(shape, tr_name + "Shape")

    cmds.sets(
        tr_name,
        e=True,
        forceElement="initialShadingGroup"
    )
    cmds.refresh(force=True) 
    print(f"Created : {tr_name}")