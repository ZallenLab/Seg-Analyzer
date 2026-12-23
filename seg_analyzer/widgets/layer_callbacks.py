from scipy.ndimage import binary_erosion

import napari
import numpy as np

'''
class to handle layer callbacks

'''



def register_keypress_pan_zoom_mode_callback(main_widget, layer, key):

	'''
	register keypress to change mode to pan zoom

	'''
	@layer.bind_key(key, overwrite=True)
	def keypress_callback(viewer):

		''' 
		keypress

		'''

		# dont allow if not in correction mode
		if not main_widget.correction_mode():
			return

		# set mode to pan zoom
		layer.mode = 'pan_zoom'



def register_keypress_toggle_paintbrush_callback(main_widget, layer, key):

	'''
	register keypress toggle paintbrush callbacks

	'''

	@layer.bind_key(key, overwrite=True)
	def keypress_callback(viewer):

		''' 
		keypress callback

		'''

		# dont allow if not in correction mode
		if not main_widget.correction_mode():
			return

		if layer.mode == 'paint':
			layer.mode = 'erase'
		elif layer.mode == 'erase':
			layer.mode = 'paint'
		elif layer.mode == 'pan_zoom':
			layer.mode = 'paint'


def register_keypress_disable_layers_callback(main_widget, layer):

	'''
	register keypress toggle paintbrush callbacks

	'''

	@layer.bind_key('=', overwrite=True)
	def block_plus(viewer):
		pass

	@layer.bind_key('-', overwrite=True)
	def block_minus(viewer):
		pass

	@layer.bind_key('m', overwrite=True)
	def block_m(viewer):
		pass

	@layer.bind_key('x', overwrite=True)
	def block_x(viewer):
		pass

	@layer.bind_key('f', overwrite=True)
	def block_f(viewer):
		pass

	@layer.bind_key('l', overwrite=True)
	def block_l(viewer):
		pass

	@layer.bind_key('3', overwrite=True)
	def block_three(viewer):
		pass

	@layer.bind_key('4', overwrite=True)
	def block_four(viewer):
		pass

	@layer.bind_key('5', overwrite=True)
	def block_five(viewer):
		pass

	@layer.bind_key('7', overwrite=True)
	def block_seven(viewer):
		pass