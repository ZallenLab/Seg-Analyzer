from qtpy.QtWidgets import QHBoxLayout, QLabel, QRadioButton, \
							QButtonGroup, QLineEdit, QMessageBox
from qtpy.QtCore import Qt

from seg_analyzer.core import utils
from custom_widget import CustomWidget


class StructureSelectorWidget(CustomWidget):

	'''
	custom widget to for visualization options

	'''

	def __init__(
		self, 
		main_widget,
		structure_type,
		title='Structure Selector',
		separator_above=False,
		display_title=True,

	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above,
			display_title=display_title,
		)

		# store arguments
		self.main_widget = main_widget
		self.title = title
		self.structure_type = structure_type

		# id type radio boxes
		self.ui_id_type()

		# structure selector
		self.ui_id_structure_selector()

		# total number of structures
		self.ui_total_num()


	def _segmentation_corrected(self):

		'''
		segmentation corrected

		'''

		self.reset()


	def ui_id_type(self):

		'''
		radio buttons to select cell id type

		'''


		# set layout
		horizontal_layout = QHBoxLayout()

		# label
		id_type_label = QLabel('ID Type:')

		# radio buttons
		self.id_type_global_btn = QRadioButton('global')
		self.id_type_local_btn = QRadioButton('local')

		# button group
		self.id_type_bgroup = QButtonGroup()
		self.id_type_bgroup.addButton(self.id_type_global_btn, id=0)
		self.id_type_bgroup.addButton(self.id_type_local_btn, id=1)
		
		# button click signal
		self.id_type_bgroup.buttonClicked.connect(lambda: self.main_widget.selector_id_type_clicked(structure=self.structure_type))
		
		# add to layout
		horizontal_layout.addWidget(id_type_label)
		horizontal_layout.addWidget(self.id_type_global_btn)
		horizontal_layout.addWidget(self.id_type_local_btn)
		
		# add to global layout
		self.layout().addLayout(horizontal_layout)
		self.layout().addStretch(1)

		# initialize to global
		self.id_type_global_btn.setChecked(True)


	def ui_id_structure_selector(self):

		'''
		structure id selector

		'''

		self.id_line_edit = QLineEdit('all')
		self.id_line_edit.setAlignment(Qt.AlignCenter)
		self.layout().addWidget(self.id_line_edit)

		self.id_line_edit.returnPressed.connect(self.id_line_edit_enter_pressed)

	
	def ui_total_num(self):

		'''
		total (global and local) structures selected

		'''



		horizontal_layout = QHBoxLayout()

		# labels
		label = QLabel(f'# {self.structure_type}s:')
		label.setStyleSheet('font-weight: bold; font-size: 10px')
		self.global_total_label = QLabel('Global: ')
		self.local_total_label = QLabel('Local: ')
		self.global_total_label.setStyleSheet('font-size: 10px')
		self.local_total_label.setStyleSheet('font-size: 10px')

		# add to layout
		horizontal_layout.addWidget(label)
		horizontal_layout.addWidget(self.global_total_label)
		horizontal_layout.addWidget(self.local_total_label)
		
		# add to global layout
		self.layout().addLayout(horizontal_layout)
		self.layout().addStretch(1)


	##############################
	###### signal functions ######
	##############################

	def _viewer_timepoint_updated(self):

		'''
		viewer timepoint updated

		'''

		# update id selector if in local mode
		if self.id_type_bgroup.checkedButton().text() == 'local':
			self.update_id_selector()

		# update total number
		self.update_total_num(local_only=self.main_widget.num_timepoints() == 1)


	def set_correction_mode_updated_state(self):

		'''
		set correction mode updated state

		'''

		self.set_data_loaded_state()


	def set_node_edge_updated_state(self):

		'''
		node-edge mode updated state
	
		'''

		# set data loaded state
		self.set_data_loaded_state()

		# if in node-edge mode
		if self.main_widget.node_edge_mode():
			
			if self.structure_type == 'node':
				self.update_total_num(local_only=not self.main_widget.seg.node_tracking_exists())

			if self.structure_type == 'edge':
				self.update_total_num(local_only=not self.main_widget.seg.edge_tracking_exists())


	def set_tracking_updated_state(self):

		'''
		set tracking updated state
	
		'''

		self.set_data_loaded_state()
		self.update_id_selector()


	def set_data_loaded_state(self):

		'''
		sets state for when data is loaded

		'''

		# reset to all
		self.reset()

		# only enable if data processed
		self.id_line_edit.setEnabled(self.main_widget.is_data_processed())

		# disable if node or edge and not in node-edge mode
		if self.structure_type in ['edge', 'node'] and not self.main_widget.node_edge_mode():

			self.disable()

			if self.main_widget.is_data_processed():
				# if tracking available set global
				if self.main_widget.tracking_mode() or (self.main_widget.correction_mode() and self.main_widget.seg.tracking_exists()):
					self.id_type_global_btn.setChecked(True)
				# otherwise set local
				else:
					self.id_type_local_btn.setChecked(True)

		# cell or node-edge in node-edge mode
		else:
			self.enable()

			if self.main_widget.is_data_processed():
				# if tracking mode or correction mode with tracking, check global
				if self.main_widget.num_timepoints() > 1 and \
					(self.main_widget.tracking_mode() or (self.main_widget.correction_mode() and self.main_widget.seg.tracking_exists())):
					self.id_type_global_btn.setChecked(True)
				
				# otherwise disable global and check local
				else:
					self.id_type_local_btn.setChecked(True)
					self.id_type_global_btn.setEnabled(False)

		# update number of structures
		if self.main_widget.is_data_processed():
			self.update_total_num()


	def set_initial_state(self):

		'''
		sets initial state

		'''

		# update total number of structures
		self.update_total_num()

		self.disable()

		self.id_type_local_btn.setChecked(True)


	def disable(self):

		'''
		disable
	
		'''

		self.update_id_line_edit()

		self.id_type_global_btn.setEnabled(False)
		self.id_type_local_btn.setEnabled(False)
		self.id_line_edit.setEnabled(False)


	def enable(self):

		'''
		enable
	
		'''

		self.id_type_global_btn.setEnabled(self.main_widget.is_data_processed())
		self.id_type_local_btn.setEnabled(self.main_widget.is_data_processed())
		self.id_line_edit.setEnabled(self.main_widget.is_data_processed())


	def id_line_edit_enter_pressed(self):

		'''
		enter pressed on line edit

		'''

		# parse id
		try:
			ids_selected = self.parse_id_line_edit()
		except ValueError as e:
			msg = QMessageBox()
			msg.setText(str(e))
			msg.exec()
			self.id_line_edit.setText('all')
			ids_selected = 'all'

		# set text for compressed string
		self.id_line_edit.setText(utils.compress_integer_list(ids_selected))

		# get timepoint id
		id_type = self.id_type_selected()
		timepoint_id = self.main_widget.current_timepoint_id()

		# make sure all ids are valid
		invalid_structure_ids = self.main_widget.seg.invalid_structure_ids(
			self.structure_type,
			ids_selected, 
			id_type=id_type, 
			timepoint_id=timepoint_id
		)

		# checks for invalid
		if len(invalid_structure_ids) > 0:
			msg = QMessageBox()
			msg.setText(f'{self.structure_type} ids {invalid_structure_ids} are invalid! These will be removed!')
			msg.exec()

		# removes invalid
		if ids_selected != 'all':
			ids_selected = [id_ for id_ in ids_selected if id_ not in invalid_structure_ids]

		# if removing invalid cells results in node cells
		# then just show all
		if len(ids_selected) == 0:
			self.id_line_edit.setText('all')
			self.id_line_edit_enter_pressed()
			return

		# set line edit text
		self.update_id_line_edit_with_id_list(ids_selected)

		# update instance segmentation
		if self.structure_type == 'cell':

			# display instance segmentation
			self.main_widget.display_instance_segmentation(source=f'{self.structure_type} selector - line edit selector enter pressed')

			# update node-edge selector
			self.main_widget.update_node_edge_selectors()

		# zoom to structure
		if len(ids_selected) == 1:
			structure_id = int(ids_selected[0])
			self.zoom_to_structure(structure_id)
	
		# update node-edge if exists
		if self.main_widget.node_edge_mode() and self.main_widget.layer_exists('node-edge segmentation') and self.main_widget.get_layer('node-edge segmentation').visible:
			self.main_widget.display_node_edge_segmentation(source=f'{self.structure_type} selector - line edit selector enter pressed')


	def zoom_to_structure(self, structure_id):

		'''
		zooms viewer to structure

		'''

		# zoom constants
		zoom_factors = {
			'cell': 4,
			'edge': 8,
			'node': 8
		}
		
		# get structure type and timepoint id
		structure_type = self.structure_type
		timepoint_id = self.main_widget.current_timepoint_id()

		# if global id type is selected then
		# get local structure in timepoint
		# if structure doesnt exist in timepoint
		# then get the first timepoint
		if self.id_type_selected() == 'global':

			# get global structure
			global_structure = self.main_widget.seg.get_structure(structure_type, structure_id)
			
			# if doesnt exist in current timepoint then get that first timepoint
			if not global_structure.exists_in_timepoint(timepoint_id):
				timepoint_id = global_structure.first_timepoint_id()

			# get local structure
			structure_id = self.main_widget.seg.global_structure_id_to_local_structure_id(
				timepoint_id=timepoint_id,
				structure_type=structure_type, 
				global_structure_id=structure_id
			)

		# get local structure
		structure = self.main_widget.seg.get_timepoint(timepoint_id).get_structure(structure_type, structure_id)
		
		# make sure structure is valid
		if structure is None:
			return

		# get centroid
		centroid_x, centroid_y = structure.centroid()

		# set camera center of viewer to centroid
		self.main_widget.viewer.camera.center = (timepoint_id, int(centroid_y), int(centroid_x))

		# set zoom
		self.main_widget.viewer.camera.zoom = zoom_factors[structure_type]

		# set timepoint
		self.main_widget.set_viewer_to_timepoint(timepoint_id)



	def id_line_edit_data_changed(self):

		'''
		data changed in line edit

		'''

		if self.main_widget.multi_select_cell_mode:
			return 

		if self.main_widget.right_double_click:
			return

		if self.main_widget.loading_seg:
			return

		# update processed
		if self.structure_type == 'cell':
			self.main_widget.display_instance_segmentation(source=f'{self.structure_type} selector - id combobox data changed')
			self.main_widget.update_node_edge_selectors()

		# update node-edge if exists
		if self.main_widget.node_edge_mode() and self.main_widget.layer_exists('node-edge segmentation') and self.main_widget.get_layer('node-edge segmentation').visible:
			self.main_widget.display_node_edge_segmentation(source=f'{self.structure_type} selector - id combobox data changed')


	def select_all_btn_clicked(self):

		'''
		selects all checkboxes in combobox and updates accordingly 

		'''

		self.id_line_edit_data_changed()
		
	
	def deselect_all_btn_clicked(self):

		'''
		deselects all checkboxes in combobox and updates accordingly 
		'''

		self.main_widget.display_instance_segmentation()

		if self.main_widget.node_edge_mode() and self.main_widget.layer_exists('node-edge segmentation') and self.main_widget.get_layer('node-edge segmentation').visible:
			self.main_widget.display_node_edge_segmentation()


	###################
	###### other ###### 
	###################


	def id_type_selected(self):

		'''
		return type of cell id selected (global or local)

		'''

		return self.id_type_bgroup.checkedButton().text()
	

	def update_id_selector(self):

		'''
		updates id selector

		'''

		# make sure seg exists
		if not hasattr(self.main_widget, 'seg'):
			return

		self.update_id_line_edit()


	def update_id_line_edit(self):

		'''
		update id line edit

		'''
	
		# set text to all
		self.id_line_edit.setText('all') 
		

	def update_total_num(self, local_only=False):

		'''
		update total number of global and local structures 

		'''

		# make sure seg exists and current timepoint is valid
		if self.main_widget.seg is None or self.main_widget.current_timepoint() is None: 
			self.local_total_label.setText('Local: 0')
			self.global_total_label.setText('Global: 0')
			return

		# no node-edge
		if (self.structure_type in ['node', 'edge']) and (not self.main_widget.seg.node_edge_exists()):
			self.local_total_label.setText('Local: 0')
			self.global_total_label.setText('Global: 0')
			return

		# if node in node-edge mode
		if not self.main_widget.node_edge_mode() and self.structure_type in ['node', 'edge']:
			self.local_total_label.setText('Local: 0')
			self.global_total_label.setText('Global: 0')
			return
	
		# always update local number
		self.local_total_label.setText(f'Local: {self.main_widget.current_timepoint().num_structures(self.structure_type)}')
		if local_only: return

		# update global number if changes
		if self.main_widget.seg.num_timepoints() > 1:
			self.global_total_label.setText(f'Global: {self.main_widget.seg.num_structures(self.structure_type)}')
		else:
			self.global_total_label.setText(f'Global: 0')




	def compress_selector_display(self):

		'''
		consolidation selector display

		'''

		# parse ids to get consolidated list
		ids = self.parse_id_line_edit()

		if ids == 'all':
			compressed_ids = 'all'
		else:	
			compressed_ids = utils.compress_integer_list(ids)


		# set text for line edit
		self.id_line_edit.setText(compressed_ids)


	def update_id_line_edit_with_id_list(self, id_list):

		'''
		updates line edit display with id list

		'''

		if id_list == 'all':
			self.id_line_edit.setText('all')
			return


		# compress id list
		compressed_ids = utils.compress_integer_list(id_list)

		# set line edit text
		self.id_line_edit.setText(compressed_ids)


	def update_selector_with_id(self, structure_id, mode='add or remove'):

		'''
		updates selector with id

		'''


		# get current text and append to it the new id
		ids_selected, id_type = self.ids_selected()

		# if all create empty list
		if ids_selected == 'all':
			ids_selected = []

		# either add or remove structure
		if mode == 'add or remove':
			if structure_id not in ids_selected:
				if structure_id != 0:
					ids_selected.append(structure_id)
			else:
				ids_selected.remove(structure_id)
		# add structure
		elif mode == 'add':
			if structure_id not in ids_selected:
				if structure_id != 0:
					ids_selected.append(structure_id)
		# remove structure
		elif mode == 'remove':
			if structure_id in ids_selected:
				ids_selected.remove(structure_id)

		# sort structure ids
		ids_selected = [id_selected for id_selected in ids_selected if id_selected is not None]
		ids_selected.sort()
		ids_text = ','.join([str(x) for x in ids_selected])

		# set line edit text
		self.id_line_edit.setText(ids_text)


	def set_selector_all(self):

		'''
		sets selector to all

		'''

		self.id_line_edit.setText('all')


	def update_selector_with_ids(self, id_list):

		'''
		updates selector with ids

		'''

		self.update_id_line_edit_with_id_list(id_list)



	def ids_selected(self):

		'''
		return ids currently selected the id type

		'''

		ids_selected = self.parse_id_line_edit()

		# see if all is selected
		if 'all' in ids_selected:
			return 'all', self.id_type_selected()

		if ids_selected == '':
			return [], self.id_type_selected()

		# convert ids to ints	
		ids_selected = [int(id_) for id_ in ids_selected]

		# remove 0 if somehow in line edit (corner case)
		if 0 in ids_selected:
			ids_selected.remove(0)

		return ids_selected, self.id_type_selected()
	

	def parse_id_line_edit(self):

		'''
		parse id line edit

		'''

		# get text from line edit
		ids_text = self.id_line_edit.text()

		# strip white space
		ids_text = ids_text.replace(' ', '')

		if ids_text == 'all':
			return 'all'

		if ids_text == '':
			return []

		# separate based on comma
		ids = []
		elements = ids_text.split(',')

		for element in elements:
			
			# can either be a range or a value
			if '-' in element:
				range_bounds = element.split('-')
				min_id, max_id = range_bounds[0], range_bounds[1]

				# ignore if not digits
				if not min_id.isdigit() or not max_id.isdigit():
					continue


				# convert to integers
				min_id, max_id = int(min_id), int(max_id)

				ids += list(range(min_id, max_id + 1))
			else:

				# only append element if is a digit
				if element.isdigit():
					ids.append(int(element))

		# remove duplicates
		ids = list(set(ids))

		# make sure sorted
		ids.sort()

		return ids


	def reset(self):

		'''
		reset line edit

		'''

		self.id_line_edit.setText('all')


	def clear_structure_selector(self):

		'''
		clears structure selector

		'''

		self.id_line_edit.setText('')
