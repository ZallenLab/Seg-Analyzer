from qtpy.QtWidgets import QHBoxLayout, QLabel, QPushButton, QFileDialog, \
							QMessageBox, QLineEdit, QCheckBox, QComboBox, QDoubleSpinBox
from qtpy.QtCore import Qt

import napari
import tifffile as tif
import numpy as np
import yaml

from os import mkdir
from os.path import exists, join, dirname, basename, splitext
import matplotlib.pyplot as plt
import matplotlib as mpl
from pathlib import Path
from matplotlib.colors import ListedColormap

from seg_analyzer.core.metrics import metrics
from seg_analyzer.core.colormaps import custom_discrete_colormaps
from custom_widget import CustomWidget
from integer_range_line_edit import IntegerRangeLineEdit
from separator_widget import SeparatorWidget


class ExportVisualizationWidget(CustomWidget):

	def __init__(
		self,
		main_widget,
		title='Export',
		separator_above=False,
		display_title=False,

	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above,
			display_title=display_title
		)



		# setup ui
		self.ui()

		# add stretch
		self.layout().addStretch(1)


	def get_description(self):

		'''
		description of widget

		'''

		description = 'Tools to export visualizations.'

		return description


	def set_initial_state(self):

		'''
		sets initial state

		'''

		self.export_visualization_btn.setEnabled(False)
		self.specify_roi_btn.setEnabled(False)

		self.export_source_combobox.setEnabled(False)
		self.timepoint_selector.set_enabled(False)
		self.scale_factor_spinbox.setEnabled(False)
	

	def set_data_loaded_state(self):

		'''
		sets state for when data is loaded

		'''

		self.export_visualization_btn.setEnabled(self.main_widget.is_data_processed())
		self.specify_roi_btn.setEnabled(self.main_widget.is_data_processed())

		self.export_source_combobox.setEnabled(self.main_widget.is_data_processed())
		self.timepoint_selector.set_enabled(self.main_widget.is_data_processed())
		self.scale_factor_spinbox.setEnabled(self.main_widget.is_data_processed())

		self.timepoint_selector.set_range_bounds(
			min_val=1,
			max_val=self.main_widget.num_timepoints()
		)


	def ui(self):

		'''
		sets up ui
	
		'''

		h_layout = QHBoxLayout()
	
		self.timepoint_selector = IntegerRangeLineEdit('Timepoints', self.main_widget)
		self.scale_factor_spinbox = QDoubleSpinBox()
		self.scale_factor_spinbox.setMinimum(1)
		self.scale_factor_spinbox.setMaximum(float('inf'))
		self.scale_factor_spinbox.setSingleStep(.5)
		self.scale_factor_spinbox.setValue(1)
		self.scale_factor_spinbox.lineEdit().setAlignment(Qt.AlignCenter)
	
		self.specify_roi_btn = QPushButton('Specify ROIs')
		self.specify_roi_btn.clicked.connect(self.specify_roi_btn_clicked)
		self.show_timepoint_text_checkbox = QCheckBox('show timepoint text')


		self.layout().addWidget(self.timepoint_selector)


		h_layout = QHBoxLayout()
		h_layout.addWidget(self.show_timepoint_text_checkbox)
		scale_factor_label = QLabel('Scale Factor:')
		scale_factor_label.setFixedWidth(85)
		h_layout.addWidget(scale_factor_label)
		h_layout.addWidget(self.scale_factor_spinbox)

		self.layout().addLayout(h_layout)
		self.layout().addWidget(self.specify_roi_btn)

		self.layout().addWidget(SeparatorWidget())

		h_layout = QHBoxLayout()
		self.export_source_combobox = QComboBox()
		self.export_source_combobox.addItems(['viewer', 'yaml file'])
		self.export_visualization_btn = QPushButton('Export Visualization')
		self.export_visualization_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)


		self.export_visualization_btn.clicked.connect(self.export_visualization_btn_clicked)
		self.export_source_help_btn = QPushButton('?')
		self.export_source_help_btn.clicked.connect(self.export_source_help_btn_clicked)
		self.export_source_help_btn.setFixedWidth(20)
		self.export_visualization_btn.setFixedWidth(150)
		self.export_source_label = QLabel('Export Source:')
		self.export_source_label.setFixedWidth(100)
		h_layout.addWidget(self.export_source_label)
		h_layout.addWidget(self.export_source_combobox)
		h_layout.addWidget(self.export_source_help_btn)
		h_layout.addWidget(self.export_visualization_btn)
		self.layout().addLayout(h_layout)


	def export_source_help_btn_clicked(self):

		'''
		export source help button clicked
	
		'''

		text_string = f'Exporting from viewer will export the visualization currently displayed in the viewer. Exporting from a YAML file\
		will export a visualization based on the configurations specified in the YAML file selected. This feature allows you to quickly\
		reproduce visualizations previously exported. YAML files are exported automatically when you export from the viewer.'
		msg = QMessageBox()
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def export_visualization_from_yaml(self):

		'''
		export visualization from yml configs
	
		'''


		options = QFileDialog.Options()
		configs_path, _ = QFileDialog.getOpenFileName(
			None,
			"Select a YAML File",
			"",
			"YAML Files (*.yml *.yaml);;All Files (*)",
			options=options
		)


		# empty string
		if configs_path == '':
			return False

		if not exists(configs_path):
			msg = QMessageBox()
			msg.setText(f'Export Failed: configs path {configs_path} does not exist!')
			msg.exec()
			return False

		# load configs
		with open(configs_path, 'r') as file:
			configs = yaml.safe_load(file)


		# make sure all images have a valid dataset name
		for configs_dict in configs['images']:
			if configs_dict['dataset name'] not in self.main_widget.loaded_dataset_names():
				msg = QMessageBox()
				msg.setText(f'Export Failed: The dataset name for one of the images is {configs_dict["dataset name"]} but it is not a currently loaded dataset!')
				msg.exec()
				return False


		# create outpath if it doesnt exist
		out_path = configs['output directory']
		if not exists(out_path):
			mkdir(out_path)

		# iterate through images
		for config_dict in configs['images']:

			# switch the dataset if not loaded
			if config_dict['dataset name'] != self.main_widget.current_dataset_name:
				self.main_widget.get_widget('Data Loader').current_dataset_combobox.setCurrentText(config_dict['dataset name'])

			# create image
			img = self.create_visualization_image(
				timepoints=config_dict['timepoints'],
				scale_factor=config_dict['resolution_scale_factor'],
				crop_x=config_dict['x'],
				crop_y=config_dict['y'],
				crop_width=config_dict['width'],
				crop_height=config_dict['height'],
				layers=config_dict['layers'],
				image_name=config_dict['filename']
			)

			# save image
			tif.imwrite(
				join(out_path, f'{config_dict["filename"]}.tif'),
				img,
				photometric='rgb',
			)

			# save colormaps
			self.save_colormaps(
				export_dir=out_path,
				out_filename=config_dict['filename']
			)

		return out_path



	def specify_roi_btn_clicked(self):

		'''
		specify roi button 

		'''

		# layer exists then dont do anything
		if self.main_widget.layer_exists('export visualization roi'):
			return

		# create shapes layer 
		shapes_layer = napari.layers.Shapes(
			name='export visualization roi',
			opacity=.5
		)


		# add to viewer
		self.main_widget.add_layer_to_viewer(
			shapes_layer
		)

		# turn off other shape buttons
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].polygon_lasso_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].polygon_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].ellipse_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].line_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].path_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].polygon_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].polyline_button.setEnabled(False)
		self.main_widget.viewer.window.qt_viewer.controls.widgets[shapes_layer].transform_button.setEnabled(False)

		# set mode
		shapes_layer.mode = 'add_rectangle'

	def export_visualization_btn_clicked(self):


		'''
		exports visualization from what visible in viewer

		'''

		# get source
		source = self.export_source_combobox.currentText()

		if source == 'viewer':
			outpath = self.export_visualization_from_viewer()
		elif source == 'yaml file':
			outpath = self.export_visualization_from_yaml()

		# message user
		if outpath:
			msg = QMessageBox()
			msg.setText(f'Visualization exported successfully to {outpath}')
			msg.exec()


	def export_visualization_from_viewer(
		self, 
		output_path=None, 
		save_yaml=True,
		save_colormaps=True
	):

		'''
		export visualization

		'''

		# get timepoint ids
		try:
			timepoint_ids = self.timepoint_selector.parse_range()
		except Exception as e:
			
			if isinstance(e, ValueError):
				msg_text = f'Export Failed: Timepoint IDs string provided is invalid! Please see the help button.'
			else:
				msg_text = f'Export Failed: Timepoint {str(e)}'

			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return False


		# get scale factor
		scale_factor = self.scale_factor_spinbox.value()

		# if layer exists get bounding box
		x, y = [], []
		width, height = [], []
		use_rois = False
		if self.main_widget.layer_exists('export visualization roi'):

			# get extent
			left_extent, top_extent = self.get_extent()

			# get layer
			roi_layer = self.main_widget.get_layer('export visualization roi')

			# only process if at least 1 roi
			# otherwise use whole timepoint
			if roi_layer.nshapes > 0:
				use_rois=True

				# get width and height of frame
				frame_width, frame_height = self.main_widget.seg.timepoint_width(), self.main_widget.seg.timepoint_height()

				# iterate through roi
				for i in range(len(roi_layer.data)):
					# get top left and bottom right
					# corner order depends on the direction the roi was drawn
					y1, x1 = roi_layer.data[i].min(axis=0).round().astype(int)
					y2, x2 = roi_layer.data[i].max(axis=0).round().astype(int)
			
					# crop top and left
					x1, y1 = max(left_extent, x1), max(top_extent, y1)

					# get width and height
					roi_width = x2 - x1 + 1
					roi_height = y2 - y1 + 1

					# set variables for export vis
					x.append(x1)
					y.append(y1)
					width.append(roi_width)
					height.append(roi_height)
			else:
				x, y, width, height = [None], [None], [None], [None]
	
			# remove layer
			self.main_widget.remove_layer('export visualization roi')
			self.main_widget.set_active_layer('instance segmentation')
		else:
			x, y, width, height = [None], [None], [None], [None]
		

		# get output path if not provided
		if output_path is None:

			# ask user for a directory
			output_path, _ = QFileDialog.getSaveFileName(
				self, 
				'Save As', 
				'', 
				"TIFF Files (*.tif *.tiff)"
			)

			# either user canceled or input empty string
			if output_path == '':
				msg = QMessageBox()
				msg.setText(f'Export Failed: Filename must not be an empty string!')
				msg.exec()
				return False

		# get timepoint of viewer before to reset after exporting
		viewer_timepoint = self.main_widget.current_timepoint_id()

		# extract directory and filename
		directory = dirname(output_path)
		filename = splitext(basename(output_path))[0]
		
		# iterate through rois and save image
		for i, (roi_x, roi_y, roi_width, roi_height) in enumerate(zip(x, y, width, height)):
			
			# compute visualization image
			visualization_image = self.create_visualization_image(
				timepoints=timepoint_ids,
				show_timepoint_text=self.show_timepoint_text_checkbox.isChecked(),
				scale_factor=scale_factor,
				crop_x=roi_x,
				crop_y=roi_y,
				crop_width=roi_width,
				crop_height=roi_height,
				image_name=filename
			)
		

			# create roi path if multiple rois
			if use_rois:
				original_path = Path(output_path)
				new_stem = original_path.stem + f'_roi_{i+1}'
				roi_path = original_path.with_name(new_stem + original_path.suffix)

			# export image
			tif.imwrite(
				roi_path if use_rois else output_path,
				visualization_image,
				photometric='rgb',
			)


	
		# save colormaps
		if save_colormaps:
			self.save_colormaps(
				export_dir=directory,
				out_filename=filename
			)

		# save yaml configs
		if save_yaml:
			self.save_yaml(
				directory, 
				filename,
				timepoint_ids,
				scale_factor,
				x,
				y,
				width,
				height,
				rois=use_rois
			)

		# set viewer back to timepoint
		self.main_widget.set_viewer_to_timepoint(viewer_timepoint)


		return directory
	


	def display_layers(
		self,
		layers
	):

		'''
		displays layers
	
		'''

		# iterate through layers		
		for layer_dict in layers:

			# collections
			if 'collection - ' in layer_dict['name']:
				collection_type, collection_name = layer_dict['name'].split(' collection - ')

				# make sure collection exists
				if collection_type not in self.main_widget.seg.collections:
					continue
				if collection_name not in self.main_widget.seg.collections[collection_type]:
					continue

				# display collection
				self.main_widget.get_widget('Collections').view_collection(collection_type, collection_name)

			# node-edge segmentation
			if layer_dict['name'] == 'node-edge segmentation':
				self.main_widget.node_edge_mode_checkbox.setChecked(True)

			# tracking visualizations
			if layer_dict['name'] == 'track starts & ends':
				self.main_widget.get_widget('Tracking').display_tracking_validation()

			if layer_dict['name'] == 'trajectories (lines)':
				self.main_widget.get_widget('Tracking').display_tracks()


			# trajectories
			if layer_dict['name'].startswith('trajectories - '):
				collection_name = layer_dict['name'].split(' - ')[1]
				trajectory_type = layer_dict['trajectory type']
				self.main_widget.get_widget('Collections').display_trajectories(
					collection_name=collection_name,
					trajectory_type=trajectory_type,
					ndim=3 if self.main_widget.num_timepoints() > 1 else 2
				)


			if layer_dict['name'] == 'tracking vector field':
				self.main_widget.get_widget('Tracking').display_tracking_vector_field()

			# annotations
			if layer_dict['name'] == 'annotations':

				# uncheck all annotations
				self.main_widget.get_widget('Annotations').uncheck_all_annotation_checkboxes()

				
				# display region annotations layer
				self.main_widget.get_widget('Annotations').display_region_annotations_layer(display_if_empty=True)

				# check visible annotations
				for annotation_name in layer_dict['annotations visible']:
					if annotation_name in self.main_widget.seg.annotations:
						self.main_widget.get_widget('Annotations').check_annotation_view_checkbox(annotation_name)


	def set_layers_configurations(self, layers):

		'''
		sets configurations for layer visualizations

		'''

		# turn off visibility of all layers
		self.main_widget.set_all_layers_visible_off()

		# iterate through layers
		for layer_dict in layers:

			# get layer name
			layer_name = layer_dict['name']

			# make sure layer exists
			if not self.main_widget.layer_exists(layer_name):
				continue

			# set visibility
			self.main_widget.get_layer(layer_name).visible = True

			# set opacity
			if 'opacity' in layer_dict:
				self.main_widget.get_layer(layer_name).opacity = layer_dict['opacity']

			# set contrast
			if 'contrast_min' in layer_dict and 'contrast_max' in layer_dict:
				self.main_widget.get_layer(layer_name).contrast_limits = (layer_dict['contrast_min'], layer_dict['contrast_max'])

			# blending
			if 'blending' in layer_dict:
				self.main_widget.get_layer(layer_name).blending = layer_dict['blending']



	def get_extent(self):

		'''
		get furthest left and top extent

		'''

		left_extent, top_extent = 0, 0
		for layer in self.main_widget.viewer.layers:

			# ignore layer if not visible
			if not layer.visible:
				continue

			# ignore roi box
			if layer.name == 'export visualization roi':
				continue

			# get extent
			layer_extent = layer.extent.data
			layer_left_extent = layer_extent[0, -1]
			layer_top_extent = layer_extent[0, -2]

			# take min
			left_extent = min(left_extent, layer_left_extent)
			top_extent = min(top_extent, layer_top_extent)

		return left_extent, top_extent


	def create_visualization_image(
		self,
		timepoints,
		show_timepoint_text=False,
		scale_factor=1,
		crop_x=None,
		crop_y=None,
		crop_width=None,
		crop_height=None,
		layers=None,
		image_name=None
	):

		'''
		creates visualization image

		'''
		
		# show timepoint text
		prev_overlay_config = self.main_widget.configs['visualization']['display_timepoint_overlay'] 
		self.main_widget.configs['visualization']['display_timepoint_overlay'] = show_timepoint_text
		self.main_widget.update_timepoint_overlay_text()

		# if layers are provided then need to turn on layers
		# so they are visible in the viewer
		if layers is not None:
			self.display_layers(layers=layers)

		# circle trajectories are displayed in 2d shapes layers
		# this can cause issues because the extents are different 
		# for each timepoint and the shapes of each timepoint may be different
		# if circle trajectories is on then turn it off and display as 3D layer
		# for all timepoints specified
		for layer in self.main_widget.viewer.layers:
			if layer.visible and layer.name.startswith('trajectories - ') and layer.__class__.__name__ == 'Shapes' and layer.ndim == 2 and len(timepoints) > 1:
				collection_name = layer.name.split(' - ')[1]
				self.main_widget.get_widget('Collections').display_trajectories(
					collection_name=collection_name,
					ndim=3
				)


		# progress bar
		self.main_widget.progress_bar_widget.prepare(
				min_val=0,
				max_val=len(timepoints),
				process=f'Exporting Visualization: {image_name}'
		)
		self.main_widget.progress_bar_widget.set_value(1)

		
		# list to hold visualization image timepoints
		visualization_image = []

		# get extent
		left_extent, top_extent = self.get_extent()

		# iterate through timepoint
		for i, timepoint in enumerate(timepoints):

			# set timepoint in viewer
			self.main_widget.set_viewer_to_timepoint(timepoint)

			# advance progress bar
			self.main_widget.progress_bar_widget.set_value(i)

			# if layers are provided then set
			# visualization of layers
			if layers is not None:
				self.set_layers_configurations(layers=layers)

			# get image
			timepoint_image = self.main_widget.viewer.export_figure(scale_factor=scale_factor)
			
			# cropping
			# if x or y is none then start at top left
			# if width or height is none then go to end of image
			x = int(scale_factor*(crop_x - left_extent)) if crop_x is not None else 0
			y = int(scale_factor*(crop_y - top_extent)) if crop_y is not None else 0
			width = int(scale_factor*crop_width) if crop_width is not None else int(scale_factor*timepoint_image.shape[1]) - x
			height= int(scale_factor*crop_height) if crop_height is not None else int(scale_factor*timepoint_image.shape[0]) - y
			timepoint_image = timepoint_image[y:y + height, x:x + width]

			# export timepoint image
			visualization_image.append(timepoint_image)


		# convert visualization image to a numpy array
		visualization_image = np.array(visualization_image)

		# reset timepoint text
		self.main_widget.configs['visualization']['display_timepoint_overlay'] = prev_overlay_config
		self.main_widget.update_timepoint_overlay_text()

		self.main_widget.progress_bar_widget.reset()

		return np.array(visualization_image)
	

	def save_colormaps(self, export_dir, out_filename):

		'''
		export colormap png for all visible collection/cell rearrangement colormaps

		'''


		# get collections in viewer
		collections_in_viewer = {'cell':[], 'edge':[], 'node':[]}
		for layer in self.main_widget.viewer.layers:
			if ' collection - ' in layer.name and layer.visible:
				# collection name and structure
				names = layer.name.split(' collection - ')
				collections_in_viewer[names[0]].append(names[-1])

		# iterate through collections
		for structure_type, collection_names in collections_in_viewer.items():
			for collection_name in collection_names:
				collection = self.main_widget.seg.collections[structure_type][collection_name]
				
				# do nothing if not a metric colormap
				if collection['colormap type'] != 'metric':
					continue

				metric_name = collection['colormap metric']
				metric_min = collection['colormap range min']
				metric_max = collection['colormap range max']
				metric_type = collection['colormap metric type']
				colormap = collection['colormap']

				# save as png in colormap folder
				self.save_colormap(
					structure_type,
					collection_name,
					metric_type,
					metric_name,
					metric_min,
					metric_max,
					colormap,
					export_dir,
					out_filename,
					colormap_range_type='percentile' if 'colormap range type' in collection and collection['colormap range type'] == 'percentile' else 'value'
				)

	def save_colormap(
		self,
		structure_type,
		name,
		metric_type,
		metric_name,
		metric_min,
		metric_max,
		colormap,
		export_dir,
		out_filename,
		colormap_range_type='value'
	):
		
		'''
		save collection colormap as png
		
		'''

		# can be discrete or continuous metric
		discrete_metric = ('discrete' in metrics[metric_type][structure_type][metric_name]) and metrics[metric_type][structure_type][metric_name]['discrete']

		# for cell collections the grayscale (metric value)
		# colormap is really just the gray colormap
		if colormap == 'Grayscale (Metric Value)':
			colormap = 'gray'

		# can be discrete or continuous colormap
		discrete_colormap = colormap in custom_discrete_colormaps or plt.get_cmap(colormap).N < 256

		# create figure
		fig, ax = plt.subplots(figsize=(6, 1))
		ax.set_axis_off()

		# case 1: continuous colormap with continuous metric
		# create a gradient from 0 to 1 and display labels at boundaries
		if not discrete_metric and not discrete_colormap:

			# get colormap from matplotlib
			cmap = plt.get_cmap(colormap)

			# 256 values spaced between 0 and 1
			gradient = np.linspace(0, 1, 256).reshape(1, -1)

			# labels are just the colormap limits
			if colormap_range_type == 'value':
				min_text, max_text = f'{metric_min}', f'{metric_max}'
			else:
				min_text, max_text = f'{metric_min} %ile', f'{metric_max} %ile'
			
			# show labels at x limits
			ax.text(-5, 0, min_text, va='center', ha='right', fontsize=16, fontweight='bold')
			ax.text(260, 0, max_text,va='center', ha='left', fontsize=16, fontweight='bold')


		# case 2: continuous colormap with a discrete metric
		# get the range of the metric and sample the continuous
		# colormap and integer values in the range
		# creates gradient from 0 to n-1 where n is number of colors
		# displays integer labels below
		if discrete_metric and not discrete_colormap:

			# get colormap from matplotlib
			cmap = plt.get_cmap(colormap)

			# get number of integers within range
			metric_vals = list(range(int(np.round(metric_min)), int(np.round(metric_max)) + 1))
			n = len(metric_vals)

			# create gradient with n colors
			gradient = np.arange(n).reshape(1, -1)

			# iterate though color dict
			for i, metric_val in enumerate(sorted(metric_vals)):
			
				# text to display is just metric value
				text = f'{metric_val}'

				# adjust text for bounds
				if i == 0:
					text = f'≤{text}'
				if i == n - 1:
					text = f'≥{text}'

				# if percentile just show bounds
				# for value show
				if colormap_range_type == 'percentile':

					# only show first and last 
					if i in [0, n-1]:
						ax.text(i, -0.05, text + ' %ile', va='top', ha='center', fontweight='bold', fontsize=14, clip_on=False, transform=ax.get_xaxis_transform())
				else:
					# place color label
					ax.text(i, -0.05, text, va='top', ha='center', fontweight='bold', fontsize=14, clip_on=False, transform=ax.get_xaxis_transform())


	 
	 	# case 3: discrete colormap with a continuous metric
	 	# display range labels beneath gradient
	 	# doesnt allow for custom discrete colormap
		if not discrete_metric and discrete_colormap:

			# create a custom colormap if specified
			# a custom colormap
			if colormap in custom_discrete_colormaps:
				message = 'Cannot save colormap for a continuous metric with a custom discrete colormap!'
				msg = QMessageBox()
				msg.setText(message)
				msg.exec()
				return
		
			cmap = plt.get_cmap(colormap)
			n_colors = cmap.N

			# gradient is just list of integers from 0 to n_colors-1
			gradient = np.arange(n_colors).reshape((1, n_colors))
			

			#number of interior bins
			n_inner = n_colors - 2

			# edges for interior bins (metric_min → metric_max)
			inner_edges = np.linspace(metric_min, metric_max, n_inner + 1)

			# place range labels below
			for i in range(n_colors):

				# case where n == 2
				# second color has soft bracket 
				if n_colors == 2:
					if i == 0:
						text = f'(\u2212\u221E, {metric_min}]'
					elif i ==1:
						text = f'({metric_max}, +\u221E)'
				else:
					if i == 0:
						text = f'(\u2212\u221E, {metric_min}]'
					elif i == n_colors - 1:
						text = f'[{metric_max}, +\u221E)'
					elif i == 1:
						text = f'({inner_edges[i-1]}, {inner_edges[i]})'
					else:
						text = f'[{inner_edges[i-1]}, {inner_edges[i]})'

				if colormap_range_type == 'value':
					ax.text(i, -.01, text, va='top', ha='center', fontsize=5, fontweight='bold', rotation=90, transform=ax.get_xaxis_transform(), clip_on=False)
				

			# show limits
			min_text, max_text = f'{metric_min}', f'{metric_max}'

			if colormap_range_type == 'percentile':
				min_text += ' %ile'
				max_text += ' %ile'

			ax.text(-3, 0, min_text, va='center', ha='left', fontsize=16, fontweight='bold')
			ax.text(n_colors, 0, max_text,va='center', ha='left', fontsize=16, fontweight='bold')

	 	# case 4: discrete colormap with a discrete metric
	 	# two subcases 
	 	#  for custom colormaps show all the colors and ignore the metric range given
	 	#  for non custom colormaps, use the metric range to map ranges of integers to each custom color

		if discrete_metric and discrete_colormap:

			# custom discrete colormaps
			if colormap in custom_discrete_colormaps:

				# get dictionary that maps metric value to color
				discrete_color_dict = custom_discrete_colormaps[colormap]

				# get number of colors
				n_colors = len(discrete_color_dict)

				# create a colormap object
				metric_values = sorted(discrete_color_dict.keys())
				colors = [discrete_color_dict[metric_value] for metric_value in metric_values]
				cmap = mpl.colors.ListedColormap(colors)
	
				# gradient is just list of integers from 0 to n_colors-1
				gradient = np.arange(n_colors).reshape((1, n_colors))

				# iterate though color dict
				for i, metric_val in enumerate(sorted(metric_values)):
				
					# text to display is just metric value
					text = f'{metric_val}'

					# adjust text for bounds
					if i == 0:
						text = f'≤{text}'
					if i == n_colors - 1:
						text = f'≥{text}'


					ax.text(i, -0.05, text, va='top', ha='center', fontweight='bold', fontsize=14, clip_on=False, transform=ax.get_xaxis_transform())

			else:

				cmap = plt.get_cmap(colormap)
				n_colors = cmap.N

				# gradient is just list of integers from 0 to n_colors-1
				gradient = np.arange(n_colors).reshape((1, n_colors))
				

				#number of interior bins
				n_inner = n_colors - 2

				# edges for interior bins (metric_min → metric_max)
				inner_edges = np.linspace(metric_min, metric_max, n_inner + 1)

				# place range labels below
				for i in range(n_colors):

					# case where n == 2
					# second color has soft bracket 
					if n_colors == 2:
						if i == 0:
							text = f'(\u2212\u221E, {metric_min}]'
						elif i ==1:
							text = f'({metric_max}, +\u221E)'
					else:
						if i == 0:
							text = f'(\u2212\u221E, {metric_min}]'
						elif i == n_colors - 1:
							text = f'[{metric_max}, +\u221E)'
						elif i == 1:
							text = f'({inner_edges[i-1]}, {inner_edges[i]})'
						else:
							text = f'[{inner_edges[i-1]}, {inner_edges[i]})'

					if colormap_range_type == 'value':
						ax.text(i, -.01, text, va='top', ha='center', fontsize=5, fontweight='bold', rotation=90, transform=ax.get_xaxis_transform(), clip_on=False)
					

				# show limits
				min_text, max_text = f'{metric_min}', f'{metric_max}'

				if colormap_range_type == 'percentile':
					min_text += ' %ile'
					max_text += ' %ile'

				ax.text(-3, 0, min_text, va='center', ha='left', fontsize=16, fontweight='bold')
				ax.text(n_colors, 0, max_text,va='center', ha='left', fontsize=16, fontweight='bold')



		# show the gradient
		ax.imshow(gradient, aspect='auto', cmap=cmap)

		# create save path
		# slashes in the collection name would be read as subfolders
		path_name = name.replace('/', '_').replace('\\', '_')
		savepath = f'{structure_type}_collection_{path_name}_metric_{metric_name}_colormap_{colormap}.png'
			
		# make directory
		if not exists(join(export_dir, f'{out_filename} colormaps')):
			mkdir(join(export_dir, f'{out_filename} colormaps'))

		plt.savefig(join(export_dir, f'{out_filename} colormaps', savepath), dpi=150, bbox_inches='tight', pad_inches=.3)
		plt.close()

	


	def save_yaml(
		self,
		export_dir,
		out_filename,
		timepoint_ids,
		scale_factor,
		x,
		y,
		width,
		height,
		rois
	):
		
		'''
		save configs in yaml file
		
		'''

		# get path for yaml
		yml_path = join(export_dir, f'{out_filename}_export_visualization_configs.yml')

		# initialize dict
		yaml_configs = {}

		# iterate through rois
		roi_list = []
		for i, (roi_x, roi_y, roi_width, roi_height) in enumerate(zip(x, y, width, height)):
	
			roi_configs = {}
		
			roi_configs['dataset name'] = self.main_widget.current_dataset_name
			if rois:
				roi_configs['filename'] = f'{out_filename}_roi_{i+1}'
			else:
				roi_configs['filename'] = f'{out_filename}'
			roi_configs['timepoints'] = timepoint_ids
			roi_configs['resolution_scale_factor'] = float(scale_factor)
			roi_configs['x'] = int(roi_x) if roi_x is not None else roi_x
			roi_configs['y'] = int(roi_y) if roi_y is not None else roi_y
			roi_configs['width'] = int(roi_width) if roi_width is not None else roi_width
			roi_configs['height'] = int(roi_height) if roi_height is not None else roi_height

			layer_info = []
			for layer in self.main_widget.viewer.layers:
				
				# ignore layers that arent visible
				if not layer.visible:
					continue

				# change layer name for annotations
				layer_name = layer.name

				# get annotations visible
				annotations_visible = None
				if layer_name == 'annotations':
					annotations_visible = self.main_widget.get_widget('Annotations').region_annotations_view_checked()
				
				# keep track of layers
				layer_dict = {
					'name':layer_name,
					'opacity':layer.opacity,
					'blending':layer.blending,
					'annotations visible': annotations_visible
				}

				# save contrast for image layers
				if layer._basename() == 'Image':
					layer_dict['contrast_min'] = float(layer.contrast_limits[0])
					layer_dict['contrast_max'] = float(layer.contrast_limits[1])

				# trajectory type
				if layer_name.startswith('trajectories - '):
					layer_dict['trajectory type'] = 'circles' if layer.__class__.__name__ == 'Shapes' else 'lines' 

			
				# append layer to layer info
				layer_info.append(layer_dict)

			roi_configs['layers'] = layer_info

			# append to list
			roi_list.append(roi_configs)
	
		# convert to dict of list of dict
		yaml_configs['images'] = roi_list

		# save output directory in yaml
		yaml_configs['output directory'] = export_dir

		# dont allow aliases
		class NoAliasDumper(yaml.SafeDumper):
			def ignore_aliases(self, data):
				return True

		# save yaml
		with open(yml_path, 'w') as file:
			yaml.dump(yaml_configs, file, Dumper=NoAliasDumper, default_flow_style=False)




