from qtpy.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, \
							QTableWidget, QTableWidgetItem, QDialog, QComboBox, QPushButton, \
							QMessageBox, QCheckBox, QStyle, QApplication, QWidget
from qtpy.QtCore import Qt
from qtpy.QtGui import QColor, QBrush, QPalette, QGuiApplication, QFont, QIcon

from separator_widget import SeparatorWidget
from seg_analyzer.core import utils

from os.path import join, abspath, dirname, exists

import napari
import numpy as np
from custom_widget import CustomWidget


class ForcedTracksWidget(CustomWidget):

	def __init__(
		self,
		main_widget,
		title='Force Tracks',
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

		# setup ui
		self.setup_ui()

	
		# add stretch
		self.layout().addStretch(1)


	def setup_ui(self):

		'''
		setup ui

		'''

		h_layout = QHBoxLayout()
		self.timepoint_combobox = QComboBox()
		self.timepoint_combobox.currentIndexChanged.connect(self.timepoint_combobox_current_index_changed)

		l = QLabel('Timepoint:')
		l.setFixedWidth(75)
		self.timepoint_combobox.setFixedWidth(100)
		h_layout.addWidget(l)
		h_layout.addWidget(self.timepoint_combobox)
		h_layout.addWidget(QWidget())
		self.layout().addLayout(h_layout)


		self.forced_tracks_table = QTableWidget()
		self.layout().addWidget(self.forced_tracks_table)

		h_layout = QHBoxLayout()
		self.start_track_btn = QPushButton('Start Track')
		self.start_track_btn.clicked.connect(self.start_track_btn_clicked)
		self.link_track_btn = QPushButton('Link Track')
		self.link_track_btn.clicked.connect(self.link_track_btn_clicked)
		self.end_track_btn = QPushButton('End Track')
		self.end_track_btn.clicked.connect(self.end_track_btn_clicked)
		self.divide_track_btn = QPushButton('Divide Track')
		self.divide_track_btn.clicked.connect(self.divide_track_btn_clicked)
		h_layout.addWidget(self.start_track_btn)
		h_layout.addWidget(self.link_track_btn)
		h_layout.addWidget(self.end_track_btn)
		h_layout.addWidget(self.divide_track_btn)
		self.layout().addLayout(h_layout)

		self.start_track_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		self.end_track_btn.setStyleSheet(
			"""
			QPushButton {
			    background-color: #573b3b;
			}
			QPushButton:hover {
			    background-color: #6e4d4d;
			}
			"""
		)

		self.link_track_btn.setStyleSheet("""
			QPushButton {
				background-color: #2f455c;
			}
			QPushButton:hover {
				background-color: #3c5873;
			}
		""")

		self.divide_track_btn.setStyleSheet(
		    """
		    QPushButton {
		        background-color: #5c4a2f;
		    }
		    QPushButton:hover {
		        background-color: #735c3c;
		    }
		    """
		)


	
	def _segmentation_corrected(self):

		'''
		called when segmentation is corrected

		'''


		# update forced tracks table
		self.update_forced_tracks_table()


	def _viewer_timepoint_updated(self):

		'''
		viewer timepoint updated
	
		'''
		
		# set timepoint display if not in tracking corrector mode
		if not self.main_widget.in_tracking_corrector_mode():
			self.set_timepoint(self.main_widget.current_timepoint_id())
		
	

	def set_initial_state(self):

		'''
		set initial state

		'''


		self.timepoint_combobox.clear()

		self.forced_tracks_table.clearContents() 
		self.forced_tracks_table.setColumnCount(0)
		self.forced_tracks_table.setRowCount(0)

		self.start_track_btn.setEnabled(False)
		self.link_track_btn.setEnabled(False)		
		self.end_track_btn.setEnabled(False)




	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''

		# reset forced tracks table
		self.reset()

		self.start_track_btn.setEnabled(True)
		self.link_track_btn.setEnabled(True)		
		self.end_track_btn.setEnabled(True)

	def end_track_btn_clicked(self):

		'''
		end track button clicked

		'''

		if self.main_widget.layer_exists('end track'):
			return

		# create points layer
		points_layer = napari.layers.Points(
			size=5, 
			ndim=3, 
			name='end track'
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=points_layer,
			position='top'
		)

		# set symbol to x
		points_layer.current_symbol = 'x'

		# set color
		points_layer.current_face_color = 'red'
		points_layer.current_edge_color = 'red'
		points_layer.current_size = 5

		# register enter callback
		self.register_start_end_track_enter_callback('end track')

		# change to add mode
		self.main_widget.get_layer('end track').mode = 'add'


	def start_track_btn_clicked(self):

		'''
		start track button clicked

		'''

		if self.main_widget.layer_exists('start track'):
			return

		# create points layer
		points_layer = napari.layers.Points(
			size=5, 
			ndim=3, 
			name='start track'
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=points_layer,
			position='top'
		)

		# set symbol to x
		points_layer.current_symbol = 'disc'

		# set color
		points_layer.current_face_color = 'green'
		points_layer.current_edge_color = 'green'
		points_layer.current_size = 5

		# register enter callback
		self.register_start_end_track_enter_callback('start track')

		# set to add mode
		self.main_widget.get_layer('start track').mode = 'add'



	def register_start_end_track_enter_callback(self, layer_name):

		'''
		register enter callback
	
		'''

		@self.main_widget.get_layer(layer_name).bind_key('Enter', overwrite=True)
		def enter_press_callback(viewer):

			''' 
			enter pressed

				- could either be start track, end track

			'''

			# get track type based on layer name
			if layer_name == 'start track':
				track_type = 'start'
			elif layer_name == 'end track':
				track_type = 'end'
		
			# get data from correct track layer
			points = self.main_widget.get_layer(layer_name).data

			# image shape
			_, image_height, image_width = self.main_widget.image_shape()
			
			# compile all points into a list of dictionaries
			forced_tracks = []
			for point in points:
		
				# get timepoint id and point
				timepoint_id = int(point[0]) + 1
				point_x, point_y = int(np.round(point[2])), int(np.round(point[1]))

				# validate point
				if not (0 <= point_x < image_width) or not (0 <= point_y < image_height):
					continue
		
		
		
				# get local cell id
				timepoint = self.main_widget.seg.get_timepoint(timepoint_id)
				local_cell_id = timepoint.labeled_image[point_y, point_x]

				# dont allow cell id to be 0
				if local_cell_id == 0:
					continue
				
				# store in dictionary
				forced_tracks.append([int(timepoint_id), int(local_cell_id)])


			# remove correct tracks layer
			self.main_widget.remove_layer(layer_name)


			# for start and end tracks must be at least 1 selected
			if len(forced_tracks) < 1:
				msg = QMessageBox()
				msg.setText(f'Correct Tracking Failed: Must select at least 1 point but only {len(forced_tracks)} valid selected!')
				msg.exec()
				return


			# add the forced track
			valid_forced_tracks, invalid_forced_tracks = self.main_widget.seg.add_start_end_forced_tracks(
				forced_tracks=forced_tracks,
				forced_track_type=track_type
			)


			# retrack cells if at least one valid
			if len(valid_forced_tracks) > 0:

				# get timepoint ids for valid
				valid_timepoint_ids = list(set([forced_track_list[0] for forced_track_list in valid_forced_tracks]))

				self.main_widget.track(
					timepoints=valid_timepoint_ids,
					track_nodes_and_edges=self.main_widget.node_edge_mode(),
					progress_bar=True
				)
	

				# reset table
				self.update_forced_tracks_table()

				# re display instance 
				self.main_widget.display_instance_segmentation(source='add start/end forced track')

			# display message
			if len(invalid_forced_tracks) > 0:

				msg = 'Add forced tracks failed for the following:\n\n'
				for invalid_track in invalid_forced_tracks:
					msg += f'Timepoint: {invalid_track[0]}  Local Cell ID: {invalid_track[1]}  due to {invalid_track[2]}\n'

				msg_box = QMessageBox()
				msg_box.setText(msg)
				msg_box.exec()


	def register_link_track_enter_callback(self, layer_name):

		'''
		register enter callback

		'''

		@self.main_widget.get_layer(layer_name).bind_key('Enter', overwrite=True)
		def enter_press_callback(viewer):

			''' 
			enter pressed

			'''

			# get data from correct track layer
			points = self.main_widget.get_layer(layer_name).data

			# image shape
			_, image_height, image_width = self.main_widget.image_shape()
			
			# compile all points into a dictionary
			forced_track_dict = {}
			for point in points:
		
				# get timepoint id and point
				timepoint_id = int(point[0]) + 1
				point_x, point_y = int(np.round(point[2])), int(np.round(point[1]))

				# validate point
				if not (0 <= point_x < image_width) or not (0 <= point_y < image_height):
					msg = QMessageBox()
					msg.setText(f'Link Forced Track Failed: Point selected outside the image!')
					msg.exec()
					self.main_widget.remove_layer(layer_name)
					return

		
				# get local cell id
				timepoint = self.main_widget.seg.get_timepoint(timepoint_id)
				local_cell_id = timepoint.labeled_image[point_y, point_x]

				# dont allow for duplicate timepoint ids for track
				if timepoint_id in forced_track_dict:
					msg = QMessageBox()
					msg.setText(f'Link Forced Track Failed: Multiple points selected in timepoint {timepoint_id}!')
					msg.exec()
					self.main_widget.remove_layer(layer_name)
					return

				# dont allow cell id to be 0
				if local_cell_id == 0:
					msg = QMessageBox()
					msg.setText(f'Link Forced Track Failed: Invalid cell selected!')
					msg.exec()
					self.main_widget.remove_layer(layer_name)
					return

	
				# store in dictionary
				forced_track_dict[timepoint_id] = int(local_cell_id)

			
			# remove correct tracks layer
			self.main_widget.remove_layer(layer_name)

			# must be more than 1 cell chosen for track type
			if len(forced_track_dict) <= 1:
				msg = QMessageBox()
				msg.setText(f'Link Forced Track Failed: Must select at least 2 points but only {len(forced_track_dict)} were selected!')
				msg.exec()
				return


			# dont allow non consecutive timepoints for track type
			timepoint_ids = list(forced_track_dict.keys())
			if max(timepoint_ids) - min(timepoint_ids) != len(timepoint_ids) - 1:
				msg = QMessageBox()
				msg.setText('Link Forced Track Failed: Timepoints selected must be consecutive!')
				msg.exec()
				return


			# add link forced track
			self.add_link_forced_track(forced_track_dict)
	

	def register_divide_track_enter_callback(self):

		'''
		register enter callback

		'''

		@self.main_widget.get_layer('divide track').bind_key('Enter', overwrite=True)
		def enter_press_callback(viewer):

			''' 
			enter pressed

			'''

			# get data from correct track layer
			points = self.main_widget.get_layer('divide track').data

			# call divide track
			flag, msg = self.divide_track(points)

			# remove the layer
			self.main_widget.remove_layer('divide track')

			# show message
			msg_box = QMessageBox()
			msg_box.setText(msg)
			msg_box.exec()

		

			

	def divide_track(self, points):

		'''
		divide track

		'''
		
		# must be exactly 3 points
		if len(points) != 3:
			return False, f'Divide Track Failed: Must place exactly 3 points to divide a track. {len(points)} points were placed.'

		# must have two points placed in timepoints after first timepoint
		timepoint_ids = np.sort(points[:,0] + 1).astype(int).tolist()
		if timepoint_ids[1] != timepoint_ids[2] or timepoint_ids[0] + 1 !=  timepoint_ids[1]:
			return False, f'Divide Track Failed: Must place 2 points one timepoint after the first timepoint. Points were placed in timepoints {timepoint_ids}'

		# compile all points into a dictionary
		forced_track_dict = {
			timepoint_ids[0]:[],
			timepoint_ids[1]:[]
		}


		# image shape
		_, image_height, image_width = self.main_widget.image_shape()
			
		for point in points:
	
			# get timepoint id and point
			timepoint_id = int(point[0]) + 1
			point_x, point_y = int(np.round(point[2])), int(np.round(point[1]))

			# validate point
			if not (0 <= point_x < image_width) or not (0 <= point_y < image_height):
				return False, f'Divide Forced Track Failed: Point placed outside of image.' 

			# get local cell id
			timepoint = self.main_widget.seg.get_timepoint(timepoint_id)
			local_cell_id = timepoint.labeled_image[point_y, point_x]

			# dont allow cell id to be 0
			if local_cell_id == 0:
				return False, f'Divide Forced Track Failed: Point placed on background pixel.' 
		
			# dont allow cell to already exist in timepoint
			if local_cell_id in forced_track_dict[timepoint_id]:
				return False, f'Divide Forced Track Failed: Two points placed on the same cell in timepoint {timepoint_id}' 

			# store in dictionary
			forced_track_dict[timepoint_id].append(int(local_cell_id))

		# add the forced division track
		flag, msg = self.main_widget.seg.add_division_forced_track(
			forced_track_dict=forced_track_dict
		)

		# if adding division failed
		if not flag:
			return False, msg


		self.main_widget.track(
			timepoints=[timepoint_ids[0], timepoint_ids[1]],
			track_nodes_and_edges=self.main_widget.node_edge_mode(),
			progress_bar=True
		)

		# reset table
		self.update_forced_tracks_table()

		# re display instance segmentation
		self.main_widget.display_instance_segmentation(source='divide track forced track')

		return True, msg

	def add_link_forced_track(self, forced_track_dict):

		'''
		add link forced track

		'''

		# add the forced track
		valid_forced_tracks, invalid_forced_tracks = self.main_widget.seg.add_link_forced_track(forced_track=forced_track_dict)

		# retrack cells if at least one valid
		if len(valid_forced_tracks) > 0:

			# get timepoint ids
			# need to add 1 to track from next timepoint
			valid_timepoint_ids = list(set([forced_track_list[0] + 1 for forced_track_list in valid_forced_tracks]))

			self.main_widget.track(
				timepoints=valid_timepoint_ids,
				track_nodes_and_edges=self.main_widget.node_edge_mode(),
				progress_bar=True
			)

			# reset table
			self.update_forced_tracks_table()

			# re display instance segmentation
			self.main_widget.display_instance_segmentation(source='add track forced track')

		# display message
		if len(invalid_forced_tracks) > 0:

			msg = 'Add forced tracks failed for the following:\n\n'
			for invalid_track in invalid_forced_tracks:
				msg += f'Timepoint: {invalid_track[0]}  Local Cell ID: {invalid_track[1]}  Next Local Cell ID: {invalid_track[2]} due to {invalid_track[3]}\n'

			msg_box = QMessageBox()
			msg_box.setText(msg)
			msg_box.exec()


		return valid_forced_tracks


	def divide_track_btn_clicked(self):

		'''
		link track button clicked	

		'''

		if self.main_widget.layer_exists('divide track'):
			return

		# create points layer
		points_layer = napari.layers.Points(
			size=5, 
			ndim=3, 
			name='divide track'
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=points_layer,
			position='top',
		)

		# register enter callback
		self.register_divide_track_enter_callback()

		# change to add mode
		self.main_widget.get_layer('divide track').mode = 'add'

	def link_track_btn_clicked(self):

		'''
		link track button clicked	

		'''

		if self.main_widget.layer_exists('link track'):
			return

		# create points layer
		points_layer = napari.layers.Points(
			size=5, 
			ndim=3, 
			name='link track'
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=points_layer,
			position='top',
		)

		# register enter callback
		self.register_link_track_enter_callback('link track')

		# change to add mode
		self.main_widget.get_layer('link track').mode = 'add'

	def reset(self):

		'''
		reset widget
	
		'''

		# reset timepoint combobox
		self.timepoint_combobox.clear()
		self.timepoint_combobox.addItems([str(x) for x in self.main_widget.timepoint_ids()])


		# update forced tracks table
		self.update_forced_tracks_table()

	def timepoint_combobox_current_index_changed(self):

		'''
		track type combobox index changed

		'''

		self.update_forced_tracks_table()



	def table_width(self):

		'''
		gets table width

		'''
		total_width = 0
		column_count = self.forced_tracks_table.columnCount()
		for col in range(column_count):
			total_width += self.forced_tracks_table.columnWidth(col)

		total_width += self.forced_tracks_table.verticalHeader().width()  

		return total_width

	def table_height(self):

		'''
		gets table width

		'''
		total_height = 0
		row_count = self.forced_tracks_table.rowCount()
		for row in range(row_count):
			total_height += self.forced_tracks_table.rowHeight(row)

		total_height += self.forced_tracks_table.horizontalHeader().height()  

		return total_height

	def set_timepoint(self, timepoint_id):

		'''
		set timepoint

		'''

		self.timepoint_combobox.setCurrentText(str(timepoint_id))


	def update_forced_tracks_table(self):

		'''
		update forced tracks

		'''

		# clear contents
		self.forced_tracks_table.clearContents() 
		self.forced_tracks_table.setColumnCount(0)
		self.forced_tracks_table.setRowCount(0)

		# make sure seg exists
		if self.main_widget.seg is None:
			return

		# make sure forced tracks exists
		if self.main_widget.seg.forced_tracks is None:
			return

		# get forced track type and timepoint
		timepoint_id = self.timepoint_combobox.currentText()
		if timepoint_id == '':
			return
		timepoint_id = int(timepoint_id)


		# set number of rows to be number of forced tracks
		# start + end + link from before and current
		num_forced_tracks = 0
		num_forced_tracks += len(self.main_widget.seg.forced_tracks['start'][timepoint_id])
		num_forced_tracks += len(self.main_widget.seg.forced_tracks['end'][timepoint_id])
		if timepoint_id < self.main_widget.num_timepoints():
			num_forced_tracks += len(self.main_widget.seg.forced_tracks['link'][timepoint_id])
			num_forced_tracks += len(self.main_widget.seg.forced_tracks['divide'][timepoint_id])
		if timepoint_id > 1:
			num_forced_tracks += len(self.main_widget.seg.forced_tracks['link'][timepoint_id-1])
			num_forced_tracks += len(self.main_widget.seg.forced_tracks['divide'][timepoint_id-1])
		
		# empty table if none
		if num_forced_tracks == 0:
			return

		self.forced_tracks_table.setRowCount(num_forced_tracks) 

		# set number of columns
		self.forced_tracks_table.setColumnCount(7) 
		if timepoint_id == 1:
			self.forced_tracks_table.setHorizontalHeaderLabels(['Global ID', 'Type', 'View', '', f'Local ID (t={timepoint_id})', f'Local ID (t={timepoint_id+1})', 'Remove'])  
		elif timepoint_id == self.main_widget.num_timepoints():
			self.forced_tracks_table.setHorizontalHeaderLabels(['Global ID', 'Type', 'View', f'Local ID (t={timepoint_id-1})', f'Local ID (t={timepoint_id})', 'Remove', ''])  
		else:
			self.forced_tracks_table.setHorizontalHeaderLabels(['Global ID', 'Type', 'View', f'Local ID (t={timepoint_id-1})', f'Local ID (t={timepoint_id})', f'Local ID (t={timepoint_id+1})', 'Remove'])  

	
		# remove vertical header
		self.forced_tracks_table.verticalHeader().setVisible(False)
	
		# keep track of row in table
		row_idx = 0
		self.forced_tracks_in_table = []

		# compile forced tracks
		# create list of length 5 tuples
		# for cell ids in global, track type, prev, cur, next
		forced_tracks_to_display = []
		forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id, 'start', '',local_cell_id,'') for local_cell_id in self.main_widget.seg.forced_tracks['start'][timepoint_id]]
		forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id, 'end',  '',local_cell_id,'') for local_cell_id in self.main_widget.seg.forced_tracks['end'][timepoint_id]]
		if timepoint_id < self.main_widget.num_timepoints():
			forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id ,'link', '', local_cell_id, local_cell_id_next) for local_cell_id, local_cell_id_next in self.main_widget.seg.forced_tracks['link'][timepoint_id].items()]	
			forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id ,'divide', '', local_cell_id, ",".join([str(x) for x in local_cell_ids_next])) for local_cell_id, local_cell_ids_next in self.main_widget.seg.forced_tracks['divide'][timepoint_id].items()]	
		if timepoint_id > 1:
			forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id-1).get_cell(local_cell_id).global_id, 'link', local_cell_id, local_cell_id_next, '') for local_cell_id, local_cell_id_next in self.main_widget.seg.forced_tracks['link'][timepoint_id-1].items()]
			forced_tracks_to_display += [(self.main_widget.seg.get_timepoint(timepoint_id-1).get_cell(local_cell_id).global_id, 'divide', local_cell_id, ",".join([str(x) for x in local_cell_ids_next]), '') for local_cell_id, local_cell_ids_next in self.main_widget.seg.forced_tracks['divide'][timepoint_id-1].items()]

		# sort forced tracks by global id
		forced_tracks_to_display = sorted(forced_tracks_to_display, key=lambda x: x[0])

		# iterate through forced tracks
		for forced_track in forced_tracks_to_display:

			# extract info
			global_cell_id, track_type, prev_local_cell_id, local_cell_id, next_local_cell_id = forced_track

			# get global id
			global_id_item = QTableWidgetItem(f'{global_cell_id}')
			global_id_item.setFlags(global_id_item.flags() & ~Qt.ItemIsEnabled)
			font = global_id_item.font()
			font.setBold(True)
			global_id_item.setFont(font)
			global_id_item.setTextAlignment(Qt.AlignCenter)
			self.forced_tracks_table.setItem(row_idx, 0, global_id_item) 

			# track type
			track_type_item = QTableWidgetItem(f'{track_type}')
			track_type_item.setFlags(global_id_item.flags() & ~Qt.ItemIsEnabled)
			font = global_id_item.font()
			font.setBold(True)
			track_type_item.setFont(font)
			track_type_item.setTextAlignment(Qt.AlignCenter)
			if track_type == 'end':
				track_type_item.setForeground(QColor(255, 0, 0))
			elif track_type == 'start':
				track_type_item.setForeground(QColor(0, 255, 0))
			elif track_type == 'link':
				track_type_item.setForeground(QColor(0, 0, 255))
			elif track_type == 'divide':
				track_type_item.setForeground(QColor(255, 165, 0))

			self.forced_tracks_table.setItem(row_idx, 1, track_type_item) 


			# display local ids
			table_item = QTableWidgetItem(f'{prev_local_cell_id}')
			table_item.setFlags(table_item.flags() & ~Qt.ItemIsEnabled)
			table_item.setTextAlignment(Qt.AlignCenter)
			self.forced_tracks_table.setItem(row_idx, 3, table_item) 

			table_item = QTableWidgetItem(f'{local_cell_id}')
			table_item.setFlags(table_item.flags() & ~Qt.ItemIsEnabled)
			table_item.setTextAlignment(Qt.AlignCenter)
			self.forced_tracks_table.setItem(row_idx, 4, table_item) 

			table_item = QTableWidgetItem(f'{next_local_cell_id}')
			table_item.setFlags(table_item.flags() & ~Qt.ItemIsEnabled)
			table_item.setTextAlignment(Qt.AlignCenter)
			self.forced_tracks_table.setItem(row_idx, 5, table_item) 

			
			# keeps track of ordered list in table
			self.forced_tracks_in_table.append(forced_track)
			row_idx += 1



		# place buttons in columns
		self.forced_track_remove_buttons, self.forced_track_view_buttons = [], []
		remove_col_idx = 6 if timepoint_id != self.main_widget.num_timepoints() else 5
		for row in range(self.forced_tracks_table.rowCount()):

			# view buttons
			view_button = QPushButton()
			icon = QIcon(join(dirname(abspath(__file__)), '..', 'icons', 'view.png'))
			view_button.setIcon(icon)
			view_button.clicked.connect(self.forced_tracks_table_view_button_clicked)
			self.forced_tracks_table.setCellWidget(row, 2, view_button)
			self.forced_track_view_buttons.append(view_button)

			# remove button
			button = QPushButton()
			icon = self.style().standardIcon(QStyle.SP_DialogCancelButton)
			button.setIcon(icon)
			button.clicked.connect(self.forced_tracks_table_remove_button_clicked)
			self.forced_tracks_table.setCellWidget(row, remove_col_idx, button)
			self.forced_track_remove_buttons.append(button)


		# resize columns to content
		self.forced_tracks_table.resizeColumnsToContents()   

		total_height = self.forced_tracks_table.horizontalHeader().height()
		for row in range(self.forced_tracks_table.rowCount()):
			total_height += self.forced_tracks_table.rowHeight(row)
		self.forced_tracks_table.setFixedHeight(total_height)

		total_width = self.forced_tracks_table.verticalHeader().width()
		for column in range(self.forced_tracks_table.columnCount()):
			total_width += self.forced_tracks_table.columnWidth(column)
		self.forced_tracks_table.setFixedWidth(total_width)

		# update table
		self.forced_tracks_table.update()

		# set max height for table
		screen = QApplication.primaryScreen()
		screen_size = screen.size()
		height = int(screen_size.height() * 0.5)
		self.forced_tracks_table.setFixedSize(self.forced_tracks_table.width(), height)

		self.forced_tracks_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
		

	
	def forced_tracks_table_remove_button_clicked(self):

		'''
		remove forced tracks button clicked

		'''

	
		# get forced track type and timepoint
		timepoint_id = int(self.timepoint_combobox.currentText())

		# get row in table
		row_idx = self.forced_track_remove_buttons.index(self.sender())

		# get forced track to view
		global_id, track_type, prev_local_cell_id, local_cell_id, next_local_cell_id = self.forced_tracks_in_table[row_idx]

		# determine timepoint id and cell id
		timepoint_id_to_remove = timepoint_id
		local_cell_id_to_remove = local_cell_id
		if track_type in ['link', 'divide'] and next_local_cell_id == '':
			timepoint_id_to_remove = timepoint_id-1
			local_cell_id_to_remove = prev_local_cell_id

		# remove forced track
		self.main_widget.seg.remove_forced_track(
			forced_track_type=track_type,
			timepoint_id=timepoint_id_to_remove,
			local_cell_id=local_cell_id_to_remove
		)


		# timepoint to retrack
		if track_type in ['start', 'end']:
			timepoint_id_to_retrack = timepoint_id
		elif track_type in ['link', 'divide']:
			if prev_local_cell_id == '':
				timepoint_id_to_retrack = timepoint_id + 1
			elif next_local_cell_id == '':
				timepoint_id_to_retrack = timepoint_id

		# retrack
		self.main_widget.track(
			timepoints=[timepoint_id_to_retrack],
			track_nodes_and_edges=self.main_widget.node_edge_mode(),
			progress_bar=True
		)


		# reset table
		self.update_forced_tracks_table()

		# if in correct tracking mode re display
		if self.main_widget.in_tracking_corrector_mode():
			self.main_widget.get_widget('Tracking').tracking_corrector_widget.display_tracking_corrector()

		# re display instance 
		self.main_widget.display_instance_segmentation(source='add start/end forced track')



	def forced_tracks_table_view_button_clicked(self):

		'''
		view button clicked

		'''

		# get timepoint id and track type
		timepoint_id = int(self.timepoint_combobox.currentText())

		# get row in table
		row_idx = self.forced_track_view_buttons.index(self.sender())

		# get forced track to view
		track_type = self.forced_tracks_in_table[row_idx][1]

		# get local cell id
		if track_type == 'divide':

			# extract cell ids
			if self.forced_tracks_in_table[row_idx][2] == '':
				local_cell_id_parent = self.forced_tracks_in_table[row_idx][3]
				local_cell_id_child_a = int(self.forced_tracks_in_table[row_idx][4].split(',')[0])
				local_cell_id_child_b = int(self.forced_tracks_in_table[row_idx][4].split(',')[1])
				global_cell_id_parent = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id_parent).global_id
				global_cell_id_child_a = self.main_widget.seg.get_timepoint(timepoint_id + 1).get_cell(local_cell_id_child_a).global_id	
				global_cell_id_child_b = self.main_widget.seg.get_timepoint(timepoint_id + 1).get_cell(local_cell_id_child_b).global_id
				local_cell_id_to_view = local_cell_id_parent

			else:
				local_cell_id_parent  = self.forced_tracks_in_table[row_idx][2]
				local_cell_id_child_a = int(self.forced_tracks_in_table[row_idx][3].split(',')[0])
				local_cell_id_child_b = int(self.forced_tracks_in_table[row_idx][3].split(',')[1])
				global_cell_id_parent = self.main_widget.seg.get_timepoint(timepoint_id-1).get_cell(local_cell_id_parent).global_id
				global_cell_id_child_a = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id_child_a).global_id	
				global_cell_id_child_b = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id_child_b).global_id	
				local_cell_id_to_view = local_cell_id_child_a

			# compile global cell ids to view
			global_cell_ids = [global_cell_id_parent, global_cell_id_child_a, global_cell_id_child_b]


	
		else:

			# get local cell id
			local_cell_id = self.forced_tracks_in_table[row_idx][3]

			# get global cell id
			global_cell_id = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id	
		
			# global cell ids to view
			global_cell_ids = [global_cell_id]

			# local cell id to view
			local_cell_id_to_view = local_cell_id


		# set timepoint in gui
		self.main_widget.set_current_timepoint(timepoint_id)

		# set cell selected to global cell id
		self.main_widget.get_widget('Cell Selector').update_selector_with_ids(global_cell_ids)
		self.main_widget.get_widget('Cell Selector').id_line_edit_enter_pressed()

		# set camera center and zoom
		centroid = self.main_widget.seg.get_timepoint(timepoint_id).get_cell(local_cell_id_to_view).centroid(pixel_coords=True)
		self.main_widget.set_viewer_to_timepoint(timepoint_id)
		self.main_widget.viewer.camera.center = (timepoint_id, centroid[1], centroid[0])
		self.main_widget.viewer.camera.zoom = 3



	
	