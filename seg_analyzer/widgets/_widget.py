from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, \
							QCheckBox, QComboBox, QMessageBox, QSizePolicy, QApplication, QLineEdit
from qtpy.QtCore import Qt, QTimer, QObject, QEvent, QSize
from qtpy.QtGui import QFontMetrics, QPixmap

import math
import napari
import numpy as np
import os
import shutil
import random
import pathlib
import sys
import warnings
import yaml
import pickle
import tifffile as tif
import cv2

from os import mkdir
from os.path import join, exists, isdir, dirname
from skimage.io import imread
from shapely.geometry import Point
from shapely.geometry.polygon import Polygon
from napari.qt.threading import thread_worker

# append current path and parent directory
widg_path = pathlib.Path(__file__).parent.resolve()
sys.path.append(join(widg_path, '.'))
sys.path.append(join(widg_path, '..'))


from seg_analyzer.core.SegmentedTimeSeries import SegmentedTimeSeries
from separator_widget import SeparatorWidget
from data_loader_widget import DataLoaderWidget
from structure_selector_widget import StructureSelectorWidget
from metrics_widget import MetricsWidget
from tracking_widget import TrackingWidget
from stacked_configs_widget import StackedConfigsWidget
from node_edge_widget import NodeEdgeWidget
from export_visualization_widget import ExportVisualizationWidget
from window_display_widget import WindowDisplayWidget
from progress_bar_widget import ProgressBarWidget
from collections_widget import CollectionsWidget
from node_edge_corrections_callbacks import NodeEdgeCorrectionsCallbacks
from annotations_widget import AnnotationsWidget
from binary_segmentation_widget import BinarySegmentationWidget
from instance_segmentation_widget import InstanceSegmentationWidget
from modified_timepoints_widget import ModifiedTimepointsWidget
from batch_metric_colormaps_widget import BatchMetricColormapsWidget

import layer_callbacks
from seg_analyzer.core.plot_configs import plot_configs

import warnings
warnings.filterwarnings("ignore")
warnings.simplefilter(action='ignore', category=FutureWarning)

import os
os.environ["OMP_DISPLAY_ENV"] = "FALSE"

class SegWidget(QWidget):

	def __init__(self, napari_viewer):

		# call super constructor
		super().__init__()

		# store napari viewer
		self.viewer = napari_viewer

		# keep track of dataset seg objects
		# that map dataset name to seg object
		# set current dataset to None
		self.datasets = {}
		self.current_dataset_name = None
		self.seg = None

		# store plot configs
		self.default_plot_configs = plot_configs

		# flag to suppress display instance segmentation 
		self.suppress_display_instance_segmentation = False
		# suppress node-edge visible
		self.suppress_node_edge_visible_callback = False

		# replace welcome screen instructions with plugin name, and hide shortcuts/tips
		welcome_widget = self.viewer.window.qt_viewer._welcome_widget
		welcome_widget = getattr(welcome_widget, '_overlay', welcome_widget)
		welcome_widget = getattr(welcome_widget, '__wrapped__', welcome_widget)
		welcome_widget._label.setText('Seg Analyzer')

		# hide every welcome screen label except the plugin name, napari logo and version
		keep_labels = (welcome_widget._label, welcome_widget._image, welcome_widget._version_label)
		for label in welcome_widget.findChildren(QLabel):
			if not any(label is keep_label for keep_label in keep_labels):
				label.hide()

		# add plugin logo below welcome screen text
		logo_path = join(dirname(widg_path), 'icons', 'logo.png')
		logo_label = QLabel()
		logo_label.setPixmap(QPixmap(logo_path).scaledToWidth(150, Qt.SmoothTransformation))
		logo_label.setAlignment(Qt.AlignCenter)

		# plugin name sits in a nested layout, so find the layout that directly contains it
		text_layout = welcome_widget._label.parentWidget().layout()
		for i in range(text_layout.count()):
			sub_layout = text_layout.itemAt(i).layout()
			if sub_layout is not None and sub_layout.indexOf(welcome_widget._label) != -1:
				text_layout = sub_layout
				break
		text_layout.insertWidget(text_layout.indexOf(welcome_widget._label) + 1, logo_label)

		# callback for closing window
		self.viewer.window._qt_window.closeEvent = self.on_window_close_callback

		# load default configs
		self.configs = self.load_default_configs()
		self.config_descriptions = self.load_config_descriptions()

		# set horizontal layout for entire plugin
		self.setLayout(QVBoxLayout())

		# main title
		self.layout().addWidget(SeparatorWidget())
		self.layout().addWidget(self.ui_main_title_label())	
		self.layout().addWidget(SeparatorWidget())

		# keep track of widgets
		self.widgets_dict = {}

		# data loading section
		self.data_loader = DataLoaderWidget(
			self,
			display_title=True
		)
		self.layout().addWidget(self.data_loader)
		self.widgets_dict['Data Loader'] = self.data_loader

		config_categories =[
			'binary_segmentation',
			'cellpose', 
			'cellsam',
			'data_specs',
			'instance_segmentation', 
			'node_edge_segmentation',
			'tracking',
			'track_lifetimes_visualization',
			'tracking_vector_visualization',
			'trajectories',
			'visualization',		 
		]
		
		# stacked configs widget
		self.stacked_configs_widget = StackedConfigsWidget(
			main_widget=self,
			config_categories=sorted(config_categories),
			separator_above=True,
			display_title=True
		)
		self.layout().addWidget(self.stacked_configs_widget)
		self.widgets_dict['Configurations'] = self.stacked_configs_widget

		# modes
		self.layout().addWidget(SeparatorWidget())
		v_layout = QVBoxLayout()

		h_layout = QHBoxLayout()
		title = QLabel('Modes')
		title.setStyleSheet('text-decoration: underline')
		h_layout.addWidget(title)
		v_layout.addLayout(h_layout)

		h_layout = QHBoxLayout()
		self.correction_mode_cbox = QCheckBox('Segmentation Corrections')
		self.correction_mode_cbox.stateChanged.connect(self.correction_mode_cbox_state_changed)
		self.correction_mode_cbox.setChecked(False)
		self.node_edge_mode_checkbox = QCheckBox('Node-Edge')
		self.node_edge_mode_checkbox.stateChanged.connect(self.node_edge_mode_checkbox_state_changed)
		self.tracking_mode_checkbox = QCheckBox('Tracking')
		self.tracking_mode_checkbox.setChecked(True)
		self.tracking_mode_checkbox.stateChanged.connect(self.tracking_mode_checkbox_state_changed)
		h_layout.addWidget(self.correction_mode_cbox)
		h_layout.addWidget(self.node_edge_mode_checkbox)
		h_layout.addWidget(self.tracking_mode_checkbox)
		v_layout.addLayout(h_layout)
		self.layout().addLayout(v_layout)


		# structure selectors
		self.layout().addWidget(SeparatorWidget())
		h_layout = QHBoxLayout()
		self.cell_selector = StructureSelectorWidget(
			self, 
			structure_type='cell',
			title='Cell Selector', 
			separator_above=False
		)
		self.widgets_dict['Cell Selector'] = self.cell_selector

		self.edge_selector = StructureSelectorWidget(
			self, 
			structure_type='edge', 
			title='Edge Selector', 
			separator_above=False
		)
		self.edge_selector.setEnabled(False)
		self.widgets_dict['Edge Selector'] = self.edge_selector

		self.node_selector = StructureSelectorWidget(
			self,
			structure_type='node',
			title='Node Selector', 
			separator_above=False
		)
		self.node_selector.setEnabled(False)
		self.widgets_dict['Node Selector'] = self.node_selector

		h_layout.addWidget(self.get_widget('Cell Selector'))
		h_layout.addWidget(self.get_widget('Edge Selector'))
		h_layout.addWidget(self.get_widget('Node Selector'))
		self.layout().addLayout(h_layout)
	
		# instantiate widgets to be in display window widget
		self.tracking_widget = TrackingWidget(self)
		self.node_edge_widget = NodeEdgeWidget(self)
		self.metrics_widget = MetricsWidget(self)
		self.export_visualization_widget = ExportVisualizationWidget(self)
		self.binary_segmentation_widget = BinarySegmentationWidget(self)
		self.collections_widget = CollectionsWidget(self)
		self.annotations_widget = AnnotationsWidget(self)
		self.instance_segmentation_widget = InstanceSegmentationWidget(self)
		self.batch_metric_colormaps_widget = BatchMetricColormapsWidget(self)

		self.widgets_dict['Tracking'] = self.tracking_widget
		self.widgets_dict['Node-Edge Segmentation'] = self.node_edge_widget
		self.widgets_dict['Metrics'] = self.metrics_widget
		self.widgets_dict['Export Visualizations'] = self.export_visualization_widget
		self.widgets_dict['Binary Segmentation'] = self.binary_segmentation_widget
		self.widgets_dict['Collections'] = self.collections_widget
		self.widgets_dict['Annotations'] = self.annotations_widget
		self.widgets_dict['Instance Segmentation'] = self.instance_segmentation_widget
		self.widgets_dict['Main Widget'] = self
		self.widgets_dict['Batch Metric Colormaps'] = self.batch_metric_colormaps_widget

		# window display widget
		self.windows_dict = {
			'Binary Segmentation': [self.binary_segmentation_widget],
			'Instance Segmentation': [self.instance_segmentation_widget],
			'Node-Edge Segmentation': [self.node_edge_widget],
			'Tracking':[self.tracking_widget],
			'Collections':[self.collections_widget],
			'Metrics':[self.metrics_widget],
			'Export Visualizations':[self.export_visualization_widget],
			'Annotations': [self.annotations_widget],
			'Batch Metric Colormaps': [self.batch_metric_colormaps_widget]
		}

		self.window_display_widget = WindowDisplayWidget(self, self.windows_dict, display_title=True)
		self.layout().addWidget(self.window_display_widget)


		# modified timepoints
		self.modified_timepoints_widget = ModifiedTimepointsWidget(self, separator_above=True)
		self.layout().addWidget(self.modified_timepoints_widget)
		self.widgets_dict['Modified Timepoints'] = self.modified_timepoints_widget
		self.modified_timepoints_widget.setVisible(False)
	
	
		# progress bar
		self.progress_bar_widget = ProgressBarWidget(self)
		self.layout().addWidget(self.progress_bar_widget)
		self.widgets_dict['Progress Bar'] = self.progress_bar_widget


		# set up viewer callbacks
		self.viewer.dims.events.current_step.connect(self.viewer_timepoint_updated_callback)
		self.viewer.events.mouse_over_canvas.connect(self.mouse_over_canvas)
		self.viewer.mouse_move_callbacks.append(self.mouse_moved)
	
		# create cell id tooltip
		self.tooltip = QLabel(self.viewer.window.qt_viewer.parent())
		self.tooltip.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
		self.tooltip.setAttribute(Qt.WA_ShowWithoutActivating)
		self.tooltip.setFixedSize(25,20)
		self.tooltip.setAlignment(Qt.AlignCenter)
		self.tooltip.sizePolicy().setHorizontalPolicy(QSizePolicy.Fixed)
		self.tooltip.setStyleSheet("color: white")
		self.tooltip.setStyleSheet("background-color: #383838")

		self.multi_select_cell_mode = False
		self.right_double_click = False
		self.loading_seg = False

		# move overlay to bottom left
		self.viewer.text_overlay.position = 'bottom_left'
		self.viewer.text_overlay.color = 'white'
		self.viewer.text_overlay.font_size = 25

		self.nodes_clicked_with_path_tool = []

		# set initial states
		self.set_widgets_initial_state()

		# register callbacks
		self.register_callbacks()


		# save brush sizes
		self.set_brush_sizes_to_default()

		# disable some buttons
		self.viewer.window._qt_viewer.layerButtons.newLabelsButton.setEnabled(False)
		self.viewer.window._qt_viewer.layerButtons.newPointsButton.setEnabled(False)
		self.viewer.window._qt_viewer.layerButtons.newShapesButton.setEnabled(False)

		# add stretch
		self.layout().addStretch(1)


	def display_window_widget(self, window_name):

		'''
		display window

		'''

		self.window_display_widget.display_window(window_name)

	def _viewer_timepoint_updated(self):

		'''
		internal viewer timepoint updated (don't do anything here)

		'''

		pass


	def register_callbacks(self):

		'''
		register callbacks

		'''

		# reset mouse double click callbacks for viewer
		# this is because by default there is a mouse double click
		# callback for the viewer that zooms in
		self.viewer.mouse_double_click_callbacks.clear()

		# register undo callback
		self.register_undo_callback(key='Shift-Z')

		self.viewer.bind_key('r', self.toggle_raw_visibility_keypress_callback)

		# register reset view callbacks
		self.register_reset_view_call_back()

		# register callback for active layer changes
		self.viewer.layers.selection.events.active.connect(self.active_layer_changed_callback)


	def toggle_raw_visibility_keypress_callback(self, viewer):

		'''
		toggle raw visibility

		'''

		# make sure raw layer exists
		if not self.layer_exists('raw'):
			return

		# flip visibility
		self.get_layer('raw').visible = not self.get_layer('raw').visible
		

	def active_layer_changed_callback(self):

		'''
		callback for when active layer is changed

		'''

		# set focus to viewer
		self.set_focus_to_viewer()


	def reset_collection_metrics(self):

		'''
		reset collection metrics

		'''

		self.get_widget('Collections').reset_collection_metrics()


	def register_reset_view_call_back(self):

		'''
		register reset view
	
		'''
		@self.viewer.bind_key('h')
		def reset_view(viewer):
		
			viewer.reset_view()


	def disable_all_widgets(self, widget):

		"""Recursively disable all widgets in all layouts of the parent widget."""

		# Loop through all child widgets of the parent widget
		for child in widget.findChildren(QWidget):
			child.setEnabled(False)

		# Loop through all layouts and recursively disable widgets in them
		for layout in widget.findChildren(QVBoxLayout) + widget.findChildren(QHBoxLayout):
			for i in range(layout.count()):
				item = layout.itemAt(i)
				if item.widget():
					item.widget().setEnabled(False)


	def node_edge_mode(self):

		'''
		true if node-edge mode

		'''

		return self.node_edge_mode_checkbox.isChecked()
	
	
	def tracking_mode(self):

		'''
		true if in tracking mode

		'''

		return self.tracking_mode_checkbox.isChecked()


	def correction_mode(self):

		'''
		true if in correction mode

		'''

		return self.correction_mode_cbox.isChecked()


	def get_current_dataset_name(self):

		'''
		current dataset name

		'''

		return self.get_widget('Data Loader').current_dataset_name()


	def loaded_dataset_names(self):

		'''
		get loaded dataset names

		'''

		return sorted(list(self.datasets.keys()))


	def set_current_dataset(self, dataset_name):

		'''
		set current dataset

		'''

		# make sure dataset is loaded
		if dataset_name not in self.loaded_dataset_names():
			return

		# set the current dataset
		self.get_widget('Data Loader').set_current_dataset(dataset_name)

				

	def register_undo_callback(self, key, layer=None):

		'''
		register undo callback

		'''

		if layer is None:
			bind_object = self.viewer
		else:
			bind_object = layer


		@bind_object.bind_key(key, overwrite=True) 
		def undo_callback(viewer):

			'''
			undo command pressed

			'''


			# make sure data is processed
			if not self.is_data_processed():
				return
		
			# undo correction for timepoint
			self.undo_correction(
				timepoint_id=self.current_timepoint_id(),
				track=self.tracking_mode()
			)

				
	def undo_correction(self, timepoint_id, track=False):

		'''
		undo correction
	
		'''

		# if no correction exists then warn and return
		if len(self.seg.undo_correction_dict[timepoint_id]) == 0:
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f"No undo available for timepoint {timepoint_id}")
			msg.exec()
			return

		# get currently active layer
		active_layer_name = None
		if self.viewer.layers.selection.active is not None:
			active_layer_name = self.viewer.layers.selection.active.name

		# call time series undo annotation
		prev_state_dict = self.seg.undo_correction(
			timepoint_id=timepoint_id, 
			track=track
		)

		# run segmentation corrected for all widgets
		self.call_widgets_segmentation_corrected()

		# display binary segmentation
		self.display_binary_segmentation(source='undo correction')

		# display instance segmentation
		self.display_instance_segmentation(source='undo correction')

		# display node-edge
		if self.node_edge_mode():
			self.display_node_edge_segmentation(source='undo correction')

		# set active layer
		if active_layer_name is not None:
			self.set_active_layer(active_layer_name)


	

	def initialize_viewer_on_data_load(self):

		'''
		initialized viewer on data load
	
		'''

		# do nothing if default dataset
		if self.current_dataset_name is None:
			return

		# set channel and timepoints
		self.viewer.dims.set_point(0, int(self.configs['binary_segmentation']['segmentation_channel'])-1)
		self.viewer.dims.set_point(1, 0)

		# update dimension slider labels
		self.update_dimension_slider_labels()

		
	def set_viewer_to_timepoint(self, timepoint, suppress_display_instance_segmentation=False):

		'''
		sets viewer.to timepoint

		'''

		# suppress displaying instance segmentation on timepoint change
		if suppress_display_instance_segmentation:
			self.suppress_display_instance_segmentation = True

		# mark timepoint slider as last used so segmentation layers update
		self.focus_axis_slider()

		# change timepoint
		self.viewer.dims.set_point(1, int(timepoint)-1)

		# no longer suppress display instance segmentation
		self.suppress_display_instance_segmentation = False



	def on_window_close_callback(self, event):

		'''
		callback for when window is closed to make sure datasets arent corrupted

		'''

		# iterate through datasets
		for dataset_name, dataset_dict in self.datasets.items():

			# ignore if no seg object
			if dataset_dict['seg'] is None:
				continue

			# track untracked timepoints
			if dataset_dict['seg'].num_timepoints() > 1:
				timepoints = dataset_dict['seg'].get_modified_timepoints('tracking')
				dataset_dict['seg'].track(timepoints=timepoints)

			# computed node-edge for modified timepoints
			timepoints = dataset_dict['seg'].get_modified_timepoints('node edge')
			dataset_dict['seg'].compute_node_edge_segmentation(timepoint_ids=timepoints)

		# allow closing of window
		event.accept()

		# close other windows
		app = QApplication.instance()

		if app is not None:
			for widget in QApplication.topLevelWidgets():
				widget.close()


	def project_dir(self):

		'''
		returns path of project

		'''

		return join(pathlib.Path(__file__).parent.resolve(), '..')



	def is_data_processed(self):

		'''
		true if data processed

		'''

		return self.seg is not None
	

	def focus_axis_slider(self):

		'''
		focus timepoint slider (dimension 1)

		'''

		self.viewer.dims.last_used = 1


	def get_widget(self, widget_name):

		'''
		returns widget

		'''

		return self.widgets_dict[widget_name]


	def collections_updated(self):

		'''
		sets widgets collections updated

		'''

		for widget_name, widget in self.widgets_dict.items():
			widget._collections_updated()

	def _collections_updated(self):

		'''
		collections updated

		'''

		pass

	
	def set_widgets_correction_mode_updated_state(self):

		'''
		sets initial widget state

		'''
		
		for widget_name, widget in self.widgets_dict.items():
			widget.set_correction_mode_updated_state()


	def set_widgets_initial_state(self):

		'''
		sets initial widget state

		'''
		
		for widget_name, widget in self.widgets_dict.items():
			widget.set_initial_state()


	def call_widgets_viewer_timepoint_updated(self):

		'''
		call viewer step updated for widgets

		'''
		
		for widget_name, widget in self.widgets_dict.items():
			widget._viewer_timepoint_updated()


	def call_widgets_segmentation_corrected(self):

		'''
		call widgets segmentation corrected

		'''
		
		for widget_name, widget in self.widgets_dict.items():
			widget._segmentation_corrected()


	def set_widgets_data_loaded_state(self, suppress_display_instance_segmentation=False):

		'''
		sets widgets data loaded state

		'''
		# suppress displaying instance segmentation on timepoint change
		if suppress_display_instance_segmentation:
			self.suppress_display_instance_segmentation = True
		
		for widget_name, widget in self.widgets_dict.items():
			widget.set_data_loaded_state()

		# no longer suppress display instance segmentation
		self.suppress_display_instance_segmentation = False


	def set_widgets_tracking_updated_state(self):

		'''
		sets widgets tracking updated

		'''
		
		for widget_name, widget in self.widgets_dict.items():
			widget.set_tracking_updated_state()


	def set_widgets_node_edge_updated_state(self):

		'''
		sets widgets tracking updated

		'''

		for widget_name, widget in self.widgets_dict.items():
			widget.set_node_edge_updated_state()


	def set_data_loaded_state(self):

		'''
		data loaded state

		'''

		# if only 1 timepoint then always disable tracking
		# otherwise always enable and keep previous checked setting
		if self.num_timepoints() == 1:
			self.tracking_mode_checkbox.setEnabled(False)
			self.tracking_mode_checkbox.setChecked(False)
		else:
			self.tracking_mode_checkbox.setEnabled(True)
			self.tracking_mode_checkbox.setChecked(True)

		# if seg doesn't exist then always turn off node-edge mode
		# if seg does exist then turn off if it doesn't exist
		# otherwise just leave previous setting
		if self.seg is None:
			self.node_edge_mode_checkbox.setChecked(False)
		else:
			# if node-edge doesn't exist then turn off
			# otherwise keep previous setting
			if not self.seg.node_edge_exists():
				self.node_edge_mode_checkbox.setChecked(False)

		# update timepoint overlay
		self.update_timepoint_overlay_text()


	def set_node_edge_updated_state(self):

		'''
		node-edge mode state

		'''

		pass

	def set_tracking_updated_state(self):

		'''
		tracking updated state

		'''

		pass

	def set_initial_state(self):

		'''
		initial state
	
		'''

		pass

	def get_version(self):

		'''
		gets version (keep in sync with version in setup.cfg)

		'''

		return 'v1.0'


	def ui_main_title_label(self):

		'''
		initialize title in GUI

		'''
		version = self.get_version()

		title_label = QLabel(f'Seg Analyzer ({version})')
		title_label.setStyleSheet('font-size: 25px') 
		title_label.setAlignment(Qt.AlignCenter)


		return title_label


	def default_configs_path(self):

		'''
		returns default configs path

		'''

		# get path for widget
		widget_path = pathlib.Path(__file__).parent.resolve()

		default_configs_path = join(
			widget_path,
			'..',
			'core',
			'configs.yml'
		)

		return default_configs_path


	def display_dataset(self, dataset_name):

		'''
		display dataset in viewer

		'''

		# suppress viewer step updated callback
		self.suppress_viewer_timepoint_updated_callback = True

		# remove all layers from viewer
		self.remove_all_layers()

		# display raw data
		self.display_raw_data(dataset_name)

		# display binary segmentation
		if self.datasets[dataset_name]['binary segmentation'] is not None:
			self.display_binary_segmentation(dataset_name, source='display dataset')

		# display instance segmentation
		if self.datasets[dataset_name]['seg'] is not None:
			self.display_instance_segmentation(source='display dataset')

		# display node-edge segmentation
		if self.datasets[dataset_name]['seg'] is not None and self.node_edge_mode():
			self.display_node_edge_segmentation(source='display dataset')

		# no longer suppress viewer step updated callback
		# to allow for viewer to be initialized
		self.suppress_viewer_timepoint_updated_callback = False

		# initialize viewer
		self.initialize_viewer_on_data_load()

		# bug fix for multichannel
		if self.num_timepoints() > 1 and self.num_channels() > 1:
			self.viewer_timepoint_updated_callback(None, force=True)


				
	def display_instance_segmentation(
		self,
		source='unknown'
	):

		'''
		displays instance segmentation

		'''

		# don't display instance segmentation
		if self.suppress_display_instance_segmentation:
			return

		# don't display if seg doesn't exist
		if self.seg is None:
			return

		# whether to display as rgb
		colorize = self.configs['instance_segmentation']['colorize']

		# compute instance segmentation
		instance_segmentation = self.compute_instance_segmentation(
			timepoints=[self.current_t()],
			colorize=colorize,
		)

		# remove first dimension since only
		# return one timepoint
		instance_segmentation = instance_segmentation[0]

		# boolean to check if rgb mode changed
		rgb_mode_changed = self.layer_exists('instance segmentation') and (self.get_layer('instance segmentation').rgb != colorize)


		# if layer doesn't exist or rgb mode has changed, then make a
		# new layer, otherwise just update
		if not self.layer_exists('instance segmentation') or rgb_mode_changed:

			# remove instance segmentation layer
			if self.layer_exists('instance segmentation'):
				self.remove_layer('instance segmentation')

			# create napari image layer
			instance_segmentation_layer = napari.layers.Image(
				instance_segmentation, 
				name='instance segmentation', 
				rgb=colorize, 
				opacity=self.configs['instance_segmentation']['opacity'],
				blending='additive'
			)

			# add layer above binary segmentation
			self.add_layer_to_viewer(
				instance_segmentation_layer, 
				position='above', 
				relative_position_layer_name='binary segmentation'
			)
		
	
			# register callbacks for instance segmentation layer
			self.register_mouse_double_click_callback('instance segmentation')
			self.register_shift_hold_callback('instance segmentation')
			self.register_mouse_click_with_shift_callback('instance segmentation')
			self.register_press_b_callback('instance segmentation')
		else:

			self.get_layer('instance segmentation').opacity = self.configs['instance_segmentation']['opacity']
			self.get_layer('instance segmentation').data = instance_segmentation
			self.get_layer('instance segmentation').refresh()


		# set contrast
		if colorize or not self.tracking_mode():
			self.viewer.layers['instance segmentation'].contrast_limits_range = (0, 255)
			self.viewer.layers['instance segmentation'].contrast_limits = (0, 255)
		else:
			self.viewer.layers['instance segmentation'].contrast_limits_range = (0, self.seg.num_cells())
			self.viewer.layers['instance segmentation'].contrast_limits = (0, self.seg.num_cells())
	

		# update total num for cells
		self.get_widget('Cell Selector').update_total_num()



	def display_binary_segmentation(
		self, 
		dataset_name=None, 
		source='unknown'
	):

		'''
		display binary segmentation in viewer

		'''

		# by default use current dataset
		if dataset_name is None:
			dataset_name = self.current_dataset_name

		# if seg exists then get from seg object otherwise from stored dict
		binary_segmentation = self.seg.binary_segmentation if self.is_data_processed() else self.datasets[dataset_name]['binary segmentation']
		configs = self.datasets[dataset_name]['configs']

		if binary_segmentation is None:
			return

		opacity = .7
		if self.layer_exists('binary segmentation'):
			opacity = self.get_layer('binary segmentation').opacity
			self.remove_layer('binary segmentation')

		# create labels layer for binary segmentation
		labels_layer = napari.layers.Labels(
			binary_segmentation.astype(np.uint8), 
			colormap={1:configs['binary_segmentation']['color']},
			name='binary segmentation',
			opacity=opacity
		)

		# add layer to viewer above raw
		self.add_layer_to_viewer(
			layer=labels_layer,
			position='above',
			relative_position_layer_name='raw'	
		)

		# register callbacks
		layer_callbacks.register_keypress_toggle_paintbrush_callback(self, layer=labels_layer, key='B')
		layer_callbacks.register_keypress_pan_zoom_mode_callback(self, layer=labels_layer, key='N')
		layer_callbacks.register_keypress_disable_layers_callback(self, layer=labels_layer)
		labels_layer.events.labels_update.connect(self.get_widget('Binary Segmentation').binary_segmentation_painted_callback)
		labels_layer.events.visible.connect(self.binary_segmentation_visible_callback)
		labels_layer.events.brush_size.connect(self.binary_seg_brush_size_changed)
		labels_layer.events.mode.connect(self.binary_seg_layer_mode_changed)
		self.register_keypress_update_binary_segmentation_callback('binary segmentation', key='Enter')
		self.register_mouse_double_click_callback('binary segmentation')
		self.register_shift_hold_callback('binary segmentation')
		self.register_mouse_click_with_shift_callback('binary segmentation')

		# don't register command z callback for binary segmentation
		self.register_undo_callback(key='Shift-Z', layer=labels_layer)

		# enable/disable
		self.set_labels_layer_enabled('binary segmentation', self.correction_mode())

		labels_layer.events.selected_label.connect(self.binary_segmentation_layer_label_changed)


	def binary_segmentation_layer_label_changed(self):

		'''
		label changed

		'''

		# default label value is 1
		LABEL = 1

		# get binary segmentation layer
		binary_segmentation_layer = self.get_layer('binary segmentation')

		if binary_segmentation_layer .selected_label != LABEL:
			binary_segmentation_layer.selected_label = LABEL
		
	def display_raw_data(self, dataset_name=None):

		'''
		load raw data

		'''

		# remove layer if already exists
		if self.layer_exists('raw'):
			self.remove_layer('raw')

		# if not dataset name provided
		# then use the current dataset
		if dataset_name is None:
			dataset_name = self.current_dataset_name

		# get raw data 
		raw_data = self.datasets[dataset_name]['raw']

		if raw_data is None:
			return
		
		# create image layer
		image_layer = napari.layers.Image(
			raw_data,
			name='raw'
		)

		# set opacity
		image_layer.opacity = self.configs['visualization']['raw_opacity']

		# set contrast limits
		image_layer.contrast_limits = (self.configs['visualization']['raw_contrast_limits_min'], self.configs['visualization']['raw_contrast_limits_max'])
		image_layer.contrast_limits_range = (
			min(self.configs['visualization']['raw_contrast_limits_min'], np.min(raw_data)), 
			max(self.configs['visualization']['raw_contrast_limits_max'], np.max(raw_data))
		)

		# add layer to viewer
		self.add_layer_to_viewer(
			layer=image_layer,
			position='bottom'
		)

		# contrast limits changed callback
		image_layer.events.contrast_limits.connect(self.raw_contrast_changed)
		image_layer.events.opacity.connect(self.raw_opacity_changed)

		# register mouse callbacks for raw layer
		self.register_mouse_double_click_callback('raw')
		self.register_shift_hold_callback('raw')
		self.register_mouse_click_with_shift_callback('raw')
		self.register_press_b_callback('raw')

		return True

	def raw_contrast_changed(self):

		'''
		raw contrast changed

		'''

		# change configs
		self.configs['visualization']['raw_contrast_limits_min'] = float(self.get_layer('raw').contrast_limits[0])
		self.configs['visualization']['raw_contrast_limits_max'] = float(self.get_layer('raw').contrast_limits[1])


		# save configs
		self.save_configs()

		# update currently displayed config
		self.get_widget('Configurations').update_currently_displayed_config()

	def raw_opacity_changed(self):

		'''
		raw opacity changed

		'''


		# change configs
		self.configs['visualization']['raw_opacity'] = float(self.get_layer('raw').opacity)

		# save configs
		self.save_configs()

		# update currently displayed config
		self.get_widget('Configurations').update_currently_displayed_config()

	def load_default_configs(self):

		'''
		load default configs dictionary

		'''

		# get default configs path
		default_configs_path = self.default_configs_path()

		# load yaml file
		with open(default_configs_path, 'r') as config_file:
			default_configs = yaml.safe_load(config_file)


		return default_configs
	

	def _segmentation_corrected(self):

		'''
		segmentation corrected

		'''

		pass


	def load_config_descriptions(self):

		'''
		load config descriptions

		'''

		# get path for widget
		widget_path = pathlib.Path(__file__).parent.resolve()

		# get path of config descriptions
		config_descriptions_path = join(
			widget_path, 
			'..',
			'core', 
			'configs_descriptions.yml'
		)

		# load yaml file
		with open(config_descriptions_path, 'r') as config_file:
			config_descriptions = yaml.safe_load(config_file)

		return config_descriptions


	def correction_mode_cbox_state_changed(self):

		'''
		correction mode checkbox state changed

		'''

		# set widgets tracking updated state
		self.set_widgets_correction_mode_updated_state()

		# set focus
		self.set_focus_to_viewer()


	def tracking_mode_checkbox_state_changed(self):

		'''
		tracking mode checkbox state changed

		'''

		# if seg object is none then nothing to do
		if self.seg is None:
			return

		
		# if tracking mode is turned on then either track from scratch
		# if tracking doesn't exist or just update the current tracking
		# from modified tracking timepoints
		if self.tracking_mode():

			# if tracking already exists then just retrack modified timepoints otherwise track all
			timepoints = self.seg.get_modified_timepoints('tracking') if self.seg.tracking_exists() else None

			# track
			self.track(
				timepoints=timepoints,
				recompute_tracking_vectors=not self.seg.tracking_exists(),
				track_nodes_and_edges=self.seg.node_edge_exists(),
				progress_bar=True
			)

			# node-edge segmentation may have been computed while tracking mode was off, in which 
			# case nodes and edges arent tracked even if no timepoints were modified
			if self.seg.tracking_exists() and self.seg.untracked_nodes_or_edges_exist():
				self.seg.track_nodes(progress_bar=True)
				self.seg.track_edges(progress_bar=True)

		else:
			pass


		# set widgets tracking updated state
		self.set_widgets_tracking_updated_state()


	def node_edge_mode_checkbox_state_changed(self):

		'''
		node-edge checkbox state changed

		'''

		# change activation of node and edge selectors
		if self.node_edge_mode():
			self.edge_selector.setEnabled(True)
			self.node_selector.setEnabled(True)
		else:
			self.edge_selector.setEnabled(False)
			self.node_selector.setEnabled(False)



		# make sure seg exists
		if self.seg is None:
			return


		# check if node-edge mode turned on
		if self.node_edge_mode():

			# if node-edge already exists then just compute node-edge for 
			# modified timepoints otherwise compute for all
			timepoints = self.seg.get_modified_timepoints('node edge') if self.seg.node_edge_exists() else None

			# compute node-edge segmentation
			self.seg.compute_node_edge_segmentation(
				timepoint_ids=timepoints,
				progress_bar=True
			)

			# track nodes and edges if in tracking and node-edge segmentation
			# was computed for some timepoints
			if self.tracking_mode() and (timepoints is None or len(timepoints) > 0):
				self.seg.track_nodes(progress_bar=True)
				self.seg.track_edges(progress_bar=True)

			# update collections
			self.seg.update_collections()

		
			# display node-edge segmentation
			self.display_node_edge_segmentation(source='node-edge mode activated')


		else:

			# remove node-edge layer 
			if self.layer_exists('node-edge segmentation'):
				self.remove_layer('node-edge segmentation')



			
		# call node-edge mode updated for each widget
		self.set_widgets_node_edge_updated_state()


		# set active layer
		if self.node_edge_mode():
			self.set_active_layer('node-edge segmentation')
		else:	
			self.set_active_layer('instance segmentation')

		# set focus to viewer
		self.set_focus_to_viewer()


	def grid_mode_canvas_coordinates_to_layer_name(self, x, y):

		'''
		converts canvas coordinates to layer name coordinates are on

		'''

		# return None if not in grid mode
		if not self.viewer.grid.enabled:
			return None

		# get view box
		viewbox_width, viewbox_height = self.viewer.window._qt_viewer.canvas._current_viewbox_size

		# get col and row position in grid mode
		row_pos = int(y / (viewbox_height + self.viewer.grid.spacing))
		col_pos = int(x / (viewbox_width + self.viewer.grid.spacing))

		# get layer index
		layer_index = self.viewer.grid.contents_at((row_pos, col_pos), nlayers=len(self.viewer.layers))
		if len(layer_index) == 0:
			return None

		layer_index = layer_index[0]

		# index to get layer name 
		layer_name = self.viewer.layers[layer_index].name

		return layer_name


	def mouse_moved(self, viewer, event):

		'''
		callback when mouse is moved

		'''

		if self.seg is not None:
			self.update_cell_id_display()


	def mouse_over_canvas(self, event):

		'''
		call back when mouse moves in or out of viewer

		'''

		# event.value is a boolean of whether cursor is within viewer
		if not event.value:
			self.tooltip.hide()
			self.get_widget('Binary Segmentation').tooltip.hide()


	def save_configs(self):

		'''
		save configs

		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		self.get_widget('Data Loader').save_configs(
			working_directory=self.configs['data_specs']['working_directory'],
			configs_dict=self.configs
		)


	def any_selector_local(self):

		'''
		returns true is any structure selector is local

		'''

		if self.get_widget('Cell Selector').id_type_bgroup.checkedButton().text() == 'local':
			return True

		if self.get_widget('Edge Selector').id_type_bgroup.checkedButton().text() == 'local':
			return True

		if self.get_widget('Node Selector').id_type_bgroup.checkedButton().text() == 'local':
			return True

		return False

	def update_dimension_slider_labels(self):

		'''
		update dimension slider labels

		'''

		self.viewer.dims.axis_labels = ('c', 't', 'y', 'x')


	def update_dimension_sliders(self):

		'''
		update dimension sliders

		'''

		# timepoint slider
		if self.num_timepoints() > 1:
			slider_widget = self.viewer.window.qt_viewer.dims.slider_widgets[1]
			max_text = str(self.num_timepoints())
			fm = slider_widget.totslice_label.fontMetrics()
			width = fm.horizontalAdvance(max_text) + 8
			slider_widget.totslice_label.setMinimumWidth(width)
			slider_widget.curslice_label.setMinimumWidth(width)
			slider_widget.curslice_label.setText(str(self.current_timepoint_id()))
			slider_widget.totslice_label.setText(str(self.num_timepoints()))

		if self.num_channels() > 1:
			slider_widget = self.viewer.window.qt_viewer.dims.slider_widgets[0]
			max_text = str(self.num_timepoints())
			fm = slider_widget.totslice_label.fontMetrics()
			width = fm.horizontalAdvance(max_text) + 8
			slider_widget.totslice_label.setMinimumWidth(width)
			slider_widget.curslice_label.setMinimumWidth(width)
			slider_widget.curslice_label.setText(str(self.current_channel_index() + 1))
			slider_widget.totslice_label.setText(str(self.num_channels()))

	def viewer_timepoint_updated_callback(self, event, force=False, source='unknown'):

		'''
		callback for whenever timepoint updated in viewer

		'''

		# make sure there is a current dataset loaded in viewer
		if self.current_dataset_name is None:
			return

		# update dimension sliders
		self.update_dimension_sliders()

		# make sure it was timepoint dimension that was updated
		if not force and event.source.last_used != 1:
			return

		# if suppressing then don't do anything
		if not force and self.suppress_viewer_timepoint_updated_callback:
			return

		# get previous active layer
		previous_active_layer = self.active_layer_name()

		# update timepoint overlay text
		self.update_timepoint_overlay_text()


		# call viewer step updated for all widgets
		self.call_widgets_viewer_timepoint_updated()

		# update instance segmentation
		if self.seg is not None:
			self.display_instance_segmentation(source='viewer timepoint updated')

		# update node-edge layer
		if self.node_edge_mode():
			if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:
				self.display_node_edge_segmentation(source='viewer timepoint updated')

		# update cell display
		self.update_cell_id_display()

		# if in correction mode then set active layer to whichever was previous
		self.set_active_layer(previous_active_layer)




	def update_timepoint_overlay_text(self, visible=True):

		'''
		updates timepoint overlay text

		'''

		if self.configs is None or not self.configs['visualization']['display_timepoint_overlay']:
			self.viewer.text_overlay.visible = False
			return

		def custom_round(x, decimals=2):
			if x == int(x):
				return str(int(x))
			else:
				return f"{x:.{decimals}f}"

		if visible:
			self.viewer.text_overlay.visible = True

			units = self.configs['visualization']['timepoint_overlay_units']
			t_res_seconds = self.configs['data_specs']['t_res']
			timepoint_id = self.current_timepoint_id()

			if units == 'timepoints':
				timepoint_text= f'Timepoint: {timepoint_id}'
			elif units == 'seconds':
				timepoint_text = f'{custom_round((timepoint_id - 1) * t_res_seconds)} seconds'
			elif units == 'minutes':
				timepoint_text = f'{custom_round((timepoint_id - 1) * t_res_seconds/60)} minutes'
			elif units == 'hours':
				timepoint_text = f'{custom_round((timepoint_id - 1) * t_res_seconds/60/60)} hours'
			elif units == 'days':
				timepoint_text = f'{custom_round((timepoint_id - 1) * t_res_seconds/60/60/24)} days'

			# set timepoint text
			self.viewer.text_overlay.text  = timepoint_text
		else:
			self.viewer.text_overlay.visible = False


	def register_keypress_update_binary_segmentation_callback(self, layer_name, key):

		'''
		register keypress callback to update binary segmentation 

		'''

		@self.get_layer(layer_name).bind_key(key, overwrite=True)
		def keypress_callback(viewer):

			'''
			keypress

			'''

			# don't trigger if the user is typing in a text field
			# (e.g. pressing enter in the cell/node/edge selector)
			if isinstance(QApplication.focusWidget(), QLineEdit):
				return

			# don't allow if not in correction mode
			if not self.correction_mode():
				return

			# if data not processed then don't allow
			if not self.is_data_processed():
				return


			# make sure not zero timepoints
			if len(self.seg.get_modified_timepoints('binary segmentation')) == 0:
				msg_txt = 'No timepoints have had their binary segmentation modified.'
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(msg_txt)
				msg.exec()
				return


			# if in node-edge mode warn the user 
			# that the node-edge might change
			if self.node_edge_mode():

				# also warn if there are any edge or node collections
				# because edge and node ids change when recomputed
				collections_warning = ''
				if any(name != f'all {structure}s' for structure in ['edge', 'node'] for name in self.seg.collections[structure]):
					collections_warning = 'Warning: Edge and node collections may no longer contain the correct edges and nodes for these timepoints and should be recreated.\n\n'

				msg_box = QMessageBox()
				msg_box.setIcon(QMessageBox.Question)
				msg_box.setWindowTitle("Update Binary Segmentation")
				msg_box.setText(f'Are you sure you want to update the binary segmentation? Updating the binary segmentation will recompute the node-edge segmentation for the entire frame and potentially undo any node-edge segmentation corrections that were made.\n\nTimepoints: {sorted(self.seg.get_modified_timepoints("binary segmentation"))}\n\n{collections_warning}Selecting No will revert the binary segmentation to its previous state.')

				# Add Yes and No buttons
				msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)

				# Set default button to No
				msg_box.setDefaultButton(QMessageBox.No)

				# Execute and get response
				response = msg_box.exec_()

				# return if responded no
				if response == QMessageBox.No:
					self.display_binary_segmentation()
					self.seg.reset_modified_timepoints('binary segmentation')
					return



			# update instance segmentation from binary
			self.update_instance_segmentation_from_binary_segmentation(
				timepoint_ids=self.seg.get_modified_timepoints('binary segmentation')
			)


	def update_instance_segmentation_from_binary_segmentation(
		self,
		timepoint_ids
	):

		'''
		update instance segmentation from binary segmentation

		'''

		# timepoint ids
		if timepoint_ids == 'all':
			timepoint_ids = self.timepoint_ids()

		# if no timepoints have been updated don't do anything
		if len(timepoint_ids) == 0:
			return
		
		# update binary segmentation
		forced_tracks_removed = self.seg.update_from_binary_segmentation(
			timepoints=timepoint_ids,
			binary_segmentation=self.get_layer('binary segmentation').data,
			progress_bar=True,
			track=self.tracking_mode(),
			update_node_edge=self.node_edge_mode(),
			global_id_mode=self.get_widget('Collections').global_selection_checkbox.isChecked()
		)

		# run segmentation corrected for all widgets
		self.call_widgets_segmentation_corrected()

		# redisplay segmentation
		self.display_binary_segmentation(source='update binary segmentation')
		self.display_instance_segmentation(source='update binary segmentation')

		if self.node_edge_mode():
			self.display_node_edge_segmentation(source='update binary segmentation')

		# run tracking updates
		if self.tracking_mode():
			self.set_widgets_tracking_updated_state()


		# set active layer as node-edge
		self.set_active_layer('binary segmentation')

		# warnings
		if len(forced_tracks_removed) > 0:

			msg_txt = ''
			for forced_track in forced_tracks_removed:
				msg_txt += f'Type: {forced_track[-1]}   Timepoint: {forced_track[0]}\n'

			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Warning: Some forced tracks were removed due to the segmentation updates.\n\n{msg_txt}')

			msg.exec()



		# notify user
		msg = QMessageBox()
		msg.setText(f'Updated instance segmentation from binary segmentation for timepoints: {",".join([str(x) for x in timepoint_ids])}')
		msg.exec()



	def track(	
		self, 
		timepoints=None,
		recompute_tracking_vectors=False,
		progress_bar=True,
		track_nodes_and_edges=None
	):

		'''
		track

		'''

		# compute tracking
		# track nodes and edges always if in node-edge mode
		self.seg.track(
			timepoints=timepoints,
			recompute_tracking_vectors=recompute_tracking_vectors,
			progress_bar=progress_bar,
			track_nodes_and_edges=self.node_edge_mode() if track_nodes_and_edges is None else track_nodes_and_edges
		)

		# update view
		self.set_widgets_tracking_updated_state()


	
	def update_tracking_vector_field(
		self, 
		mask,
		timepoint_ids, 
		v_x=None, 
		v_y=None
	):

		'''
		updates tracking vector field

		'''

		self.suppress_viewer_timepoint_updated_callback = True

		print('update tracking vector field')

		# recompute vector field
		self.seg.compute_tracking_vectors(
			mask=mask,
			timepoint_ids=timepoint_ids,
			v_x=v_x,
			v_y=v_y
		)


		# retrack using direction vectors
		self.track(
			timepoints=timepoint_ids,
			progress_bar=True
		)

		self.suppress_viewer_timepoint_updated_callback = False
	

	def cur_timepoint_track_data(self):

		# get timepoint id
		current_timepoint_id = self.current_timepoint_id()
		current_timepoint_idx = current_timepoint_id - 1

		# get global cell ids in current timepoint
		cell_ids_in_timepoint = self.seg.get_timepoint(current_timepoint_id).global_cell_ids()

		# only display track data from current timepoint
		# and if cell is in timepoint
		cell_ids_displayed = self.cell_ids_displayed()

		if cell_ids_displayed == 'all':
			cur_timepoint_track_data = [x for x in self.seg.track_data if x[1] >= current_timepoint_idx and x[0] in cell_ids_in_timepoint]
		else:
			cur_timepoint_track_data = [x for x in self.seg.track_data 
				if x[1] >= current_timepoint_idx and x[0] in cell_ids_displayed and self.seg.cell_in_timepoint(current_timepoint_id, x[0])]

		return cur_timepoint_track_data


	def structure_selectors_to_global(self):

		'''
		sets all structure selectors to have global id type

		'''

		# uncheck local
		self.get_widget('Cell Selector').id_type_local_btn.setChecked(False)
		self.get_widget('Edge Selector').id_type_local_btn.setChecked(False)
		self.get_widget('Node Selector').id_type_local_btn.setChecked(False)


		# check global
		self.get_widget('Cell Selector').id_type_global_btn.setChecked(True)
		self.get_widget('Edge Selector').id_type_global_btn.setChecked(True)
		self.get_widget('Node Selector').id_type_global_btn.setChecked(True)



	def enable_structure_selectors_global_id_type(self):

		'''
	 	enable global id type for structure selectors

		'''


		self.get_widget('Cell Selector').id_type_global_btn.setEnabled(True) 
		self.get_widget('Edge Selector').id_type_global_btn.setEnabled(True) 	
		self.get_widget('Node Selector').id_type_global_btn.setEnabled(True) 


	def disable_structure_selectors_local_id_type(self):

		'''
	 	enable global id type for structure selectors

		'''


		self.get_widget('Cell Selector').id_type_local_btn.setEnabled(False) 
		self.get_widget('Edge Selector').id_type_local_btn.setEnabled(False) 	
		self.get_widget('Node Selector').id_type_local_btn.setEnabled(False) 


	def enable_all_structure_selectors(self):

		'''
		enables all structure selectors

		''' 

		self.get_widget('Cell Selector').id_type_global_btn.setEnabled(True) 
		self.get_widget('Edge Selector').id_type_global_btn.setEnabled(True) 	
		self.get_widget('Node Selector').id_type_global_btn.setEnabled(True) 


		self.get_widget('Cell Selector').id_type_local_btn.setEnabled(True) 
		self.get_widget('Edge Selector').id_type_local_btn.setEnabled(True) 	
		self.get_widget('Node Selector').id_type_local_btn.setEnabled(True) 


	def disable_all_structure_selectors(self):

		'''
		disable all structure selectors

		''' 

		self.get_widget('Cell Selector').disable()
		self.get_widget('Edge Selector').disable()
		self.get_widget('Node Selector').disable()


	def enable_all_structure_selectors(self):

		'''
		enable all structure selectors

		''' 

		self.get_widget('Cell Selector').enable()
		self.get_widget('Edge Selector').enable()
		self.get_widget('Node Selector').enable()


	def update_structure_selectors(self):

		'''
		updates selectors

		'''
		self.get_widget('Cell Selector').update_id_selector()
		self.get_widget('Edge Selector').update_id_selector()
		self.get_widget('Node Selector').update_id_selector()


	def reset_structure_selectors(self):

		'''
		reset structure selectors

		'''

		self.cell_selector.reset()
		self.edge_selector.reset()
		self.node_selector.reset()


	def reset_node_edge_structure_selectors(self):

		'''
		reset node and edge selectors
		'''

		self.edge_selector.reset()
		self.node_selector.reset()


	def set_correction_mode_updated_state(self):

		'''
		sets correction mode updated state

		'''

		# always disable node-edge
		self.set_shapes_layer_enabled('node-edge segmentation', False)


		# enable binary segmentation if before processing seg or correction mode
		self.set_labels_layer_enabled('binary segmentation', self.correction_mode())


		# set binary segmentation layer to pan zoom mode
		# to avoid painting layer when not in correction mode
		if not self.correction_mode() and self.layer_exists('binary segmentation'):
			self.get_layer('binary segmentation').mode = 'pan_zoom'


		# set active layer to node-edge if in node-edge mode
		# otherwise set to binary segmentation
		if self.seg is not None and self.correction_mode():
			if self.node_edge_mode():
				self.set_active_layer('node-edge segmentation')
			else:
				self.set_active_layer('binary segmentation')


	def set_shapes_layer_enabled(self, layer_name, enable):

		'''
		set enabled for shapes layer

		'''

		# make sure layer exists
		if not self.layer_exists(layer_name):
			return

		# get layer
		layer = self.get_layer(layer_name)

		if layer in self.viewer.window.qt_viewer.controls.widgets:
			self.viewer.window.qt_viewer.controls.widgets[layer].direct_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].move_back_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].move_front_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].rectangle_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].polygon_lasso_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].polygon_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].select_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].delete_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].ellipse_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].line_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].path_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].vertex_remove_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].vertex_insert_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].polygon_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].polyline_button.setEnabled(enable)
			self.viewer.window.qt_viewer.controls.widgets[layer].transform_button.setEnabled(enable)

		# set to pan zoom
		layer.mode = 'pan_zoom'


	def set_labels_layer_enabled(self, layer_name, enable):

		'''
		set enabled for labels layer		

		'''

		# make sure layer exists
		if not self.layer_exists(layer_name):
			return


		# get layer
		layer = self.get_layer(layer_name)

		# enable/disable tools
		self.viewer.window.qt_viewer.controls.widgets[layer].erase_button.setEnabled(enable)
		self.viewer.window.qt_viewer.controls.widgets[layer].paint_button.setEnabled(enable)

		# always deactivate some tools
		self.viewer.window.qt_viewer.controls.widgets[layer].transform_button.setEnabled(False)
		self.viewer.window.qt_viewer.controls.widgets[layer].polygon_button.setEnabled(False)
		self.viewer.window.qt_viewer.controls.widgets[layer].pick_button.setEnabled(False)
		self.viewer.window.qt_viewer.controls.widgets[layer].fill_button.setEnabled(False)


	def register_mouse_click_with_shift_callback(self, layer_name):

		'''
		register shift click callback

		'''

		@self.get_layer(layer_name).mouse_drag_callbacks.append
		def mouse_click(layer, event):

			'''
			mouse click function if shift is pressed to select multiple cells

			'''

			if self.seg is None:
				return

			# if instance segmentation not visible
			if not self.get_layer('instance segmentation').visible:
				return
			
			# make sure shift is pressed
			if 'Shift' not in event.modifiers:
				return

			if not self.is_data_processed():
				return

			yield

			# check whether cell selector is showing global or local
			cell_id_type = self.get_widget('Cell Selector').id_type_bgroup.checkedButton().text()

		
			prev_local_id = None		
			while event.type == 'mouse_move':
	
				# get cell of cursor on mouse drag
				timepoint_id, local_cell_id, global_cell_id = self.parse_event_position(event.position)

				# if moved mouse over a new cell
				# then either add or remove

				if prev_local_id != local_cell_id and local_cell_id is not None:

					prev_local_id = local_cell_id
					
			
					# update structure selector
					self.get_widget('Cell Selector').update_selector_with_id(global_cell_id if cell_id_type == 'global' else local_cell_id)
		
					# update instance segmentation
					self.display_instance_segmentation(
						source='multiple cell select with shift'
					)
				
			
					# update node-edge if layer exists
					if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:
						self.update_node_edge_selectors()
						self.display_node_edge_segmentation(source='multiple cell select')
					
				yield


	


	def hide_all_layers_except(self, layer_names):

		'''
		hide all layers except ones given

		'''

		# iterate through layers
		for layer in self.viewer.layers:

			# set layer visible to false if not specified
			if layer.name not in layer_names:
				layer.visible = False
				

	def register_press_b_callback(self, layer_name):

		'''
		registers press b collapse callback

		'''

		@self.get_layer(layer_name).bind_key('B', overwrite=True)
		def b_press_callback(viewer):

			''' 
			b pressed

			'''

			if not self.is_data_processed():
				return

			if not self.correction_mode():
				return

			self.set_active_layer('binary segmentation')
			self.get_layer('binary segmentation').visible = True
			self.get_layer('binary segmentation').mode = 'paint'
			self.get_layer('binary segmentation').brush_size = self.binary_seg_paint_brush_size 


	def remove_callback(self, layer_name, callback_name, callback_type):

		'''
		removes callback from layer with name

		'''

		# get layer
		layer = self.get_layer(layer_name)

		# get proper callbacks list
		if callback_type == 'mouse drag':
			callbacks = layer.mouse_drag_callbacks
			layer.mouse_drag_callbacks = [callback for callback in callbacks if callback_name not in callback.__qualname__]
		elif callback_type == 'mouse move':
			callbacks = layer.mouse_move_callbacks
			layer.mouse_move_callbacks = [callback for callback in callbacks if callback_name not in callback.__qualname__]


	def register_shift_hold_callback(self, layer_name):

		'''
		registers callback on processed layer for holding cmd on Mac (not shift)
		which allows for multiple cell selection

		'''

		@self.get_layer(layer_name).bind_key('Shift', overwrite=True)
		def shift_hold(viewer):
	
			# shift pressed
			
			yield

			# shift released
			self.set_active_layer(layer_name)


	def update_node_edge_selectors(self):

		'''
		update node-edge selectors based on which cells are selected
		
		'''

		# don't update if node-edge doesn't exist
		if not self.layer_exists('node-edge segmentation'):
			return 

		# get current timepoint
		timepoint = self.current_timepoint()

		# get cells selected
		cell_ids_selected, cell_ids_type = self.get_widget('Cell Selector').ids_selected()
		_, edge_ids_type = self.get_widget('Edge Selector').ids_selected()
		_, node_ids_type = self.get_widget('Node Selector').ids_selected()
	

		# if all cells are selected then select all nodes and edges
		if cell_ids_selected == 'all':
			self.get_widget('Edge Selector').set_selector_all()
			self.get_widget('Node Selector').set_selector_all()
			return

		if cell_ids_type == 'global':

			# if cell ids are global then 
			# iterate through all global cell ids

			# get global or local nodes and edges from global cell id
			edge_ids, node_ids = set(), set()
			for global_cell_id in cell_ids_selected:

				# edges
				if edge_ids_type == 'global':
					edge_ids.update(self.seg.cell_edge_ids(global_cell_id))
				else:
					edge_ids.update(self.seg.get_cell_local_edge_ids_in_timepoint(timepoint.id, global_cell_id))	

				# nodes
				if node_ids_type == 'global':
					node_ids.update(self.seg.cell_node_ids(global_cell_id))
				else:
					node_ids.update(self.seg.get_cell_local_node_ids_in_timepoint(timepoint.id, global_cell_id))

		elif cell_ids_type == 'local':

			# if cell ids type is local then get all
			# the local node and edge ids for that cell
		
			# iterate through cells and get nodes and edges
			edge_ids, node_ids = set(), set()
			for local_cell_id in cell_ids_selected:
				
				# get local cell in timepoint
				cell = timepoint.get_cell(local_cell_id)

				# update edge and node ids
				edge_ids.update(cell.edge_ids())
				node_ids.update(cell.node_ids())

			# if edge/node ids type are global then convert
			if edge_ids_type == 'global':
				edge_ids = set(self.seg.local_edge_ids_to_global_edge_ids(timepoint.id, edge_ids))
			if node_ids_type == 'global':
				node_ids = set(self.seg.local_node_ids_to_global_node_ids(timepoint.id, node_ids))

		# update selectors for nodes and edges
		self.get_widget('Edge Selector').update_selector_with_ids(edge_ids)
		self.get_widget('Node Selector').update_selector_with_ids(node_ids)


	def selector_id_type_clicked(self, structure):

		'''
		structure selector id type changed
		'''

		# get ids and id type
		ids_selected, id_type = self.get_widget(f'{structure.capitalize()} Selector').ids_selected()

		# all
		if ids_selected == 'all':
			return

		# local ids, convert to global
		elif id_type == 'global':
			new_ids = set(self.seg.local_structure_ids_to_global_structure_ids(self.current_timepoint_id(), structure, ids_selected))
		# global ids, convert to local
		elif id_type == 'local':
			new_ids = set(self.seg.global_structure_ids_to_local_structure_ids(self.current_timepoint_id(), structure, ids_selected))
		else:
			new_ids = set()

		# update selector with new ids
		self.get_widget(f'{structure.capitalize()} Selector').update_selector_with_ids(new_ids)


	def reference_axes_common_to_datasets(self, dataset_names, with_perp=False):

		'''
		gets reference axis names common to datasets

		'''

		# do nothing if no datasets are selected
		if dataset_names is None:
			return []

		if len(dataset_names) == 0:
			return []

		# iterate through datasets and keep only reference axes
		# that are common to all the datasets
		common_reference_axis_names = []
		for i, dataset_name in enumerate(dataset_names):

			# get reference axis names for dataset
			dataset_reference_axis_names = []
			for name, annotation_dict in self.datasets[dataset_name]['annotations'].items():
				if annotation_dict['shape type'] == 'line':
					dataset_reference_axis_names.append(name)

			# include all for first to allow logic to work
			if i == 0:
				common_reference_axis_names = dataset_reference_axis_names
			else:
				# keep only common names
				common_reference_axis_names = list(set(common_reference_axis_names) & set(dataset_reference_axis_names))

		# sorted
		common_reference_axis_names = sorted(common_reference_axis_names)

		if with_perp:
			common_reference_axis_names += [f'{ref_name} (\u22A5)' for ref_name in common_reference_axis_names]

		return common_reference_axis_names


	def reference_points_common_to_datasets(self, dataset_names):

		'''
		gets reference point names common to datasets

		'''

		# do nothing if no datasets are selected
		if dataset_names is None:
			return []

		if len(dataset_names) == 0:
			return []

		# iterate through datasets and keep only reference points
		# that are common to all the datasets
		common_reference_point_names = []
		for i, dataset_name in enumerate(dataset_names):

			# get reference point names for dataset
			dataset_reference_point_names = []
			for name, annotation_dict in self.datasets[dataset_name]['annotations'].items():
				if annotation_dict['shape type'] == 'ellipse':
					dataset_reference_point_names.append(name)

			# include all for first to allow logic to work
			if i == 0:
				common_reference_point_names = dataset_reference_point_names
			else:
				# keep only common names
				common_reference_point_names = list(set(common_reference_point_names) & set(dataset_reference_point_names))

		# sorted
		common_reference_point_names = sorted(common_reference_point_names)

		return common_reference_point_names



	def get_raw_data_segmentation_channel(self):

		'''
		gets raw data used for segmentation
	
		'''

		return self.get_layer('raw').data[int(self.configs['binary_segmentation']['segmentation_channel']) - 1]

		
	def register_mouse_double_click_callback(self, layer_name):

		'''
		callback that is called whenever mouse is double clicked on layer
	
		'''

		@self.get_layer(layer_name).mouse_double_click_callbacks.append
		def on_second_click_of_double_click(layer, event):

			if not self.is_data_processed():
				return

			if not self.get_layer('instance segmentation').visible:
				return
			
			if event.button == 1:

				# get cursor position and timepoint
				_, timepoint_idx, cursor_y, cursor_x = event.position
				timepoint_id, cursor_x, cursor_y = int(timepoint_idx) + 1, int(np.round(cursor_x)), int(np.round(cursor_y))
				
				# get timepoint
				timepoint = self.seg.get_timepoint(timepoint_id)

				# make sure cursor is in valid location
				if not timepoint.is_coord_valid(cursor_x, cursor_y):
					return

				# get local cell id based on cursor location
				local_cell_id = timepoint.labeled_image[cursor_y, cursor_x]
		
				# zero is not a cell
				if local_cell_id == 0:
					return

				# check whether cell selector is showing global or local
				cell_id_type = self.get_widget('Cell Selector').id_type_bgroup.checkedButton().text()

				# if global is selected get the global cell id
				if cell_id_type == 'global':
					global_cell_id = timepoint.get_cell(local_cell_id).global_id

					# sometimes global cell ids is none because of no dynamic tracking
					# so in this case just return
					if global_cell_id is None:
						return

				# check box with id based on cell id type
				if cell_id_type == 'global' :
					self.get_widget('Cell Selector').update_selector_with_id(global_cell_id)
				elif cell_id_type == 'local':
					self.get_widget('Cell Selector').update_selector_with_id(local_cell_id)

				# update instance segmentation
				self.display_instance_segmentation(
					source='double click on cell'
				)


				# update node-edge if layer exists
				if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:
					self.update_node_edge_selectors()
					self.display_node_edge_segmentation(source='double click cell')


			elif event.button == 2:
	
				# double click with right should revert back to showing all cells

				self.right_double_click = True
			
				# uncheck all checkboxes
				self.get_widget('Cell Selector').clear_structure_selector()

				if self.layer_exists('node-edge segmentation'):
					self.get_widget('Edge Selector').clear_structure_selector()
					self.get_widget('Node Selector').clear_structure_selector()
			
				# check all cell boxes
				self.get_widget('Cell Selector').set_selector_all()

				# only check node and edge boxes if node-edge is visible
				if self.layer_exists('node-edge segmentation'):
					self.get_widget('Node Selector').set_selector_all()
					self.get_widget('Edge Selector').set_selector_all()
				
				self.right_double_click = False

				# update instance segmentation
				self.display_instance_segmentation(
					source='right double click reset'
				)


				# reset node-edge
				if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:
					self.display_node_edge_segmentation(source='right double click')

			self.set_active_layer('instance segmentation')


	def cursor_position_valid(self, x, y):

		'''
		checks if cursor position is valid

		'''
		_, image_height, image_width = self.image_shape()

		return (0 <= x < image_width) and (0 <= y < image_height)

	
	def cursor_position(self):

		'''
		returns cursor position

		'''

		_, timepoint_idx, y, x = self.viewer.cursor.position

		return int(timepoint_idx) + 1, x, y


	def current_timepoint_id(self):

		'''
		gets id of current timepoint viewer

		'''

		return int(self.viewer.dims.point[1]) + 1


	def current_t(self):

		'''
		current t

		'''

		return self.current_timepoint_id()


	def get_layer(self, layer_name):

		'''
		gets layer by name
		
		'''

		if not self.layer_exists(layer_name):
			return

		return self.viewer.layers[layer_name]

	def remove_all_layers(self):

		'''
		removes all layers from viewer

		'''

		self.viewer.layers.clear()


	def remove_layer(self, layer_name):

		'''
		removes layer by name

		'''

		if layer_name in self.viewer.layers:
			self.viewer.layers.remove(layer_name)


	def layer_exists(self, layer_name):

		'''
		checks if layer exists

		'''

		return layer_name in self.viewer.layers
	

	def working_directory_exists(self):

		'''
		check if working directory exists

		'''

		return isdir(self.configs['data_specs']['working_directory'])
	

	def save_raw(self, raw_data=None):

		'''
		save raw 
			- only used for transform dataset
		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		if raw_data is None:
			raw_data = self.datasets[self.current_dataset_name]['raw']

		# create output directory 
		out_dir_path = join(self.configs['data_specs']['working_directory'], 'raw.tif')

		# save raw.tif
		tif.imwrite(
			out_dir_path, 
			raw_data.copy(),
			ome=True,
    		metadata={'axes': 'CTYX'}
		)


	def remove_binary_segmentation(self):

		'''
		remove binary layer and directory
		'''

		if self.layer_exists('binary segmentation'):
			self.remove_layer('binary segmentation')

		# remove directory
		if exists(join(self.configs['data_specs']['working_directory'], 'binary_segmentation')):
			shutil.rmtree(join(self.configs['data_specs']['working_directory'], 'binary_segmentation'))

		# remove file
		if exists(join(self.configs['data_specs']['working_directory'], 'binary_segmentation.tif')):
			os.remove(join(self.configs['data_specs']['working_directory'], 'binary_segmentation.tif'))


	def set_tooltip(self, text, x_size=None, y_size=None, padding=10):

		'''
		sets tooltip text 

		'''

		# Compute size only if needed
		if x_size is None or y_size is None:
			fm = QFontMetrics(self.tooltip.font())

			# No width constraint
			rect = fm.boundingRect(
				0, 0, 0, 0,
				Qt.TextSingleLine if "\n" not in text else Qt.TextWordWrap,
				text
			)

			if x_size is None:
				x_size = rect.width() + padding
			if y_size is None:
				y_size = rect.height() + padding

		
		with warnings.catch_warnings():
			warnings.simplefilter("ignore")
			pos = self.viewer.window.qt_viewer.cursor().pos()
			self.tooltip.move(pos.x() + 20, pos.y() + 20)
			self.tooltip.setFixedSize(x_size, y_size)
			self.tooltip.setText(str(text))
			self.tooltip.show()


	def update_cell_id_display(self):

		'''
		update display of cell id based on cursor position

		'''

		# display tooltip configs
		if not self.configs['visualization']['display_structure_id_tooltip']:
			self.tooltip.hide()
			return

		# make sure seg object exists
		if self.seg is None:
			self.tooltip.hide()
			return			

		# make sure processed layer exists
		if not self.layer_exists('instance segmentation'):
			self.tooltip.hide()
			return

		# active layer must be in
		tooltip_layers = ['raw', 'instance segmentation', 'binary segmentation', 'node-edge segmentation']
		if self.active_layer_name() not in tooltip_layers:
			self.tooltip.hide()
			return

		# get cursor position	
		timepoint_id, cursor_x, cursor_y = self.cursor_position()

		# whether to display global ids or not
		display_global_ids = self.configs['visualization']['structure_id_tooltip_structure_type']

		# if timepoint is not valid hide tooltip
		if not self.seg.is_timepoint_id_valid(timepoint_id):
			self.tooltip.hide()
			self.viewer.text_overlay.visible = False
			return

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# if cursor is not over timepoint
		if not timepoint.is_coord_valid(cursor_x, cursor_y):
			self.tooltip.hide()
			return


		# if node/edge exists give preference to node/edges for tooltip
		node_id, edge_id = None, None
		if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible and timepoint.nodes is not None and timepoint.edges is not None:

			if display_global_ids and not self.seg.node_edge_exists():
				pass
			else:

				# check if cursor above node
				local_node_id = self.cursor_over_node(
					timepoint_id=timepoint_id,
					cursor_x=cursor_x,
					cursor_y=cursor_y
				)

				# if node id found
				if local_node_id is not None:

					# convert to global
					node_id = local_node_id
					tooltip_string = 'Local Node:'
					if self.configs['visualization']['structure_id_tooltip_structure_type'] == 'global' and self.tracking_mode():
						node_id = self.seg.local_node_id_to_global_node_id(timepoint_id, node_id)
						tooltip_string = 'Global Node:'

					# display if node is visible
					self.set_tooltip(f'{tooltip_string} {node_id}')

			# if node wasn't found then see if cursor is above an edge
			if node_id is None and not (display_global_ids and not self.seg.node_edge_exists()):

				# check if cursor above edge
				local_edge_id = self.cursor_over_edge(
					timepoint_id=timepoint_id,
					cursor_x=cursor_x,
					cursor_y=cursor_y
				)

				# if edge id found
				if local_edge_id is not None:

					# convert to global
					edge_id = local_edge_id
					tooltip_string = 'Local Edge:'
					if self.configs['visualization']['structure_id_tooltip_structure_type'] == 'global' and self.tracking_mode():
						edge_id = self.seg.local_edge_id_to_global_edge_id(timepoint_id, edge_id)
						tooltip_string = 'Global Edge:'

					# display if above node
					self.set_tooltip(f'{tooltip_string} {edge_id}')


		# cell id tooltip
		# only gets here if node/edge not displayed
		if node_id is None and edge_id is None:
			cell_id = self.seg.get_timepoint(timepoint_id).labeled_image[int(cursor_y), int(cursor_x)]
			tooltip_string = 'Local Cell:'

			# hide cell id display if cell not visible
			if cell_id == 0:
				self.tooltip.hide()
			else:
				# convert cell id to global id
				if self.configs['visualization']['structure_id_tooltip_structure_type'] == 'global' and self.tracking_mode():
					cell_id = self.seg.get_timepoint(timepoint_id).get_cell(cell_id).global_id
					tooltip_string = 'Global Cell:'

				# set tooltip based on number of digits
				num_digits = len(str(cell_id))
				self.set_tooltip(f'{tooltip_string} {cell_id}')


	def node_is_visible(self, node_id, node_id_type):

		'''
		checks if node is visible in current timepoint

		'''

		# current timepoint id
		current_timepoint_id = self.current_timepoint_id()

		# convert node id to local id
		if node_id_type == 'global':
			node_id = self.seg.global_node_id_to_local_node_id(current_timepoint_id, node_id)

		# get selected nodes
		node_ids_selected, node_id_selected_type = self.get_widget('Node Selector').ids_selected()

		# if all then return true
		if node_ids_selected == 'all':
			return True

		# convert node ids to local ids
		if node_id_selected_type == 'global':
			node_ids_selected = self.seg.global_node_ids_to_local_node_ids(current_timepoint_id, node_ids_selected)

		return node_id in node_ids_selected


	def cursor_over_cell(self, timepoint_id, cursor_x, cursor_y):

		'''
		checks if cursor is over cell
	
		'''

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# convert to int
		cursor_x, cursor_y = int(cursor_x), int(cursor_y)


		# check if within bounds
		if not (0 <= cursor_x < timepoint.labeled_image.shape[1]) or not (0 <= cursor_y < timepoint.labeled_image.shape[0]):
			return None


		# index into labeled image
		local_cell_id = timepoint.labeled_image[int(cursor_y), int(cursor_x)]


		if local_cell_id == 0:
			return None

		return local_cell_id


	def cursor_over_structure(self, structure_type, timepoint_id, cursor_x, cursor_y, edge_width=None, node_radius=None):

		'''
		returns structure if cursor over structure

		'''

		if structure_type == 'cell':
			return self.cursor_over_cell(timepoint_id, cursor_x, cursor_y)
		elif structure_type == 'edge':
			return self.cursor_over_edge(timepoint_id, cursor_x, cursor_y, edge_width=edge_width)
		elif structure_type == 'node':
			return self.cursor_over_node(timepoint_id, cursor_x, cursor_y, node_radius=node_radius)


	def cursor_over_node(self, timepoint_id, cursor_x, cursor_y, node_radius=None):

		'''
		check if cursor is above node
	
		'''

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# get node radius
		if node_radius is None:
			node_radius = self.configs['node_edge_segmentation']['node_radius']

		# iterate through nodes in timepoint
		for node in timepoint.get_nodes():
			
			# compute distance between cursor and node
			dist = math.sqrt((cursor_x - node.x)**2 + (cursor_y - node.y)**2)
			
			# check if within node
			if dist <= node_radius:
				return node.id

		return None


	def cursor_over_edge(self, timepoint_id, cursor_x, cursor_y, edge_width=None):

		'''
		return edge if that cursor is over

		'''

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# get edge width
		if edge_width is None:
			edge_width = self.configs['node_edge_segmentation']['edge_width']
	
		# iterate through all edges
		for edge in timepoint.get_edges():

			# get corners of edge polygon
			a, b, c, d = edge.corners(width=edge_width)
			point, polygon = Point(cursor_x, cursor_y), Polygon([a, b, c, d])																	
			
			# check if polygon edge contains point
			if polygon.contains(point):
				edge_id = edge.id
				return edge_id

		return None
	
	def edge_is_visible(self, edge_id, edge_id_type):

		'''
		checks if edge is visible in current timepoint

		'''

		# current timepoint id
		current_timepoint_id = self.current_timepoint_id()

		# convert edge id to local id
		if edge_id_type == 'global':
			edge_id = self.seg.global_edge_id_to_local_edge_id(current_timepoint_id, edge_id)

		# get selected edges
		edge_ids_selected, edge_id_selected_type = self.get_widget('Edge Selector').ids_selected()

		# if all then return true
		if edge_ids_selected == 'all':
			return True

		# convert edge ids to local ids
		if edge_id_selected_type == 'global':
			edge_ids_selected = self.seg.global_edge_ids_to_local_edge_ids(current_timepoint_id, edge_ids_selected)

		return edge_id in edge_ids_selected
		
				
	def cell_ids_displayed(self):

		'''
		returns list of cell ids selected and displayed
		cells could be cells selected + neighbors/adjacent


		'''

		# get cells selected (global ids)
		cell_ids_selected, cell_ids_type = self.get_widget('Cell Selector').ids_selected()

		if cell_ids_selected == 'all':
			return 'all'

		# if global then convert to local
		if cell_ids_type == 'global':
			cell_ids_selected = self.seg.global_cell_ids_to_local_cell_ids(self.current_timepoint_id(), cell_ids_selected)
		
		# if neighbors are visualized then add neighbors
		neighbor_cell_ids = []
		if self.configs['instance_segmentation']['neighbors']:
			for cell_id in cell_ids_selected:
				local_cell_id = self.seg.global_cell_id_to_local_cell_id(self.current_timepoint_id(), cell_id)
				cell = self.current_timepoint().get_cell(local_cell_id)
				if cell is not None:
					neighbors = cell.neighbor_ids()

					# convert to global ids
					neighbors = self.seg.local_cell_ids_to_global_cell_ids(self.current_timepoint_id(), neighbors)

					neighbor_cell_ids += neighbors

			return cell_ids_selected + neighbor_cell_ids
	

		return cell_ids_selected


	def current_timepoint(self):

		'''
		gets current timepoint object

		'''


		return self.seg.get_timepoint(self.current_timepoint_id())


	def groups_exist(self):

		'''
		true if groups exist

		'''

		if self.seg is None:
			return False

		return self.seg.groups_exist()
	



	def groups_selected(self):

		'''
		returns selected groups

		'''

		# make sure widget exists
		if not hasattr(self, 'group_selector'):
			return None

		return groups_selected
	

	def compute_instance_segmentation(
		self, 
		colorize,
		timepoints=None
	):


		'''
		computes instance segmentation for standard view

		'''

		# get selected cell ids
		cell_ids_selected, cell_ids_type = self.get_widget('Cell Selector').ids_selected()

		# compute instance segmentation for time series
		instance_segmentation = self.seg.to_standard_image(
		 	colorize=self.configs['instance_segmentation']['colorize'],
			color='random',
		 	display_global_ids=self.configs['instance_segmentation']['cell_id_type'] == 'global',
		 	timepoint_ids=timepoints,
		 	cell_ids=cell_ids_selected,
		 	cell_ids_type=cell_ids_type,
			adjacent_cells=False,
		 	borders=self.configs['instance_segmentation']['borders'],
		 	centroid_radius=self.configs['instance_segmentation']['centroids_radius'],
		 	centroids=self.configs['instance_segmentation']['centroids'],
		 	ignore_cells_at_timepoint_edge=False,
		 	long_axes=self.configs['instance_segmentation']['long_short_axes'],
		 	neighbors=self.configs['instance_segmentation']['neighbors'],
		 	short_axes=self.configs['instance_segmentation']['long_short_axes'],
		 	cell_neighbor_type=self.configs['instance_segmentation']['neighbors_segmentation_type']
		)

		return instance_segmentation


	def save_binary_segmentation(self, timepoints=None):

		'''
		saves binary segmentation for timepoint ids

		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if seg exists get binary segmentation from seg object
		# otherwise get from layer
		if self.seg is not None and self.seg.binary_segmentation is not None:
			self.seg.save_binary_segmentation(timepoint_ids=timepoints)	
			return

		binary_segmentation = self.datasets[self.current_dataset_name]['binary segmentation']

		# if no timepoint ids provided then save all
		if timepoints is None:
			timepoints = self.timepoint_ids()

		# create output directory 
		out_dir_path = join(
			self.configs['data_specs']['working_directory'], 
			'binary_segmentation'
		)
		if not exists(out_dir_path):
			mkdir(out_dir_path)

		# iterate through timepoint ids 
		for timepoint in timepoints:

			# get binary segmentation timepoint from layer
			binary_seg_timepoint = binary_segmentation[timepoint-1].copy()

			# make sure has value 255 for display
			binary_seg_timepoint[binary_seg_timepoint > 0] = 255

			# get binary segmentation path
			binary_segmentation_path = join(
				out_dir_path,
				f't{timepoint}.tif'
			)
		
			# save binary segmentation
			tif.imwrite(
				binary_segmentation_path, 
				binary_seg_timepoint, 
				imagej=True
			)


	def save_instance_segmentation(self, instance_segmentation, timepoints=None):

		'''
		save instance seg (requires image array)
		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if no timepoint ids provided then save all
		if timepoints is None:
			timepoints = self.timepoint_ids()

		# create output directory 
		out_dir_path = join(
			self.configs['data_specs']['working_directory'], 
			'instance_segmentation'
		)

		if not exists(out_dir_path):
			mkdir(out_dir_path)

		# iterate through timepoint ids 
		for timepoint_id in timepoints:

			# get segmentation path
			instance_segmentation_path = join(
				out_dir_path,
				f't{timepoint_id}.tif'
			)
		
			# save segmentation
			tif.imwrite(
				instance_segmentation_path, 
				instance_segmentation[timepoint_id-1].copy(), 
				imagej=True
			)
			

	def node_edge_corrected(
		self,
		timepoint_ids,
		affected_cell_ids=None,
		update_binary_segmentation_and_instance_segmentation=True
	):

		'''
		node-edge annotated

		'''

		# suppress node-edge visible callback for fast corrections
		self.suppress_node_edge_visible_callback = True

		# update model
		forced_tracks_removed = self.seg.node_edge_corrected(
			timepoint_ids=timepoint_ids,
			track=self.tracking_mode(),
			affected_cell_ids=affected_cell_ids,
			update_binary_segmentation_and_instance_segmentation=update_binary_segmentation_and_instance_segmentation
		)

		# get initial visibility
		binary_visible = self.get_layer('binary segmentation').visible
		instance_visible = self.get_layer('instance segmentation').visible

		# run segmentation corrected for all widgets
		self.call_widgets_segmentation_corrected()
	
		# redisplay segmentations
		self.display_binary_segmentation(source='node-edge corrected')
		self.display_instance_segmentation(source='node-edge correction')
		self.display_node_edge_segmentation(source='node-edge correction')
		
		# reset visibility
		self.get_layer('binary segmentation').visible = binary_visible
		self.get_layer('instance segmentation').visible = instance_visible

		# unsuppress
		self.suppress_node_edge_visible_callback = False

		# disable shapes layer buttons
		self.set_shapes_layer_enabled('node-edge segmentation', False)

	
		# warnings
		if len(forced_tracks_removed) > 0:

			msg_txt = ''
			for forced_track in forced_tracks_removed:
				msg_txt += f'Type: {forced_track[-1]}   Timepoint: {forced_track[0]}\n'

			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Warning: Some forced tracks were removed due to the segmentation corrections.\n\n{msg_txt}')

			msg.exec()



	def is_layer_visible(self, layer_name):

		'''
		layer is visible
		'''

		return self.layer_exists(layer_name) and self.get_layer(layer_name).visible
	

	def get_visible_layers(self):

		'''
		get all visible layers
		'''

		visible_layers = []
		for layer in self.viewer.layers:
			if layer.visible:
				visible_layers.append(layer.name)

		return visible_layers


	def set_layers_buttons_enabled(self):

		'''
		set layers buttons enables

		'''

		# only enable binary segmentation if in correction mode
		self.set_labels_layer_enabled('binary segmentation', self.correction_mode())

		# only enable node-edge layer if in correction mode
		self.set_shapes_layer_enabled('node-edge segmentation', False)


	def set_layers_visible(self, layer_names=None):

		'''
		set layers visible
		
		'''


		# if layer is none then set all layers visible
		if layer_names is None:
			layer_names = [layer.name for layer in self.viewer.layers]

		# iterate through layers names and set visible if exists
		for layer_name in layer_names:
			if self.layer_exists(layer_name):
				self.get_layer(layer_name).visible = True

		# set layers buttons enabled/disabled
		self.set_layers_buttons_enabled()


	def set_all_layers_visible(self):

		'''
		set all layers visible

		'''

		for layer in self.viewer.layers:
			layer.visible = True

	def set_all_layers_not_visible_except_specified(self, layer_names):

		'''
		set all layers visible

		'''

		for layer in self.viewer.layers:
			layer.visible = layer.name in layer_names

	def set_all_layers_visible_off(self):
		
		'''
		set all layers visible

		'''

		for layer in self.viewer.layers:
			layer.visible = False


	def disable_dim_slider_events(self):

		'''
		disables dim slider

		'''

		self.viewer.dims.events.block_all()


	def enable_dim_slider_events(self):

		'''
		enables dim slider

		'''

		self.viewer.dims.events.unblock_all()


	def set_focus_to_viewer(self):

		'''
		sets focus to viewer

		'''

		self.viewer.window.qt_viewer.setFocus()


	def in_tracking_corrector_mode(self):

		'''
		true if in tracking corector mode

		'''

		return self.get_widget('Tracking').in_tracking_corrector_mode()


	def initialize_seg(
		self,
		name,
		input_segmentation_type,
		segmentation,
		timepoint_ids=None,
		binary_segmentation=None,
		from_segmentation_layer=False,
		timepoints_to_process=None,
		annotations=None,
		raw_data=None,
		progress_bar=True
	):

		'''
		creates time series segmentation object

		- only update underlying model, not display

		'''

		# all timepoint ids
		if timepoint_ids == 'all':
			timepoint_ids = self.timepoint_ids()

		# create instance segmentation directory if not exists
		instance_segmentation_path = join(self.configs['data_specs']['working_directory'], 'instance_segmentation')
		if not exists(instance_segmentation_path):
			mkdir(instance_segmentation_path)

		# only try to load tracking if in tracking mode or
		# tracking data exists (this means tracking had been computed before and should be updated if changes made)
		load_tracking = self.tracking_mode() or exists(join(self.configs['data_specs']['working_directory'], 'tracking', 'cell_tracks.json'))

		# only try to load node-edge if in node-edge mode or
		# node-edge data exists (this means node-edge had been computed before and should be updated if changes made)
		load_node_edge = self.node_edge_mode() or exists(join(self.configs['data_specs']['working_directory'], 'node_edge'))

		# instance segmentation as int16
		segmentation = segmentation.astype(np.uint16)

		# creates seg time series object
		seg = SegmentedTimeSeries(
			name=name,
			configs=self.configs, 
			segmentation_type=input_segmentation_type,
			segmentation=segmentation,
			timepoint_ids=timepoint_ids,
			binary_segmentation=binary_segmentation,
			annotations=annotations,
			correction_mode=self.correction_mode(),
			load_tracking=load_tracking,
			load_node_edge=load_node_edge,
			progress_bar_widget=self.progress_bar_widget if progress_bar else None,
			raw_data=raw_data,
		)

		return seg
	

	def load_node_edge(self):

		'''
		load node-edge data if it exists

		'''

		# if no node-edge exists return false
		if not self.node_edge_pre_computed():
			return False

		# load node-edge segmentation
		self.seg.load_node_edge_segmentation(
			track=self.tracking_mode()
		)

		return True



	def image_shape(self):

		'''
		gets number of timepoints

		'''

		# if raw don't return channels dimension
		if self.layer_exists('raw'):
			return self.get_layer('raw').data.shape[1:]

		if self.layer_exists('binary segmentation'):
			return self.get_layer('binary segmentation').data.shape

		if self.layer_exists('instance segmentation'):
			return self.get_layer('instance segmentation').data.shape


	def timepoint_ids(self):

		'''
		gets list of timepoints ids

		'''

		return list(range(1, self.num_timepoints()+1))


	def num_channels(self):

		'''
		number of raw channels

		'''

		# get raw data and configs
		raw_data = self.datasets[self.current_dataset_name]['raw']
	
		if raw_data is not None:
			return raw_data.shape[0]

		return 0
	

	def num_timepoints(self, dataset_name=None):

		'''
		gets number of timepoints

		'''


		# if no dataset name provided then set to current dataset name
		if dataset_name is None:
			dataset_name = self.current_dataset_name

		# get raw data and configs
		raw_data = self.datasets[dataset_name]['raw']
		binary_segmentation = self.datasets[dataset_name]['binary segmentation']

		# take from raw if exists
		if raw_data is not None:
			return raw_data.shape[1]

		if binary_segmentation is not None:
			return raw_data.shape[0]

		return 0
	

	def set_current_timepoint(self, timepoint_id):

		'''
		sets timepoint

		'''

		# mark timepoint slider as last used so segmentation layers update
		self.focus_axis_slider()

		self.viewer.dims.set_point(1, timepoint_id - 1)


	def structure_ids_selected(self, structure, timepoint_id=None, dataset=None):

		'''
		gets global and local ids of structure selected
			- local ids from current timepoint (default) or timepoint specified in args

		'''

		# if no dataset is provided use the current
		if dataset is None:
			seg = self.seg
		else:
			seg = self.datasets[dataset]['seg']
	

		# if no timepoint id provided then use current
		if timepoint_id is None: timepoint_id = self.current_timepoint_id()


		# if timepoint id is not valid for dataset then 

		if structure == 'cell':
			ids, id_type = self.get_widget('Cell Selector').ids_selected()
		elif structure == 'edge':
			ids, id_type = self.get_widget('Edge Selector').ids_selected()
		elif structure == 'node':
			ids, id_type = self.get_widget('Node Selector').ids_selected()
		elif structure == 'timepoint':
			return None


		# handle all case
		if ids == 'all':

			global_ids=None
			if seg.tracking_exists():
				global_ids = seg.global_structure_ids(structure)

			# if timepoint isn't valid then return empty list
			local_ids = []
			if seg.is_timepoint_id_valid(timepoint_id):
				local_ids = seg.local_structure_ids(timepoint_id, structure)	

			return global_ids, local_ids

		# if global get local
		# if local get global
		if id_type == 'global':

			# only keep valid
			global_ids = [global_id for global_id in ids if seg.is_structure_id_valid(structure, global_id)]
			
			# convert from global to local if timepoint is valid
			local_ids = []
			if seg.is_timepoint_id_valid(timepoint_id):
				local_ids = seg.global_ids_to_local_ids(timepoint_id, global_ids, structure)
		
		elif id_type == 'local':
			local_ids = [local_id for local_id in ids if seg.get_timepoint(timepoint_id).is_structure_id_valid(structure, local_id)]

			# convert from global to local if timepoints is valid
			global_ids = []
			if seg.is_timepoint_id_valid(timepoint_id):
				global_ids = seg.local_ids_to_global_ids(timepoint_id, local_ids, structure)


		return global_ids, local_ids


	def active_layer_name(self):

		'''
		returns active layer name

		'''

		if self.viewer.layers.selection.active is None:
			return ''

		return self.viewer.layers.selection.active.name

	def deselect_all_layers(self):

		'''
		deselect all layers

		'''

		self.viewer.layers.selection.clear()


	def set_active_layer(self, layer_names, collection=False):

		'''
		sets active layer

		'''

		# if collection flag then set active to collection
		if collection:
			for layer in self.viewer.layers[::-1]:
				if 'collection - ' in layer.name:
					self.viewer.layers.selection.active = layer
					return

		# convert to list
		if isinstance(layer_names, str):
			layer_names = [layer_names]

		# try each layer
		for layer_name in layer_names:

			# make sure layer exists
			if self.layer_exists(layer_name):
				self.viewer.layers.selection.active = self.get_layer(layer_name)
				return


	def current_channel_index(self):

		'''
		gets current channel index

		'''

		return self.viewer.dims.current_step[0]
	

	def parse_event_position(self, event_cursor_position):

		'''
		parses event position for cursor position

		'''


		# get cursor position and timepoint
		if len(event_cursor_position) == 4:
			_, timepoint_idx, cursor_y, cursor_x = event_cursor_position
		else:
			timepoint_idx, cursor_y, cursor_x = event_cursor_position

		timepoint_id, cursor_x, cursor_y = int(timepoint_idx) + 1, int(np.round(cursor_x)), int(np.round(cursor_y))

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# make sure coord is valid
		if not timepoint.is_coord_valid(cursor_x, cursor_y):
			return timepoint_id, None, None

		# get local and global cell ids
		local_cell_id = timepoint.labeled_image[cursor_y, cursor_x]

		# zero is not a cell
		if local_cell_id == 0:
			return timepoint_id, None, None
		
		# get global id
		global_cell_id = timepoint.get_cell(local_cell_id).global_id

		return timepoint_id, local_cell_id, global_cell_id


	def update_cell_selected_borders(self, timepoint_id, cell_id):

		'''
		updates viewer by either display or removing border highlight for
		multiple cell selection

		 - cell id is global id

		'''

		if cell_id is None:
			return 

		if self.seg.tracking_exists():
			local_cell_id = self.seg.global_cell_id_to_local_cell_id(timepoint_id, cell_id)
		else:
			local_cell_id = cell_id

		# only update viewer if cell id is currently displayed in viewer or all are displayed
		#if self.cell_ids_displayed() == 'all' or local_cell_id in self.cell_ids_displayed():


		# get border coordinates
		if self.seg.tracking_exists():
			border_coords = self.seg.get_cell(timepoint_id, cell_id).border_coords
		else:
			border_coords = self.seg.get_timepoint(timepoint_id).get_cell(cell_id).border_coords

		
		# whether to display or remove cell border highlight
		if cell_id not in self.shift_multiple_cell_select_ids:

			# append cell id 
			self.shift_multiple_cell_select_ids.add(cell_id)

			# highlight borders
			self.get_layer('multiple cell selector').data[timepoint_id-1, border_coords[:,1], border_coords[:,0]] = 1

		else:

			# remove cell id 
			self.shift_multiple_cell_select_ids.remove(cell_id)

			# highlight borders
			self.get_layer('multiple cell selector').data[timepoint_id-1, border_coords[:,1], border_coords[:,0]] = 0


			# refresh layer
			self.get_layer('multiple cell selector').refresh()


	def get_layer_index(self, layer_name):

		'''
		gets index of layer

		'''

		for i, layer in enumerate(self.viewer.layers):
			if layer.name == layer_name:
				return i


	def add_layer_to_viewer(
		self,
		layer, 
		position='top', 
		relative_position_layer_name=None, 
		register_callbacks=True
	):

		'''
		adds layer to view
	
		'''

		self.suppress_tracking_updates = True
		self.suppress_viewer_timepoint_updated_callback = True

		# if position is a relative position then make sure other
		# layer exists and if not add to top
		if position in ['above', 'below'] and not self.layer_exists(relative_position_layer_name):
			self.add_layer_to_viewer(layer, position='top')
			return 

		if position == 'above':

			# get layer index
			layer_idx = self.get_layer_index(relative_position_layer_name)

			# insert layer above layer
			self.viewer.layers.insert(layer_idx+1, layer)


		elif position == 'below':

			# get layer index
			layer_idx = self.get_layer_index(relative_position_layer_name)

			# insert layer below
			self.viewer.layers.insert(layer_idx, layer)

		elif position == 'bottom':
			self.viewer.layers.insert(0, layer)
		elif position == 'top':
			self.viewer.layers.append(layer)


		# register callbacks
		if register_callbacks:
			self.register_toggle_raw_visibility_callback(layer)


		# unsuppress 
		self.suppress_tracking_updates = False
		self.suppress_viewer_timepoint_updated_callback = False



	def register_toggle_raw_visibility_callback(self, layer):

		'''
		register shift-r press callback to change visibility of raw layer

		'''

		@layer.bind_key('R', overwrite=True)
		def r_press_callback(viewer):

			''' 
			r pressed

			'''

			# make sure raw layer exists
			if not self.layer_exists('raw'):
				return

			# flip visibility
			self.get_layer('raw').visible = not self.get_layer('raw').visible

			# set focus to viewer
			self.set_focus_to_viewer()


	def get_standard_nodes_and_edges(
		self, 
		timepoint_id,
		node_radius
	):

		'''
		for a given timepoint find which nodes and edges to display

		'''

		# make sure seg exists
		if self.seg is None:
			return

		# get timepoint
		timepoint = self.seg.get_timepoint(timepoint_id)

		# get all ids of nodes and edges selected
		# ids are returned in local coordinates
		edge_ids_selected, edge_ids_type = self.get_widget('Edge Selector').ids_selected()
		node_ids_selected, node_ids_type = self.get_widget('Node Selector').ids_selected()

		# get selected edges
		if edge_ids_selected == 'all':
			edges = timepoint.get_edges()
		else:

			# convert global edge ids to local
			if edge_ids_type == 'global':
				edge_ids_selected = self.seg.global_edge_ids_to_local_edge_ids(timepoint.id, edge_ids_selected)
		
			edges = timepoint.get_edges(edge_ids_selected)

		# get selected nodes
		if node_ids_selected == 'all':
			nodes = timepoint.get_nodes()

		else:
			# convert global node ids to local
			if node_ids_type == 'global':
				node_ids_selected = self.seg.global_node_ids_to_local_node_ids(timepoint.id, node_ids_selected)

			nodes = timepoint.get_nodes(node_ids_selected)

		# if neighbors or adjacent visualization checked
		if self.configs['instance_segmentation']['neighbors']:

			# keep track of which checkbox
			type_ = 'neighbors'

			# get cell selected 
			cell_ids_selected, cell_ids_type = self.get_widget('Cell Selector').ids_selected()
			if cell_ids_selected != 'all':
				
				if cell_ids_type == 'global':
					cell_ids_selected = self.seg.global_cell_ids_to_local_cell_ids(timepoint.id, cell_ids_selected)

				# for every cell selected add edges of all adjacent cells
				for cell_id in cell_ids_selected:

					if type_ == 'adjacent cells':
						other_cell_ids = timepoint.get_cell(cell_id).compute_adjacent_cell_ids()
					else:
						other_cell_ids = timepoint.get_cell(cell_id).compute_neighbor_cell_ids('node-edge' if self.node_edge_mode() else 'instance')

					for other_cell_id in other_cell_ids:
						edges += timepoint.get_cell(other_cell_id).edges
						nodes += timepoint.get_cell(other_cell_id).nodes

				# get rid of duplicates
				edges = list(set(edges))
				nodes = list(set(nodes))


		# convert to shapes layer data
		node_data, edge_data = self.get_node_edge_data(nodes, edges, node_radius)

		# get ids
		node_ids = [node.id for node in nodes if node is not None]
		edge_ids = [edge.id for edge in edges if edge is not None]

		return node_data, edge_data, node_ids, edge_ids



	def get_node_edge_data(
		self, 
		nodes,
		edges, 
		node_radius
	):

		'''
		convert nodes and edges into data for shapes layer

		'''

		# compile edge data
		edge_data = []
		for edge in edges:

			if edge is None:
				continue

			x1, y1, x2, y2 = edge.reduced_length_coords(node_radius)
			edge_data.append([[y1, x1], [y2, x2]])

		# compile node data
		node_data = []
		for node in nodes:

			if node is None:
				continue
				
			node_data.append([[node.y, node.x],[node_radius, node_radius]])

		return node_data, edge_data
	

	def get_nodes_and_edges_to_display(
		self,
		timepoint_id,
		view='standard'
	):

		'''
		get node and edge data & colors for export visualization
		
		'''

		# node-edge segmentation configs
		node_color = self.configs['node_edge_segmentation']['node_color']
		node_radius = self.configs['node_edge_segmentation']['node_radius']
		edge_color =  self.configs['node_edge_segmentation']['edge_color']
		edge_width =  self.configs['node_edge_segmentation']['edge_width']

		# get data to display from node and edge selectors
		node_data, edge_data, node_ids, edge_ids = self.get_standard_nodes_and_edges(timepoint_id, node_radius)
		
		return node_data, edge_data, node_color, edge_color, edge_width, node_ids, edge_ids


	def display_node_edge_segmentation(
		self, 
		new_layer=False,
		source='unknown'
	):

		'''
		displays node-edge segmentation

		'''

		# make sure seg exists
		if self.seg is None:
			return

		# make sure node-edge exists
		if not self.seg.node_edge_exists():
			return

		# display nodes and edges for current timepoint
		timepoint_id = self.current_timepoint_id()
	
		# get node and edge data from visualization parameters
		node_data, edge_data, _, _, _, node_ids, edge_ids = self.get_nodes_and_edges_to_display(timepoint_id)

		# either update or make new layer
		if self.layer_exists('node-edge segmentation') and not new_layer:

			# get node-edge layer
			node_edge_layer = self.get_layer('node-edge segmentation')

			# remove data from node-edge layer
			node_edge_layer.data = []

			# add edges
			node_edge_layer.add_lines(
				data=edge_data,
				edge_color=self.configs['node_edge_segmentation']['edge_color'],
				edge_width=self.configs['node_edge_segmentation']['edge_width']
			)
		
			# add nodes
			node_edge_layer.add_ellipses(
				data=node_data,
				face_color=self.configs['node_edge_segmentation']['node_color'],
				edge_width=0
			)
	
			# reset some settings
			node_edge_layer.current_edge_width = self.configs['node_edge_segmentation']['edge_width']
			node_edge_layer.current_edge_color = self.configs['node_edge_segmentation']['edge_color']

			# refresh layer
			node_edge_layer.refresh()

		else:

			# remove layer if it exists
			self.remove_layer('node-edge segmentation')
		
			# create shapes layers which will highlight borders
			shapes = napari.layers.Shapes(
				name='node-edge segmentation',
				opacity=1,
			)

			# add lines for edges to shapes layer
			shapes.add_lines(
				data=edge_data,
				edge_color=self.configs['node_edge_segmentation']['edge_color'],
				edge_width=self.configs['node_edge_segmentation']['edge_width']
			)

			# add circles for nodes to shapes layer
			shapes.add_ellipses(
				data=node_data,
				face_color=self.configs['node_edge_segmentation']['node_color'],
				edge_width=0
			)

	
			# add shapes layers to viewer
			self.add_layer_to_viewer(
				shapes, 
				position='above', 
				relative_position_layer_name='instance segmentation'
			)

			# register cell selection callbacks
			self.register_mouse_double_click_callback('node-edge segmentation')
			self.register_shift_hold_callback('node-edge segmentation')
			self.register_mouse_click_with_shift_callback('node-edge segmentation')
			self.register_press_b_callback('node-edge segmentation')
		
			# register node-edge correction callbacks
			NodeEdgeCorrectionsCallbacks(
				main_widget=self,
				layer_name='node-edge segmentation'
			).register_callbacks()
	

			self.get_layer('node-edge segmentation').events.visible.connect(self.node_edge_visible_callback)
			self.get_layer('node-edge segmentation').events.mode.connect(self.node_edge_layer_mode_changed)


		# update properties
		self.shape_ids_displayed = edge_ids + node_ids
		self.num_edges_displayed = len(edge_ids)
 
		# deselect all data
		self.get_layer('node-edge segmentation').selected_data = set()

		# always disable
		self.set_shapes_layer_enabled('node-edge segmentation', False)

		# update total num for nodes and edges
		self.get_widget('Node Selector').update_total_num()
		self.get_widget('Edge Selector').update_total_num()

	def cell_selector_id_type(self):

		'''
		cell selector id type

		'''

		return self.get_widget('Cell Selector').id_type_bgroup.checkedButton().text()


	def node_edge_layer_mode_changed(self):

		'''
		callback for when the tool mode in node-edge layer is changed

		'''

		# don't allow to click any shapes tool
		if self.get_layer('node-edge segmentation').mode in ['add_rectangle', 'add_polygon', 'add_polygon_lasso']:
			self.get_layer('node-edge segmentation').mode = 'pan_zoom'

		# deselect all data
		self.get_layer('node-edge segmentation').selected_data = set()

		# reset some settings
		self.get_layer('node-edge segmentation').current_edge_width = 1
		self.get_layer('node-edge segmentation').current_edge_color = '#777777ff'


	def set_brush_sizes_to_default(self, config_keys=('default_paint_brush_size', 'default_eraser_brush_size')):

		'''
		set brush sizes to default values in configs

		'''

		# store brush sizes
		if 'default_paint_brush_size' in config_keys:
			self.binary_seg_paint_brush_size = self.configs['binary_segmentation']['default_paint_brush_size']
		if 'default_eraser_brush_size' in config_keys:
			self.binary_seg_erase_brush_size = self.configs['binary_segmentation']['default_eraser_brush_size']

		# update displayed brush size
		if self.layer_exists('binary segmentation'):
			self.binary_seg_layer_mode_changed()


	def binary_seg_brush_size_changed(self):

		'''
		when brush size is changed then store brush size

		'''

		# get binary segmentation layer
		binary_seg_layer = self.get_layer('binary segmentation')

		# store brush size
		if binary_seg_layer.mode == 'paint':
			self.binary_seg_paint_brush_size = binary_seg_layer.brush_size
		elif binary_seg_layer.mode == 'erase':
			self.binary_seg_erase_brush_size = binary_seg_layer.brush_size


	def binary_seg_layer_mode_changed(self):

		'''
		when mode changed then set brush size

		'''

		# get binary segmentation layer
		binary_seg_layer = self.get_layer('binary segmentation')

		# update displayed brush size
		if binary_seg_layer.mode == 'paint':
			binary_seg_layer.brush_size = self.binary_seg_paint_brush_size
		elif binary_seg_layer.mode == 'erase':
			binary_seg_layer.brush_size = self.binary_seg_erase_brush_size


	def binary_segmentation_visible_callback(self):

		'''
		binary segmentation visible callback

		'''

		# if layer is visible
		if self.layer_exists('binary segmentation') and self.get_layer('binary segmentation').visible:
			self.set_labels_layer_enabled('binary segmentation', self.correction_mode())



	def node_edge_visible_callback(self):

		'''
		callback for when node-edge layer visibility changes

		'''

		# suppress node-edge visible callback
		if self.suppress_node_edge_visible_callback:
			return

		# if node-edge is made visible then should
		# show node-edge for current timepoint
		if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:

			self.reset_node_edge_structure_selectors()

			# redisplay node-edge segmentation
			self.display_node_edge_segmentation(source='node-edge visible callback')

			# disable shapes layer buttons
			self.set_shapes_layer_enabled('node-edge segmentation', False)


	def select_cells(self, cell_ids):

		'''
		select cells by cell ids

		'''

		self.get_widget('Cell Selector').update_selector_with_ids(cell_ids)


		# update processed image
		self.display_instance_segmentation(source='main widget - select')
	
		# update node-edge selectors
		self.update_node_edge_selectors()

		# update node-edge if exists
		if self.layer_exists('node-edge segmentation') and self.get_layer('node-edge segmentation').visible:
			self.display_node_edge_segmentation(source='select cells')

		self.set_active_layer('instance segmentation')

