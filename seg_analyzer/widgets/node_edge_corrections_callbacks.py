from qtpy.QtWidgets import QMessageBox

import napari
import numpy as np
import tifffile as tif


class NodeEdgeCorrectionsCallbacks:

	"""
	class to handle node-edge correction callbacks

	"""

	def __init__(self, main_widget, layer_name):

		# store attributes
		self.main_widget = main_widget
		self.layer_name = layer_name

		# get the layer
		self.layer = self.main_widget.get_layer(self.layer_name)

		# define keys
		self.key_press_map = {
			'add edge': 'A',
			'collapse edge': 'C',
			'delete edge': 'D',
			'expand node by cells': 'X',
			'expand node by nodes':'N',
			'move node': 'M'
		}


	def register_callbacks(self):

		'''
		registers callbacks
	
		'''

		self.register_add_edge_callback(key=self.key_press_map['add edge'])
		self.register_collapse_edge_callback(key=self.key_press_map['collapse edge'])
		self.register_delete_edge_callback(key=self.key_press_map['delete edge'])
		self.register_expand_node_by_cells_callback(key=self.key_press_map['expand node by cells'])
		self.register_expand_node_by_nodes_callback(key=self.key_press_map['expand node by nodes'])
		self.register_move_node_callback(key=self.key_press_map['move node'])
		


	def register_collapse_edge_callback(self, key):

		'''
		register holding c callback for edge collapse

		'''

		@self.layer.bind_key(key, overwrite=True)
		def collapse_edge_key_pressed(viewer):

			''' 
			collapse edge

			'''


			# set edge collapse successful to be None
			self.edge_collapse_successful = None
	
			# dont allow if not in correction mode
			if not self.main_widget.correction_mode():
				return
			

			# register collapse edge mouse click
			self.register_collapse_edge_mouse_clicked_callback()

			# register mouse move with c callback
			self.main_widget.viewer.cursor.events.position.connect(self.collapse_edge_mouse_moved)

			# wait until key is released
			yield
		
			# remove mouse drag callback
			self.main_widget.remove_callback(self.layer_name, 'collapse_edge_mouse_click', 'mouse drag')
			self.main_widget.viewer.cursor.events.position.disconnect(self.collapse_edge_mouse_moved)

			# set to pan zoom mode
			self.layer.mode = 'pan_zoom'

			# display message if not successful
			if (self.edge_collapse_successful is not None) and not self.edge_collapse_successful:
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'Edge Collapse Failed: {self.edge_collapse_message}')
				msg.exec()
		

	def register_collapse_edge_mouse_clicked_callback(self):

		'''
		register mouse click callback for collapse edge

		'''

		@self.layer.mouse_drag_callbacks.append
		def collapse_edge_mouse_clicked(layer, event):

			'''
			mouse click function if shift is pressed to select multiple cells

			'''

			# dont do anything if already had unsuccessful collapse
			if self.edge_collapse_successful is not None:
				return
			
	
			# get cursor position
			timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()

			# check if cursor is over edge
			edge_id = self.main_widget.cursor_over_edge(
				timepoint_id=timepoint_id,
				cursor_x=cursor_x,
				cursor_y=cursor_y
			)

		
			# if edge is none then dont do anything
			if edge_id is None:
				return 

			# get current timepoint
			timepoint = self.main_widget.current_timepoint()

			# get previous state for timepoint
			prev_state = self.main_widget.seg.compile_prev_state(timepoint_id)
			self.main_widget.seg.undo_correction_dict[timepoint_id].append(('edge collapsed', prev_state))

			# try to collapse edge
			collapse_flag, collapse_msg, affected_cell_ids = timepoint.collapse_edge(edge_id, cursor_x, cursor_y)

			# collapse edge if successful
			if collapse_flag:

				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint_id],
					affected_cell_ids={timepoint_id:affected_cell_ids}
				)
			
			else:
				self.main_widget.seg.undo_correction_dict[timepoint_id].pop()

			# reset layer tool to pan zoom
			self.layer.mode = 'pan_zoom'

			# set active layer to node-edge
			self.main_widget.set_active_layer(self.layer_name)

			# set message 
			self.edge_collapse_successful, self.edge_collapse_message = collapse_flag, collapse_msg



	def collapse_edge_mouse_moved(self, event):

		'''
		collapse edge mouse moved

		'''

		# dont do anything if already had unsuccessful collapse
		if self.edge_collapse_successful is not None:
			return
		

		# get cursor position
		timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()
		timepoint = self.main_widget.current_timepoint()

		# check if cursor is over edge
		edge_id = self.main_widget.cursor_over_edge(
			timepoint_id=timepoint_id,
			cursor_x=cursor_x,
			cursor_y=cursor_y
		)

		# highlight the edge if edge is being hovered over
		# otherwise deselect data
		if edge_id is not None:
			edge_idx = self.main_widget.shape_ids_displayed.index(edge_id)
			self.layer.selected_data = [edge_idx]
			self.layer.mode = 'direct'
		else:
			self.layer.selected_data = set()
			self.layer.mode = 'pan_zoom'		

	
	def register_add_edge_callback(self, key):

		'''
		key press callback for adding edge

		'''

		@self.layer.bind_key(key, overwrite=True)
		def add_edge_key_pressed(viewer):

			# make sure in correction mode
			if not self.main_widget.correction_mode():
				return
			

			# create shapes layer
			layer_name = 'add edge selector'
			shapes = napari.layers.Shapes(
				name=layer_name,
				opacity=1
			)	
			shapes.current_face_color = self.main_widget.configs['node_edge_segmentation']['edge_color']
			shapes.current_edge_color = self.main_widget.configs['node_edge_segmentation']['edge_color']
			shapes.current_edge_width = self.main_widget.configs['node_edge_segmentation']['edge_width']
			shapes.mode = 'add_line'
			
			# add layer to viewer
			self.main_widget.add_layer_to_viewer(
				layer=shapes,
				position='top',
				register_callbacks=False
			)
		
			# wait until a is released
			yield

			# no shapes placed
			if shapes.nshapes == 0:
				self.main_widget.remove_layer(layer_name)
				self.main_widget.set_active_layer(self.layer_name)
				return

			# if there isn't exactly 1 line
			if shapes.nshapes != 1 or shapes.shape_type[0] != 'line':

				# remove layer
				self.main_widget.remove_layer(layer_name)
				self.main_widget.set_active_layer(self.layer_name)

				msg = QMessageBox()
				msg.setText(f'Add Edge Failed: Must place exactly 1 edge!')
				msg.exec()

				return

			# get edge data
			edge_data = shapes.data[0]

			# extract endpoint of new edge
			y1, x1 = edge_data[0]
			y2, x2 = edge_data[1]

			# get current timepoint
			timepoint = self.main_widget.current_timepoint()

			# add previous state 
			prev_state = self.main_widget.seg.compile_prev_state(timepoint.id)
			self.main_widget.seg.undo_correction_dict[timepoint.id].append(('edge added', prev_state))
				
			# try to create edge
			create_edge_flag, create_edge_msg = timepoint.create_edge(x1, y1, x2, y2)

			# check if edge was created successfully
			if create_edge_flag:

				# get affected cells ids
				# which will be the two highest cell ids
				affected_cell_ids = sorted(timepoint.cell_ids(), reverse=True)[:2]

				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint.id],
					affected_cell_ids={timepoint.id: affected_cell_ids}
				)

			else:
				# pop previous state
				self.main_widget.seg.undo_correction_dict[timepoint.id].pop()

				msg = QMessageBox()
				msg.setText(f'Add Edge Failed: {create_edge_msg}')
				msg.exec()
		

			# remove layer
			self.main_widget.remove_layer(layer_name)
			self.main_widget.set_active_layer(self.layer_name)



	def register_delete_edge_callback(self, key):

		'''
		register delete edge key press callback

	
		'''

		@self.layer.bind_key(key, overwrite=True)
		def delete_edge_key_pressed(viewer):

			''' 
			delete edge key press callback

			'''

			# set edge collapse successful to be None
			self.edge_delete_successful = None

			# dont allow if not in annotation mode
			if not self.main_widget.correction_mode():
				return


			# register mouse click with d callback
			self.register_delete_edge_mouse_clicked_callback()

			# register mouse move with d callback
			self.main_widget.viewer.cursor.events.position.connect(self.delete_edge_mouse_moved)
		

			# wait until d released
			yield
	
			# need to remove mouse click with c callback
			self.main_widget.remove_callback(self.layer_name, 'delete_edge_mouse_clicked', 'mouse drag')
			self.main_widget.viewer.cursor.events.position.disconnect(self.delete_edge_mouse_moved)

			# reset tool 
			self.layer.mode = 'pan_zoom'

			# display message if not successful
			if (self.edge_delete_successful is not None) and not self.edge_delete_successful:
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'Edge Delete Failed: {self.edge_delete_message}')
				msg.exec()
	



	def register_delete_edge_mouse_clicked_callback(self):

		'''
		delete edge mouse clicked

		'''

		@self.layer.mouse_drag_callbacks.append
		def delete_edge_mouse_clicked(layer, event):

			'''
			delete edge mouse clicked

			'''

			# dont do anything if already had unsuccessful collapse
			if self.edge_delete_successful is not None:
				return
			
	
			# get cursor position
			timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()

			# check if cursor is over edge
			edge_id = self.main_widget.cursor_over_edge(
				timepoint_id=timepoint_id,
				cursor_x=cursor_x,
				cursor_y=cursor_y
			)

			# if edge is none then dont do anything
			if edge_id is None:
				return 

			# get current timepoint
			timepoint = self.main_widget.current_timepoint()

			# get previous state for timepoint
			prev_state = self.main_widget.seg.compile_prev_state(timepoint_id)
			self.main_widget.seg.undo_correction_dict[timepoint_id].append(('delete edge', prev_state))

			# try to collapse edge
			delete_flag, delete_msg = timepoint.delete_edge(edge_id)

			# collapse edge if successful
			if delete_flag:

				# get affected cells ids
				# which will be highest cell id
				affected_cell_id = sorted(timepoint.cell_ids(), reverse=True)[0]

				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint_id],
					affected_cell_ids={timepoint.id: [affected_cell_id]}
				)
	
			else:
				self.main_widget.seg.undo_correction_dict[timepoint_id].pop()

			# reset layer tool to pan zoom
			self.layer.mode = 'pan_zoom'

			# set active layer to node-edge
			self.main_widget.set_active_layer(self.layer_name)

			# set message 
			self.edge_delete_successful, self.edge_delete_message = delete_flag, delete_msg



	def delete_edge_mouse_moved(self, event):

	
		'''
		delete edge mouse moved

		'''

		# dont do anything if already had unsuccessful collapse
		if self.edge_delete_successful is not None:
			return
		

		# get cursor position
		timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()
		timepoint = self.main_widget.current_timepoint()

		# check if cursor is over edge
		edge_id = self.main_widget.cursor_over_edge(
			timepoint_id=timepoint_id,
			cursor_x=cursor_x,
			cursor_y=cursor_y
		)

		# highlight the edge if edge is being hovered over
		# otherwise deselect data
		if edge_id is not None:
			edge_idx = self.main_widget.shape_ids_displayed.index(edge_id)
			self.layer.selected_data = [edge_idx]
			self.layer.mode = 'direct'
		else:
			self.layer.selected_data = set()
			self.layer.mode = 'pan_zoom'

	def register_move_node_hover_callback(self):

		'''
		register move node hover callback

		'''

		@self.layer.mouse_move_callbacks.append
		def move_node_hover(layer, event):

			# ignore while a drag is in progress
			if event.type != 'mouse_move' or len(event.dims_displayed) == 0:
				pass

			timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()

			node_id = self.main_widget.cursor_over_node(
				timepoint_id=timepoint_id,
				cursor_x=cursor_x,
				cursor_y=cursor_y,
			)

			# select mode only when actually over a node; pan_zoom otherwise
			desired_mode = 'select' if node_id is not None else 'pan_zoom'
			if self.layer.mode != desired_mode:
				self.layer.mode = desired_mode	

	
	def register_move_node_callback(self, key):

		'''
		register node move callback

		'''

		@self.layer.bind_key(key, overwrite=True)
		def move_node_key_pressed(viewer):

			''' 
			move node key pressed

			'''

			# set edge collapse successful to be None
			self.node_move_successful = None

			# dont allow if not in annotation mode
			if not self.main_widget.correction_mode():
				return
			
			# set mode to select
			self.layer.mode = 'pan_zoom'

			# register the hover-driven mode switcher (mouse MOVE callback)
			self.register_move_node_hover_callback()

			# node-edge mouse moved callback
			self.register_move_node_mouse_clicked_callback()

			# wait until m released
			yield
	
			# need to remove mouse click with c callback
			self.main_widget.remove_callback(self.layer_name, 'move_node_mouse_clicked', 'mouse drag')
			self.main_widget.remove_callback(self.layer_name, 'move_node_hover', 'mouse move')


			# display message if not successful and redisplay node-edge
			if (self.node_move_successful is not None) and not self.node_move_successful:
				self.main_widget.display_node_edge_segmentation(source='node move failed')
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'Node Move Failed: {self.node_move_message}')
				msg.exec()

			# reset tool 
			self.layer.mode = 'pan_zoom'

		
	
	def register_move_node_mouse_clicked_callback(self):

		'''
		move node mouse click callback

		'''

		@self.layer.mouse_drag_callbacks.append
		def move_node_mouse_clicked(layer, event):

			'''
			move node mouse clicked

			'''

	
			# dont do anything if already had unsuccessful move node
			if self.node_move_successful is not None:
				return
			

			# get cursor position
			timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()
			timepoint = self.main_widget.seg.get_timepoint(timepoint_id)

			# check if cursor is over node
			node_id = self.main_widget.cursor_over_node(
				timepoint_id=timepoint_id,
				cursor_x=cursor_x,
				cursor_y=cursor_y
			)

			# if didnt click a node
			if node_id is None:
				self.node_move_successful = False
				self.node_move_message = 'did not click on a node'
				return

			yield

			drag = False
			while event.type == 'mouse_move':

				# the yield statement allows the mouse UI to keep working while
				# this loop is executed repeatedly
				drag = True
				yield


			# if didnt drag then dont do anything
			if not drag:
				self.node_move_successful = False
				self.node_move_message = 'node was not dragged'
				return


			# get selected shape data
			try:
				shape_id = list(layer.selected_data)[0]
				shape_data = layer.data[shape_id]
			except:
				self.node_move_successful = None
				self.main_widget.display_node_edge_segmentation(source='node move failed - shapes layer list index out of range')
				return


			# if not a node is moved
			if layer.shape_type[shape_id] != 'ellipse':
				self.node_move_successful = None
				self.main_widget.display_node_edge_segmentation(source='node move failed - didnt move a node')
				return
		

			# add prev
			prev_state = self.main_widget.seg.compile_prev_state(timepoint.id)
			self.main_widget.seg.undo_correction_dict[timepoint.id].append(('node moved', prev_state))

			# get new coordinates
			x = shape_data.mean(axis=0)[1]
			y = shape_data.mean(axis=0)[0]

			# try to move node 
			node_move_successful, node_move_message, affected_cell_ids = timepoint.move_node(
				node_id=node_id,
				new_x=x,
				new_y=y
			)

			# try to update the node 
			if node_move_successful:
				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint_id],
					affected_cell_ids={timepoint_id: affected_cell_ids}
				)
			else:
				self.main_widget.seg.undo_correction_dict[timepoint_id].pop()

			# reset layer tool to pan zoom
			self.layer.mode = 'pan_zoom'

			# set active layer to node-edge
			self.main_widget.set_active_layer(self.layer_name)

			# set message 
			self.node_move_successful, self.node_move_message = node_move_successful, node_move_message



	def register_expand_node_by_cells_callback(self, key):

		'''
		expand node by cells callback

		'''

		@self.layer.bind_key(key, overwrite=True)
		def expand_node_by_cells_key_pressed(viewer):

			# make sure in correction mode
			if not self.main_widget.correction_mode():
				return
			

			# set to store cells to expand by
			self.x_hold_cells = set()

			# get image shape
			_, timepoint_height, timepoint_width = self.main_widget.image_shape()

			# create labels layers which will highlight borders of cells selected
			layer_name = 'expand node by cell selector'
			labels = napari.layers.Labels(
				np.zeros(shape=(timepoint_height, timepoint_width)).astype(np.uint8),
				name=layer_name,
				opacity=1
			)	

			# add layer to viewer
			self.main_widget.add_layer_to_viewer(
				layer=labels,
				position='top',
				register_callbacks=False
			)
	
			# register expand node by cells mouse clicked
			self.register_expand_node_by_cells_mouse_clicked_callback(layer=labels)

			# wait until x is released
			yield

			# get timepoint
			timepoint = self.main_widget.current_timepoint()

			# add previous state
			prev_state = self.main_widget.seg.compile_prev_state(timepoint.id)
			self.main_widget.seg.undo_correction_dict[timepoint.id].append(('node expanded by cells', prev_state))
		
			# expand node
			expand_flag, expand_message, affected_cell_ids = timepoint.expand_node_by_cells(list(self.x_hold_cells))

			# if expand was successful then update node-edge
			if expand_flag:
			
				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint.id],
					affected_cell_ids={timepoint.id: affected_cell_ids}
				)

			else:

				self.main_widget.seg.undo_correction_dict[timepoint.id].pop()

				# display message
				msg = QMessageBox()
				msg.setText(f'Expand Node Failed: {expand_message}')
				msg.exec()
	

			# remove layer
			self.main_widget.remove_layer(layer_name)

			# set active layer to node-edge
			self.main_widget.set_active_layer(self.layer_name)

			# set tool to pan
			self.layer.mode = 'pan_zoom'


	def register_expand_node_by_cells_mouse_clicked_callback(self, layer):

		'''
		register expand node by cells mouse clicked

		'''

		@layer.mouse_drag_callbacks.append
		def expand_node_by_cells_mouse_clicked(layer, event):

			'''
			expand node by cells mouse clicked

			'''

			# get position on mouse press
			timepoint_id, local_cell_id, global_cell_id = self.main_widget.parse_event_position(event.position)

			# highlight border for cell
			if local_cell_id is None:
				return

			# get cell
			cell = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id)
	
			# set data
			layer.data[cell.border_coords[:,1], cell.border_coords[:,0]] = 1
		
			# refresh layer
			layer.refresh()

			# add to
			self.x_hold_cells.add(cell)


	def register_expand_node_by_nodes_callback(self, key):

		'''
		registers expand node by nodes callback

		'''

		@self.layer.bind_key(key, overwrite=True)
		def expand_node_by_nodes_key_pressed(viewer):

			# make sure in correction mode
			if not self.main_widget.correction_mode():
				return
			

			# create shapes layer
			layer_name = 'expand node by nodes selector'
			points_layer = napari.layers.Points(
				name=layer_name,
				opacity=1
			)	
			points_layer.mode = 'add'
			points_layer.current_size = 3
			points_layer.current_face_color = 'red'

			# add layer to viewer
			self.main_widget.add_layer_to_viewer(
				layer=points_layer,
				position='top',
				register_callbacks=False
			)


			# wait until key is released
			yield

			# get points data
			points_data = points_layer.data
	
			# if there arent exactly 2 points
			if len(points_data) != 2:

				# remove layer
				self.main_widget.remove_layer(layer_name)
				self.main_widget.set_active_layer(self.layer_name)

				msg = QMessageBox()
				msg.setText(f'Expand Node by Nodes Failed: Must place exactly 2 nodes!')
				msg.exec()

				return

			# get timepoint
			timepoint = self.main_widget.current_timepoint()

			# get coordinates of nodes
			point_a = points_data[0,-2:].tolist()[::-1]
			point_b = points_data[1,-2:].tolist()[::-1]
	
			# add to previous states
			prev_state = self.main_widget.seg.compile_prev_state(timepoint.id)
			self.main_widget.seg.undo_correction_dict[timepoint.id].append(('node expanded by nodes', prev_state))


			# expand node
			expand_flag, expand_msg, affected_cell_ids = timepoint.expand_node(
				new_node_a_coords=point_a,
				new_node_b_coords=point_b,
			)

			# node-edge annotated
			if expand_flag:
			
				self.main_widget.node_edge_corrected(
					timepoint_ids=[timepoint.id],
					affected_cell_ids={timepoint.id: affected_cell_ids}
				)

			else:
				self.main_widget.seg.undo_correction_dict[timepoint.id].pop()

				msg = QMessageBox()
				msg.setText(f'Expand Node by Nodes Failed: {expand_msg}')
				msg.exec()


			# remove layer
			self.main_widget.remove_layer(layer_name)
			self.main_widget.set_active_layer(self.layer_name)

