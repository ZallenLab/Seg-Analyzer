from qtpy.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, \
							QTableWidget, QTableWidgetItem, QDialog, QComboBox, QPushButton, \
							QMessageBox, QCheckBox, QStyle, QApplication
from qtpy.QtCore import Qt
from qtpy.QtGui import QColor, QBrush, QPalette, QGuiApplication, QFont

from separator_widget import SeparatorWidget
from seg_analyzer.core import utils

import napari
import numpy as np
from custom_widget import CustomWidget


class TrackingCorrectorWidget(CustomWidget):

	def __init__(
		self,
		main_widget,
		title='Tracking Corrector',
		separator_above=False,
		display_title=False

	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above, 
			display_title=display_title,
		)

		# active timepoint of the tracking corrector (text box can hold text that
		# has not been entered yet so should not be used to get the timepoint)
		self.active_timepoint_id = None

		# setup ui
		self.setup_ui()

	
		# add stretch
		self.layout().addStretch(1)


	def setup_ui(self):

		'''
		setup ui

		'''

	

		self.toggle_tracking_corrector_btn = QPushButton('Activate Tracking Corrector')
		self.toggle_tracking_corrector_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.toggle_tracking_corrector_btn.clicked.connect(self.toggle_tracking_corrector_btn_clicked)
		self.layout().addWidget(self.toggle_tracking_corrector_btn)
		
		h_layout = QHBoxLayout()
		self.tracking_corrector_timepoint_line_edit = QLineEdit()
		self.tracking_corrector_timepoint_line_edit.setAlignment(Qt.AlignCenter)
		self.tracking_corrector_timepoint_line_edit.returnPressed.connect(self.tracking_corrector_timepoint_line_edit_enter_pressed)
		self.tracking_corrector_timepoint_line_edit.setEnabled(False)
		self.tracking_corrector_timepoint_left_btn = QPushButton()
		self.tracking_corrector_timepoint_right_btn = QPushButton()
		self.tracking_corrector_timepoint_left_btn.setIcon(self.style().standardIcon(QStyle.SP_ArrowLeft))
		self.tracking_corrector_timepoint_right_btn.setIcon(self.style().standardIcon(QStyle.SP_ArrowRight))
		self.tracking_corrector_timepoint_left_btn.clicked.connect(self.tracking_corrector_timepoint_left_btn_clicked)
		self.tracking_corrector_timepoint_right_btn.clicked.connect(self.tracking_corrector_timepoint_right_btn_clicked)
		self.tracking_corrector_timepoint_left_btn.setEnabled(False)
		self.tracking_corrector_timepoint_right_btn.setEnabled(False)
		h_layout.addWidget(QLabel('Timepoint:'))
		h_layout.addWidget(self.tracking_corrector_timepoint_left_btn)
		h_layout.addWidget(self.tracking_corrector_timepoint_line_edit)
		h_layout.addWidget(self.tracking_corrector_timepoint_right_btn)
		self.layout().addLayout(h_layout)

		h_layout = QHBoxLayout()
		self.tracking_corrector_cell_selected_line_edit = QLineEdit()
		self.tracking_corrector_cell_selected_line_edit .setAlignment(Qt.AlignCenter)
		self.tracking_corrector_cell_selected_line_edit.setText('-')
		self.tracking_corrector_cell_selected_line_edit.setReadOnly(True)
		self.tracking_corrector_cell_selected_line_edit.setEnabled(False)
		self.tracking_corrector_cell_selected_line_edit.setStyleSheet('color: #ba5656;')
		h_layout.addWidget(QLabel('Cell Selected:'))
		h_layout.addWidget(self.tracking_corrector_cell_selected_line_edit)
		self.layout().addLayout(h_layout)


		h_layout = QHBoxLayout()
		self.potential_tracking_errors_line_edit = QLineEdit()
		self.potential_tracking_errors_line_edit.setAlignment(Qt.AlignCenter)
		self.potential_tracking_errors_line_edit.setText('-')
		self.potential_tracking_errors_line_edit.setReadOnly(True)
		self.potential_tracking_errors_line_edit.setEnabled(False)
		self.track_type_cbox = QComboBox()
		self.track_type_cbox.addItems(['all', 'start', 'end'])
		self.track_type_cbox.currentIndexChanged.connect(self.track_type_cbox_current_index_changed)
		h_layout.addWidget(QLabel('# Potential Tracking Errors:'))
		h_layout.addWidget(self.potential_tracking_errors_line_edit)
		h_layout.addWidget(QLabel('Type:'))
		h_layout.addWidget(self.track_type_cbox)
		self.layout().addLayout(h_layout)


	def track_type_cbox_current_index_changed(self):

		'''
		track type cbox

		'''

		# do nothing if seg doesnt exist
		if self.main_widget.seg is None:
			return

		# dont do anything if not in tracking corrector mode
		if not self.in_tracking_corrector_mode():
			return

		# reset tracking corrector display
		self.display_tracking_corrector()


	def tracking_corrector_timepoint_left_btn_clicked(self):

		'''
		left button clicked

		'''

		timepoint_id = self.active_timepoint_id

		# cant go below 1
		if timepoint_id == 1:
			return

		next_timepoint_id = timepoint_id - 1

		self.active_timepoint_id = next_timepoint_id

		# set timepoint
		self.main_widget.set_viewer_to_timepoint(next_timepoint_id)

		self.display_tracking_corrector()


	def tracking_corrector_timepoint_right_btn_clicked(self):

		'''
		right button clicked

		'''
		timepoint_id = self.active_timepoint_id

		# cant go up to last timepoint
		if timepoint_id == self.main_widget.seg.num_timepoints():
			return

		next_timepoint_id = timepoint_id + 1

		self.active_timepoint_id = next_timepoint_id

		# set timepoint
		self.main_widget.set_viewer_to_timepoint(next_timepoint_id)


		# re display
		self.display_tracking_corrector()


	def _segmentation_corrected(self):

		'''
		called when segmentation is corrected

		'''


		# if in tracking corrector mode then re display
		if self.in_tracking_corrector_mode():
			self.display_tracking_corrector()


	def _viewer_timepoint_updated(self):

		'''
		viewer timepoint updated
	
		'''

		# set timepoint display if not in tracking corrector mode
		if self.in_tracking_corrector_mode():
			self.set_timepoint(self.active_timepoint_id)
		else:
			self.set_timepoint(self.main_widget.current_timepoint_id())
		


		# if not in tracking corrector mode then update tracking corrector timepoint
		if not self.in_tracking_corrector_mode():
			timepoint_id = self.main_widget.current_timepoint_id()
			self.tracking_corrector_timepoint_line_edit.setText(str(timepoint_id))

	

	def in_tracking_corrector_mode(self):

		'''
		true if in tracking corrector mode
	
		'''

		return self.toggle_tracking_corrector_btn.text() == 'Deactivate Tracking Corrector'

	def toggle_tracking_corrector_btn_clicked(self):

		'''
		toggle tracking corrector button

		'''

		if self.toggle_tracking_corrector_btn.text() == 'Activate Tracking Corrector':
			self.activate_tracking_corrector()	
		else:
			self.deactivate_tracking_corrector()
		

	def activate_tracking_corrector(self):

		'''
		activate tracking corrector

		'''

		# change text and color of push button
		self.toggle_tracking_corrector_btn.setText('Deactivate Tracking Corrector')
		self.toggle_tracking_corrector_btn.setStyleSheet("""
			QPushButton {
				background-color: #BA5656;

			}
			QPushButton:hover {
				background-color: #D87575;  /* lighter muted red */
			}
		""")
		self.toggle_tracking_corrector_btn.update()

		self.tracking_corrector_timepoint_left_btn.setEnabled(True)
		self.tracking_corrector_timepoint_right_btn.setEnabled(True)
		self.tracking_corrector_timepoint_line_edit.setEnabled(True)

		self.tracking_corrector_timepoint_left_btn.setEnabled(True)
		self.tracking_corrector_timepoint_right_btn.setEnabled(True)

		# display tracking corrector
		timepoint_id = self.main_widget.current_timepoint_id()
		self.active_timepoint_id = timepoint_id
	
		self.main_widget.set_viewer_to_timepoint(timepoint_id)
 
		self.display_tracking_corrector()



	def tracking_corrector_timepoint_line_edit_enter_pressed(self):

		'''
		timepoint line edit enter pressed

		'''

		# must be in tracking corrector mode
		if not self.in_tracking_corrector_mode():
			return

		# get timepoint id
		timepoint_id = self.tracking_corrector_timepoint_line_edit.text()

	
		# convert to int
		try:
			timepoint_id = int(timepoint_id)
		except:
			msg = QMessageBox()
			msg.setText(f'Timepoint provided must be an integer!')
			msg.exec()
			self.tracking_corrector_timepoint_line_edit.setText(str(self.active_timepoint_id))
			return
	
		# make sure timepoint valid
		if not (1 <= timepoint_id <= self.main_widget.num_timepoints()):
			msg = QMessageBox()
			msg.setText(f'Timepoint is not valid!')
			msg.exec()
			self.tracking_corrector_timepoint_line_edit.setText(str(self.active_timepoint_id))
			return

		# set timepoint
		self.active_timepoint_id = timepoint_id
		self.main_widget.set_viewer_to_timepoint(timepoint_id)

		# display tracking corrector
		self.display_tracking_corrector()


	def display_tracking_corrector(self):

		'''
		display tracking corrector

		'''


		# remove previous layer and hide others
		self.main_widget.remove_layer('tracking corrector')
		self.main_widget.hide_all_layers_except(['raw', 'binary segmentation'])

		# reset cell selected
		self.tracking_corrector_cell_selected_line_edit.setText('-')
		self.tracking_corrector_cell_selected_line_edit.setStyleSheet('color: #ba5656;')

		# get timepoint id for tracking corrector
		timepoint_id = self.active_timepoint_id
		self.tracking_corrector_timepoint_line_edit.setText(str(timepoint_id))

		# get track type
		track_type = self.track_type_cbox.currentText()

		# get current timepoint
		timepoint = self.main_widget.seg.get_timepoint(timepoint_id)

		# iterate through cells in timepoint and 
		# add to end track or start track lists
		start_local_cell_ids, end_local_cell_ids = [], []
		for local_cell_id, local_cell in timepoint.cells.items():

			# get global id
			global_cell_id = local_cell.global_id

			# make sure global id is not none
			if global_cell_id is None:
				continue

			# get global cell
			global_cell = self.main_widget.seg.cells[global_cell_id]

			# end track
			if track_type in ['end', 'all'] and global_cell.last_timepoint_id() == timepoint.id:
				end_local_cell_ids.append(local_cell_id)

			# start track
			if track_type in ['start', 'all'] and global_cell.first_timepoint_id() == timepoint.id:
				start_local_cell_ids.append(local_cell_id)


		# update number of cells
		num_errors = 0
		if track_type in ['start', 'all']:
			num_errors += len(start_local_cell_ids)

		if track_type in ['end', 'all']:
			num_errors += len(end_local_cell_ids)

		# set text for potential number of errors
		self.potential_tracking_errors_line_edit.setText(str(num_errors))
	
	
		# show the cells whose track ends in red
		# and start in green
		
		# create rgb image
		track_image = np.zeros(shape=list(self.main_widget.image_shape())  + [3]).astype(np.uint8)

		# show all tracks that end in timepoint
		if track_type in ['all', 'end'] and len(end_local_cell_ids) > 0:
			end_track_image = self.main_widget.seg.get_timepoint(timepoint_id).to_standard_image(
				cell_ids=end_local_cell_ids,
				colorize=True,
				color=np.array([255,0,0])
			)
			track_image[timepoint_id-1] += end_track_image

		# show all tracks that start in timepoint
		if track_type in ['all', 'start'] and len(start_local_cell_ids) > 0:
			start_track_image = self.main_widget.seg.get_timepoint(timepoint_id).to_standard_image(
				cell_ids=start_local_cell_ids,
				colorize=True,
				color=np.array([0,255,0])
			)
			track_image[timepoint_id-1] += start_track_image

		# create new layer and show global cell outlined
		image_layer = napari.layers.Image(
			data=track_image,
			name='tracking corrector',
			rgb=True,
			blending='additive',
			opacity=.5,
		)
		
		image_layer.contrast_limits = (0, 255)

		self.main_widget.add_layer_to_viewer(
			layer=image_layer,
			position='top'
		)
	
		# register double click callback
		self.register_mouse_double_click_callback_tracking_corrector('tracking corrector')
	


	def deactivate_tracking_corrector(self):

		'''
		deactivate tracking corrector

		'''

		# change text and color
		self.toggle_tracking_corrector_btn.setText('Activate Tracking Corrector')
		self.toggle_tracking_corrector_btn.setStyleSheet(
				"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.toggle_tracking_corrector_btn.update()

		# set text
		self.potential_tracking_errors_line_edit.setText('-')
		self.tracking_corrector_timepoint_line_edit.setText(str(self.main_widget.current_timepoint_id()))

		self.tracking_corrector_timepoint_left_btn.setEnabled(False)
		self.tracking_corrector_timepoint_right_btn.setEnabled(False)
		self.tracking_corrector_timepoint_line_edit.setEnabled(False)

		self.tracking_corrector_cell_selected_line_edit.setText('-')
		self.tracking_corrector_cell_selected_line_edit.setStyleSheet('color: #ba5656;')

		self.tracking_corrector_timepoint_left_btn.setEnabled(False)
		self.tracking_corrector_timepoint_right_btn.setEnabled(False)

		# remove tracking corrector layer
		self.main_widget.remove_layer('tracking corrector')

		# set all layers visible
		self.main_widget.set_all_layers_visible()


	def set_tracking_updated_state(self):

		'''
		set tracking updated state

		'''

		# if in tracking corrector mode
		# redisplay the tracking corrector
		if self.in_tracking_corrector_mode():
			self.display_tracking_corrector()


	def set_initial_state(self):

		'''
		set initial state

		'''


		self.toggle_tracking_corrector_btn.setEnabled(False)	
		self.tracking_corrector_timepoint_line_edit.setEnabled(False)

		self.tracking_corrector_timepoint_left_btn.setEnabled(False)
		self.tracking_corrector_timepoint_right_btn.setEnabled(False)
		
		self.tracking_corrector_cell_selected_line_edit.setEnabled(False)
		self.tracking_corrector_cell_selected_line_edit.setText('-')
	
		self.potential_tracking_errors_line_edit.setEnabled(False)	
		self.potential_tracking_errors_line_edit.setText('-')

		self.track_type_cbox.setEnabled(False)
		self.track_type_cbox.setCurrentText('all')




	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''



		# deactivate tracking corrector
		self.deactivate_tracking_corrector()
	
		self.toggle_tracking_corrector_btn.setEnabled(True)	
		self.tracking_corrector_timepoint_line_edit.setEnabled(True)

	
		self.tracking_corrector_cell_selected_line_edit.setEnabled(True)
		self.tracking_corrector_cell_selected_line_edit.setText('-')
	
		self.potential_tracking_errors_line_edit.setEnabled(True)	
		self.potential_tracking_errors_line_edit.setText('-')

		self.track_type_cbox.setCurrentText('all')
		self.track_type_cbox.setEnabled(True)


	def set_timepoint(self, timepoint_id):

		'''
		set timepoint

		'''

		self.main_widget.get_widget('Tracking').forced_tracks_widget.timepoint_combobox.setCurrentText(str(timepoint_id))



	def tracking_corrector_cell_selected(self):

		'''
		true if cell selected in tracking corrector

		'''

		return self.tracking_corrector_cell_selected_line_edit.text() != '-'

	
	def register_mouse_double_click_callback_tracking_corrector(self, layer_name):

		'''
		mouse double click callback
	
		'''

		@self.main_widget.get_layer(layer_name).mouse_double_click_callbacks.append
		def on_second_click_of_double_click(layer, event):
			

			# end track timepoint
			track_timepoint_id = self.active_timepoint_id
			track_timepoint = self.main_widget.seg.get_timepoint(track_timepoint_id)
		
			# double left click
			if event.button == 1:

				# get cursor position and timepoint
				_, timepoint_idx, cursor_y, cursor_x = event.position
				click_timepoint_id, cursor_x, cursor_y = int(timepoint_idx) + 1, int(np.round(cursor_x)), int(np.round(cursor_y))
				
				# get timepoint
				click_timepoint = self.main_widget.seg.get_timepoint(click_timepoint_id)

				# make sure cursor is in valid location
				if not click_timepoint.is_coord_valid(cursor_x, cursor_y):
					return

				# get local cell id based on cursor location
				local_cell_id = click_timepoint.labeled_image[cursor_y, cursor_x]
		
				# zero is not a cell
				if local_cell_id == 0:
					return

				# get local cell object
				local_cell = self.main_widget.seg.get_timepoint(click_timepoint_id).get_cell(local_cell_id)

				# if cell not selected then double click to select 
				# a cell and to show options in next timepoint
				if not self.tracking_corrector_cell_selected():
					
					# timepoint id should be same as end track timepoint
					if click_timepoint_id != track_timepoint_id:
						msg = QMessageBox()
						msg.setText(f'Tracks can only be corrected for the active timepoint. The active timepoint is timepoint {track_timepoint_id}.')
						msg.exec()
						return

					# make sure local cell is actually one displayed
					# by making sure cell is colored in layer
					cell_color = self.main_widget.get_layer('tracking corrector').data[click_timepoint_id-1, local_cell.coords[0][1], local_cell.coords[0][0]]
					if np.all(cell_color == 0):
						return
				
					# get global id
					global_cell_id = local_cell.global_id

					# update cell selected line edit
					self.tracking_corrector_cell_selected_line_edit.setText(f'Global: {global_cell_id}    Local: {local_cell_id}')
					self.tracking_corrector_cell_selected_line_edit.setStyleSheet('color: #75a374;')

					
			
					# track ends
					adjacent_timepoints = []
					if cell_color[0] == 255 and track_timepoint_id < self.main_widget.num_timepoints():
						adjacent_timepoints.append(self.main_widget.seg.get_timepoint(track_timepoint_id + 1))
					
					# track starts
					if cell_color[1] == 255 and track_timepoint_id > 1:
						adjacent_timepoints.append(self.main_widget.seg.get_timepoint(track_timepoint_id - 1))
					
					
					# get cell in corrector timepoint
					track_cell = track_timepoint.get_cell(local_cell_id)
					
					for adjacent_timepoint in adjacent_timepoints:

						# get all unique cell ids underneath cell in next timepoint
						adjacent_timepoint_cell_ids = np.unique(adjacent_timepoint.labeled_image[track_cell.coords[:,1], track_cell.coords[:,0]]).tolist()

						# remove 0
						if 0 in adjacent_timepoint_cell_ids:
							adjacent_timepoint_cell_ids.remove(0)

						# add all adjacent cells
						all_cell_ids = set()
						for cell_id in adjacent_timepoint_cell_ids:
							all_cell_ids.update(adjacent_timepoint.get_cell(cell_id).compute_adjacent_cell_ids())
							all_cell_ids.add(cell_id)
						all_cell_ids = list(all_cell_ids)
			
						# show all tracks that end in timepoint
						image = adjacent_timepoint.to_standard_image(
							cell_ids=all_cell_ids,
							colorize=True
						)

						# set data
						self.main_widget.get_layer('tracking corrector').data[adjacent_timepoint.id-1] = image
					
					self.main_widget.get_layer('tracking corrector').refresh()

					# set timepoint either forward or back
					if track_timepoint_id+1 in [timepoint.id for timepoint in adjacent_timepoints]:
						self.main_widget.set_viewer_to_timepoint(track_timepoint_id + 1)
					elif track_timepoint_id-1 in [timepoint.id for timepoint in adjacent_timepoints]:
						self.main_widget.set_viewer_to_timepoint(track_timepoint_id - 1)

				else:

					# create link forced track between cells

					
					# must select in next or previous timepoint
					if click_timepoint_id not in [track_timepoint_id-1 , track_timepoint_id + 1]:
						return

					# get local cell id of cell in previous timepoint
					track_local_cell_id = self.tracking_corrector_cell_selected_line_edit.text().split('    ')[1].split(':')[-1]
					track_local_cell_id = int(track_local_cell_id)
				

					# make sure local cell id is displayed
					local_cell_selected_color = self.main_widget.get_layer('tracking corrector').data[click_timepoint_id-1, cursor_y, cursor_x]
					if np.all(local_cell_selected_color == 0):
						return

					# track either backwards or forwards depending on click
					if click_timepoint_id == (track_timepoint_id - 1):
						forced_track_dict = {
							int(track_timepoint_id-1):int(local_cell_id), 
							int(track_timepoint_id):int(track_local_cell_id)
						}

					elif click_timepoint_id == (track_timepoint_id + 1):
						forced_track_dict = {
							int(track_timepoint_id):int(track_local_cell_id), 
							int(track_timepoint_id + 1):int(local_cell_id)
						}

					# add link forced track
					valid_forced_tracks = self.main_widget.get_widget('Tracking').forced_tracks_widget.add_link_forced_track(forced_track_dict)

					# error message if success
					if len(valid_forced_tracks) > 0:

				
						msg = QMessageBox()
						msg.setText(f'Successfully linked cells with a forced track!')
						msg.exec()

					# set timepoint
					self.main_widget.set_viewer_to_timepoint(track_timepoint_id)

					# display the tracking corrector
					self.display_tracking_corrector()
					
			if event.button == 2:

				# right double click to reset

		
				# set timepoint back
				self.main_widget.set_viewer_to_timepoint(track_timepoint_id)

				# re display
				self.display_tracking_corrector()
