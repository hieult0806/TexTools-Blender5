import bpy

from . import utilities_color
from . import utilities_ui
from .settings import tt_settings, prefs


gamma = 2.2


class op(bpy.types.Operator):
	bl_idname = "uv.textools_color_assign"
	bl_label = "Assign Color"
	bl_description = "Assign color to selected Objects or faces in Edit Mode"
	bl_options = {'UNDO'}

	index: bpy.props.IntProperty(description="Color Index", default=0)

	@classmethod
	def poll(cls, context):
		if bpy.context.area.ui_type != 'UV':
			return False
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object not in bpy.context.selected_objects:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		return True

	def execute(self, context):
		assign_color(self, context, self.index)
		return {'FINISHED'}


def assign_color(self, context, index):
	selected_obj = bpy.context.selected_objects.copy()

	previous_mode = 'OBJECT'
	if len(selected_obj) == 1:
		previous_mode = bpy.context.active_object.mode

	for obj in selected_obj:
		# Select object
		bpy.ops.object.mode_set(mode='OBJECT')
		bpy.ops.object.select_all(action='DESELECT')
		obj.select_set(True)
		bpy.context.view_layer.objects.active = obj

		# Enter Edit mode
		bpy.ops.object.mode_set(mode='EDIT')

		if previous_mode == 'OBJECT':
			bpy.ops.mesh.select_all(action='SELECT')
		
		if tt_settings().color_assign_mode == 'MATERIALS':
			# Verify material slots
			for _ in range(index+1):
				if index >= len(obj.material_slots):
					bpy.ops.object.material_slot_add()

			utilities_color.assign_slot(obj, index)

			# Assign to selection
			obj.active_material_index = index
			bpy.ops.object.material_slot_assign()

		else:  # mode == VERTEXCOLORS
			color = utilities_color.get_color(index)
			r, g, b = color[0], color[1], color[2]
			if prefs().bool_color_id_vertex_color_gamma:
				# Optional gamma for visual consistency (legacy TexTools preference)
				r = pow(r, 1/gamma); g = pow(g, 1/gamma); b = pow(b, 1/gamma)
			rgba = (r, g, b, 1.0)

			# Write the color into a corner color attribute for the selected faces.
			# Done in OBJECT mode through the mesh data API rather than a bmesh edit
			# session: repeatedly editing the edit-mesh + active color attribute and
			# triggering a redraw could crash Blender. The linear `.color` setter stores
			# the matching sRGB bytes, so the result matches the chosen swatch. Replaces
			# bpy.ops.paint.vertex_color_set() + brush.color, broken since Blender 5.0.
			bpy.ops.object.mode_set(mode='OBJECT')   # flush edit selection to polygons
			me = obj.data
			# Storage type is user-selectable: 'FLOAT_COLOR' (Color, 32-bit linear) or
			# 'BYTE_COLOR' (Byte Color, 8-bit sRGB). Re-create the layer when its type
			# no longer matches the chosen one.
			want_type = tt_settings().vertex_color_type
			ca = me.color_attributes.get('TexTools_colorID')
			if ca is not None and (ca.data_type != want_type or ca.domain != 'CORNER'):
				me.color_attributes.remove(ca)
				ca = None
			if ca is None:
				ca = me.color_attributes.new(name='TexTools_colorID', type=want_type, domain='CORNER')
			idx = me.color_attributes.find('TexTools_colorID')
			me.color_attributes.active_color_index = idx
			me.color_attributes.render_color_index = idx
			for poly in me.polygons:
				if poly.select:
					for li in poly.loop_indices:
						ca.data[li].color = rgba
			me.update()

	# restore mode
	bpy.ops.object.mode_set(mode='OBJECT')
	bpy.ops.object.select_all(action='DESELECT')
	for obj in selected_obj:
		obj.select_set(True)
	bpy.ops.object.mode_set(mode=previous_mode)

	# Show Material or Data Tab
	utilities_color.update_properties_tab()

	# Change View mode
	utilities_color.update_view_mode()
