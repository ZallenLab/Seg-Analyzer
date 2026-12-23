from qtpy.QtWidgets import QPushButton, QComboBox, QLabel, QHBoxLayout, \
							QMessageBox, QSlider, QFileDialog, QLineEdit, \
							QCheckBox, QSizePolicy, QDialog, QVBoxLayout, QMessageBox, \
							QButtonGroup, QRadioButton, QWidget
from qtpy.QtCore import Qt, QSize
from qtpy.QtGui import QGuiApplication, QIcon

import os
import numpy as np
import napari
import tifffile as tif
import torch
import cv2
import copy
import math
import importlib.util
import sys
import hashlib

from textwrap import dedent
from decimal import Decimal
from scipy import ndimage
from skimage.morphology import skeletonize

try:
	from cellpose import models
	cellpose = True
except:
	cellpose = False
	print("could not import Cellpose")

try:
	from micro_sam import automatic_segmentation
	microsam = True
except:
	microsam = False
	print("could not import microSAM")

try:
	import cellSAM
	cellsam = True
except:
	cellsam = False
	print("could not import CellSAM")

import seg_analyzer.core.binary_segmentation_models as custom_models
from seg_analyzer.core import utils
from seg_analyzer.core.stack import Stack
from custom_widget import CustomWidget
from separator_widget import SeparatorWidget
from checkable_combobox_widget import CheckableComboBox
from os.path import join, abspath, dirname, exists
from os import listdir, mkdir
from integer_range_line_edit import IntegerRangeLineEdit
from scipy import ndimage

import warnings
warnings.filterwarnings("ignore")

class BinarySegmentationWidget(CustomWidget):

	def __init__(
		self,
		main_widget,
		title='Binary Segmentation',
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


		# default models
		self.default_models = {}

		# add cellpose
		if cellpose: 
			self.default_models['cellpose_cyto'] = {'type': 'cellpose'}
			self.default_models['cellpose_cyto2'] = {'type': 'cellpose'}
			self.default_models['cellpose_cyto3'] = {'type': 'cellpose'}
	
		
		# add cellsam
		if cellsam:
			self.default_models['cellsam_general'] = {'type': 'cellsam'}
			self.default_models['cellsam_extra'] = {'type': 'cellsam'}
		
		# add microsam
		if microsam:
			self.default_models['microsam_vit_t_lm'] = {'type': 'microsam'}
			self.default_models['microsam_vit_b_lm'] = {'type': 'microsam'}
			self.default_models['microsam_vit_l_lm'] = {'type': 'microsam'}
	
		# initialize loaded models to a dict that maps
		# the model name to the path
		self.loaded_models = dict()

		# flag to ignore adjust binary seg callback
		self.ignore_adjust_binary_segmentation_reject_callback = False

		# dataset that the current binary segmentation prediction was computed for
		self.prediction_dataset = None

		# setup ui
		self.ui()

		# callback for mouse moved
		self.main_widget.viewer.mouse_move_callbacks.append(self.mouse_moved)

		# tooltip for model test
		self.initialize_model_test_tooltip()

		# add stretch
		self.layout().addStretch(1)

	def initialize_model_test_tooltip(self):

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

	def ui(self):

		'''
		setup ui

		'''


		# Create radio buttons
		label = QLabel('Mode:')
		label.setFixedWidth(45)
		self.preview_mode_radio_btn = QRadioButton('Preview')
		self.compute_mode_radio_btn = QRadioButton('Compute')
		self.mode_help_btn = QPushButton('?')
		self.mode_help_btn.clicked.connect(self.mode_help_btn_clicked)
		self.mode_help_btn.setFixedWidth(20)
		self.preview_mode_radio_btn.setFixedWidth(80)
		self.compute_mode_radio_btn.setFixedWidth(80)

		h_layout = QHBoxLayout()
		h_layout.addWidget(label)
		h_layout.addWidget(self.preview_mode_radio_btn)
		h_layout.addWidget(self.compute_mode_radio_btn)
		h_layout.addWidget(self.mode_help_btn)
		h_layout.addWidget(QWidget())

		# Group them so only one can be selected
		self.mode_radio_btn_group = QButtonGroup(self)
		self.mode_radio_btn_group.addButton(self.preview_mode_radio_btn)
		self.mode_radio_btn_group.addButton(self.compute_mode_radio_btn)
		self.mode_radio_btn_group.buttonClicked.connect(self.mode_radio_btn_group_changed)

		self.layout().addLayout(h_layout)

		# keep track of which mode gui belongs to
		self.preview_mode_widgets, self.compute_mode_widgets = [], []


		h_layout = QHBoxLayout()

		# model selectors
		self.preview_models_label = QLabel('Selected Models:')
		self.preview_models_selector = CheckableComboBox(
			item_text='model',
			display_num_selected=True,
			display_num_selected_text='model(s) selected'
		)
		self.preview_models_selector.addItems(sorted(self.default_models.keys()))
		self.preview_models_selector.setMinimumWidth(250)
		self.model_selector_label = QLabel('Selected Model:')
		self.model_selector_cbox = QComboBox()
		self.model_selector_cbox.addItems(sorted(self.default_models.keys()))
		self.load_models_btn = QPushButton('Load Models')
		self.load_models_btn.clicked.connect(self.load_models_btn_clicked)
		self.reset_models_btn = QPushButton('Reset')
		self.reset_models_btn.setStyleSheet("""
			QPushButton {
				background-color: #6a2f2f;
			}
			QPushButton:hover {
				background-color: #874040;
			}
		""") 
		self.load_models_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.reset_models_btn.clicked.connect(self.reset_models_btn_clicked)
		h_layout.addWidget(self.preview_models_label)
		h_layout.addWidget(self.preview_models_selector)
		h_layout.addWidget(self.model_selector_label)
		h_layout.addWidget(self.model_selector_cbox)
		h_layout.addWidget(self.load_models_btn)
		h_layout.addWidget(self.reset_models_btn)

		self.preview_models_label.setFixedWidth(110)
		self.model_selector_label.setFixedWidth(110)
		self.load_models_btn.setFixedWidth(100)
		self.reset_models_btn.setFixedWidth(55)

		self.preview_mode_widgets.append(self.preview_models_label)
		self.preview_mode_widgets.append(self.preview_models_selector)
		self.compute_mode_widgets.append(self.model_selector_label)
		self.compute_mode_widgets.append(self.model_selector_cbox)

		self.layout().addLayout(h_layout)


		# timepoint selector
		self.timepoint_selector = IntegerRangeLineEdit(label='Timepoints', main_widget=self.main_widget)
		self.timepoint_selector.all_checkbox.setChecked(True)
		self.layout().addWidget(self.timepoint_selector)


		# region selection
		h_layout = QHBoxLayout()
		self.region_select_label = QLabel('Region Selection:')
		self.region_select_btn = QPushButton('Select Region')
		self.region_select_btn.clicked.connect(self.region_select_btn_clicked)
		self.region_select_help_btn = QPushButton('?')
		self.region_select_help_btn.clicked.connect(self.region_select_help_btn_clicked)
		self.region_select_label.setFixedWidth(110)
		self.region_select_btn.setFixedWidth(120)
		self.region_select_help_btn.setFixedWidth(20)

		self.region_select_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #2f455c;
			}
			QPushButton:hover {
				background-color: #3c5873;
			}
			"""
		)
		h_layout.addWidget(self.region_select_label)
		h_layout.addWidget(self.region_select_btn)
		h_layout.addWidget(self.region_select_help_btn)
		h_layout.addWidget(QWidget())
		self.layout().addLayout(h_layout)

		# compute segmentation button
		h_layout = QHBoxLayout()
		self.compute_binary_segmentation_btn = QPushButton('Compute Binary Segmentation')
		self.compute_binary_segmentation_btn.clicked.connect(self.compute_binary_segmentation_btn_clicked)
		self.compute_binary_segmentation_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		h_layout.addWidget(self.compute_binary_segmentation_btn)
		self.layout().addLayout(h_layout)

		# update the mode gui
		self.update_mode_gui()



	def get_mode(self):

		'''
		get mode

		'''

		mode = 'preview' if self.preview_mode_radio_btn.isChecked() else 'compute'

		return mode


	def compute_binary_segmentation_btn_clicked(self):

		'''
		compute binary segmentation button clicked

		'''

		# get mode
		mode = self.get_mode()

		if mode == 'preview':
			self.preview_models()
		elif mode == 'compute':
			self.compute_binary_segmentation()


	def mode_radio_btn_group_changed(self):

		'''
		radio button mode changed
		
		'''

		self.update_mode_gui()

	def update_mode_gui(self):

		'''
		update mode gui
	
		'''

		# update gui based on mode
		if self.preview_mode_radio_btn.isChecked():
			for widget in self.compute_mode_widgets:
				widget.hide()
			for widget in self.preview_mode_widgets:
				widget.show()

			# disable timepoint selector and select current
			self.timepoint_selector.all_checkbox.setChecked(False)
			self.timepoint_selector.current_checkbox.setChecked(True)
			self.timepoint_selector.setEnabled(False)

			# compute text
			self.compute_binary_segmentation_btn.setText('Preview Binary Segmentation')

		elif self.compute_mode_radio_btn.isChecked():
			for widget in self.preview_mode_widgets:
				widget.hide()
			for widget in self.compute_mode_widgets:
				widget.show()

			# compute text
			self.compute_binary_segmentation_btn.setText('Compute Binary Segmentation')

			self.timepoint_selector.all_checkbox.setChecked(True)
			self.timepoint_selector.current_checkbox.setChecked(False)
			self.timepoint_selector.setEnabled(True)

			# reset preview models
			self.reset_preview_models()


	

	def reset_loaded_models(self):

		'''
		reset loaded models
	
		'''

		# reset loaded models dict
		self.loaded_models = dict()

		# update comboboxes
		self.update_model_comboboxes()


	def apply_morphological_operation_btn_clicked(self):

		'''
		apply morphological operation button clicked

		'''

		# get morphological operation
		operation = self.morphological_operation_combobox.currentText()

		# adjust binary segmentation prediction
		if self.in_preview_models_mode():
			self.adjust_binary_segmentation_previews(operation=operation)
		else:
			self.adjust_binary_segmentation_prediction(operation=operation)


	def adjust_binary_segmentation_previews(self, operation):

		'''
		adjust binary segmentation previews

		'''

		# iterate through all preview models layers
		for layer in self.main_widget.viewer.layers:

			# must be a preview models layer
			if not layer.name.startswith('preview models -'):
				continue

			# get model name
			model_name = layer.name.removeprefix('preview models - ')

			# get timepoint data
			data = copy.deepcopy(layer.data)
		
			# perform operation
			if operation == 'dilate':
				data =  ndimage.binary_dilation(data)
			elif operation == 'erode':
				data =  ndimage.binary_erosion(data)
			elif operation == 'skeletonize':
				data = skeletonize(data)
			elif operation == 'reset':
				idx = self.preview_model_names.index(model_name)
				prediction_probs = self.preview_models_predictions[idx]
				data = prediction_probs > self.get_threshold()
			elif operation == 'threshold':
				idx = self.preview_model_names.index(model_name)
				prediction_probs = self.preview_models_predictions[idx]
				data = prediction_probs > self.get_threshold()


			# update binary segmentation prediction layer
			layer.data = data.astype(np.uint8) * 2

			# refresh layer
			layer.refresh()


	def adjust_binary_segmentation_prediction(self, operation):

		'''
		adjust binary segmentation prediction

		'''

		# make sure prediction still exists for the current dataset
		if not self.is_prediction_available():
			self.close_unavailable_prediction()
			return

		# get layer
		binary_segmentation_prediction_layer = self.main_widget.get_layer('binary segmentation prediction')

		# iterate through the timepoint indices that were used
		# to compute the binary segmentation prediction
		for t_idx in self.timepoint_indices:
			
			# get timepoint data
			timepoint_data = copy.deepcopy(binary_segmentation_prediction_layer.data[t_idx])
			timepoint_data[timepoint_data > 0] = 1
		
			# perform operation
			if operation == 'dilate':
				timepoint_data =  ndimage.binary_dilation(timepoint_data)
			elif operation == 'erode':
				timepoint_data =  ndimage.binary_erosion(timepoint_data)
			elif operation == 'skeletonize':
				timepoint_data = skeletonize(timepoint_data)
			elif operation == 'reset':
				timepoint_data = self.prediction_probabilities[t_idx] > self.get_threshold()
			elif operation == 'threshold':
				timepoint_data = self.prediction_probabilities[t_idx] > self.get_threshold()

	
			# update binary segmentation prediction layer
			binary_segmentation_prediction_layer.data[t_idx][self.region_mask] = timepoint_data[self.region_mask].astype(np.uint8)*2

		# refresh layer
		binary_segmentation_prediction_layer.refresh()



	def set_initial_state(self):

		'''
		sets initial state

		'''

		self.region_select_btn.setEnabled(False)
		self.compute_binary_segmentation_btn.setEnabled(False)

		# disable and uncheck radio buttons
		self.preview_mode_radio_btn.setChecked(True)
		self.compute_mode_radio_btn.setChecked(False)
		self.preview_mode_radio_btn.setEnabled(False)
		self.compute_mode_radio_btn.setEnabled(False)


		# update mode gui
		self.update_mode_gui()
	


	def set_data_loaded_state(self):

		'''
		sets state for when data is loaded

		'''

		self.region_select_btn.setEnabled(True)
		self.compute_binary_segmentation_btn.setEnabled(True)

		# set timepoint selector range bounds
		self.timepoint_selector.set_range_bounds(1, self.main_widget.num_timepoints())

		# set to preview mode
		self.preview_mode_radio_btn.setChecked(True)
		self.compute_mode_radio_btn.setChecked(False)
		self.preview_mode_radio_btn.setEnabled(True)
		self.compute_mode_radio_btn.setEnabled(True)

		# update mode gui
		self.update_mode_gui()




	def keyboard_shortcuts_button_clicked(self):

		'''
		list available keyboard shortcuts
		'''

		msg = QMessageBox(self)
		msg.setIcon(QMessageBox.Information)
		msg.setText(dedent("""
				After accepting the binary segmentation, you can edit it with the napari paint tools. Make sure 'Correction Mode' is checked and you're on the binary segmentation layer. 
				
				- Toggle between paint and erase modes: press 'B'
				- Paint mode: press 'P' (built-in napari)
				- Erase mode: press 'E' (built-in napari)
					 
				Further details available in the User Guide!
			""").strip())
		msg.exec()
		return



	def binary_segmentation_painted_callback(self):

		'''
		callback for when binary segmentation layer is painted

		'''

		# if seg doesnt exist then save binary segmentation
		# and update stored binary segmentation
		if self.main_widget.seg is None:

			# store binary segmentation
			self.main_widget.datasets[self.main_widget.current_dataset_name]['binary segmentation'] = self.main_widget.get_layer('binary segmentation').data

			# save binary segmentation
			self.main_widget.save_binary_segmentation() 

			return

		# add to binary labels updated set
		current_timepoint_id = self.main_widget.current_timepoint_id()
		self.main_widget.seg.modified_timepoints['binary segmentation'].add(current_timepoint_id)

		# update display
		self.main_widget.get_widget('Modified Timepoints').update()


	def reset_preview_models(self):

		'''
		reset preview models

		'''

		# remove region
		if self.main_widget.layer_exists('region selector - binary segmentation'):
			self.main_widget.remove_layer('region selector - binary segmentation')

		# get layer names
		layer_names = [layer.name for layer in self.main_widget.viewer.layers]

		# remove layers
		for layer_name in layer_names:
			if 'preview models - ' in layer_name:
				self.main_widget.remove_layer(layer_name)

		# overlay mode
		self.main_widget.viewer.grid.enabled = False

		self.main_widget.deselect_all_layers()



	def mouse_moved(self, viewer, event):

		'''
		viewer timepoint updated

		'''

		# get position of cursor
		x, y = event.pos

	

		# if in model test mode update model tooltip
		if self.in_preview_models_mode():
			self.update_model_tooltip(x, y)
		else:
			self.tooltip.hide()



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


	def cursor_position_valid(self, x, y):

		'''
		checks if cursor position is valid

		'''
		_, image_height, image_width = self.main_widget.image_shape()

		return (0 <= x < image_width) and (0 <= y < image_height)


	def update_model_tooltip(self, x, y):

		'''
		update model tooltip
	
		'''


		# get layer coordinates are above
		layer_name = self.main_widget.grid_mode_canvas_coordinates_to_layer_name(x,y)

		if layer_name is None:
			self.tooltip.hide()
			return
		
		# make sure model layer is a model preview layer
		if 'preview models - ' not in layer_name:
			self.tooltip.hide()
			return
	
		# get tooltip text
		tooltip_text = layer_name.removeprefix('preview models - ')

		# compute size
		fm = self.tooltip.fontMetrics()
		width = fm.horizontalAdvance(tooltip_text) + 10  # padding
		height = fm.height() + 6

		# set tooltip
		self.set_tooltip(tooltip_text, width, height)

		
		

	def loaded_model_names(self):

		'''
		get loaded model names

		'''

		return [self.model_selector_cbox.itemText(i) for i in range(self.model_selector_cbox.count())]


	def in_preview_models_mode(self):

		'''
		true if in model test mode

		'''

		return self.preview_mode_radio_btn.isChecked()
	

	def preview_models(self):

		'''
		preview models

		'''


		# if any preview model layer exists then dont allow
		# to preview again
		if any(['preview models' in layer.name for layer in self.main_widget.viewer.layers]):
			msg_text = 'Preview model layers are still in the viewer. Please press the reset button first.'
			msg = QMessageBox(self)
			msg.setText(msg_text)
			msg.exec()
			return

		# get timepoint
		timepoint_id = int(self.timepoint_selector.parse_range()[0])

		# get region mask if one exists
		region_mask = self.get_region_mask(layer_name='region selector - binary segmentation')

		# get all model names 
		model_names = self.preview_models_selector.checkboxes_selected()

		# must select models names
		if len(model_names) == 0:
			msg = QMessageBox(self)
			msg.setText('No models selected to preview. Please select at least one model!')
			msg.exec()
			return

		# ask user if they are sure they want to preview
		region_selected_string = 'True' if self.main_widget.layer_exists('region selector - binary segmentation') else 'Entire Frame'
		models_string = ', '.join(sorted(model_names))
		reply = QMessageBox.question(
			self,
			'Compute Binary Segmentation Prediction',
			f'Are you sure you want to preview the binary segmentation for the following models, timepoint, and region? This will NOT overwrite any current binary segmentation.\n\nModels: {models_string}\n\nTimepoint: {timepoint_id}\n\nRegion Selected: {region_selected_string}',
			QMessageBox.Yes | QMessageBox.No,
			QMessageBox.No
		)

		# remove layer and do nothing if not accepted
		if reply == QMessageBox.No:
			if self.main_widget.layer_exists('region selector - binary segmentation'):
				self.main_widget.remove_layer('region selector - binary segmentation')
			return


		# set up progress bar
		self.main_widget.get_widget('Progress Bar').prepare(
			min_val=0,
			max_val=len(model_names),
			process=f'Test All Models'
		)

		# send one timepoint through all modes
		self.preview_models_predictions = []
		self.preview_model_names = []
		error_messages = []
		for model_idx, model_name in enumerate(sorted(model_names, reverse=True)):

			# update progress bar
			self.main_widget.get_widget('Progress Bar').set_value(model_idx)
			self.main_widget.get_widget('Progress Bar').set_text(f'preview models - {model_name} - {model_idx+1}/{len(model_names)}')

			# try to compute segmentation prediction
			# if fails dont do anything
			try: 
				prediction = self.compute_segmentation(
					model_name=model_name,
					timepoint_indices=[timepoint_id-1],
					region_mask=region_mask,
					progress_bar=False
				)	
			except Exception as e:
				error_messages.append(f'{model_name}: {e}')
			
			else:

				# only one timepoint predicted
				prediction = prediction[0]

				# store prediction
				self.preview_models_predictions.append(prediction)
				self.preview_model_names.append(model_name)

		# create layer for each model
		is_binary_prediction_list = []
		for model_name, prediction in zip(self.preview_model_names, self.preview_models_predictions):

			# see if probabilities predicted
			unique_predicted_values = np.unique(prediction)
			is_binary_prediction_list.append(np.all(np.isin(unique_predicted_values, [0, 1])))


			# create layer
			n_timepoints, height, width = self.main_widget.image_shape()
			prediction_layer = napari.layers.Labels(
				np.zeros(shape=(height, width)).astype(int),
				opacity=1, 
				colormap={2:self.main_widget.configs['binary_segmentation']['prediction_color']},
				name=f'preview models - {model_name}'
			)


			# set data and give value of 2 for prediction
			prediction_layer.data = (prediction > .5) * 2
	
			# insert layer
			self.main_widget.add_layer_to_viewer(
				layer=prediction_layer,
				position='above',
				relative_position_layer_name='raw'	
			)


		# change grid shape based on number of layers
		num_layers = len(self.main_widget.viewer.layers)
		grid_size = math.ceil(math.sqrt(num_layers))
		self.main_widget.viewer.grid.shape = (grid_size, grid_size)


		# Set to grid layout
		self.main_widget.viewer.grid.enabled = True

		# reset progress bar
		self.main_widget.get_widget('Progress Bar').reset()

		# deselect all layers
		self.main_widget.deselect_all_layers()

		# remove region selector
		if self.main_widget.layer_exists('region selector - binary segmentation'):
			self.main_widget.remove_layer('region selector - binary segmentation')



		# error messages
		if len(error_messages) > 0:
			msg = QMessageBox(self)
			compiled_messages = '\n'.join(error_messages)
			msg.setText(f'Preview models completed with the following errors.\n\n{compiled_messages}')
			msg.exec()
		else:
			msg = QMessageBox(self)
			msg.setText(f'Preview models completed!')
			msg.exec()


		# display dialog for adjustments 
		self.adjust_binary_segmentation_dialog = QDialog(self)
		self.adjust_binary_segmentation_dialog.setWindowTitle('Adjust Binary Segmentation Previews')
		layout = QVBoxLayout(self.adjust_binary_segmentation_dialog)

	

		# threshold slider
		h_layout = QHBoxLayout()
		self.threshold_slider = QSlider(Qt.Horizontal)
		self.threshold_slider.sliderReleased.connect(self.threshold_slider_released)
		self.threshold_slider.valueChanged.connect(self.update_threshold_slider_label)
		self.threshold_slider_label = QLabel('.50')
		self.threshold_slider_label.setAlignment(Qt.AlignCenter)
		self.threshold_slider_label.setStyleSheet("border: 1px")
		label = QLabel('Threshold:')
		self.threshold_slider_help_btn = QPushButton('?')
		self.threshold_slider_help_btn.setFixedWidth(20)
		self.threshold_slider_help_btn.clicked.connect(self.threshold_slider_help_btn_clicked)
		label.setFixedWidth(70)
		self.threshold_slider_label.setFixedWidth(60)

		self.threshold_slider_label.setStyleSheet("""
			border: 2px solid white;   /* white outline */
			border-radius: 3px;        /* optional rounded corners */
			color: white;              /* text color */
			padding: 2px;              /* spacing between text and border */
		""")

		h_layout.addWidget(label)
		h_layout.addWidget(self.threshold_slider)
		h_layout.addWidget(self.threshold_slider_label)
		h_layout.addWidget(self.threshold_slider_help_btn)
		
		# only add to layout if not a binary prediction (predicts probabilities)
		if not all(is_binary_prediction_list):	
			layout.addLayout(h_layout)
	

		# morphological operations
		h_layout = QHBoxLayout()
		self.morphological_operation_combobox = QComboBox()
		self.morphological_operation_combobox.addItems(['dilate', 'erode', 'skeletonize'])
		self.apply_morphological_operation_btn = QPushButton('Apply')
		self.apply_morphological_operation_btn.clicked.connect(self.apply_morphological_operation_btn_clicked)
		self.morphological_operation_help_btn = QPushButton('?')
		self.morphological_operation_help_btn.clicked.connect(self.morphological_operation_help_btn_clicked)
		self.morphological_operation_help_btn.setFixedWidth(20)
		self.morphological_operation_combobox.setMinimumWidth(120)
		label = QLabel('Morphological Operations:')
		label.setFixedWidth(170)
		self.apply_morphological_operation_btn.setFixedWidth(85)
		h_layout.addWidget(label)
		h_layout.addWidget(self.morphological_operation_combobox)
		h_layout.addWidget(self.morphological_operation_help_btn)
		h_layout.addWidget(self.apply_morphological_operation_btn)
		layout.addLayout(h_layout)

		self.apply_morphological_operation_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		# reset binary segmentation prediction
		h_layout = QHBoxLayout()
		self.reset_binary_segmentation_prediction_btn = QPushButton('Reset Binary Segmentation Previews')
		self.reset_binary_segmentation_prediction_btn.clicked.connect(self.reset_binary_segmentation_prediction_btn_clicked)
		self.reset_binary_segmentation_prediction_help_btn = QPushButton('?')
		self.reset_binary_segmentation_prediction_help_btn.setFixedWidth(20)
		self.reset_binary_segmentation_prediction_help_btn.clicked.connect(self.reset_binary_segmentation_prediction_help_btn_clicked)
		h_layout.addWidget(self.reset_binary_segmentation_prediction_btn)
		h_layout.addWidget(self.reset_binary_segmentation_prediction_help_btn)
		layout.addLayout(h_layout)


		# accept and reject buttons
		btn_layout = QHBoxLayout()
		exit_btn = QPushButton("Exit Preview Binary Segmentation Mode")
		btn_layout.addWidget(exit_btn)
		layout.addLayout(btn_layout)
		exit_btn.setStyleSheet("""
			QPushButton {
			    background-color: #573b3b;
			}
			QPushButton:hover {
			    background-color: #6e4d4d;
			}
		""") 

		exit_btn.clicked.connect(self.exit_preview_mode_btn_clicked)
		self.adjust_binary_segmentation_dialog.rejected.connect(self.exit_preview_mode_btn_clicked)

		# reset slider
		self.reset_slider()


		# deactivates widget
		self.deactivate_widget()

		# show the dialog
		self.adjust_binary_segmentation_dialog.show()




	def _viewer_timepoint_updated(self):

		'''
		viewer timepoint updated

		'''

		pass


	def get_timepoints(self, indices=False):

		'''
		get timepoints from timepoints line edit

		'''

		# parse timepoint ids
		timepoints = self.timepoint_selector.parse_range()


		# convert to indices
		if indices:
			timepoints = [timepoint-1 for timepoint in timepoints]

		return timepoints

	def region_select_btn_clicked(self):

		'''
		create region select layer

		'''

		# dont show layer twice
		if self.main_widget.layer_exists('region selector - binary segmentation'):
			msg = QMessageBox(self)
			msg.setText('Region selector shapes layer already exists!')
			msg.exec()
			return

		# create shapes field layer
		shapes_layer = napari.layers.Shapes(
			name='region selector - binary segmentation',
			opacity=.25
		)

		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			layer=shapes_layer,
			position='top',
		)


	def reset_binary_segmentation_prediction_btn_clicked(self):

		'''
		reset binary segmentation prediction

		'''

		# reset the slider
		self.reset_slider()

		# adjust binary segmentation prediction
		if self.in_preview_models_mode():
			self.adjust_binary_segmentation_previews(operation='reset')
		else:
			self.adjust_binary_segmentation_prediction(operation='reset')




	def update_threshold_slider_label(self):

		'''
		update threshold slider label

		'''

		threshold_value = self.get_threshold()

		# convert to formatted string
		dec_num = Decimal(str(threshold_value))
    
		# Check the number of decimal places
		if -dec_num.as_tuple().exponent > 3:
			display_value =  f"{threshold_value:.3e}"
		else:
			display_value = f"{threshold_value:.3f}"

		self.threshold_slider_label.setText(display_value)



	def load_models_btn_clicked(self):

		'''
		load models button clicked
		
		'''


		# ask user for directory name
		models_dir = QFileDialog.getExistingDirectory(self, "Choose Directory", "")

		if models_dir == '':
			return

		# load model names
		self.load_models(models_dir)



	def exit_preview_mode_btn_clicked(self):

		'''
		exit preview mode

		'''

		# reset preview models
		self.reset_preview_models()

		# set all layers visible
		self.main_widget.set_all_layers_visible()


		# close the dialog
		self.adjust_binary_segmentation_dialog.close()

		# activate widget
		self.activate_widget()


	
	def reject_segmentation_btn_clicked(self):

		'''
		reject

		'''

		# ignore callback
		if self.ignore_adjust_binary_segmentation_reject_callback:
			return

		# remove binary segmentation prediction
		if self.main_widget.layer_exists('binary segmentation prediction'):
			self.main_widget.remove_layer('binary segmentation prediction')

		# remove region selector layer
		if self.main_widget.layer_exists('region selector - binary segmentation'):
			self.main_widget.remove_layer('region selector - binary segmentation')

		# remove region selector layer
		if self.main_widget.layer_exists('region selector - adjust binary segmentation prediction'):
			self.main_widget.remove_layer('region selector - adjust binary segmentation prediction')


		# set all layers visible
		self.main_widget.set_all_layers_visible()


		# close the dialog
		self.ignore_adjust_binary_segmentation_reject_callback = True
		self.adjust_binary_segmentation_dialog.close()
		self.ignore_adjust_binary_segmentation_reject_callback = False

		# activate widget
		self.activate_widget()

		# message user
		msg_text = 'Binary segmentation prediction rejected!'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec()





	def is_prediction_available(self):

		'''
		true if the binary segmentation prediction layer exists and
		was computed for the current dataset
			- compares the dataset itself because the name can be changed

		'''

		current_dataset = self.main_widget.datasets.get(self.main_widget.current_dataset_name)

		return (
			self.main_widget.layer_exists('binary segmentation prediction') and
			current_dataset is not None and
			current_dataset is self.prediction_dataset
		)


	def close_unavailable_prediction(self, batch_mode=False):

		'''
		closes the adjust dialog when the prediction no longer exists
		(e.g. the dataset was changed or the layer was deleted)
			- nothing is saved

		'''

		print('binary segmentation prediction no longer available...')

		# remove region selector layer
		if self.main_widget.layer_exists('region selector - adjust binary segmentation prediction'):
			self.main_widget.remove_layer('region selector - adjust binary segmentation prediction')

		# set all layers visible
		self.main_widget.set_all_layers_visible()

		# close the dialog
		self.ignore_adjust_binary_segmentation_reject_callback = True
		self.adjust_binary_segmentation_dialog.close()
		self.ignore_adjust_binary_segmentation_reject_callback = False

		# activate widget
		self.activate_widget()

		# message user
		if not batch_mode:
			msg = QMessageBox(self)
			msg.setText('The binary segmentation prediction is no longer available because the dataset was changed or the prediction layer was deleted. Nothing was saved.')
			msg.exec()


	def accept_segmentation_btn_clicked(self, batch_mode=False):

		'''
		accept binary segmentation

		'''

		print('accept binary segmentation...')

		# make sure prediction still exists for the current dataset
		# before anything is modified or saved
		if not self.is_prediction_available():
			self.close_unavailable_prediction(batch_mode=batch_mode)
			return

		# get dataset name and the timepoints the prediction was computed for
		# dont use the timepoint selector because it can change after
		# the prediction is computed (e.g. "current" follows the viewer)
		dataset_name = self.main_widget.current_dataset_name
		timepoints = [t_idx + 1 for t_idx in self.timepoint_indices]


		# remove region selector layer
		if self.main_widget.layer_exists('region selector - adjust binary segmentation prediction'):
			self.main_widget.remove_layer('region selector - adjust binary segmentation prediction')


	
		# different behavior if seg already exists or not
		if self.main_widget.seg is None:

			# if binary segmentation is not in datasets dict then need to create
			# this will occur the first time binary segmentation
			if self.main_widget.datasets[dataset_name]['binary segmentation'] is None:
				self.main_widget.datasets[dataset_name]['binary segmentation'] = np.zeros(shape=self.main_widget.image_shape()).astype(np.uint8)
				self.main_widget.save_binary_segmentation() 

			# for each timepoint save in datasets dict
			# dont override 
			for t in timepoints:

				new_binary_segmentation = self.main_widget.get_layer('binary segmentation prediction').data[t-1].astype(np.uint8)

				# skeletonize
				new_binary_segmentation = skeletonize(new_binary_segmentation).astype(np.uint8)

				new_binary_segmentation[new_binary_segmentation > 0] = 1
				self.main_widget.datasets[dataset_name]['binary segmentation'][t-1] = new_binary_segmentation
	

			# save binary segmentation only for timepoints computed
			self.main_widget.save_binary_segmentation(timepoints=timepoints)

			# display binary segmentation
			self.main_widget.display_binary_segmentation(source='accept binary segmentation')

		else:

			# take the entire new binary segmentation prediction
			new_binary_segmentation = self.main_widget.get_layer('binary segmentation prediction').data
			new_binary_segmentation[new_binary_segmentation > 0] = 1

			# allocate output
			skeleton_binary_seg = np.zeros_like(new_binary_segmentation, dtype=bool)

			# skeletonize each timepoint
			for t in range(skeleton_binary_seg .shape[0]):
				skeleton_binary_seg[t] = skeletonize(new_binary_segmentation[t])
			new_binary_segmentation = skeleton_binary_seg

			# update binary segmentation for timepoint from prediction layer
			# this will automatically save the updated binary segmentation
			self.main_widget.seg.update_from_binary_segmentation(
				timepoints=timepoints,
				binary_segmentation=new_binary_segmentation,
				track=self.main_widget.tracking_mode(),
				update_node_edge=self.main_widget.node_edge_mode(),
				progress_bar=True,
			)

			# display layers
			self.main_widget.display_binary_segmentation(source='accept binary segmentation')
			self.main_widget.display_instance_segmentation(source='computed binary segmentation')
			if self.main_widget.node_edge_mode():
				self.main_widget.display_node_edge_segmentation(source='computed binary segmentation')



		# remove prediction layer
		self.main_widget.remove_layer('binary segmentation prediction')

		# set all layers visible
		self.main_widget.set_layers_visible()

		# segmentation corrected
		self.main_widget.call_widgets_segmentation_corrected()

		# display message
		if not batch_mode:
			msg = QMessageBox(self)
			msg.setText(f'Accepted binary segmentation!')
			msg.exec()


		# activate widget
		self.activate_widget()

		# close the dialog
		self.ignore_adjust_binary_segmentation_reject_callback = True
		self.adjust_binary_segmentation_dialog.close()
		self.ignore_adjust_binary_segmentation_reject_callback = False



	def get_threshold(self):

		'''
		returns threshold compute from threshold bounds

		'''

		min_threshold = 0
		max_threshold = 1

		return (max_threshold - min_threshold) * self.threshold_slider.value()/1000 + min_threshold
	

	def region_mask_exists(self, layer_name):

		'''
		check if binary seg region layer exists
		'''

		return self.main_widget.layer_exists(layer_name)


	def get_region_mask(self, layer_name):

		'''
		gets region mask 

		'''

		# image shape
		num_timepoints, timepoint_height, timepoint_width = self.main_widget.image_shape()

		# no regions
		if not self.main_widget.layer_exists(layer_name):
			return np.ones(shape=(timepoint_height, timepoint_width)).astype(bool)

		# get layer
		binary_seg_region_layer = self.main_widget.get_layer(layer_name)
			
		if len(binary_seg_region_layer.data) == 0:
			shape_mask = np.ones(shape=(timepoint_height, timepoint_width)).astype(bool)
		else:
			shape_masks = binary_seg_region_layer.to_masks(mask_shape=(timepoint_height, timepoint_width))
			shape_mask = np.logical_or.reduce(shape_masks, axis=0)

		return shape_mask


		


	def threshold_slider_released(self):

		'''
		slider released

		'''

		# adjust binary segmentation prediction
		if self.in_preview_models_mode():
			self.adjust_binary_segmentation_previews(operation='threshold')
		else:
			self.adjust_binary_segmentation_prediction(operation='threshold')





	def reset_slider(self):

		'''
		reset slider

		'''

		self.threshold_slider.setMinimum(0)
		self.threshold_slider.setMaximum(1000)
		self.threshold_slider.setValue(500)
		self.threshold_slider.setTickInterval(1)


	def create_binary_segmentation_prediction_layer(self):

		'''
		creates binary segmentation prediction layer

		'''

		# create empty layer
		prediction_layer = napari.layers.Labels(
			np.zeros_like(self.main_widget.get_raw_data_segmentation_channel()).astype(int), 
			colormap={
				1:self.main_widget.configs['binary_segmentation']['color'], 
				2:self.main_widget.configs['binary_segmentation']['prediction_color']
			},
			name='binary segmentation prediction'
		)


		# insert layer
		self.main_widget.add_layer_to_viewer(
			layer=prediction_layer,
			position='above',
			relative_position_layer_name='binary segmentation'	
		)



		# keep track of prediction probabilities
		self.prediction_probabilities = np.zeros_like(self.main_widget.get_raw_data_segmentation_channel()).astype(float)

		# deactivate layer
		self.main_widget.set_labels_layer_enabled('binary segmentation prediction', False)



	def compute_segmentation(
		self,
		model_name,
		timepoint_indices,
		region_mask,
		progress_bar=True
	):

		'''
		computes segmentation

		'''

		# get raw data
		raw_data = self.main_widget.get_raw_data_segmentation_channel()

		# crop raw data by region mask so that if computing
		# for a small region then not sending a large image for prediction
		# which can take a long time
		dilated_region_mask = ndimage.binary_dilation(region_mask, iterations=5)
		dilated_region_mask_coords = np.argwhere(dilated_region_mask)
		y_min, x_min = dilated_region_mask_coords.min(axis=0)
		y_max, x_max = dilated_region_mask_coords.max(axis=0)
		raw_data_cropped = raw_data[timepoint_indices, y_min:y_max+1, x_min:x_max+1]

		# get model info
		if model_name in self.default_models:
			model_type = self.default_models[model_name]['type']
		else:
			model_type = self.loaded_models[model_name]['type']
		
		# compute prediction for default models
		if model_type in ['cellpose', 'custom cellpose']:
			predicted_region = self.predict_cellpose_model(
				raw_data_cropped, 
				model_name, 
				progress_bar=progress_bar
			)
		elif model_type == 'cellsam':
			predicted_region = self.predict_cellsam_model(
				raw_data_cropped, 
				model_name, 
				progress_bar=progress_bar
			)
		elif model_type == 'microsam':
			predicted_region = self.predict_microsam_model(
				raw_data_cropped, 
				model_name, 
				progress_bar=progress_bar
			)
		else:
			predicted_region = self.predict_custom_model(
				raw_data_cropped,
				model_name, 
				progress_bar=progress_bar
			)


		# place prediction back in larger frame
		num_timepoints, timepoint_height, timepoint_width = self.main_widget.image_shape()
		prediction = np.zeros(shape=(len(timepoint_indices), timepoint_height, timepoint_width)).astype(float)
		prediction[:, y_min:y_max+1, x_min:x_max+1] = predicted_region
		prediction[:, ~region_mask] = 0

		return prediction

	def is_valid_segmentation_model(self, model_name):

		'''
		checks if model is valid

		'''

		return (model_name in self.loaded_models) or (model_name in self.default_models)

	def deactivate_widget(self):

		'''
		deactivates widget
	
		'''

		self.preview_models_selector.setEnabled(False)
		self.preview_mode_radio_btn.setEnabled(False)
		self.compute_mode_radio_btn.setEnabled(False)
		self.model_selector_cbox.setEnabled(False)
		self.timepoint_selector.setEnabled(False)
		self.region_select_btn.setEnabled(False)
		self.compute_binary_segmentation_btn.setEnabled(False)
		self.load_models_btn.setEnabled(False)
		self.reset_models_btn.setEnabled(False)

		# dont allow the dataset to be changed
		self.main_widget.get_widget('Data Loader').set_dataset_controls_locked(True)

	def activate_widget(self):

		'''
		activates widget
	
		'''

		self.preview_models_selector.setEnabled(True)
		self.preview_mode_radio_btn.setEnabled(True)
		self.compute_mode_radio_btn.setEnabled(True)
		self.model_selector_cbox.setEnabled(True)
		self.timepoint_selector.setEnabled(True)
		self.region_select_btn.setEnabled(True)
		self.compute_binary_segmentation_btn.setEnabled(True)
		self.load_models_btn.setEnabled(True)
		self.reset_models_btn.setEnabled(True)

		# allow the dataset to be changed
		self.main_widget.get_widget('Data Loader').set_dataset_controls_locked(False)

		self.update_mode_gui()


	def compute_binary_segmentation(self, batch_mode=False):

		'''
		compute binary segmentation button clicked

		'''

		# if binary segmentation prediction layer exists already then do nothing
		if self.main_widget.layer_exists('binary segmentation prediction'):
			msg_text = 'A binary segmentation prediction layer already exists. You must first accept or reject the current binary segmentation prediction before computing another one.'
			msg = QMessageBox(self)
			msg.setText(msg_text)
			msg.exec()
			return

		# get region mask if one exists
		region_mask = self.get_region_mask(layer_name='region selector - binary segmentation')

		# get inputs
		model_name = self.model_selector_cbox.currentText()

		# ask user if they are sure they want to compute binary segmentation
		# this can take a long time
		region_selected_string = 'True' if self.main_widget.layer_exists('region selector - binary segmentation') else 'Entire Frame'
		reply = QMessageBox.question(
			self,
			'Compute Binary Segmentation Prediction',
			f'Are you sure you want to compute the binary segmentation for the following model, timepoints, and region? This will NOT overwrite any current binary segmentation. You will have an opportunity to accept or reject the predicted binary segmentation after it has been computed. \n\nModel: {model_name}\n\nTimepoints: {utils.compress_integer_list(self.get_timepoints())}\n\nRegion Selected: {region_selected_string}',
			QMessageBox.Yes | QMessageBox.No,
			QMessageBox.No
		)

		# remove layer and do nothing if not accepted
		if reply == QMessageBox.No:
			if self.main_widget.layer_exists('region selector - binary segmentation'):
				self.main_widget.remove_layer('region selector - binary segmentation')
			return

		# get timepoint indices
		timepoint_indices = self.get_timepoints(indices=True)

		# compute segmentation
		try:
			prediction = self.compute_segmentation(
				model_name=model_name,
				timepoint_indices=timepoint_indices,
				region_mask=region_mask,
				progress_bar= not batch_mode
			)
		except Exception as e:
			print(f'{model_name} error: {e}')
		
			msg = QMessageBox(self)
			msg.setText(f'{model_name} segmentation failed: {e}')
			msg.exec()

			# reset progress bar
			if not batch_mode:
				self.main_widget.get_widget('Progress Bar').reset()
			return


		# no timepoints computed
		if len(timepoint_indices) == 0:
			msg = QMessageBox(self)
			msg.setText("Segmentation was not computed for any timepoints!")
			msg.exec()
			return

		# deactivates widget
		self.deactivate_widget()

		# see if probabilities predicted
		unique_predicted_values = np.unique(prediction)
		is_binary_prediction = np.all(np.isin(unique_predicted_values, [0, 1]))

		# create binary segmentation prediction layer
		self.create_binary_segmentation_prediction_layer()

		# remove region selector
		if self.main_widget.layer_exists('region selector - binary segmentation'):
			self.main_widget.remove_layer('region selector - binary segmentation')

		# store the region mask and the timepoint indices that were used
		# so that when making updates will know which pixels to modify
		self.region_mask = region_mask
		self.timepoint_indices = timepoint_indices

		# store the dataset the prediction was computed for
		self.prediction_dataset = self.main_widget.datasets[self.main_widget.current_dataset_name]


		# store predictions
		self.prediction_probabilities[timepoint_indices] = prediction

		# display binary segmentation for timepoints
		# if previous binary segmentation exists then give label 2 to those
		prediction_prob_layer = self.main_widget.get_layer('binary segmentation prediction')

		# start with old layer
		# previous segmentation  should be given values of 1
		if self.main_widget.layer_exists('binary segmentation'):
			prediction_prob_layer.data = copy.deepcopy(self.main_widget.get_layer('binary segmentation').data)
	
		# new prediction should be given label value of 2
		for t_idx in timepoint_indices:
			prob_values =  (self.prediction_probabilities[t_idx][region_mask] > .5) * 2
			prediction_prob_layer.data[t_idx][region_mask] = prob_values

		# refresh layer
		prediction_prob_layer.refresh()

		# hide other layer if processed
		# but dont hide binary segmentation
		if self.main_widget.layer_exists('binary segmentation'):
			if self.main_widget.layer_exists('node-edge segmentation'): self.main_widget.get_layer('node-edge segmentation').visible = False
			if self.main_widget.layer_exists('instance segmentation'): self.main_widget.get_layer('instance segmentation').visible = False
			if self.main_widget.layer_exists('binary segmentation'): self.main_widget.get_layer('binary segmentation').visible = False


		# inform user binary segmentation prediction computed
		msg_text = f'A binary segmentation prediction has been computed and displayed in {self.main_widget.configs["binary_segmentation"]["prediction_color"]} in the viewer for the selected regions (the entire frame if no regions were selected). If a previous binary segmentation existed it will be displayed in {self.main_widget.configs["binary_segmentation"]["color"]}.\n\nAfter closing this message, a dialog box will appear with tools to adjust the binary segmentation prediction. Only the new predicted binary segmentation in {self.main_widget.configs["binary_segmentation"]["prediction_color"]} will be allowed to be adjusted.\n\nAfter adjusting the binary segmentation prediction you can choose to either accept or reject the binary segmentation prediction.'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec()


		# display dialog for adjustments 
		self.adjust_binary_segmentation_dialog = QDialog(self)
		self.adjust_binary_segmentation_dialog.setWindowTitle('Adjust Binary Segmentation Prediction')
		layout = QVBoxLayout(self.adjust_binary_segmentation_dialog)

	

		# threshold slider
		h_layout = QHBoxLayout()
		self.threshold_slider = QSlider(Qt.Horizontal)
		self.threshold_slider.sliderReleased.connect(self.threshold_slider_released)
		self.threshold_slider.valueChanged.connect(self.update_threshold_slider_label)
		self.threshold_slider_label = QLabel('.50')
		self.threshold_slider_label.setAlignment(Qt.AlignCenter)
		self.threshold_slider_label.setStyleSheet("border: 1px")
		label = QLabel('Threshold:')
		self.threshold_slider_help_btn = QPushButton('?')
		self.threshold_slider_help_btn.setFixedWidth(20)
		self.threshold_slider_help_btn.clicked.connect(self.threshold_slider_help_btn_clicked)
		label.setFixedWidth(70)
		self.threshold_slider_label.setFixedWidth(60)

		self.threshold_slider_label.setStyleSheet("""
			border: 2px solid white;   /* white outline */
			border-radius: 3px;        /* optional rounded corners */
			color: white;              /* text color */
			padding: 2px;              /* spacing between text and border */
		""")

		h_layout.addWidget(label)
		h_layout.addWidget(self.threshold_slider)
		h_layout.addWidget(self.threshold_slider_label)
		h_layout.addWidget(self.threshold_slider_help_btn)
		
		# only add to layout if not a binary prediction (predicts probabilities)
		if not is_binary_prediction:	
			layout.addLayout(h_layout)
	

		# morphological operations
		h_layout = QHBoxLayout()
		self.morphological_operation_combobox = QComboBox()
		self.morphological_operation_combobox.addItems(['dilate', 'erode', 'skeletonize'])
		self.apply_morphological_operation_btn = QPushButton('Apply')
		self.apply_morphological_operation_btn.clicked.connect(self.apply_morphological_operation_btn_clicked)
		self.morphological_operation_help_btn = QPushButton('?')
		self.morphological_operation_help_btn.clicked.connect(self.morphological_operation_help_btn_clicked)
		self.morphological_operation_help_btn.setFixedWidth(20)
		self.morphological_operation_combobox.setMinimumWidth(120)
		label = QLabel('Morphological Operations:')
		label.setFixedWidth(170)
		self.apply_morphological_operation_btn.setFixedWidth(85)
		h_layout.addWidget(label)
		h_layout.addWidget(self.morphological_operation_combobox)
		h_layout.addWidget(self.morphological_operation_help_btn)
		h_layout.addWidget(self.apply_morphological_operation_btn)
		layout.addLayout(h_layout)

		self.apply_morphological_operation_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		# reset binary segmentation prediction
		h_layout = QHBoxLayout()
		self.reset_binary_segmentation_prediction_btn = QPushButton('Reset Binary Segmentation Prediction')
		self.reset_binary_segmentation_prediction_btn.clicked.connect(self.reset_binary_segmentation_prediction_btn_clicked)
		self.reset_binary_segmentation_prediction_help_btn = QPushButton('?')
		self.reset_binary_segmentation_prediction_help_btn.setFixedWidth(20)
		self.reset_binary_segmentation_prediction_help_btn.clicked.connect(self.reset_binary_segmentation_prediction_help_btn_clicked)
		h_layout.addWidget(self.reset_binary_segmentation_prediction_btn)
		h_layout.addWidget(self.reset_binary_segmentation_prediction_help_btn)
		layout.addLayout(h_layout)

		layout.addWidget(SeparatorWidget())


		# accept and reject buttons
		btn_layout = QHBoxLayout()
		accept_btn = QPushButton("Accept Binary Segmentation Prediction")
		reject_btn = QPushButton("Reject")
		btn_layout.addWidget(accept_btn, 75)
		btn_layout.addWidget(reject_btn, 25)
		layout.addLayout(btn_layout)

		accept_btn.setStyleSheet("""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		reject_btn.setStyleSheet("""
			QPushButton {
			    background-color: #573b3b;
			}
			QPushButton:hover {
			    background-color: #6e4d4d;
			}
		""") 

		# button connections
		accept_btn.clicked.connect(self.accept_segmentation_btn_clicked)
		reject_btn.clicked.connect(self.reject_segmentation_btn_clicked)
		self.adjust_binary_segmentation_dialog.rejected.connect(self.reject_segmentation_btn_clicked)

		# reset slider
		self.reset_slider()

		# show the dialog
		self.adjust_binary_segmentation_dialog.show()



	def threshold_slider_help_btn_clicked(self):

		'''
		threshold slider help btn

		'''


		msg_text = f'For models that predict probabilities for each pixel, pixels with a predicted probability greater than the threshold will be considered signal and those with a predicted probability less than or equal to the threshold will be considered background.'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec_()


	def predict_custom_model(
		self, 
		data, 
		model_name, 
		progress_bar=False
	):

		'''
		predict custom model

		'''

		# get the model 
		model = self.loaded_models[model_name]['model']

		# set device to cpu
		torch_device = torch.device('cpu')		

		# place model in eval mode
		model.eval()

		# predict
		stack = Stack(
			raw_data=data, 
			device=torch_device, 
			progress_bar_widget=self.main_widget.get_widget('Progress Bar'),
			display_progress_bar=progress_bar
		)

		# perform prediction for timepoints
		prediction = stack.predict(model=model)

		return prediction
	

	def predict_cellsam_model(self, data, model_name, progress_bar=False):

		'''
		predict using cellSAM
		'''

		# add third channel to raw data
		raw_data = data[:,:,:,np.newaxis]

		# prepare progress bar
		if progress_bar:		
			self.main_widget.get_widget('Progress Bar').prepare(
				min_val=0,
				max_val=len(raw_data),
				process=f'Compute Binary Segmentation Prediction (CellSAM)'
			)

		# store prediction
		prediction = []

		# only predict on timepoint indices
		for i, data_timepoint in enumerate(raw_data, start=1):

			# set progress bar value
			if progress_bar:
				self.main_widget.get_widget('Progress Bar').set_text(f'Compute Binary Segmentation Prediction (CellSAM) - Timepoint {i}/{len(raw_data)}')	
				self.main_widget.get_widget('Progress Bar').set_value(i)

			# parameters
			bbox_threshold = self.main_widget.configs['cellsam']['bbox_threshold']

			# predict mask
			masks, _, _ = cellSAM.segment_cellular_image(
				data_timepoint,
				model=cellSAM.get_model(model_name),
				bbox_threshold=bbox_threshold,
			)

			# convert to outline
			timepoint_prediction = self.masks_to_outlines(masks)

			prediction.append(timepoint_prediction)

		# reset progress bar
		if progress_bar:
			self.main_widget.get_widget('Progress Bar').reset()

		return np.array(prediction)


	def predict_microsam_model(self, data, model_name, progress_bar=False):

		'''
		predict using microSAM\

		'''

		# add third channel to raw data
		raw_data = data[:,:,:,np.newaxis]

		# get model to use
		model_type = model_name.split('_', 1)[1]

		# prepare progress bar
		if progress_bar:		
			self.main_widget.get_widget('Progress Bar').prepare(
				min_val=0,
				max_val=len(raw_data),
				process=f'Compute Binary Segmentation Prediction (microSAM - {model_type})'
			)

		# get model backbones
		predictor, segmenter = automatic_segmentation.get_predictor_and_segmenter(model_type)

		# store prediction
		prediction = []

		# only predict on timepoint indices
		for i, data_timepoint in enumerate(raw_data, start=1):

			# set progress bar value
			if progress_bar:
				self.main_widget.get_widget('Progress Bar').set_text(f'Compute Binary Segmentation Prediction (microSAM) - {model_type} -  Timepoint {i}/{len(raw_data)}')	
				self.main_widget.get_widget('Progress Bar').set_value(i)

			# instance segmentation prediction
			masks = automatic_segmentation.automatic_instance_segmentation(predictor, segmenter, np.squeeze(data_timepoint))

			# convert to outline
			timepoint_prediction = self.masks_to_outlines(masks)

			prediction.append(timepoint_prediction)

		# reset progress bar
		if progress_bar:
			self.main_widget.get_widget('Progress Bar').reset()

		return np.array(prediction)


	def predict_cellpose_model(
		self, 
		data, 
		model_name, 
		progress_bar=False
	):

		'''
		predict using cellpose

		'''

		# built in cellpose model
		if model_name in self.default_models:
			model_type = model_name.split('_', 1)[1]
			model = models.CellposeModel(gpu=False, model_type=model_type)
		else:
			model_type = 'custom cellpose'
			model = self.loaded_models[model_name]['model']


		# prepare progress bar
		if progress_bar:		
			self.main_widget.get_widget('Progress Bar').prepare(
				min_val=0,
				max_val=len(data),
				process=f'Compute Binary Segmentation Prediction (Cellpose - {model_type})'
			)

		# store prediction
		prediction = []

		# only predict on timepoint indices
		for i, data_timepoint in enumerate(data, start=1):

			# set progress bar value
			if progress_bar:
				self.main_widget.get_widget('Progress Bar').set_text(f'Compute Binary Segmentation Prediction (Cellpose) - {model_type} - Timepoint {i}/{len(data)}')	
				self.main_widget.get_widget('Progress Bar').set_value(i)

			# get cellpose parameters from configs
			normalize = self.main_widget.configs['cellpose']['normalize']
			diameter = self.main_widget.configs['cellpose']['diameter']
			resample = self.main_widget.configs['cellpose']['resample']
			rescale = self.main_widget.configs['cellpose']['rescale']
			flow_threshold = self.main_widget.configs['cellpose']['flow_threshold']
			cellprob_threshold = self.main_widget.configs['cellpose']['cellprob_threshold']
			min_size = self.main_widget.configs['cellpose']['min_size']
			tile_overlap = self.main_widget.configs['cellpose']['tile_overlap']
			interp = self.main_widget.configs['cellpose']['interp']

			# predict
			outputs = model.eval(
				data_timepoint, 
				channels=[0,0], 
				do_3D=False,
				diameter=diameter if diameter != 'None' else None,
				normalize=normalize,
				resample=resample,
				rescale=rescale if rescale != 'None' else None,
				flow_threshold=flow_threshold,
				cellprob_threshold=cellprob_threshold,
				min_size=min_size,
				tile_overlap=tile_overlap,
				interp=interp
			)

			# convert to outline
			timepoint_prediction = self.masks_to_outlines(outputs[0])
			prediction.append(timepoint_prediction)

		# reset progress bar
		if progress_bar:
			self.main_widget.get_widget('Progress Bar').reset()

		return np.array(prediction)


	def is_file_pytorch_executable(self, path):

		'''
		checks if pytorch executable
	
		'''

		try:	
			torch.load(path, map_location=torch.device('cpu'))
			return True
		except Exception:	
			return False
	

	def load_models(self, models_dir):

		'''
		loads model names into cbox

		'''

		# iterate through files in model path
		# and if model is valid and not already in dict 
		# then add to loaded models dict
		new_models_loaded = 0
		success_str, error_str = '', ''
		for filename in sorted(listdir(models_dir)):

			# ignore any file that does not end in .pth
			if not filename.endswith('.pth'):
				continue

			# ignore hidden files
			if filename.startswith('.'):
				continue

			# get full path of potential model .pth file
			full_file_path = join(models_dir, filename)

			# remove extension
			model_name = os.path.splitext(filename)[0]

			# dont allow to load model with same name as a loaded model
			if model_name in self.loaded_models:
				error_str += f'\n{model_name}: a model with the same name is already loaded.'
				continue

			# dont allow to load model with same name as a default model
			if model_name in self.default_models:
				error_str += f'\n{model_name}: model has same name as a default model.'
				continue

			# make sure the file can be loaded with torch
			try:
				model_dict = torch.load(full_file_path, map_location='cpu')
			except Exception as e:
				error_str += f'\n{model_name}: file is not a valid .pth file and failed to load with torch.load()\nError: {e}'
				continue

			# must be a dictionary
			if not isinstance(model_dict, dict):
				error_str += f'\n{model_name}: .pth file must load object of type dictionary but is of type {type(model_dict)}.'
				continue

			# if model_state dict not in model dict
			if 'model_state_dict' not in model_dict:
				error_str += f'\n{model_name}: model_state_dict must be a key in the .pth file but is not.'
				continue

			# if model_class_name
			if 'model_class_name' not in model_dict:
				error_str += f'\n{model_name}: model_class_name must be a key in the .pth file but is not.'
				continue


			# if cellpose is the model class name then use the cellpose model
			# otherwise ensure the model can be found in the binary_segmentation_models_directory
			if model_dict['model_class_name'] == 'cellpose':

				# instantiate cellpose model 
				model = models.CellposeModel(
					gpu=False, 
					pretrained_model=None
				)

				# update model with weights
				try:
					model.net.load_state_dict(model_dict['model_state_dict'])
				except Exception as e:
					error_str += f'\n{model_name}: error when updating the cellpose model with the state dict.\nError: {e}'
					continue

				# loading the weights only updates the diameters in the network, so also need to
				# update the diameters used by cellpose (otherwise they stay at the default of 30)
				model.diam_mean = model.net.diam_mean.item()
				model.diam_labels = model.net.diam_labels.item()

				# model type
				model_type = 'custom cellpose'

			else:

				# path to where custom models are stored
				script_path = os.path.abspath(__file__)
				binary_segmentation_models_path = os.path.join(
					os.path.dirname(script_path), 
					'..', 
					'core',
					'binary_segmentation_models'
				)


				# make sure the class exists
				model_class_filename = join(
					binary_segmentation_models_path, 
					model_dict['model_class_name'] + '.py'
				)
				if not exists(model_class_filename):
					error_str += f'\n{model_name}: {model_dict["model_class_name"] + ".py"} does not exist in the binary_segmentation_models directory.'
					continue

	
				# hash the file path to make it unique
				path_hash = hashlib.md5(model_class_filename.encode()).hexdigest()[:8]
				module_name = f"{model_dict['model_class_name']}_{path_hash}"
		
				# import the module
				spec = importlib.util.spec_from_file_location(model_dict['model_class_name'], model_class_filename)
				module = importlib.util.module_from_spec(spec)
				sys.modules[module_name] = module
				spec.loader.exec_module(module)

				# get model class
				try:
					Model = getattr(module, model_dict['model_class_name'])
				except Exception as e:
					error_str += f'\n{model_name}: the .py module has no class named {model_dict["model_class_name"]}.\nError: {e}'
					continue

				# instantiate model
				try:
					model = Model()
				except Exception as e:
					error_str += f'\n{model_name}: error instantiating the model\nError: {e}'
					continue

				# model type
				model_type = 'custom'
		

				# update model with weights
				try:
					model.load_state_dict(model_dict['model_state_dict'])
				except Exception as e:
					error_str += f'\n{model_name}: error when updating the model with the state dict.\nError: {e}'
					continue

	
			# successfully loaded
			self.loaded_models[model_name] = {
				'model': model,
				'type': model_type
			}

			new_models_loaded += 1
			success_str += f'\n{model_name}'


		# update model comboboxes
		self.update_model_comboboxes()

		# message user
		msg_text = f'{new_models_loaded} model(s) loaded!\n\nSuccessfully Loaded Models:\n{success_str}\n\n\nModels Failed to Load:\n{error_str}'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec()




	def update_model_comboboxes(self):
		
		'''
		update model comboboxes

		'''

		# clear comboboxes
		self.model_selector_cbox.clear()
		self.preview_models_selector.clear()
		self.preview_models_selector.reset()

		# create list of models
		all_model_names = sorted(list(self.default_models.keys()) + list(self.loaded_models.keys()))

		# add loaded models and default models
		self.model_selector_cbox.addItems(all_model_names)
		self.preview_models_selector.addItems(all_model_names)





	def get_description(self):

		'''
		description of widget

		'''

		description = 'Tools to compute the binary segmentation.'

		return description
	

	def masks_to_outlines(self, masks):

		"""
		The following function is copied from Cellpose.
		Original Source URL: https://github.com/MouseLand/cellpose/blob/main/cellpose/utils.py
		
		Copyright © 2020 Howard Hughes Medical Institute
		"""

		if masks.ndim > 3 or masks.ndim < 2:
			raise ValueError("masks_to_outlines takes 2D or 3D array, not %dD array" %
							masks.ndim)
		outlines = np.zeros(masks.shape, bool)

		if masks.ndim == 3:
			for i in range(masks.shape[0]):
				outlines[i] = self.masks_to_outlines(masks[i])
			return outlines
		else:
			slices = ndimage.find_objects(masks.astype(int))
			for i, si in enumerate(slices):
				if si is not None:
					sr, sc = si
					mask = (masks[sr, sc] == (i + 1)).astype(np.uint8)
					contours = cv2.findContours(mask, cv2.RETR_EXTERNAL,
												cv2.CHAIN_APPROX_NONE)
					pvc, pvr = np.concatenate(contours[-2], axis=0).squeeze().T
					vr, vc = pvr + sr.start, pvc + sc.start
					outlines[vr, vc] = 1
			return outlines

	######################
	#### help buttons ####
	######################


	def mode_help_btn_clicked(self):

		'''
		reset models button clicked

		'''

		msg_text = f'Preview mode allows for the simultaneous visualization of the binary segmentation output for multiple models for the current timepoint displayed in the viewer. Use this mode if you are unsure which segmentation model works best for your data.\n\nCompute mode allows you to compute the actual binary segmentation for the current dataset. A binary segmentation prediction will be computed for the selected timepoints and regions. If no region is selected then it will be computed for the entire frame. After the binary segmentation prediction is computed you will have an opportunity to adjust it using morphological operations and a threshold (if you used a model that predicts probabilities). You will then have an opportunity to either accept or reject the binary segmentation prediction.'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec_()

	def reset_binary_segmentation_prediction_help_btn_clicked(self):

		'''
		reset binary segmentation prediction help

		'''

		msg_text = f'Resets binary segmentation prediction back to original state before any adjustments.'
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec_()

	def morphological_operation_help_btn_clicked(self):

		'''
		morphological operation help button

		'''

		# morphological operation 
		morphological_operation = self.morphological_operation_combobox.currentText()

		if morphological_operation == 'dilate':
			msg_text = 'Applies binary dilation to the binary segmentation prediction. Binary dilation expands regions of predicted signal, filling in gaps.'
		elif morphological_operation == 'erode':
			msg_text = 'Applies binary erosion to the binary segmentation prediction. Binary erosion shrinks regions of predicted signal, removing isolated regions.'
		elif morphological_operation == 'skeletonize':
			msg_text = 'Applies binary skeletonization to the binary segmentation prediction. Binary skeletonization reduces the predicted signal to one pixel in width, maintaining the morphology.'
		
		msg = QMessageBox(self)
		msg.setText(msg_text)
		msg.exec()

	def compute_binary_segmentation_help_btn_clicked(self):

		'''
		preview models help button clicked

		'''


		text_string = f'Compute the binary segmentation. Use this tool if you already know which segmentation model you want to use.'
		msg = QMessageBox(self)

		msg = QMessageBox(self)
		msg.setText('Loaded models reset to default!')
		msg.exec()


	def reset_models_btn_clicked(self):

		'''
		reset models button clicked

		'''

		self.reset_loaded_models()

		msg = QMessageBox(self)
		msg.setText('Loaded models reset to default!')
		msg.exec()

	def region_select_help_btn_clicked(self):

		'''
		select region help button

		'''


		text_string = f'Creates a shapes layer that can be used to specify regions to compute the binary segmentation for. If no regions are selected then the binary segmentation will be computed for the entire frame.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()


	def compute_segmentation_select_region_help_btn_clicked(self):

		'''
		compute segmentation select region button clicked

		'''

		text_string = f'Creates a shapes layer that can be used to specify regions to compute the binary segmentation for. If no shape is drawn \
		then the binary segmentation will be computed for the entire frame of the timepoints selected. If one or more shapes are drawn, then the \
		binary segmentation will only be computed in those regions for the specified timepoints. If you choose to accept the binary segmentation, \
		and a previous binary segmentation exists, the previous binary segmentation will only be updated in the specified regions for the selected timepoints.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()


	def preview_models_select_region_help_btn_clicked(self):

		'''
		compute segmentation select region button clicked

		'''

		text_string = f'Creates a shapes layer that can be used to specify regions to compute the binary segmentation for. If no shape is drawn \
		then the binary segmentation will be computed for the entire frame of the timepoints selected.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()


	def preview_models_help_btn_clicked(self):

		'''
		preview models help button clicked

		'''


		text_string = f'The preview models tool allows for the simultaneous visualization of the binary \
						segmentation output of multiple models for the current timepoint displayed in the viewer. Use this tool if you are \
						unsure which segmentation model works best for your data.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()


	def compute_binary_segmentation_help_btn_clicked(self):

		'''
		preview models help button clicked

		'''


		text_string = f'Compute the binary segmentation. Use this tool if you already know which segmentation model you want to use.'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()


