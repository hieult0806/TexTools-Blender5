import bpy
import bmesh

from . import utilities_color
from . import utilities_bake
from . import utilities_ui
from .settings import tt_settings, prefs


gamma = 2.2



class op(bpy.types.Operator):
	bl_idname = "uv.textools_color_convert_to_vertex_colors"
	bl_label = "Pack Texture"
	bl_description = "Pack ID Colors into single texture and UVs"
	bl_options = {'REGISTER', 'UNDO'}
	
	@classmethod
	def poll(cls, context):
		if bpy.context.area.ui_type != 'UV':
			return False
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object not in bpy.context.selected_objects:
			return False
		if len(bpy.context.selected_objects) != 1:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		return True


	def execute(self, context):
		convert_vertex_colors(self, context)
		return {'FINISHED'}



def convert_vertex_colors(self, context):
	obj = bpy.context.active_object

	# Write the per-material ID colors straight into a corner color attribute in
	# OBJECT mode. Replaces bpy.ops.paint.vertex_color_set() + brush.color, which
	# no longer fills with the supplied color since Blender 5.0's brush-asset overhaul.
	if obj.mode != 'OBJECT':
		bpy.ops.object.mode_set(mode='OBJECT')

	me = obj.data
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

	for i in range(len(obj.material_slots)):
		if not obj.material_slots[i].material:
			continue
		color = utilities_color.get_color(i)
		r, g, b = color[0], color[1], color[2]
		if prefs().bool_color_id_vertex_color_gamma:
			r = pow(r, 1/gamma); g = pow(g, 1/gamma); b = pow(b, 1/gamma)
		rgba = (r, g, b, 1.0)
		for poly in me.polygons:
			if poly.material_index == i:
				for li in poly.loop_indices:
					ca.data[li].color = rgba
	me.update()

	# Switch Properties Tab to Object Data
	for area in bpy.context.screen.areas:
		if area.type == 'PROPERTIES':
			for space in area.spaces:
				if space.type == 'PROPERTIES':
					space.context = 'DATA'

	# Switch to solid shading showing vertex colors
	for area in bpy.context.screen.areas:
		if area.type == 'VIEW_3D':
			for space in area.spaces:
				if space.type == 'VIEW_3D':
					space.shading.type = 'SOLID'
					space.shading.color_type = 'VERTEX'

	bpy.ops.ui.textools_popup('INVOKE_DEFAULT', message="Vertex colors assigned")
