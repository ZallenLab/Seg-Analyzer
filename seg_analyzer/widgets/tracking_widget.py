from qtpy.QtWidgets import QLabel, QPushButton, QCheckBox, QHBoxLayout, \
							QLineEdit, QMessageBox, QSizePolicy, QDialog, QVBoxLayout, QComboBox, \
							QDoubleSpinBox
from qtpy.QtCore import Qt

import napari
import numpy as np
import math
import matplotlib.colors as colors
import matplotlib.colors as mcolors

from window_display_widget import WindowWidget
from forced_tracks_widget import ForcedTracksWidget
from tracking_corrector_widget import TrackingCorrectorWidget
from integer_range_line_edit import IntegerRangeLineEdit
from separator_widget import SeparatorWidget
from custom_widget import CustomWidget

import warnings
warnings.filterwarnings("ignore")


class TrackingWidget(CustomWidget):

	'''
	custom widget to for visualization options

	'''

	def __init__(
		self, 
		main_widget,
		title='Tracking',
		display_title=False
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title
		)

		self.suppress_viewer_timepoint_updated_callback = False

		self.layout().addWidget(SeparatorWidget())

		#timepoint selection
		self.timepoint_selector = IntegerRangeLineEdit(
			label='Timepoints',
			main_widget=self.main_widget
		)
		self.layout().addWidget(self.timepoint_selector)


		h_layout = QHBoxLayout()
		self.track_btn = QPushButton('Track')
		self.track_btn.clicked.connect(self.track_btn_clicked)
		self.track_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.recompute_vector_field_cbox = QCheckBox('Recompute Tracking Vector Field')
		h_layout.addWidget(self.track_btn, 75)
		h_layout.addWidget(self.recompute_vector_field_cbox, 25)
		self.layout().addLayout(h_layout)


		self.layout().addWidget(SeparatorWidget())



		# display visualization checkboxes
		track_lifetimes_visualization_label = QLabel('Track Lifetimes Visualization:')
		track_lifetimes_visualization_label.setFixedWidth(200)
		self.cell_lifetimes_visualization_cbox = QCheckBox('cells')
		self.edge_lifetimes_visualization_cbox = QCheckBox('edges')
		self.node_lifetimes_visualization_cbox = QCheckBox('nodes')
		self.track_lifetimes_visualization_help_btn = QPushButton('?')
		self.track_lifetimes_visualization_help_btn.setFixedWidth(20)
		self.track_lifetimes_visualization_help_btn.clicked.connect(self.track_lifetimes_visualization_help_btn_clicked)

		h_layout = QHBoxLayout()
		h_layout.addWidget(track_lifetimes_visualization_label)
		h_layout.addWidget(self.cell_lifetimes_visualization_cbox)
		h_layout.addWidget(self.edge_lifetimes_visualization_cbox)
		h_layout.addWidget(self.node_lifetimes_visualization_cbox)
		h_layout.addWidget(self.track_lifetimes_visualization_help_btn)
		self.layout().addLayout(h_layout)

		self.display_tracking_vector_field_cbox = QCheckBox('Tracking Vector Field')
		self.display_cosine_similarity_threshold_cbox = QCheckBox('Cosine Similarity Thresholds')

		# vector field update
		h_layout = QHBoxLayout()
		self.update_tracking_vector_field_btn = QPushButton('Update Tracking Vector Field')
		self.display_tracking_vector_field_cbox.toggled.connect(self.display_tracking_vector_field_cbox_toggled)
		self.update_tracking_vector_field_btn.clicked.connect(self.update_tracking_vector_field_btn_clicked)
		self.tracking_vector_field_help_btn = QPushButton('?')
		self.display_tracking_vector_field_cbox.setFixedWidth(225)
		self.tracking_vector_field_help_btn.setFixedWidth(20)
		self.tracking_vector_field_help_btn.clicked.connect(self.tracking_vector_field_help_btn_clicked)
		h_layout.addWidget(self.display_tracking_vector_field_cbox)
		h_layout.addWidget(self.update_tracking_vector_field_btn)
		h_layout.addWidget(self.tracking_vector_field_help_btn)
		self.set_tracking_vector_field_gui_enabled(False)
		self.layout().addLayout(h_layout)


		h_layout = QHBoxLayout()
		self.update_cosine_threshold_btn = QPushButton('Update Cosine Similarity Thresholds')
		self.display_cosine_similarity_threshold_cbox.toggled.connect(self.display_cosine_similarity_threshold_cbox_toggled)
		self.update_cosine_threshold_btn.clicked.connect(self.update_cosine_threshold_btn_clicked)
		self.cosine_threshold_help_btn = QPushButton('?')
		self.cosine_threshold_help_btn.setFixedWidth(20)
		self.cosine_threshold_help_btn.clicked.connect(self.cosine_threshold_help_btn_clicked)
		self.display_cosine_similarity_threshold_cbox.setFixedWidth(225)
		h_layout.addWidget(self.display_cosine_similarity_threshold_cbox)
		h_layout.addWidget(self.update_cosine_threshold_btn)
		h_layout.addWidget(self.cosine_threshold_help_btn)
		self.set_cosine_similarity_threshold_gui_enabled(False)
		self.layout().addLayout(h_layout)

		# forced tracks
		self.forced_tracks_widget = ForcedTracksWidget(self.main_widget)
		self.tracking_corrector_widget = TrackingCorrectorWidget(self.main_widget)

		# create window
		self.forced_tracks_window = WindowWidget(
			main_widget=self.main_widget,
			widgets=[self.forced_tracks_widget],
			title='Force Tracks'
		)

		self.tracking_corrector_window = WindowWidget(
			main_widget=self.main_widget,
			widgets=[self.tracking_corrector_widget],
			title='Tracking Corrector'
		)

		h_layout = QHBoxLayout()
		self.view_forced_tracks_btn = QPushButton('Force Tracks')
		self.view_forced_tracks_btn.clicked.connect(self.view_forced_tracks_btn_clicked)
		self.cell_lifetimes_visualization_cbox.toggled.connect(lambda checked, structure='cell': self.track_lifetimes_visualization_cbox_toggled(checked, structure))
		self.edge_lifetimes_visualization_cbox.toggled.connect(lambda checked, structure='edge': self.track_lifetimes_visualization_cbox_toggled(checked, structure))
		self.node_lifetimes_visualization_cbox.toggled.connect(lambda checked, structure='node': self.track_lifetimes_visualization_cbox_toggled(checked, structure))
		self.correct_tracks_help_btn = QPushButton('?')
		self.correct_tracks_help_btn.setFixedWidth(20)
		self.correct_tracks_help_btn.clicked.connect(self.correct_tracks_help_btn_clicked)
		h_layout.addWidget(self.view_forced_tracks_btn, 95)
		h_layout.addWidget(self.correct_tracks_help_btn, 5)
		self.layout().addLayout(h_layout)

		self.view_forced_tracks_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #2f455c;
			}
			QPushButton:hover {
				background-color: #3c5873;
			}
			"""
		)

		h_layout = QHBoxLayout()
		self.view_tracking_corrector_btn = QPushButton('Tracking Corrector')
		self.view_tracking_corrector_btn.clicked.connect(self.view_tracking_corrector_btn_clicked)
		self.tracking_corrector_help_btn = QPushButton('?')
		self.tracking_corrector_help_btn.setFixedWidth(20)
		self.tracking_corrector_help_btn.clicked.connect(self.tracking_corrector_help_btn_clicked)
		h_layout.addWidget(self.view_tracking_corrector_btn, 95)
		h_layout.addWidget(self.tracking_corrector_help_btn, 5)
		self.layout().addLayout(h_layout)

		self.view_tracking_corrector_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #b35a1f;
			}
			QPushButton:hover {
				background-color: #cc6a24;
			}
			"""
		)


		# tooltip for model test
		self.initialize_vector_tooltip()

		# callback for mouse moved
		self.main_widget.viewer.cursor.events.position.connect(self.mouse_moved)
		self.main_widget.viewer.events.mouse_over_canvas.connect(self.mouse_over_canvas)

		# add stretch
		self.layout().addStretch(1)

	def track_lifetimes_visualization_help_btn_clicked(self):

		'''
		track lifetimes visualization help btn clicked

		'''


		text_string = f'Displays the first and last timepoint of each structure.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def correct_tracks_help_btn_clicked(self):

		'''
		correct tracks help button

		'''


		text_string = f'The force tracks subwidget provides tools to manually correct tracking errors.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def tracking_corrector_help_btn_clicked(self):

		'''
		correct tracks help button

		'''


		text_string = f'The tracking corrector subwidget displays potential tracking mistakes and allows for forced tracks to be made.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()



	def tracking_vector_field_help_btn_clicked(self):

		'''
		tracking vector field help button

		'''


		text_string = f'The tracking vector field defines a vector for each pixel that is meant to estimate the direction of cell movement at that pixel. The tracking vectors \
		     			are initially computed from the tracking algorithm, but can also be set manually. The extent to which the tracking vectors are enforced in the tracking \
		     			algorithm is determined by the cosine similarity thresholds. To update the tracking vector field, display the tracking vector field with the view checkbox, \
		     			and then press the update button. A shapes layer will be created in which you can draw the regions to update the tracking vectors in. Then press the enter key \
		     			and a dialog box will appear to specify the vector. A custom vector can be specified, or the tracking vectors can be updated by running the tracking algorithm. \
		     			If no shape is specified, the tracking vector will be updated for the entire frame. The tracking vectors will be updated only in the timepoints specified in the \
		     			timepoint selector.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def cosine_threshold_help_btn_clicked(self):

		'''
		cosine threshold help button

		'''


		text_string = f'The cosine similarity threshold determines the extent to which the tracking algorithm requires tracks to align with the direction of the \
						tracking vector field. The cosine similarity threshold must be between -1 and 1. A threshold of 1 is the most strict and requires that tracks \
						must move in the exact same direction as the tracking vectors. A threshold of -1 is the most lenient and sets no requirement on the direction \
						of the tracks. A threshold of 0 would require that cells in adjacent timepoints move in a direction within 90 degrees of the tracking vectors in \
						order to be tracked. To update the cosine similarity threshold, display the cosine similarity thresholds with the view checkbox, \
		     			and then press the update button. A shapes layer will be created in which you can draw the regions to update the threshold in. Then press the enter key \
		     			and a dialog box will appear to specify the threshold. If no shape is specified, the thresholds will be updated for the entire frame. The thresholds \
		     			will be updated only in the timepoints specified in the timepoint selector.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def set_node_edge_updated_state(self):

		'''
		node-edge mode updated state

		'''

		# enable/disable edge start ends checkbox
		self.edge_lifetimes_visualization_cbox.setEnabled(self.main_widget.node_edge_mode())
		self.node_lifetimes_visualization_cbox.setEnabled(self.main_widget.node_edge_mode())


		# uncheck
		if not self.main_widget.node_edge_mode():
			self.main_widget.remove_layer('edge lifetimes visualization')
			self.main_widget.remove_layer('node lifetimes visualization')
			self.edge_lifetimes_visualization_cbox.setEnabled(False)
			self.node_lifetimes_visualization_cbox.setEnabled(False)
			self.edge_lifetimes_visualization_cbox.setChecked(False)
			self.node_lifetimes_visualization_cbox.setChecked(False)

	def set_tracking_updated_state(self):

		'''
		set tracking updated state
	
		'''

		# display visualization if checkboxes checked
		if self.cell_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='cell')
		if self.edge_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='edge')
		if self.node_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='node')
		if self.display_tracking_vector_field_cbox.isChecked():
			self.display_tracking_vector_field(source='tracking updated')


		# reset forced tracks table
		self.forced_tracks_widget.update_forced_tracks_table()

		# update correction mode
		self.tracking_corrector_widget.set_tracking_updated_state()



	def set_cosine_similarity_threshold_gui_enabled(self, enable):

		'''
		set tracking vector field gui enabled
	
		'''

		self.update_cosine_threshold_btn.setEnabled(enable)

	def set_tracking_vector_field_gui_enabled(self, enable):

		'''
		set tracking vector field gui enabled
	
		'''

		self.update_tracking_vector_field_btn.setEnabled(enable)
	

	def display_cosine_similarity_thresholds(self):

		'''
		display cosine similarity thresholds

		'''

		layer_name = 'cosine similarity thresholds'

		if self.main_widget.layer_exists(layer_name):
			self.main_widget.remove_layer(layer_name)


		# compile cosine similarity thresholds into an array
		cosine_similarity_thresholds = np.stack([self.main_widget.seg.cosine_similarity_thresholds[i] for i in sorted(self.main_widget.seg.cosine_similarity_thresholds)])

		# create and display image layer
		image_layer = napari.layers.Image(
			data=cosine_similarity_thresholds,
			name=layer_name,
			opacity=.5
		)

		# set contrast limits
		image_layer.contrast_limits = [-1, 1]

		# display vector layer
		self.main_widget.add_layer_to_viewer(image_layer)


	def display_tracking_vector_field(
		self, 
		suppress_timepoint_updated_callback=False,
		source='unknown'
	):

		'''
		display tracking vector field

		'''

		print(f'display tracking vector field - source: {source}')

		# remove layer
		self.main_widget.remove_layer('tracking vector field')

		# suppress callback
		if suppress_timepoint_updated_callback:
			self.suppress_viewer_timepoint_updated_callback = True

		# don't display if unchecked and remove layer
		if not self.display_tracking_vector_field_cbox.isChecked():
			return
			
		# if exists then remover layer
		if self.main_widget.layer_exists('tracking vector field'):
			self.main_widget.remove_layer('tracking vector field')
	
		# get display sampling	
		grid_sampling = self.main_widget.configs['tracking_vector_visualization']['sampling']
		vector_position_type = self.main_widget.configs['tracking_vector_visualization']['vector_position_type']

	
		# get vectors for current timepoint
		timepoint = self.main_widget.current_timepoint()

		# if tracking vectors in timepoint then dont display
		if timepoint.id not in self.main_widget.seg.tracking_vectors:
			return

		# get vector field 
		timepoint_tracking_vector_field = self.main_widget.seg.tracking_vectors[timepoint.id]

		# choose how to display
		if vector_position_type == 'cell centroids':

			# only show for cells selected in structure select
			cell_ids_selected, cell_ids_type = self.main_widget.get_widget('Cell Selector').ids_selected()

			if cell_ids_type == 'local':
				if cell_ids_selected == 'all':
					local_cell_ids = timepoint.cell_ids()
				else:
					local_cell_ids = cell_ids_selected
			elif cell_ids_type == 'global':
				if cell_ids_selected == 'all':
					local_cell_ids = timepoint.cell_ids()
				else:
					global_cell_ids =  [x for x in cell_ids_selected if x in self.main_widget.seg.global_cell_ids_in_timepoint(timepoint_id=timepoint.id)]
					local_cell_ids = self.main_widget.seg.global_cell_ids_to_local_cell_ids(timepoint_id=timepoint.id, global_cell_ids=global_cell_ids)


			# instantiate vector data
			vector_data = []

			# iterate through cells and display at centroids
			for cell_id in local_cell_ids:

				# get cel
				cell = timepoint.get_cell(cell_id)

				# get vector at centroid
				centroid_x, centroid_y = cell.centroid(pixel_coords=True)
				delta_x, delta_y = timepoint_tracking_vector_field[0, centroid_y, centroid_x], timepoint_tracking_vector_field[1, centroid_y, centroid_x]

				# create vector data for cell
				cell_vector_data = [
					[centroid_y, centroid_x], 
					[delta_y, delta_x]
				]
		
				# append cell vector data
				vector_data.append(cell_vector_data)

			# convert to numpy array
			vector_data = np.array(vector_data)


		elif vector_position_type == 'grid':

			# get all coordinates of all cells in timepoint
			cell_pixel_coords = timepoint.get_all_cell_pixel_coords()
			x_cells, y_cells = cell_pixel_coords[:,0], cell_pixel_coords[:,1]

			# get min and max y and x
			min_x, max_x = x_cells.min(), x_cells.max()
			min_y, max_y = y_cells.min(), y_cells.max()

			# sample on meshgrid around cell boundary
			x, y = np.meshgrid(
				np.arange(min_x, max_x+1, grid_sampling),
				np.arange(min_y, max_y+1, grid_sampling),
			)

			x = x.ravel()
			y = y.ravel()

			# create vector data for layer
			vector_data = np.zeros((len(x), 2, 2))
			
			# set starting position of vectors
			vector_data[:,0,0] = y
			vector_data[:,0,1] = x

			# set vector data
			vector_data[:,1,0] = timepoint_tracking_vector_field[1,y,x]
			vector_data[:,1,1] = timepoint_tracking_vector_field[0,y,x]
	

		# create vector layer
		vector_layer = napari.layers.Vectors(
			data = vector_data,
			name='tracking vector field',
			edge_width=self.main_widget.configs['tracking_vector_visualization']['vector_width']
		)

		vector_layer.length = self.main_widget.configs['tracking_vector_visualization']['vector_length']
		vector_layer.edge_color = self.main_widget.configs['tracking_vector_visualization']['vector_color']
		vector_layer.vector_style = self.main_widget.configs['tracking_vector_visualization']['vector_style']

		# display vector layer
		self.main_widget.add_layer_to_viewer(vector_layer)


		# unsuppress callback
		if suppress_timepoint_updated_callback:
			self.suppress_viewer_timepoint_updated_callback = False


	def _segmentation_corrected(self):

		'''
		called when segmentation is corrected

		'''



		# display visualization if checkboxes checked
		if self.display_tracking_vector_field_cbox.isChecked():
			self.display_tracking_vector_field(source='segmentation corrected')

		# display visualization if checkboxes checked
		if self.cell_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='cell')
		if self.edge_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='edge')
		if self.node_lifetimes_visualization_cbox.isChecked():
			self.display_track_lifetimes_visualization(structure='node')


		# called forced tracks widget segmentation corrected
		self.forced_tracks_widget._segmentation_corrected()
		self.tracking_corrector_widget._segmentation_corrected()
			

	
	def _viewer_timepoint_updated(self):

		'''
		callback for when viewer timepoint updated

		'''

		# suppress
		if self.suppress_viewer_timepoint_updated_callback:
			return

		# update tracking vector field if checked and visible
		if self.display_tracking_vector_field_cbox.isChecked():
			self.display_tracking_vector_field(source='viewer timepoint updated')


		# change timepoint for forced tracks table
		self.forced_tracks_widget._viewer_timepoint_updated()
		self.tracking_corrector_widget._viewer_timepoint_updated()
	



	def mouse_over_canvas(self, event):

		'''
		call back when mouse moves in or out of viewer

		'''

		# event.value is a boolean of whether cursor is within viewer
		if not event.value:
			self.tooltip.hide()


	def update_vector_tooltip(self):

		'''
		update model tooltip
	
		'''

		# get cursor position	
		timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()

		if not self.main_widget.cursor_position_valid(cursor_x, cursor_y) or timepoint_id == self.main_widget.num_timepoints():
			self.tooltip.hide()
			return


		# get vector
		v_x, v_y = self.main_widget.seg.tracking_vectors[timepoint_id][0][int(cursor_y), int(cursor_x)], self.main_widget.seg.tracking_vectors[timepoint_id][1][int(cursor_y), int(cursor_x)]
		cos_thresh = np.round(float(self.main_widget.seg.cosine_similarity_thresholds[timepoint_id][int(cursor_y), int(cursor_x)]),2)

		
		self.set_tooltip(f'Tracking Vector: <{np.round(float(v_x), 1)},{np.round(float(v_y), 1)}>\nCosine Similarity Threshold: {cos_thresh}', 250, 50)
	

	def set_tooltip(self, tooltip_text, x_size, y_size):

		'''
		sets tooltip text 

		'''
		
		with warnings.catch_warnings():
			warnings.simplefilter("ignore")
			pos = self.main_widget.viewer.window.qt_viewer.cursor().pos()
			self.tooltip.move(pos.x() + 20, pos.y() + 20)
			self.tooltip.setFixedSize(x_size, y_size)
			self.tooltip.setText(str(tooltip_text))
			self.tooltip.show()


	def mouse_moved(self):

		'''
		viewer timepoint updated

		'''


		# if any of the layers are visible and active then show the tooltip
		layer_names = ['tracking vector field', 'cosine similarity thresholds']

		for layer_name in layer_names:
			if self.main_widget.layer_exists(layer_name) and self.main_widget.active_layer_name() == layer_name:
				self.update_vector_tooltip()
				return

		# hide if none of the layers are visible
		self.tooltip.hide()


	def in_tracking_corrector_mode(self):

		'''
		true if in tracking corrector mode

		'''

		return self.tracking_corrector_widget.in_tracking_corrector_mode()


	def initialize_vector_tooltip(self):

		'''
		initialize model test tooltip
	
		'''

		self.tooltip = QLabel(self.main_widget.viewer.window.qt_viewer.parent())
		self.tooltip.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
		self.tooltip.setAttribute(Qt.WA_ShowWithoutActivating)
		self.tooltip.setAlignment(Qt.AlignCenter)
		self.tooltip.sizePolicy().setHorizontalPolicy(QSizePolicy.Fixed)
		self.tooltip.setStyleSheet("color: white")
		self.tooltip.setStyleSheet("background-color: #383838")


	

	def view_forced_tracks_btn_clicked(self):

		'''
		view forced tracks button clicked

		'''


		# display window
		self.forced_tracks_window.show()



	def view_tracking_corrector_btn_clicked(self):

		'''
		view tracking corrector

		'''


		# display window
		self.tracking_corrector_window.show()



	################################
	###### UI setup functions ######
	################################


	def set_initial_state(self):

		'''
		sets initial state

		'''

		# boxes
		self.display_tracking_vector_field_cbox.setEnabled(False)
		self.display_cosine_similarity_threshold_cbox.setEnabled(False)
	
		self.recompute_vector_field_cbox.setEnabled(False)

		# buttons
		self.track_btn.setEnabled(False)
		self.update_tracking_vector_field_btn.setEnabled(False)
		self.update_cosine_threshold_btn.setEnabled(False)

		# set initial state for tracking widget
		self.forced_tracks_widget.set_initial_state()
		self.tracking_corrector_widget.set_initial_state()

		self.view_forced_tracks_btn.setEnabled(False)
		self.view_tracking_corrector_btn.setEnabled(False)
		self.timepoint_selector.setEnabled(False)


		# enable/disable edge start ends checkbox
		self.cell_lifetimes_visualization_cbox.setEnabled(False)
		self.cell_lifetimes_visualization_cbox.setChecked(False)
		self.edge_lifetimes_visualization_cbox.setEnabled(False)
		self.edge_lifetimes_visualization_cbox.setChecked(False)
		self.node_lifetimes_visualization_cbox.setEnabled(False)
		self.node_lifetimes_visualization_cbox.setChecked(False)


		

	def set_data_loaded_state(self):

		'''
		data loaded state

		'''
		

		# timepoint selector
		self.timepoint_selector.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)
		self.timepoint_selector.set_range_bounds(1, self.main_widget.num_timepoints())

		# uncheck and enable boxes
		self.display_tracking_vector_field_cbox.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)
		self.display_cosine_similarity_threshold_cbox.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)

		self.recompute_vector_field_cbox.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)

		self.display_tracking_vector_field_cbox.setChecked(False)
		self.recompute_vector_field_cbox.setChecked(False)


		self.track_btn.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)

		# forced tracks table
		self.forced_tracks_widget.set_data_loaded_state()
		self.tracking_corrector_widget.set_data_loaded_state()
		self.view_forced_tracks_btn.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)
		self.view_tracking_corrector_btn.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)


		# deactivate tracking vector field gui
		self.set_tracking_vector_field_gui_enabled(False)


		# enable/disable edge start ends checkbox
		self.cell_lifetimes_visualization_cbox.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.num_timepoints() > 1)
		self.cell_lifetimes_visualization_cbox.setChecked(False)
		self.edge_lifetimes_visualization_cbox.setEnabled(self.main_widget.node_edge_mode())
		self.node_lifetimes_visualization_cbox.setEnabled(self.main_widget.node_edge_mode())

		# uncheck
		self.cell_lifetimes_visualization_cbox.setChecked(False)
		self.edge_lifetimes_visualization_cbox.setChecked(False)
		self.node_lifetimes_visualization_cbox.setChecked(False)
	


	def register_update_cosine_similarity_threshold_enter_callback(self, layer):

		'''
		register enter callback

		'''
		@layer.bind_key('Enter', overwrite=True)
		def enter_press_callback(viewer):

			''' 
			enter pressed

			'''

			layer_name = 'update cosine similarity thresholds'

			# create dialog box
			dialog = QDialog()
			dialog.setWindowTitle('Update Cosine Similarity Thresholds')
			layout = QVBoxLayout(dialog)

	
			h_layout = QHBoxLayout()
			self.threshold_line_edit = QLineEdit()
			self.threshold_line_edit.setPlaceholderText("Enter a value between -1 and 1")
			self.threshold_line_edit.setAlignment(Qt.AlignCenter)

			h_layout.addWidget(QLabel('Threshold:'))
			h_layout.addWidget(self.threshold_line_edit)
			layout.addLayout(h_layout)


			# --- OK button (always visible) ---
			ok_button = QPushButton('OK')
			ok_button.clicked.connect(dialog.accept)
			layout.addWidget(ok_button)

			dialog.setLayout(layout)
			result = dialog.exec_()

			# if not accepted then reject
			if result != QDialog.Accepted:
				self.main_widget.remove_layer(layer_name)
				return

			# make sure threshold is a number
			try:
				threshold = float(self.threshold_line_edit.text())
			except:
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'Threshold must be a number between -1 and 1!')
				msg.exec()
				self.main_widget.remove_layer(layer_name)
				return

			# make sure between -1 and 1
			if not (-1 <= threshold <= 1):
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'Threshold must be a number between -1 and 1!')
				msg.exec()
				self.main_widget.remove_layer(layer_name)
				return

			# create masks
			num_timepoints, timepoint_height, timepoint_width = self.main_widget.image_shape()

			# if no shapes then compute for entire frame
			if layer.nshapes == 0:
				shape_mask = np.ones(shape=(timepoint_height, timepoint_width)).astype(bool)
			else:
				shape_masks = layer.to_masks(mask_shape=(timepoint_height, timepoint_width))
				shape_mask = np.logical_or.reduce(shape_masks, axis=0)


			# get timepoints 
			timepoints = self.timepoint_selector.parse_range()

			# ask user if they are sure
			reply = QMessageBox.question(
				self,
				"Update Cosine Similarity Thresholds",
				f"Are you sure you want to update the cosine similarity thresholds?\n\nThreshold: {threshold}\nTimepoints: {timepoints}\nEntire Frame: {layer.nshapes==0}",
				QMessageBox.Yes | QMessageBox.No,
				QMessageBox.No
			)

			if reply == QMessageBox.No:
				self.main_widget.remove_layer(layer_name)
				return

			# update cosine similarity threshold with mask
			self.update_cosine_similarity_thresholds(
				threshold=threshold, 
				timepoints=timepoints, 
				mask=shape_mask
			)
			
			# remove layer
			self.main_widget.remove_layer(layer_name)

			# display again
			self.display_cosine_similarity_thresholds()

	

	def update_cosine_similarity_thresholds(self, threshold, timepoints, mask=None):

		'''
		update cosine similarity thresholds

		'''


		# update cosine similarity threshold field
		for timepoint in timepoints:
			if mask is not None:
				self.main_widget.seg.cosine_similarity_thresholds[timepoint][mask] = threshold
			else:
				self.main_widget.seg.cosine_similarity_thresholds[timepoint][:] = threshold


		# save cosine similarity thresholds
		self.main_widget.seg.save_cosine_similarity_thresholds(timepoints=timepoints)

		# re track
		self.main_widget.track(
			timepoints=timepoints,
			track_nodes_and_edges=self.main_widget.node_edge_mode(),
			progress_bar=True
		)
	



	def register_update_tracking_vector_field_enter_callback(self, layer):

		'''
		register enter callback

		'''
		@layer.bind_key('Enter', overwrite=True)
		def enter_press_callback(viewer):

			''' 
			enter pressed

			'''

			layer_name = 'update tracking vector field'

			# create dialog box
			dialog = QDialog()
			dialog.setWindowTitle('Update Tracking Vector Field')
			layout = QVBoxLayout(dialog)

			# --- Update method selection ---
			method_layout = QHBoxLayout()
			self.update_tracking_vector_method_cbox = QComboBox()
			self.update_tracking_vector_method_cbox.addItems(
			    ['from tracking', 'custom vector']
			)

			method_layout.addWidget(QLabel('Update Method:'))
			method_layout.addWidget(self.update_tracking_vector_method_cbox)
			layout.addLayout(method_layout)

			# --- Custom vector inputs (initially hidden) ---
			vector_layout = QHBoxLayout()

			self.tracking_vector_x = QDoubleSpinBox()
			self.tracking_vector_x.setRange(-1e6, 1e6)
			self.tracking_vector_x.setDecimals(4)

			self.tracking_vector_y = QDoubleSpinBox()
			self.tracking_vector_y.setRange(-1e6, 1e6)
			self.tracking_vector_y.setDecimals(4)

			vector_layout.addWidget(QLabel('X:'))
			vector_layout.addWidget(self.tracking_vector_x)
			vector_layout.addWidget(QLabel('Y:'))
			vector_layout.addWidget(self.tracking_vector_y)

			layout.addLayout(vector_layout)

			# Hide initially (because default is "from tracking")
			self.tracking_vector_x.hide()
			self.tracking_vector_y.hide()
			for i in range(vector_layout.count()):
				vector_layout.itemAt(i).widget().hide()

			# --- Show/hide logic ---
			def on_method_changed(index):
				is_custom = self.update_tracking_vector_method_cbox.currentText() == 'custom vector'
				for i in range(vector_layout.count()):
					vector_layout.itemAt(i).widget().setVisible(is_custom)

			self.update_tracking_vector_method_cbox.currentIndexChanged.connect(on_method_changed)

			# --- OK button (always visible) ---
			ok_button = QPushButton('OK')
			ok_button.clicked.connect(dialog.accept)
			layout.addWidget(ok_button)

			dialog.setLayout(layout)
			result = dialog.exec_()

			# if not accepted then reject
			if result != QDialog.Accepted:
				self.main_widget.remove_layer(layer_name)
				return
		
			
			# create masks
			num_timepoints, timepoint_height, timepoint_width = self.main_widget.image_shape()
	
			# if no shapes then compute for entire frame
			if layer.nshapes == 0:
				shape_mask = np.ones(shape=(timepoint_height, timepoint_width)).astype(bool)
			else:
				shape_masks = layer.to_masks(mask_shape=(timepoint_height, timepoint_width))
				shape_mask = np.logical_or.reduce(shape_masks, axis=0)

			# get timepoints
			timepoint_ids = self.timepoint_selector.parse_range()

			# remove last timepoint
			timepoint_ids = [x for x in timepoint_ids if x != num_timepoints]

			# logic to get vectors to use
			# negate the y vector
			v_x, v_y = None, None
			vector_text = 'from tracking'
			if self.update_tracking_vector_method_cbox.currentText() == 'custom vector':
				v_x, v_y = self.tracking_vector_x.value(), self.tracking_vector_y.value()
				vector_text = f'<{v_x},{v_y}>'

			# ask user if they are sure
			reply = QMessageBox.question(
				self,
				"Update Tracking Vector Field",
				f"Are you sure you want to update the tracking vector field?\n\nTracking Vector: {vector_text}\nTimepoints: {timepoint_ids}\nEntire Frame: {layer.nshapes==0}",
				QMessageBox.Yes | QMessageBox.No,
				QMessageBox.No
			)

			if reply == QMessageBox.No:
				self.main_widget.remove_layer(layer_name)
				return

			# update vector field
			# negate the y value
			self.main_widget.update_tracking_vector_field(
				mask=shape_mask,
				timepoint_ids=timepoint_ids,
				v_x=v_x,
				v_y=v_y
			)

			# remove shapes layer and set active layer
			self.main_widget.remove_layer(layer_name)
			self.main_widget.set_active_layer('tracking vector field', collection=True)

			# success message
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Information)
			msg.setText(f'Updated tracking vector field!')
			msg.exec()




	

	def parse_timepoints_text(self, timepoints_text):

		'''
		parses timepoints text to get timepoint ids

		'''

		# strip white space
		timepoints_text = timepoints_text.strip()

		if timepoints_text == 'all':
			return self.main_widget.seg.timepoint_ids()

		# separate based on comma
		timepoint_ids = []
		elements = timepoints_text.split(',')
		for element in elements:
			
			# can either be a range or a value
			if '-' in element:
				range_bounds = element.split('-')
				min_timepoint_id, max_timepoint_id = range_bounds[0], range_bounds[1]
				timepoint_ids += list(range(int(min_timepoint_id), int(max_timepoint_id)+ 1))
			else:
				timepoint_ids.append(element)


		# convert to ints
		timepoint_ids = [int(x) for x in timepoint_ids]

		# remove duplicates
		timepoint_ids = list(set(timepoint_ids))

		# make sure sorted
		timepoint_ids.sort()

		return timepoint_ids


	def update_cosine_threshold_btn_clicked(self):

		'''
		update cosine threshold

		'''

		layer_name = 'update cosine similarity thresholds'

		# do nothing if layer exists
		if self.main_widget.layer_exists(layer_name):
			return

		# create update tracking vector field layer
		shapes_layer = napari.layers.Shapes(
			name=layer_name
		)


		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=shapes_layer,
			position='top'
		)


		# register enter callback
		self.register_update_cosine_similarity_threshold_enter_callback(shapes_layer)




	def update_tracking_vector_field_btn_clicked(self):

		'''
		update tracking vector field

		'''

		# suppress viewer timepoint update to prevent bug
		self.main_widget.suppress_viewer_timepoint_updated_callback = True

		layer_name = 'update tracking vector field'

		if self.main_widget.layer_exists(layer_name):
			return

		if not self.display_tracking_vector_field_cbox.isChecked():
			return

		# create update tracking vector field layer
		shapes_layer = napari.layers.Shapes(
			name=layer_name
		)


		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=shapes_layer,
			position='top'
		)


		self.register_update_tracking_vector_field_enter_callback(shapes_layer)

		# suppress viewer timepoint update to prevent bug
		self.main_widget.suppress_viewer_timepoint_updated_callback = False



	def display_cosine_similarity_threshold_cbox_toggled(self):

		'''
		display cosine similarity 

		'''

		update_layer_name = 'update cosine similarity thresholds'
		if self.main_widget.layer_exists(update_layer_name):
			self.main_widget.remove_layer(update_layer_name)

		# enable/disable gui
		self.set_cosine_similarity_threshold_gui_enabled(self.display_cosine_similarity_threshold_cbox.isChecked())

		if self.display_cosine_similarity_threshold_cbox.isChecked():

			# display tracking vector field
			self.display_cosine_similarity_thresholds()

		else:
			self.main_widget.remove_layer('cosine similarity thresholds')
	



	def display_tracking_vector_field_cbox_toggled(self):

		'''
		display tracking vectors 

		'''
			
		self.main_widget.remove_layer('tracking vector field')

		# enable/disable gui
		self.set_tracking_vector_field_gui_enabled(self.display_tracking_vector_field_cbox.isChecked())

		if self.display_tracking_vector_field_cbox.isChecked():

			# display tracking vector field
			self.display_tracking_vector_field(source='tracking vector field checkbox toggled')



	def activate(self):

		'''
		activate features for user

		'''

		self.cell_lifetimes_visualization_cbox.setEnabled(True)
		self.display_tracking_vector_field_cbox.setEnabled(True)



	def get_description(self):

		'''
		description of widget

		'''

		description = 'Tools to compute, correct, and visualize the cell tracking.'

		return description



	def track_btn_clicked(self):

		'''
		track button clicked

		'''

		# suppress viewer timepoint update to prevent bug
		self.main_widget.suppress_viewer_timepoint_updated_callback = True

		# get timepoints
		timepoints = self.timepoint_selector.parse_range()

		# track
		self.main_widget.track(
			timepoints=timepoints,
			recompute_tracking_vectors=self.recompute_vector_field_cbox.isChecked(),
			track_nodes_and_edges=self.main_widget.node_edge_mode(),
			progress_bar=True
		)

		# enable viewer timepoint update to prevent bug
		self.main_widget.suppress_viewer_timepoint_updated_callback = False

	

	def track_lifetimes_visualization_cbox_toggled(self, checked, structure):

		'''
		track lifetime visualization cbox togged

		'''

		# if checked then display
		# otherwise remove the layer
		if checked:
			self.display_track_lifetimes_visualization(structure)
		else:
			self.main_widget.remove_layer(f'{structure} lifetimes visualization')



	def display_track_lifetimes_visualization(self, structure):

		'''
		display track lifetimes visualization

		'''

		# remove layer 
		self.main_widget.remove_layer(f'{structure} lifetimes visualization')


		# make sure edges and nodes exist
		if structure == 'edge' and self.main_widget.seg.edges is None:
			return
		if structure == 'node' and self.main_widget.seg.nodes is None:
			return

		# iterate through global structures
		data, colors, symbols = [], [], []
		for global_structure_id in self.main_widget.seg.global_structure_ids(structure):

			# get global structure
			global_structure = self.main_widget.seg.get_global_structure(structure, global_structure_id)
		
			# get first and last timepoint id
			start_timepoint_id, end_timepoint_id = global_structure.first_timepoint_id(), global_structure.last_timepoint_id()

			# get local edges
			start_local_structure = global_structure.local_structure(start_timepoint_id)
			end_local_structure = global_structure.local_structure(end_timepoint_id)

			# get structure data for edges/nodes
			if structure == 'cell':

				# get cell centroids in timepoint
				start_centroid = start_local_structure.centroid()
				end_centroid = end_local_structure.centroid()

				# append data, colors, and symbols
				if start_timepoint_id == end_timepoint_id:
					data.append([start_timepoint_id-1, start_centroid[1], start_centroid[0]])
					colors += [self.main_widget.configs['track_lifetimes_visualization']['single_timepoint_color']]
					symbols += [self.main_widget.configs['track_lifetimes_visualization']['single_timepoint_cell_marker']]
				else:
					data.append([start_timepoint_id-1, start_centroid[1], start_centroid[0]])
					data.append([end_timepoint_id-1, end_centroid[1], end_centroid[0]])
					colors += [self.main_widget.configs['track_lifetimes_visualization']['first_timepoint_color'], self.main_widget.configs['track_lifetimes_visualization']['last_timepoint_color']]
					symbols += [self.main_widget.configs['track_lifetimes_visualization']['first_timepoint_cell_marker'], self.main_widget.configs['track_lifetimes_visualization']['last_timepoint_cell_marker']]
			
			elif structure in ['edge', 'node']:

				if structure == 'node':
					start_structure_data = start_local_structure.to_napari_shapes_data(radius=self.main_widget.configs['track_lifetimes_visualization']['node_radius'])
					end_structure_data = end_local_structure.to_napari_shapes_data(radius=self.main_widget.configs['track_lifetimes_visualization']['node_radius'])
				elif structure == 'edge':
					start_structure_data = start_local_structure.to_napari_shapes_data()
					end_structure_data = end_local_structure.to_napari_shapes_data()

				# set color
				if start_timepoint_id == end_timepoint_id:
					data += [start_structure_data]
					colors += [self.main_widget.configs['track_lifetimes_visualization']['single_timepoint_color']]
				else:
					data += [start_structure_data, end_structure_data]
					colors += [
						self.main_widget.configs['track_lifetimes_visualization']['first_timepoint_color'], 
						self.main_widget.configs['track_lifetimes_visualization']['last_timepoint_color']
					]

		if structure == 'cell':

			# create points layer
			layer = napari.layers.Points(
				data=data,
				size=self.main_widget.configs['track_lifetimes_visualization']['cell_marker_size'],
				ndim=3, 
				name=f'{structure} lifetimes visualization',
				symbol=symbols,
				face_color=colors
			)

		elif structure in ['node', 'edge']:
			
			# create shapes layer
			layer = napari.layers.Shapes(
				name=f'{structure} lifetimes visualization',
				ndim=3
			)

			# add data
			if structure == 'edge':
				layer.add_lines(
					data,
					edge_width=self.main_widget.configs['track_lifetimes_visualization']['edge_width'],
					edge_color=colors
				)

			elif structure == 'node':		
				layer.add_ellipses(
					data,
					edge_width=0,
					face_color=colors
				)


		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=layer,
			position='top'
		)


		


	


	

	def repeat_array_forward(self, x):

		'''
		tiles array as such

		[A, B, C, D] -> [A, A, B, A, B, C, A, B, C, D]

		'''

		# number of elements
		n = len(x)

		# create indices array
		indices = np.arange(n)

		# 2d mask
		mask = indices <= indices[:, None]
		
		# 2d value array
		value_matrix = np.tile(x, (n, 1))

		# mask the matrix
		repeated_array = value_matrix[mask]

		return repeated_array
	

	def repeat_array_reverse_forward(self, x):

		'''
		tiles array as such

		[A, B, C, D] -> [A, B, A, C, B, A, D, C, B, A]

		Note: does not work if there are duplicate values in x

		'''

		# number of elements
		n = len(x)

		# reverse the array
		x_rev = x[::-1]

		# create mask
		mask = x_rev >= x[:, None]
			
		# create value matrix	
		value_matrix = np.ones((n, 1), dtype=int) * x_rev
			
		# mask the matrix	
		repeated_array = value_matrix[mask]
	
		return repeated_array


	def display_trajectory_circles(
		self, 
		collection_name,
		color='random',
		ndim=2,
	):

		'''
		display trajectories as circles in a shapes layer
		
			- display as 3d shapes layer

		'''

		# max size for point
		min_radius = self.main_widget.configs['trajectories']['min_radius']
		max_radius = self.main_widget.configs['trajectories']['max_radius']
		min_opacity = self.main_widget.configs['trajectories']['min_opacity']
		max_opacity = self.main_widget.configs['trajectories']['max_opacity']
		tail_size = self.main_widget.configs['trajectories']['tail_size']

		# display trajectory in 2d or 3d
		if ndim == 2:
			self.display_trajectory_circles_2d(
				collection_name=collection_name,
				color=color,
				min_radius=min_radius,
				max_radius=max_radius,
				min_opacity=min_opacity,
				max_opacity=max_opacity,
				tail_size=tail_size
			)

		else:
			self.display_trajectory_circles_3d(
				collection_name=collection_name,
				color=color,
				min_radius=min_radius,
				max_radius=max_radius,
				min_opacity=min_opacity,
				max_opacity=max_opacity,
				tail_size=tail_size
			)


	def display_trajectory_circles_3d(
		self,
		collection_name,
		color,
		min_radius,
		max_radius,
		min_opacity,
		max_opacity,
		tail_size,
	):

		''' 
		display trajectory circles as a 3d layer with all trajectories

		'''
	
		# remove trajectories layer if it already exists
		layer_name = f'trajectories - {collection_name}'
		self.main_widget.remove_layer(layer_name)

		# get all timepoint ids
		timepoint_ids = self.main_widget.seg.timepoint_ids()

		# get global cell ids in the collection
		global_cell_ids = self.main_widget.seg.global_ids_in_collection(
			collection_type='cell',
			collection_name=collection_name
		)

		# create a shapes layer
		shapes_layer = napari.layers.Shapes(
			name=layer_name,
			ndim=3,
			opacity=1,
		)


		# iterate through global cell ids and create trajectories
		ellipse_data, color_data = [], []
		for global_cell_id in global_cell_ids:

			# get global cell
			global_cell = self.main_widget.seg.get_cell(global_cell_id)

			# get cell color
			if color =='random':
				track_color = np.array([x/255 for x in global_cell.color])
			else:
				track_color = colors.to_rgb(color)

			# full trajectory for this cell
			global_cell_timepoint_ids = np.array(global_cell.timepoint_ids())
			centroids = np.array([global_cell.local_structure(timepoint_id).centroid() for timepoint_id in global_cell_timepoint_ids])

			# for each displayed timepoint, draw its trailing window of circles
			for j, display_timepoint_id in enumerate(global_cell_timepoint_ids):

				# only keep the last tail_size circles behind the current one
				start = max(0, j - tail_size + 1)
				window_len = j - start + 1

				# fade spread over the actual window length (matches 2d version)
				# linspace(max, min, L)[0] is the newest circle -> index by age
				radii = np.linspace(max_radius, min_radius, window_len)
				opacities = np.linspace(max_opacity, min_opacity, window_len)

				# iterate the window from current (j) back to oldest (start)
				for age, k in enumerate(range(j, start - 1, -1)):

					y, x = centroids[k][1], centroids[k][0]
					radius = radii[age]

					# one ellipse: [z, y, x] corners, z = displayed timepoint
					circle = np.zeros((4, 3))
					circle[:, 0] = display_timepoint_id - 1
					circle[:, 1] = y
					circle[:, 2] = x
					circle[[0, 0, 1, 3], [1, 2, 1, 2]] += radius
					circle[[1, 2, 2, 3], [2, 1, 2, 1]] -= radius

					# append to ellipse data
					ellipse_data.append(circle)
					color_data.append(np.append(track_color, opacities[age]))


		# stack ellipse and color data
		if len(ellipse_data) > 0:
			ellipse_data = np.stack(ellipse_data)

		if len(color_data) > 0:
			color_data = np.stack(color_data)
	
		# add ellipses
		shapes_layer.add_ellipses(
			data=ellipse_data,
			face_color=color_data,
			edge_width=0,
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=shapes_layer,
			position='above', 
			relative_position_layer_name='instance segmentation'
		)



	def display_trajectory_circles_2d(
		self,
		collection_name,
		color,
		min_radius,
		max_radius,
		min_opacity,
		max_opacity,
		tail_size
	):

		''' 
		display trajectory circles as a 2d layer with all trajectories

		'''

		# remove trajectories layer if it already exists
		layer_name = f'trajectories - {collection_name}'
		self.main_widget.remove_layer(layer_name)

		# get current timepoint id
		current_timepoint_id = self.main_widget.current_timepoint_id()

		# get global cell ids in the collection
		global_cell_ids = self.main_widget.seg.global_ids_in_collection(
			collection_type='cell',
			collection_name=collection_name
		)

		# create a shapes layer
		shapes_layer = napari.layers.Shapes(
			name=layer_name,
			ndim=2,
			opacity=1,
		)

		# iterate through global cell ids and create trajectories
		ellipse_data, color_data = [], []
		for i, global_cell_id in enumerate(global_cell_ids):

			# get global cell
			global_cell = self.main_widget.seg.get_cell(global_cell_id)

			# if global cell not in timepoint then 
			if not global_cell.exists_in_timepoint(current_timepoint_id):
				continue

			# get cell color
			if color =='random':
				track_color = np.array([x/255 for x in global_cell.color])
			else:
				track_color = colors.to_rgb(color)

			# get timepoint id info
			# only keeping tail size
			global_cell_timepoint_ids = np.array(global_cell.timepoint_ids())


			# only keep timepoint ids up until current timepoint
			global_cell_timepoint_ids = global_cell_timepoint_ids[global_cell_timepoint_ids <= current_timepoint_id][-tail_size:]
			num_circles = len(global_cell_timepoint_ids)

			# centroids
			centroids = np.array([global_cell.local_structure(timepoint_id).centroid() for timepoint_id in global_cell_timepoint_ids])
			x_centroids, y_centroids = centroids[:,0], centroids[:, 1]
			
			# compute radii
			radii = np.linspace(max_radius, min_radius, num_circles)[::-1]

			# compute colors with opacities
			opacities = np.linspace(max_opacity, min_opacity, num_circles)[::-1]
			track_colors = np.tile(track_color, (len(opacities),1))
			track_colors = np.hstack((track_colors, opacities[:, None]))
			
			# create empty array to store ellipse data
			global_cell_circle_data = np.zeros((num_circles, 2, 2))

			# set centroid and radius
			global_cell_circle_data[:, 0, 0] = y_centroids
			global_cell_circle_data[:, 0, 1] = x_centroids
			global_cell_circle_data[:, 1, 0] = radii
			global_cell_circle_data[:, 1, 1] = radii

			# append to ellipse data
			ellipse_data.append(global_cell_circle_data)
			color_data.append(track_colors)


		# concatenate ellipse and color data
		if len(ellipse_data) > 0:
			ellipse_data = np.concatenate(ellipse_data)

		if len(color_data) > 0:
			color_data = np.concatenate(color_data)
	
		# add ellipses
		shapes_layer.add_ellipses(
			data=ellipse_data,
			face_color=color_data,
			edge_width=0,
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=shapes_layer,
			position='above', 
			relative_position_layer_name='instance segmentation'
		)

		# select layer to be node-edge
		self.main_widget.set_active_layer('instance segmentation', collection=True)





	def display_trajectory_lines(
		self, 
		collection_name,
		color
	):

		'''
		display trajectory lines	as napari tracks layer

		'''

		# remove trajectories layer if it already exists
		layer_name = f'trajectories - {collection_name}'
		self.main_widget.remove_layer(layer_name)


		# get global cell ids in the collection
		global_cell_ids = self.main_widget.seg.global_ids_in_collection(
			collection_type='cell',
			collection_name=collection_name
		)

		# get current timepoint id
		cur_timepoint = self.main_widget.current_timepoint()
		cur_timepoint_id = self.main_widget.current_timepoint_id()


		# only keep global cell ids in current timepoint
		global_cell_ids = [global_cell_id for global_cell_id in global_cell_ids if self.main_widget.seg.get_cell(global_cell_id).exists_in_timepoint(cur_timepoint_id)]

		# list to keep track of track data and colors
		track_data, track_colors = [], []



		# iterate through global cell ids
		for global_cell_id in global_cell_ids:
			
			# get global cell
			global_cell = self.main_widget.seg.cells[global_cell_id]

			# get timepoints 
			timepoint_ids = np.array(global_cell.timepoint_ids())

			cell_track_data = []
			for timepoint_id in timepoint_ids:
				local_cell = global_cell.local_cell(timepoint_id)
				cx, cy = local_cell.centroid()
				cell_track_data.append([global_cell_id, timepoint_id-1, cy, cx])

				# get cell color
				if color =='random':
					track_color = np.array([x/255 for x in global_cell.color])
				else:
					track_color = colors.to_rgb(color)
				track_colors.append(track_color)
			
			track_data += cell_track_data


		# create a tracks layer
		tracks_layer = napari.layers.Tracks(
			data=track_data, 
			head_length=6,
			tail_width=1.0,
			name=layer_name
		)

		# set track colors
		track_colors = np.array(track_colors)
		ones = np.ones((track_colors.shape[0], 1))
		track_colors = np.clip(np.concatenate([track_colors, ones], axis=1), 0, 1)
		tracks_layer.track_colors = track_colors

		self.main_widget.add_layer_to_viewer(
			layer=tracks_layer,
			position='above', 
			relative_position_layer_name='instance segmentation'
		)

		# disable colormap dropdown
		self.main_widget.viewer.window.qt_viewer.controls.widgets[self.main_widget.get_layer(layer_name)]._colormap_combobox_control.colormap_combobox.setEnabled(False)






