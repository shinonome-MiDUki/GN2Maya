import json
import bpy

# Stores the mouse cursor position (in region coordinates) at the moment of right-click
_rmb_pos = {"x": 0, "y": 0}


class GN2MAYA_OT_record_rmb(bpy.types.Operator):
    """Record the right-click mouse position and pass the event through to open the context menu"""
    bl_idname = "gn2maya.record_rmb"
    bl_label = "Record RMB Position"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        _rmb_pos["x"] = event.mouse_region_x
        _rmb_pos["y"] = event.mouse_region_y
        return {'PASS_THROUGH'}


class GN2MAYA_OT_confirm_socket_action(bpy.types.Operator):
    """Confirm parameters and save the configuration to the GN2Maya_config text block"""
    bl_idname = "gn2maya.confirm_socket_action"
    bl_label = "Confirm and Save"
    bl_options = {'INTERNAL'}

    tree_name: bpy.props.StringProperty()
    param_name: bpy.props.StringProperty()
    node_name: bpy.props.StringProperty()
    socket_idx: bpy.props.IntProperty()
    array_idx: bpy.props.IntProperty()
    is_out: bpy.props.BoolProperty()
    range_min: bpy.props.FloatProperty()
    range_max: bpy.props.FloatProperty()

    def execute(self, context):
        target_obj = context.window_manager.gn2maya_target_obj
        if not target_obj:
            self.report({'WARNING'}, "No Target Object selected")
            return {'CANCELLED'}

        param_key = self.param_name.strip()
        if not param_key:
            self.report({'WARNING'}, "Parameter name cannot be empty")
            return {'CANCELLED'}

        obj_name = target_obj.name
        tree_key = self.tree_name

        # 1. Get or create the "GN2Maya_config" text data-block
        text_name = "GN2Maya_config"
        text_block = bpy.data.texts.get(text_name)
        if text_block is None:
            text_block = bpy.data.texts.new(text_name)

        # 2. Parse existing JSON content
        raw_str = text_block.as_string().strip()
        if raw_str:
            try:
                config_dict = json.loads(raw_str)
                if not isinstance(config_dict, dict):
                    config_dict = {}
            except json.JSONDecodeError as e:
                self.report({'ERROR'}, f"Failed to parse JSON: {e}")
                return {'CANCELLED'}
        else:
            config_dict = {}

        # 3. Ensure nested hierarchy ("objects" -> Object Name -> Node Tree Name -> Parameter Name)
        objects_dict = config_dict.setdefault("objects", {})
        if not isinstance(objects_dict, dict):
            config_dict["objects"] = {}
            objects_dict = config_dict["objects"]

        obj_dict = objects_dict.setdefault(obj_name, {})
        if not isinstance(obj_dict, dict):
            objects_dict[obj_name] = {}
            obj_dict = objects_dict[obj_name]

        tree_dict = obj_dict.setdefault(tree_key, {})
        if not isinstance(tree_dict, dict):
            obj_dict[tree_key] = {}
            tree_dict = obj_dict[tree_key]

        # 4. Update parameter entry
        tree_dict[param_key] = {
            "node": self.node_name,
            "input_idx": self.socket_idx,
            "val_idx": self.array_idx,
            "range": [self.range_min, self.range_max],
            "is_out": self.is_out,
        }

        # 5. Write formatted JSON back to the text data-block
        text_block.clear()
        text_block.write(json.dumps(config_dict, indent=4, ensure_ascii=False))

        self.report(
            {'INFO'},
            f'Updated GN2Maya_config: objects["{obj_name}"]["{tree_key}"]["{param_key}"]'
        )
        return {'FINISHED'}


class GN2MAYA_OT_custom_socket_action(bpy.types.Operator):
    """Capture socket metadata and open a popup to configure target object, parameter name, and range"""
    bl_idname = "gn2maya.custom_socket_action"
    bl_label = "GN2Maya Parameter Setup"
    bl_description = "Capture socket info and configure target object, parameter name, and value range"

    tree_name: bpy.props.StringProperty(name="Node Tree")
    param_name: bpy.props.StringProperty(name="Param Name", default="")
    node_name: bpy.props.StringProperty(name="Node")
    socket_name: bpy.props.StringProperty(name="Socket")
    is_out: bpy.props.BoolProperty(name="Is Out")
    socket_idx: bpy.props.IntProperty(name="Socket Index", min=0)
    prop_id: bpy.props.StringProperty(name="Property")
    array_index: bpy.props.IntProperty(name="Array Index", default=-1, min=-1)
    range_min: bpy.props.FloatProperty(name="Min", default=0.0)
    range_max: bpy.props.FloatProperty(name="Max", default=1.0)

    @classmethod
    def poll(cls, context):
        return (
            context.area is not None
            and context.area.type == 'NODE_EDITOR'
            and getattr(context, "button_prop", None) is not None
        )

    def invoke(self, context, event):
        pointer = getattr(context, "button_pointer", None)
        prop = getattr(context, "button_prop", None)

        if not isinstance(pointer, bpy.types.NodeSocket):
            self.report({'WARNING'}, "Selected UI element is not a node socket")
            return {'CANCELLED'}

        node = pointer.node
        node_tree = node.id_data
        self.tree_name = node_tree.name if node_tree else "UnknownTree"
        self.node_name = node.name
        self.socket_name = pointer.name
        self.prop_id = prop.identifier if prop else "Unknown"

        inputs_list = list(node.inputs)
        if pointer in inputs_list:
            self.socket_idx = inputs_list.index(pointer)
            self.is_out = False
        else:
            self.socket_idx = list(node.outputs).index(pointer)
            self.is_out = True

        is_array = bool(prop and prop.is_array)
        if is_array:
            self.array_index = self._calc_array_index(context, node, pointer, prop)
        else:
            self.array_index = -1

        # Generate default parameter name from socket name and array axis
        base_name = self.socket_name.strip().lower().replace(" ", "_")
        if self.array_index >= 0:
            axis_names = ["x", "y", "z", "w"]
            suffix = f"_{axis_names[self.array_index]}" if self.array_index < len(axis_names) else f"_{self.array_index}"
            self.param_name = f"{base_name}{suffix}"
        else:
            self.param_name = base_name

        # Set default range to [current_value - 50.0, current_value + 50.0]
        current_val = 0.0
        if prop and hasattr(pointer, prop.identifier):
            raw_val = getattr(pointer, prop.identifier)
            try:
                if is_array and 0 <= self.array_index < len(raw_val):
                    current_val = float(raw_val[self.array_index])
                else:
                    current_val = float(raw_val)
            except (TypeError, ValueError):
                current_val = 0.0

        self.range_min = current_val - 50.0
        self.range_max = current_val + 50.0

        return context.window_manager.invoke_popup(self, width=340)

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager

        row_obj = layout.row()
        row_obj.prop(wm, "gn2maya_target_obj", text="Target Object")

        row_name = layout.row()
        row_name.activate_init = True
        row_name.prop(self, "param_name", text="Param Name")

        row_range = layout.row(align=True)
        row_range.label(text="Range:")
        row_range.prop(self, "range_min", text="Min")
        row_range.prop(self, "range_max", text="Max")

        row_footer = layout.row(align=True)
        op = row_footer.operator(GN2MAYA_OT_confirm_socket_action.bl_idname, text="Confirm", icon='CHECKMARK')
        op.tree_name = self.tree_name
        op.param_name = self.param_name
        op.node_name = self.node_name
        op.socket_idx = self.socket_idx
        op.array_idx = self.array_index
        op.is_out = self.is_out
        op.range_min = self.range_min
        op.range_max = self.range_max

    def execute(self, context):
        return {'FINISHED'}

    def _calc_array_index(self, context, node, socket, prop):
        """Calculate the clicked array element index from the right-click Y coordinate in View2D space"""
        region = context.region
        v2d = region.view2d
        if not v2d:
            return 0

        _, click_view_y = v2d.region_to_view(_rmb_pos["x"], _rmb_pos["y"])
        ui_scale = context.preferences.system.ui_scale
        cursor_y = node.location.y - (30.0 * ui_scale)

        for out_sock in node.outputs:
            if out_sock.enabled and not out_sock.hide:
                cursor_y -= 22.0 * ui_scale

        for in_sock in node.inputs:
            if not in_sock.enabled or in_sock.hide:
                continue

            is_expanded_array = (
                not in_sock.is_linked
                and hasattr(in_sock, "default_value")
                and getattr(in_sock.bl_rna.properties.get("default_value"), "is_array", False)
                and in_sock.type in {'VECTOR', 'ROTATION', 'MATRIX'}
            )

            if in_sock == socket and is_expanded_array:
                first_row_top = cursor_y - (20.0 * ui_scale)
                row_height = 20.0 * ui_scale
                offset_from_top = first_row_top - click_view_y
                idx = int(offset_from_top // row_height)
                return max(0, min(prop.array_length - 1, idx))

            if is_expanded_array:
                arr_len = in_sock.bl_rna.properties["default_value"].array_length
                cursor_y -= (20.0 * (1 + arr_len) + 4.0) * ui_scale
            else:
                cursor_y -= 22.0 * ui_scale

        return 0


def gn2maya_draw_context_menu(self, context):
    """Append the GN2Maya operator to the right-click button context menu in Geometry Nodes"""
    if context.area and context.area.type == 'NODE_EDITOR':
        tree = getattr(context.space_data, "edit_tree", None)
        if tree and tree.bl_idname == 'GeometryNodeTree':
            if getattr(context, "button_prop", None) is not None:
                layout = self.layout
                layout.separator()
                layout.operator(GN2MAYA_OT_custom_socket_action.bl_idname, icon='NODETREE')


classes = (
    GN2MAYA_OT_record_rmb,
    GN2MAYA_OT_confirm_socket_action,
    GN2MAYA_OT_custom_socket_action,
)

addon_keymaps = []


def register():
    bpy.types.WindowManager.gn2maya_target_obj = bpy.props.PointerProperty(
        name="Target Object",
        type=bpy.types.Object,
        description="Select a target object from the viewport or list"
    )

    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.UI_MT_button_context_menu.append(gn2maya_draw_context_menu)

    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name='Node Editor', space_type='NODE_EDITOR')
        kmi = km.keymap_items.new(GN2MAYA_OT_record_rmb.bl_idname, 'RIGHTMOUSE', 'PRESS')
        addon_keymaps.append((km, kmi))


def unregister():
    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()

    bpy.types.UI_MT_button_context_menu.remove(gn2maya_draw_context_menu)

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

    if hasattr(bpy.types.WindowManager, "gn2maya_target_obj"):
        del bpy.types.WindowManager.gn2maya_target_obj


if __name__ == "__main__":
    register()