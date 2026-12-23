from qtpy.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, \
							QComboBox, QLineEdit, QCheckBox, QMessageBox, QFileDialog, \
							QDialog, QGridLayout, QDoubleSpinBox, QSpinBox, QWidget, QSizePolicy
from qtpy.QtCore import Qt
from qtpy.QtGui import QIntValidator, QDoubleValidator

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import copy
import re
from textwrap import dedent
from os import mkdir
from os.path import join, exists
from scipy.stats import linregress, pearsonr
import matplotlib.ticker as ticker

from seg_analyzer.core import utils
from separator_widget import SeparatorWidget
from custom_widget import CustomWidget
from seg_analyzer.core.metrics import metrics, metric_configs, metric_plot_types, metric_type_descriptions, metric_type_configs, metric_units, \
	plot_types, type_configs, is_collection_derived_structure, collection_structure as metric_collection_structure, \
	metric_names as structure_metric_names
from seg_analyzer.core.plot_configs import plot_configs, all_aggregate_functions
from dataset_selector_widget import DatasetSelectorWidget
from collection_selector_widget import CollectionSelectorWidget
from time_range_line_edit import TimeRangeLineEdit
from configurations_dialog import ConfigurationsDialog


class MetricsWidget(CustomWidget):

	'''
	custom widget to for visualization options

	'''

	def __init__(
		self, 
		main_widget,
		title='Metrics',
		display_title=False,
		separator_above=False
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title,
			separator_above=separator_above
		)

		# plot types
		self.plot_types = [
			'binned bar',
			'correlation',
			'distribution',
			'time series',
		]

		# dictionary mapping metric type to
		# types of valid alignments
		self.align_by_dict = {
			'per timepoint': ['none', 'appearance', 'disappearance', 't0'],
		}

		# valid alignments for structures that differ from the metric type
		self.align_by_structure_dict = {
			'tissue': ['none', 't0']
		}

		
		# ui
		self.setup_ui()


	def setup_ui(self):

		'''
		ui

		'''


		# dataset selector
		self.dataset_selector = DatasetSelectorWidget(main_widget=self.main_widget, separator_above=True, only_processed=True)
		self.dataset_selector.dataset_combobox.connect_data_changed_callback(self.dataset_selector_data_changed)
		self.layout().addWidget(self.dataset_selector)
		
		# collection selector
		h_layout = QHBoxLayout()

		# combobox for selecting structure
		self.structure_select_label = QLabel('Structure Type:')
		self.structure_select_cbox = QComboBox()
		self.structure_select_cbox.addItems(['cell', 'edge', 'node', 'tissue'])
		self.structure_select_cbox.currentIndexChanged.connect(self.structure_select_cbox_index_changed)
		self.collections_selector = CollectionSelectorWidget(main_widget=self.main_widget)
		self.structure_select_cbox.setFixedWidth(95)
		h_layout.addWidget(self.structure_select_label)
		h_layout.addWidget(self.structure_select_cbox)
		h_layout.addWidget(self.collections_selector)
		self.layout().addLayout(h_layout)

		# combobox for selecting the type of structure of the collection
		# the metric is computed on, only shown for tissue metrics
		h_layout = QHBoxLayout()
		self.collection_type_label = QLabel('Collection Type:')
		self.collection_type_cbox = QComboBox()
		self.collection_type_cbox.addItems(['cell', 'edge', 'node'])
		self.collection_type_cbox.setFixedWidth(95)
		self.collection_type_cbox.currentIndexChanged.connect(self.structure_select_cbox_index_changed)
		self.collection_type_help_btn = QPushButton('?')
		self.collection_type_help_btn.setFixedWidth(20)
		self.collection_type_help_btn.clicked.connect(self.collection_type_help_btn_clicked)
		h_layout.addWidget(self.collection_type_label)
		h_layout.addWidget(self.collection_type_cbox)
		h_layout.addWidget(self.collection_type_help_btn)
		h_layout.addStretch(1)
		self.layout().addLayout(h_layout)
		self.collection_type_widgets = [self.collection_type_label, self.collection_type_cbox, self.collection_type_help_btn]
		self.update_collection_type_visibility()

		self.layout().addWidget(SeparatorWidget())



		h_layout = QHBoxLayout()
		self.metric_type_label = QLabel('Metric Type:')
		self.metric_type_cbox = QComboBox()
		self.metric_type_cbox.addItems(list(metrics.keys()))
		self.metric_type_cbox.setCurrentText('per timepoint')
		self.metric_type_label.setFixedWidth(85)
		self.metric_type_cbox.setFixedWidth(200)
		self.metric_type_help_btn = QPushButton('?')
		self.metric_type_help_btn.setFixedWidth(20)
		self.metric_type_help_btn.clicked.connect(self.metric_type_help_btn_clicked)
		self.metric_type_cbox.currentIndexChanged.connect(self.metric_type_cbox_current_index_changed)
		h_layout.addWidget(self.metric_type_label)
		h_layout.addWidget(self.metric_type_cbox)
		h_layout.addWidget(self.metric_type_help_btn)
		h_layout.addWidget(QWidget())
		self.layout().addLayout(h_layout)

		# combobox for selecting plot type
		h_layout = QHBoxLayout()
		self.plot_type_select_label = QLabel('Plot Type:')
		self.plot_type_select_cbox = QComboBox()
		self.plot_type_select_cbox.addItems(self.plot_types)
		self.plot_type_select_cbox.setCurrentText('distribution')
		self.plot_type_select_cbox.setMinimumWidth(150)
		self.plot_type_select_cbox.currentIndexChanged.connect(self.plot_type_select_cbox_index_changed)
		self.plot_configs_btn = QPushButton('Plot Configurations')
		self.plot_configs_btn.setFixedWidth(150)
		self.plot_configs_btn.clicked.connect(self.plot_configs_btn_clicked)
		self.plot_type_help_btn = QPushButton('?')
		self.plot_type_help_btn.clicked.connect(self.plot_type_help_btn_clicked)
		self.plot_type_help_btn.setFixedWidth(20)
		self.plot_type_select_label.setFixedWidth(85)

		self.distribution_plot_type_cbox = QComboBox()
		self.distribution_plot_type_cbox.addItems(['box', 'histogram', 'polar', 'violin'])
		self.distribution_plot_type_cbox.setCurrentText('histogram')
		self.distribution_plot_type_cbox.setFixedWidth(110)
		self.distribution_plot_type_label = QLabel('Graph Type:')
		self.distribution_plot_type_label.setFixedWidth(80)

		self.alignment_type_cbox = QComboBox()
		self.alignment_type_cbox.addItems(self.align_by_dict['per timepoint'])
		self.alignment_type_cbox.setFixedWidth(120)
		self.alignment_type_label = QLabel('Alignment:')
		self.alignment_type_label.setFixedWidth(70)
		self.alignment_type_help_btn = QPushButton('?')
		self.alignment_type_help_btn.clicked.connect(self.alignment_type_help_btn_clicked)
		self.alignment_type_help_btn.setFixedWidth(20)

		self.plot_configs_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #444444;
			}
			QPushButton:hover {
				background-color: #666666;
			}
			"""
		)

		h_layout.addWidget(self.plot_type_select_label)
		h_layout.addWidget(self.plot_type_select_cbox)
		h_layout.addWidget(self.plot_type_help_btn)
		h_layout.addWidget(self.distribution_plot_type_label)
		h_layout.addWidget(self.distribution_plot_type_cbox)

		h_layout.addWidget(self.alignment_type_label)
		h_layout.addWidget(self.alignment_type_cbox)
		h_layout.addWidget(self.alignment_type_help_btn)

		h_layout.addWidget(self.plot_configs_btn)
		self.layout().addLayout(h_layout)


		# combobox for selecting metric
		h_layout = QHBoxLayout()
		self.metric_select_label = QLabel('Metric:')
		self.metric_select_cbox = QComboBox()
		self.metric_help_btn = QPushButton('?')
		self.metric_help_btn.clicked.connect(self.metric_help_btn_clicked)
		self.metric_configs_btn = QPushButton('Metric Configurations')
		self.metric_configs_btn.clicked.connect(self.metric_configs_btn_clicked)
		self.metric_select_label.setFixedWidth(85)
		self.metric_help_btn.setFixedWidth(20)
		self.metric_configs_btn.setFixedWidth(150)
		h_layout.addWidget(self.metric_select_label)
		h_layout.addWidget(self.metric_select_cbox)
		h_layout.addWidget(self.metric_help_btn)
		h_layout.addWidget(self.metric_configs_btn)

		self.metric_configs_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #444444;
			}
			QPushButton:hover {
				background-color: #666666;
			}
			"""
		)
		self.layout().addLayout(h_layout)

	
		# current metric
		metric_type = self.metric_type_cbox.currentText()
		current_metric = self.metric_select_cbox.currentText()

		# add metric names
		metric_names = sorted(metrics[metric_type]['cell'].keys())
		self.metric_select_cbox.addItems(metric_names)

		# second metric used for correlation plot
		h_layout = QHBoxLayout()
		self.second_metric_select_label = QLabel('Metric (y):')
		self.second_metric_select_cbox = QComboBox()
		self.second_metric_select_cbox.addItems(metric_names)
		self.metric_y_help_btn = QPushButton('?')
		self.metric_y_help_btn.clicked.connect(self.metric_y_help_btn_clicked)
		self.metric_y_configs_btn = QPushButton('Metric Configurations')
		self.metric_y_configs_btn.clicked.connect(self.metric_y_configs_btn_clicked)
		self.metric_y_configs_btn.setFixedWidth(150)
		self.second_metric_select_label.setFixedWidth(85)
		self.metric_y_help_btn.setFixedWidth(20)
		h_layout.addWidget(self.second_metric_select_label)
		h_layout.addWidget(self.second_metric_select_cbox)
		h_layout.addWidget(self.metric_y_help_btn)
		h_layout.addWidget(self.metric_y_configs_btn)
		self.layout().addLayout(h_layout)

		self.metric_select_cbox.currentIndexChanged.connect(self.metric_select_cbox_current_index_changed)

		self.metric_y_configs_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #444444;
			}
			QPushButton:hover {
				background-color: #666666;
			}
			"""
		)

		# timepoint selector
		self.time_selector = TimeRangeLineEdit(
			main_widget=self.main_widget
		)
		self.layout().addWidget(self.time_selector)

		# generate plot and export data button
		self.display_plot_btn = QPushButton('Display Plot')
		self.display_plot_btn.clicked.connect(self.display_plot_btn_clicked)
		self.export_raw_data_btn = QPushButton('Export Data')
		self.export_raw_data_btn.clicked.connect(self.export_data_btn_clicked)

	
		h_layout = QHBoxLayout()
		self.display_plot_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		self.export_raw_data_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #2f455c;
			}
			QPushButton:hover {
				background-color: #3c5873;
			}
			"""
		)

		h_layout.addWidget(self.display_plot_btn, 70)
		h_layout.addWidget(self.export_raw_data_btn, 30)
		self.layout().addLayout(h_layout)

		# update gui
		self.update_gui()


		# add stretch
		self.layout().addStretch(1)


	def update_gui(self):

		'''
		update gui
	
		'''

		# get settings
		metric_type = self.metric_type_cbox.currentText()
		plot_type = self.plot_type_select_cbox.currentText()

		# hide widgets that change
		self.distribution_plot_type_label.hide()
		self.distribution_plot_type_cbox.hide()
		self.hide_second_metric_layout()
		self.alignment_type_cbox.hide()
		self.alignment_type_label.hide()
		self.alignment_type_help_btn.hide()
		self.time_selector.hide()


		# metric type
		if metric_type == 'per timepoint':
			self.time_selector.show()
		elif metric_type == 'per lifetime':
			pass

		# plot type
		if plot_type in 'correlation':
			self.show_second_metric_layout()
			self.metric_select_label.setText('Metric (x):')
		elif plot_type == 'binned bar':
			self.show_second_metric_layout()
			self.metric_select_label.setText('Metric (x):')
			self.plot_configs['aggregate function']['value'] = 'mean'
		elif plot_type == 'distribution':
			self.metric_select_label.setText('Metric:')
			self.distribution_plot_type_label.show()
			self.distribution_plot_type_cbox.show()
		elif plot_type == 'time series':
			self.metric_select_label.setText('Metric:')

			if metric_type == 'per timepoint':
				self.alignment_type_cbox.show()
				self.alignment_type_label.show()
				self.alignment_type_help_btn.show()
				self.update_align_by_cbox()


	def update_align_by_cbox(self):

		'''
		update align by cbox

		'''

		self.alignment_type_cbox.clear()
		structure_type = self.structure_select_cbox.currentText()
		if structure_type in self.align_by_structure_dict:
			self.alignment_type_cbox.addItems(self.align_by_structure_dict[structure_type])
		else:
			self.alignment_type_cbox.addItems(self.align_by_dict[self.metric_type_cbox.currentText()])



	def metric_select_cbox_current_index_changed(self):

		'''
		current index changed

		'''

		pass



	def hide_second_metric_layout(self):

		'''
		hide second metric layout

		'''

		self.second_metric_select_cbox.hide()
		self.second_metric_select_label.hide()
		self.metric_y_help_btn.hide()
		self.metric_y_configs_btn.hide()

	def show_second_metric_layout(self):

		'''
		show second metric layout

		'''

		self.second_metric_select_cbox.show()
		self.second_metric_select_label.show()
		self.metric_y_help_btn.show()
		self.metric_y_configs_btn.show()


	def structure_select_cbox_index_changed(self):

		'''
		display all metrics that allow for structure and plot type

		'''

		# get current plot type selected
		current_plot_type = self.plot_type_select_cbox.currentText()

		# get current structure selected
		current_structure = self.structure_select_cbox.currentText()

		# get current metric and metric type
		metric_type = self.metric_type_cbox.currentText()
		metric = self.metric_select_cbox.currentText()


		# update metric 
		if current_structure != "":

			self.metric_select_cbox.clear()
			self.second_metric_select_cbox.clear()

			# get static metrics in dict order
			metric_names = structure_metric_names(metric_type, current_structure, self.collection_structure())

			self.metric_select_cbox.addItems(metric_names)
			self.second_metric_select_cbox.addItems(metric_names)

			# if metric in metrics then set
			if metric in metric_names:
				self.metric_select_cbox.setCurrentText(metric)

		# get selected collections and reselect them
		collections_selected = self.collections_selector.collections_selected()

		# show collection type for structures computed on collections
		self.update_collection_type_visibility()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.collection_structure()
		)

		# reselect collections
		self.collections_selector.select_collections(collections_selected)

		# update metric type combobox
		self.update_metric_type_combobox()


	def collection_structure(self):

		'''
		returns structure type of the collections that metrics are computed on

			- for tissue this is the collection type, otherwise the structure

		'''

		structure_type = self.structure_select_cbox.currentText()

		if is_collection_derived_structure(structure_type):
			return self.collection_type_cbox.currentText()

		return structure_type


	def update_collection_type_visibility(self):

		'''
		shows the collection type selector only for structures computed on collections

		'''

		visible = is_collection_derived_structure(self.structure_select_cbox.currentText())

		for widget in self.collection_type_widgets:
			widget.setVisible(visible)


	def collection_type_help_btn_clicked(self):

		'''
		collection type help button clicked

		'''

		msg_text = 'Tissue metrics are computed on a collection. The collection type is the structure type of the collections to select (cell, edge, or node). Only metrics computed on that collection type are listed.'

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()


	def update_metric_type_combobox(self):

		'''
		update metric type combobox

		'''



		# get structure type
		structure_type = self.structure_select_cbox.currentText()
		metric_type = self.metric_type_cbox.currentText()

		# do nothing if no structure type
		if structure_type == '':
			return

		# get valid metric types for structure type
		valid_metric_types = [metric_type for metric_type, metric_type_dict in metrics.items() if len(metric_type_dict[structure_type]) > 0]

		# clear metric type combobox box and add items
		self.metric_type_cbox.clear()
		self.metric_type_cbox.addItems(valid_metric_types)

		if metric_type in valid_metric_types:
			self.metric_type_cbox.setCurrentText(metric_type)



	def plot_type_select_cbox_index_changed(self):

		'''
		hide aggregate for instantaneous plot

		'''

		self.update_gui()


	def update_plot_type_combobox(self):

		'''
		update plot type combobox

		'''

		# get metric type, structure,  and metric
		structure_type = self.structure_select_cbox.currentText()
		metric_type = self.metric_type_cbox.currentText()


		# clear plot type box
		self.plot_type_select_cbox.clear()

		# populate plot types
		self.plot_type_select_cbox.addItems(sorted(plot_types(metric_type, structure_type)))


	def metric_type_cbox_current_index_changed(self):

		'''
		metric type cbox current index changed

		'''

		# get metric type
		metric_type = self.metric_type_cbox.currentText()


		# ignore if on metric type
		if metric_type == '':
			return

		structure_type = self.structure_select_cbox.currentText()

		# update metric cbox
		self.metric_select_cbox.clear()
		metric_names = structure_metric_names(metric_type, structure_type, self.collection_structure())
		self.metric_select_cbox.addItems(metric_names)

		# update plot type
		self.update_plot_type_combobox()

		# if metric type is local structure default to distribution
		if metric_type == 'per timepoint':
			self.plot_type_select_cbox.setCurrentText('distribution')

		# update gui
		self.update_gui()

	def alignment_type_help_btn_clicked(self):

		'''
		alignment type help button
	
		'''	

		msg_text = (
			'Alignment for per timepoint time series data.\n\n'
			'none: No alignment is applied.\n\n'
			'appearance: Each structure is aligned so that its first timepoint is set to time zero. Structures already present at the start of the analyzed timepoint range are excluded. When the alignment - exclude divisions plot configuration is enabled, cells that arise from division are excluded.\n\n'
			'disappearance: Each structure is aligned so that its last timepoint is set to time zero. Structures still present at the end of the analyzed timepoint range are excluded. When the alignment - exclude divisions plot configuration is enabled, cells that divide are excluded.\n\n'
			't0: Plots are aligned to the t0 dataset configuration, which can be set in the data specs category of the Dataset Configurations Widget. The time axis is shifted so that t0 corresponds to time zero, with earlier timepoints negative and later timepoints positive.'
		)

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()


	def metric_type_help_btn_clicked(self):

		'''
		metric type help button clicked

		'''

		# get metric type
		metric_type = self.metric_type_cbox.currentText()

		# get description
		msg_text = metric_type_descriptions[metric_type]

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()


	def plot_type_help_btn_clicked(self):

		'''
		plot type help button clicked

		'''

		# get plot type
		plot_type = self.plot_type_select_cbox.currentText()

		msg_text = ''

		if plot_type == 'distribution':
			msg_text = 'Distribution of metrics plotted as either a histogram, box plot, violin plot, or polar plot.'
		elif plot_type == 'time series':
			msg_text = 'Line plot of metric values over time.'
		elif plot_type == 'correlation':
			msg_text = 'Scatter plot comparing two metrics.'
		elif plot_type == 'binned bar':
			msg_text = 'Bar plot where structures are grouped by one metric on the x-axis and the height of each bar is the aggregate of a second metric across all structures in that bin.'


		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()


	def plot_configs_btn_clicked(self):

		'''
		plot configs button clicked

		'''

		# get plot type
		plot_type = self.plot_type_select_cbox.currentText()
		datasets_selected = self.dataset_selector.datasets_selected()
		metric_type = self.metric_type_cbox.currentText()
		structure_type = self.structure_select_cbox.currentText()
		metric = self.metric_select_cbox.currentText()

		# get all valid config keys
		config_keys = []
		for config_name, config_val in self.plot_configs.items():

			# if plot type not in plot types then dont include
			if plot_type not in self.plot_configs[config_name]['plot types']:
				continue

			# distribution
			if plot_type == 'distribution':
				graph_type = self.distribution_plot_type_cbox.currentText()
				if graph_type not in self.plot_configs[config_name]['distribution plot types']:
					continue

			# special cases for tissue metric
			if is_collection_derived_structure(structure_type):
				if config_name == 'aggregate function' and metrics[metric_type][structure_type][metric]['time series type'] == 'single measurement':
					continue

				if config_name == 'aggregate':
					continue

			config_keys.append(config_name)

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Plot Configurations - {plot_type}',
			configs=self.plot_configs,
			config_keys_to_display=config_keys, 
			dataset_names=datasets_selected,
			parent=self
		)

		# display dialog
		configurations_dialog.display()


	def metric_y_configs_btn_clicked(self):

		'''
		metric y configs button clicked

		'''

		# get metric and structure
		structure = self.structure_select_cbox.currentText()
		metric_name = self.second_metric_select_cbox.currentText()
		datasets_selected = self.dataset_selector.datasets_selected()
		metric_type = self.metric_type_cbox.currentText()

		# get all valid config keys
		config_keys = sorted(metrics[metric_type][structure][metric_name]['configs'] + type_configs(metric_type, structure))

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Metric Configurations - {metric_name}',
			configs=self.metric_y_configs,
			config_keys_to_display=config_keys,
			dataset_names=datasets_selected, 
			parent=self
		)

		# display dialog
		configurations_dialog.display()


	def metric_configs_btn_clicked(self):

		'''
		metric configs button clicked

		'''

		# get metric and structure
		structure = self.structure_select_cbox.currentText()
		metric_name = self.metric_select_cbox.currentText()
		datasets_selected = self.dataset_selector.datasets_selected()
		metric_type = self.metric_type_cbox.currentText()

		# get all valid config keys
		config_keys = sorted(metrics[metric_type][structure][metric_name]['configs'] + type_configs(metric_type, structure))

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Metric Configurations - {metric_name}',
			configs=self.metric_configs,
			config_keys_to_display=config_keys,
			dataset_names=datasets_selected, 
			parent=self
		)

		# display dialog
		configurations_dialog.display()


	def dataset_selector_data_changed(self):

		'''
		dataset selector data changed

		'''


		# update collections selector 
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.collection_structure(),
			prev_selected_collections=self.collections_selector.collections_selected()
		)

		# update reference axis to horizontal
		if 'reference axis' in self.metric_configs:
			if not self.metric_configs['reference axis']['value'] in ['horizontal', 'vertical'] + self.main_widget.reference_axes_common_to_datasets(self.dataset_selector.datasets_selected(), with_perp=True):
				self.metric_configs['reference axis']['value'] = 'horizontal'
		if 'reference axis - line' in self.metric_configs:
			annotated_axes = self.main_widget.reference_axes_common_to_datasets(self.dataset_selector.datasets_selected())
			if not self.metric_configs['reference axis - line']['value'] in annotated_axes:
				self.metric_configs['reference axis - line']['value'] = annotated_axes[0] if len(annotated_axes) > 0 else ''
		if 'reference axis - projection' in self.metric_configs:
			if not self.metric_configs['reference axis - projection']['value'] in ['horizontal', 'vertical'] +self.main_widget.reference_axes_common_to_datasets(self.dataset_selector.datasets_selected(), with_perp=True):
				self.metric_configs['reference axis - projection']['value'] = 'none'
		if 'reference point' in self.metric_configs:
			if not self.metric_configs['reference point']['value'] in ['center'] + self.main_widget.reference_points_common_to_datasets(self.dataset_selector.datasets_selected()):
				self.metric_configs['reference point']['value'] = 'center'


	def annotations_updated(self):

		'''
		annotations updated
		'''


		pass


	def _collections_updated(self):

		'''
		collections updated
	
		'''

		# update collections selector 
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.collection_structure()
		)


	def set_initial_state(self):

		'''
		sets initial state

		'''

		# instantiate metric and plot configs
		self.metric_configs = copy.deepcopy(metric_configs)
		self.metric_y_configs = copy.deepcopy(metric_configs)
		self.plot_configs = copy.deepcopy(plot_configs)


		self.time_selector.setEnabled(False)
		self.display_plot_btn.setEnabled(False)	
		self.export_raw_data_btn.setEnabled(False)

		# reset
		self.dataset_selector.reset()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.collection_structure()
		)


	def set_data_loaded_state(self):

		'''
		sets data loaded state

		'''

		# enable timepoint selector and set max to maximum of all datasets
		self.time_selector.setEnabled(True)
	
		self.display_plot_btn.setEnabled(self.main_widget.is_data_processed())	
		self.export_raw_data_btn.setEnabled(self.main_widget.is_data_processed())
	
		# get previously selected collections
		prev_selected_collections = self.collections_selector.collections_selected()

		# update datasets displayed
		self.dataset_selector.set_data_loaded_state()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.collection_structure(),
			prev_selected_collections=prev_selected_collections
		)


		# update some metric configs
		self.metric_configs['timepoint ID first']['value'] = 1
		self.metric_configs['timepoint ID last']['value'] = self.main_widget.num_timepoints()

	

	def update_structure_combobox(self):

		'''
		update structure combobox

		'''

		# clear structures
		self.structure_select_cbox.clear()

		# add items
		self.structure_select_cbox.addItems(['cell', 'edge', 'node', 'tissue'])




	def set_node_edge_updated_state(self):
		
		'''
		node-edge mode cbox toggled

		'''

		self.set_data_loaded_state()

		# change exclude node-edge config
		if not self.main_widget.node_edge_mode():
			self.metric_configs['exclude incomplete node-edge structures']['value'] = False
			self.metric_y_configs['exclude incomplete node-edge structures']['value'] = False


	def get_description(self):

		'''
		description of widget

		'''

		description = 'Metrics computed on collections.'

		return description


	def display_plot_btn_clicked(self):

		'''
		display plot button clicked

		'''

		# get datasets and collections
		datasets_selected = self.dataset_selector.datasets_selected()
		collections_selected = self.collections_selector.collections_selected()

		if len(datasets_selected) == 0:
			msg = QMessageBox()
			msg.setText(f'No datasets selected! Please select at least one dataset!')
			msg.exec()
			return

		if len(collections_selected) == 0:
			msg = QMessageBox()
			msg.setText(f'No collections selected! Please select at least one collection!')
			msg.exec()
			return

		# get info from gui
		structure = self.structure_select_cbox.currentText()
		metric_type = self.metric_type_cbox.currentText()
		plot_type = self.plot_type_select_cbox.currentText()
		metric = self.metric_select_cbox.currentText()
		time_values, time_units = self.time_selector.get_time_range()
		metric_configs = {k:v['value'] for k,v in self.metric_configs.items()}
		plot_configs = {k:v['value'] for k,v in self.plot_configs.items()}
		second_metric = self.second_metric_select_cbox.currentText()
		second_metric_configs = {k:v['value'] for k,v in self.metric_y_configs.items()}
		distribution_plot_type = self.distribution_plot_type_cbox.currentText()

		# compile metric
		metric_dict = self.compile_metric(
			datasets=datasets_selected,
			collections=collections_selected,
			metric_type=metric_type,
			structure=structure,
			metric=metric,
			time_values=time_values,
			time_units=time_units,
			metric_configs=metric_configs,
			plot_configs=plot_configs
		)

		# compile second metric if necessary
		second_metric_dict = None
		if metric_type == 'per timepoint' and plot_type in ['correlation', 'binned bar']:
			second_metric_dict = self.compile_metric(
				datasets=datasets_selected,
				collections=collections_selected,
				metric_type=metric_type,
				structure=structure,
				metric=second_metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=second_metric_configs,
				plot_configs=plot_configs
			)


		# display metric
		self.display_metric_plot(
			metric_type=metric_type,
			metric_dict=metric_dict,
			plot_type=plot_type,
			structure=structure,
			metric=metric,
			time_values=time_values,
			time_units=time_units,
			metric_configs=metric_configs,
			plot_configs=plot_configs,
			second_metric=second_metric,
			second_metric_dict=second_metric_dict,
			second_metric_configs=second_metric_configs
		)


	def export_data_btn_clicked(self):

		'''
		export data button clicked

		'''

		# make sure datasets and collections are selected
		datasets_selected = self.dataset_selector.datasets_selected()
		collections_selected = self.collections_selector.collections_selected()

		if len(datasets_selected) == 0:
			msg = QMessageBox()
			msg.setText(f'No datasets selected! Please select at least one dataset!')
			msg.exec()
			return

		if len(collections_selected) == 0:
			msg = QMessageBox()
			msg.setText(f'No collections selected! Please select at least one collection!')
			msg.exec()
			return


		# ask user for a directory
		output_path, _ = QFileDialog.getSaveFileName(self, 'Save As', '', "CSV Files (*.csv);;All Files (*)")

		if output_path == '':
			return


		# get info from gui
		structure = self.structure_select_cbox.currentText()
		metric_type = self.metric_type_cbox.currentText()
		plot_type = self.plot_type_select_cbox.currentText()
		metric = self.metric_select_cbox.currentText()
		metric_b = self.second_metric_select_cbox.currentText()
		time_values, time_units = self.time_selector.get_time_range()
		metric_configs = {k:v['value'] for k,v in self.metric_configs.items()}
		plot_configs = {k:v['value'] for k,v in self.plot_configs.items()}
		second_metric = self.second_metric_select_cbox.currentText()
		second_metric_configs = {k:v['value'] for k,v in self.metric_y_configs.items()}
		distribution_plot_type = self.distribution_plot_type_cbox.currentText()


		# compile metric
		metric_dict = self.compile_metric(
			datasets=datasets_selected,
			collections=collections_selected,
			metric_type=metric_type,
			structure=structure,
			metric=metric,
			time_values=time_values,
			time_units=time_units,
			metric_configs=metric_configs,
			plot_configs=plot_configs
		)

		# compile second metric if necessary
		second_metric_dict = None
		if metric_type == 'per timepoint' and plot_type in ['correlation', 'binned bar']:
			second_metric_dict = self.compile_metric(
				datasets=datasets_selected,
				collections=collections_selected,
				metric_type=metric_type,
				structure=structure,
				metric=second_metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=second_metric_configs,
				plot_configs=plot_configs,
			)

		# export data
		self.export_metric_data(
			outpath=output_path,
			metric_type=metric_type,
			metric_dict=metric_dict,
			plot_type=plot_type,
			structure=structure,
			metric=metric,
			time_values=time_values,
			time_units=time_units,
			metric_configs=metric_configs,
			plot_configs=plot_configs,
			second_metric=second_metric,
			second_metric_dict=second_metric_dict,
			second_metric_configs=second_metric_configs
		)

		# completion message
		msg = QMessageBox()
		msg.setText(f'Successfully saved data to {output_path}!')
		msg.exec()



	def compile_metric(
		self,
		datasets,
		collections,
		metric_type,
		structure,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
	):

		'''
		compile metric for either display or export

		'''

		if is_collection_derived_structure(structure):
			metric_dict = self.compile_tissue_metric(
				datasets=datasets,
				collections=collections,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs
			)

		elif metric_type == 'per timepoint':
			metric_dict = self.compile_per_timepoint_metric(
				datasets=datasets,
				collections=collections,
				structure=structure,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs
			)

		elif metric_type == 'per lifetime':
			metric_dict = self.compile_per_lifetime_metric(
				datasets=datasets,
				collections=collections,
				structure=structure,
				metric=metric,
				metric_configs=metric_configs
			)

		return metric_dict

	def display_metric_plot(
		self,
		metric_type,
		metric_dict,
		plot_type,
		structure,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
		second_metric=None,
		second_metric_dict=None,
		second_metric_configs=None,
	):

		'''
		displays plot from metric dict

		'''

		if is_collection_derived_structure(structure):
			self.display_tissue_metric_plot(
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs
			)

		elif metric_type == 'per timepoint':
			self.display_per_timepoint_metric_plot(
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				second_metric=second_metric,
				second_metric_dict=second_metric_dict,
				second_metric_configs=second_metric_configs
			)

		elif metric_type == 'per lifetime':
			self.display_per_lifetime_metric_plot(
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs
			)




	def export_metric_data(
		self,
		outpath,
		metric_type,
		metric_dict,
		plot_type,
		structure,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
		second_metric=None,
		second_metric_dict=None,
		second_metric_configs=None,
	):

		'''
		exports data from metric dict

		'''

		if is_collection_derived_structure(structure):
			self.export_tissue_metric_data(
				outpath=outpath,
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs
			)

		elif metric_type == 'per timepoint':
			self.export_per_timepoint_metric_data(
				outpath=outpath,
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				second_metric=second_metric,
				second_metric_dict=second_metric_dict,
				second_metric_configs=second_metric_configs
			)

		elif metric_type == 'per lifetime':
			self.export_per_lifetime_metric_data(
				outpath=outpath,
				metric_dict=metric_dict,
				plot_type=plot_type,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs
			)



	def compile_per_timepoint_metric(
		self,
		datasets,
		collections,
		structure,
		metric,
		time_values,
		time_units,
		metric_configs
	):

		'''
		compile per timepoint metric

		'''

		# metrics dict to store metrics
		metric_dict = {}

		# iterate through collections
		for collection in collections:

			# create dict for collection
			metric_dict[collection] = {}

			# iterate through datasets
			for dataset in datasets:

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# compile per timepoint metric dict
				local_structure_metric_dict = dataset_seg.compile_per_timepoint_metric_dict(
					structure=structure,
					collection=collection,
					timepoint_ids=timepoint_ids,
					metric=metric,
					metric_configs=metric_configs
				)

				# store in dictionary
				metric_dict[collection][dataset] = local_structure_metric_dict

		return metric_dict


	def compile_tissue_metric(
		self,
		datasets,
		collections,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs
	):

		'''
		compile tissue metric

		'''

		# structure type of the collections the metric is computed on
		collection_structure = metric_collection_structure(metric_type, structure, metric)

		# metrics dict to store metrics
		metric_dict = {}

		# iterate through collections
		for collection in collections:

			# create dict for collection
			metric_dict[collection] = {}

			# iterate through datasets
			for dataset in datasets:

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# compile per timepoint metric dict
				local_structure_metric_dict = dataset_seg.compile_tissue_metric_dict(
					structure=collection_structure,
					collection=collection,
					timepoint_ids=timepoint_ids,
					metric=metric,
					metric_configs=metric_configs
				)

				# store in dictionary
				metric_dict[collection][dataset] = local_structure_metric_dict

		return metric_dict

		
	def compile_per_lifetime_metric(
		self,
		datasets,
		collections,
		structure,
		metric,
		metric_configs
	):

		'''
		compile per lifetime metric

		'''

		# metrics dict to store metrics
		metric_dict = {}

		# iterate through collections
		for collection in collections:

			# create dict for collection
			metric_dict[collection] = {}

			# iterate through datasets
			for dataset in datasets:

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']
			
				# compile metric
				global_structure_metric_dict = dataset_seg.compile_per_lifetime_metric_dict(
					structure=structure,
					collection=collection,
					metric=metric,
					metric_configs=metric_configs
				)

				# store in dictionary
				metric_dict[collection][dataset] = global_structure_metric_dict


		return metric_dict

	def compile_per_lifetime_metric_dict_for_distribution_plot(
		self,
		metric_dict,
		pool_across_datasets=False

	):

		'''
		compile per lifetime metric dict for distribution plot
	
		'''

		# lists to store data and labels
		data, labels = [], []
		pooled_data, pooled_labels = [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):

			# pooled data
			pooled_collection_data = []
			dataset_names = []

			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get metric values
				dataset_metric_values = [metric_value for global_structure_id, metric_value in sorted(dataset_dict.items())]

				# data and labels
				data.append(dataset_metric_values)
				labels.append(f'{collection} - {dataset}')

				# pooled data and labels
				pooled_collection_data += dataset_metric_values
				dataset_names.append(dataset)


			# compile pooled data
			pooled_data.append(pooled_collection_data)
			pooled_labels.append(f'{collection} - {",".join(dataset_names)}')
			

		# return pooled data
		if pool_across_datasets:
			return pooled_data, pooled_labels


		return data, labels


	def compile_per_timepoint_metric_dict_for_distribution_plot(
		self,
		metric_dict,
		pool_across_datasets=False
	):

		'''
		compile per timepoint metric dict for distribution plot
	
		'''

		# lists to store data and labels
		data, labels = [], []
		pooled_data, pooled_labels = [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):

			# pooled data
			pooled_collection_data = []
			dataset_names = []

			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get metric values
				dataset_metric_values = [metric_value for timepoint_id, timepoint_dict in sorted(dataset_dict.items()) for structure_id, metric_value in sorted(timepoint_dict.items())]

				# data and labels
				data.append(dataset_metric_values)
				labels.append(f'{collection} - {dataset}')

				# pooled data and labels
				pooled_collection_data += dataset_metric_values
				dataset_names.append(dataset)


			# compile pooled data
			pooled_data.append(pooled_collection_data)
			pooled_labels.append(f'{collection} - {",".join(dataset_names)}')
			

		# return pooled data
		if pool_across_datasets:
			return pooled_data, pooled_labels


		return data, labels


	def compile_per_timepoint_metric_dict_for_timeseries_plot(
		self,
		metric_dict,
		structure,
		time_values,
		time_units,
		plot_configs
	):

		'''
		compile per timepoint metric dict for timeseries plot

		'''

		# two lists to hold all information
		all_data, all_data_time_values, all_labels = [], [], []
		error_bars = []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):
			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids_to_compute = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# get timepoint vals
				dataset_time_vals = dataset_seg.timepoint_ids_to_time_series_axis(
					timepoint_ids=timepoint_ids_to_compute,
					time_units=time_units
				)
		
				# compile into a 2d list
				global_metric_dict = {}

				# number of timepoints
				num_timepoints = len(dataset_dict)

				# iterate through all structure ids
				for t_idx, (timepoint_id, timepoint_dict) in enumerate(sorted(dataset_dict.items())):
					for local_structure_id, metric_value in sorted(timepoint_dict.items()):

						# convert local structure id to global structure id
						global_structure_id = dataset_seg.local_structure_id_to_global_structure_id(
							timepoint_id=timepoint_id, 
							structure_type=structure, 
							structure_id=local_structure_id
						)

						if global_structure_id is None:
							continue

						# each global structure will have a list as long as number of timepoint ids
						if global_structure_id not in global_metric_dict:
							global_metric_dict[global_structure_id] = [np.nan]*num_timepoints
						
						# place metric value
						global_metric_dict[global_structure_id][t_idx] = metric_value
		

				# compile data into final lists
				dataset_metric_array, dataset_labels, dataset_time_values = [], [], []
				for global_structure_id, metric_list in sorted(global_metric_dict.items()):

					# convert to numpy array
					structure_time_vals = dataset_time_vals.copy()
					metric_array = np.array(metric_list)

					# align by
					if self.alignment_type_cbox.currentText() != 'none':
						structure_time_vals, metric_array = self.align_by(
							time_values=dataset_time_vals, 
							metric_array=metric_array, 
							structure=structure,
							global_structure_id=global_structure_id, 
							t_res=dataset_seg.configs['data_specs']['t_res'], 
							time_units=time_units,
							dataset_seg= dataset_seg,
							alignment_type=self.alignment_type_cbox.currentText(),
							timepoint_id_a=timepoint_ids_to_compute[0],
							timepoint_id_b=timepoint_ids_to_compute[-1],
							exclude_divisions=plot_configs['alignment - exclude divisions']
						)

				

					dataset_metric_array.append(metric_array)
					dataset_labels.append(f'{collection} - {dataset} - {global_structure_id}')
					dataset_time_values.append(structure_time_vals)


				# aggregate vs non-aggregate
				if plot_configs['aggregate']:
					aggregated_metric = utils.aggregate_metrics(dataset_metric_array, plot_configs['aggregate function'])
					all_data.append(aggregated_metric)

					# compute time values
					if self.alignment_type_cbox.currentText() == 'appearance':
						dataset_time_vals = np.arange(1, len(dataset_time_vals) + 1)
						dataset_time_vals = np.array([utils.compute_total_time(1, x, dataset_seg.configs['data_specs']['t_res'], time_units) for x in dataset_time_vals])
					elif self.alignment_type_cbox.currentText() == 'disappearance':
						dataset_time_vals = np.arange(1, len(dataset_time_vals) + 1)
						dataset_time_vals = np.array([utils.compute_total_time(1, x, dataset_seg.configs['data_specs']['t_res'], time_units) for x in dataset_time_vals])[::-1]*-1
					elif self.alignment_type_cbox.currentText() == 't0':
						if len(dataset_time_values) > 0:
							dataset_time_vals = dataset_time_values[0]
						else:
							# no structures so align the time values directly
							dataset_time_vals, _ = self.align_by(
								time_values=np.array(dataset_time_vals), 
								metric_array=np.full(len(dataset_time_vals), np.nan), 
								structure=structure,
								global_structure_id=None, 
								t_res=dataset_seg.configs['data_specs']['t_res'], 
								time_units=time_units,
								dataset_seg= dataset_seg,
								alignment_type='t0',
								timepoint_id_a=timepoint_ids_to_compute[0],
								timepoint_id_b=timepoint_ids_to_compute[-1],
								exclude_divisions=plot_configs['alignment - exclude divisions']
							)

					all_data_time_values.append(dataset_time_vals)
					all_labels.append(f'{collection} - {dataset}')
				else:
					all_data += dataset_metric_array
					all_data_time_values += dataset_time_values
					all_labels += dataset_labels


				# show error bars if aggregating
				if plot_configs['aggregate'] and plot_configs['error bars'] != 'none':
					error_bars.append(utils.aggregate_metrics(dataset_metric_array, plot_configs['error bars']))

		return all_data, all_data_time_values, all_labels, error_bars

	
	def align_by(
		self, 
		time_values, 
		metric_array, 
		structure, 
		global_structure_id, 
		t_res,
		time_units, 
		dataset_seg, 
		alignment_type,
		timepoint_id_a,
		timepoint_id_b,
		exclude_divisions=True,
	):

		'''
		align for per timepoint time series

		'''

		# n value
		n = len(time_values)
	

		# align based on type
		if alignment_type == 't0':


			# get the t0 and convert units
			t0_timepoint = dataset_seg.configs['data_specs']['t0']
			t0_time_units = utils.time_series_axis_offset(t0_timepoint, t_res, time_units)

			# subtract the time values by the t0 time value
			aligned_time_vals = time_values - t0_time_units

		elif alignment_type == 'appearance':
	
			# get first timepoint id of structure
			first_timepoint_id = dataset_seg.get_structure(structure, global_structure_id).first_timepoint_id()

			# get cutoff timepoint
			timepoint_id_cutoff = max(timepoint_id_a, 1)

			# ignore if in first timepoint id or before
			if first_timepoint_id <= timepoint_id_cutoff:
				return np.full(n, np.nan), np.full(n, np.nan)

			# for cells, ignore if the cell arose from a division
			if exclude_divisions and structure == 'cell':
				if dataset_seg.get_structure(structure, global_structure_id).is_from_division():
					return np.full(n, np.nan), np.full(n, np.nan)

			# align the time values
			aligned_time_vals = time_values - utils.time_series_axis_offset(first_timepoint_id, t_res, time_units)

			# remove negative time values and pad
			non_neg_mask = aligned_time_vals >= 0
			
			# remove nans and pad
			aligned_time_vals = utils.pad_1d_with_nans(aligned_time_vals[non_neg_mask], target_size=n, pad_position='end')
			metric_array = utils.pad_1d_with_nans(metric_array[non_neg_mask], target_size=n, pad_position='end')

		elif alignment_type == 'disappearance':
			
			# get last timepoint id
			last_timepoint_id = dataset_seg.get_structure(structure, global_structure_id).last_timepoint_id()

			# get cutoff timepoint
			timepoint_id_cutoff = min(timepoint_id_b, dataset_seg.num_timepoints())

			# ignore if in last timepoint or after
			if last_timepoint_id >= timepoint_id_cutoff:
				return np.full(n, np.nan), np.full(n, np.nan)

			# for cells, ignore if the cell disappeared due to a division
			if exclude_divisions and structure == 'cell':
				if dataset_seg.get_structure(structure, global_structure_id).divides():
					return np.full(n, np.nan), np.full(n, np.nan)

			# align the time values
			aligned_time_vals = time_values - utils.time_series_axis_offset(last_timepoint_id, t_res, time_units)
			
			# remove pos
			neg_mask = aligned_time_vals <= 0
			
			# remove nans and pad
			aligned_time_vals = utils.pad_1d_with_nans(aligned_time_vals[neg_mask], target_size=n, pad_position='start')
			metric_array = utils.pad_1d_with_nans(metric_array[neg_mask], target_size=n, pad_position='start')


		return aligned_time_vals, metric_array



	def compile_tissue_metric_dict_for_timeseries_plot(
		self,
		metric_dict,
		structure,
		time_values,
		time_units,
		plot_configs,
		aggregate
	):

		'''
		compile tissue metric dict for timeseries plot

		'''

		# two lists to hold all information
		all_data, all_data_time_values, all_labels = [], [], []
		error_bars = []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):
			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids_to_compute = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# get timepoint vals
				dataset_time_vals = dataset_seg.timepoint_ids_to_time_series_axis(
					timepoint_ids=timepoint_ids_to_compute,
					time_units=time_units
				)

				# number of timepoints
				num_timepoints = len(timepoint_ids_to_compute)

				# compile into a 2d list
				metric_list = [np.nan]*num_timepoints

				# error bars are only computed if multiple measurements are aggregated in each timepoint
				show_error_bars = aggregate and plot_configs['error bars'] != 'none'
				error_list = [np.nan]*num_timepoints

				# iterate through metric values
				for timepoint_id, metric_values in sorted(dataset_dict.items()):

					# t_idx is index of timepoint id in timepoint ids to compute
					t_idx = timepoint_ids_to_compute.index(timepoint_id)

					# place metric value
					if aggregate:
						metric_list[t_idx] = utils.aggregate_metrics(metric_values, plot_configs['aggregate function'])
					else:
						metric_list[t_idx] = metric_values[0]

					# error bar for the measurements of this timepoint
					if show_error_bars:
						error_list[t_idx] = utils.aggregate_metrics(metric_values, plot_configs['error bars'])

				
				# copy the time values
				d_time_vals = dataset_time_vals.copy()

				# align by
				if self.alignment_type_cbox.currentText() != 'none':
					d_time_vals, metric_array = self.align_by(
						time_values=np.array(dataset_time_vals), 
						metric_array=np.array(metric_list), 
						structure=structure,
						global_structure_id=None, 
						t_res=dataset_seg.configs['data_specs']['t_res'], 
						time_units=time_units,
						dataset_seg= dataset_seg,
						alignment_type=self.alignment_type_cbox.currentText(),
						timepoint_id_a=timepoint_ids_to_compute[0],
						timepoint_id_b=timepoint_ids_to_compute[-1],
						exclude_divisions=plot_configs['alignment - exclude divisions']
					)



				all_data.append(metric_list)
				all_data_time_values.append(d_time_vals)
				all_labels.append(f'{collection} - {dataset}')
			

				# one error bar per timepoint if aggregating
				if show_error_bars:
					error_bars.append(np.array(error_list))


		return all_data, all_data_time_values, all_labels, error_bars


	def compile_per_timepoint_metric_dict_for_timeseries_export(
		self,
		metric_dict,
		structure,
		time_values,
		time_units,
		plot_configs
	):

		'''
		compile per timepoint metric dict for timeseries export

		'''

		# lists to store data
		all_data, all_data_time_values, all_structure_labels, all_labels = [], [], [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):
			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids_to_compute = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# get timepoint vals
				dataset_time_vals = dataset_seg.timepoint_ids_to_time_series_axis(
					timepoint_ids=timepoint_ids_to_compute,
					time_units=time_units
				)
		
				# compile into a 2d list
				global_metric_dict = {}

				# number of timepoints
				num_timepoints = len(dataset_dict)

				# iterate through all structure ids
				for t_idx, (timepoint_id, timepoint_dict) in enumerate(sorted(dataset_dict.items())):
					for local_structure_id, metric_value in sorted(timepoint_dict.items()):

						# convert local structure id to global structure id
						global_structure_id = dataset_seg.local_structure_id_to_global_structure_id(
							timepoint_id=timepoint_id, 
							structure_type=structure, 
							structure_id=local_structure_id
						)

						if global_structure_id is None:
							continue

						# each global structure will have a list as long as number of timepoint ids
						if global_structure_id not in global_metric_dict:
							global_metric_dict[global_structure_id] = [np.nan]*num_timepoints
						
						# place metric value
						global_metric_dict[global_structure_id][t_idx] = metric_value
					
				
				# compile data into final lists
				dataset_metric_array, dataset_structure_labels, structure_time_vals_all = [], [], []
				for global_structure_id, metric_list in sorted(global_metric_dict.items()):

					# convert to numpy array
					structure_time_vals = dataset_time_vals.copy()
					metric_array = np.array(metric_list)

					# align by
					if self.alignment_type_cbox.currentText() != 'none':
						structure_time_vals, metric_array = self.align_by(
							time_values=structure_time_vals, 
							metric_array=metric_array, 
							structure=structure,
							global_structure_id=global_structure_id, 
							t_res=dataset_seg.configs['data_specs']['t_res'], 
							time_units=time_units,
							dataset_seg= dataset_seg,
							alignment_type=self.alignment_type_cbox.currentText(),
							timepoint_id_a=timepoint_ids_to_compute[0],
							timepoint_id_b=timepoint_ids_to_compute[-1],
							exclude_divisions=plot_configs['alignment - exclude divisions']
						)


					structure_time_vals_all.append(structure_time_vals)
					dataset_metric_array.append(metric_array.tolist())
					dataset_structure_labels.append(f'Global {structure} {global_structure_id}')


				# compute time values
				if self.alignment_type_cbox.currentText() == 'appearance':
					dataset_time_vals = np.arange(1, len(dataset_time_vals) + 1)
					dataset_time_vals = np.array([utils.compute_total_time(1, x, dataset_seg.configs['data_specs']['t_res'], time_units) for x in dataset_time_vals])
				elif self.alignment_type_cbox.currentText() == 'disappearance':
					dataset_time_vals = np.arange(1, len(dataset_time_vals) + 1)
					dataset_time_vals = np.array([utils.compute_total_time(1, x, dataset_seg.configs['data_specs']['t_res'], time_units) for x in dataset_time_vals])[::-1]*-1
				elif self.alignment_type_cbox.currentText() == 't0':
					if len(structure_time_vals_all) > 0:
						dataset_time_vals = np.array(structure_time_vals_all[0])
					else:
						# no structures so align the time values directly
						dataset_time_vals, _ = self.align_by(
							time_values=np.array(dataset_time_vals), 
							metric_array=np.full(len(dataset_time_vals), np.nan), 
							structure=structure,
							global_structure_id=None, 
							t_res=dataset_seg.configs['data_specs']['t_res'], 
							time_units=time_units,
							dataset_seg= dataset_seg,
							alignment_type='t0',
							timepoint_id_a=timepoint_ids_to_compute[0],
							timepoint_id_b=timepoint_ids_to_compute[-1],
							exclude_divisions=plot_configs['alignment - exclude divisions']
						)


				# append the raw data
				all_data.append(dataset_metric_array)
				all_data_time_values.append(dataset_time_vals)
				all_structure_labels.append(dataset_structure_labels)
				all_labels.append(f'{collection} - {dataset}')

		return all_data, all_data_time_values, all_structure_labels, all_labels

	

	def compile_tissue_metric_dict_for_timeseries_export(
		self,
		metric_dict,
		structure,
		time_values,
		time_units,
		plot_configs
	):

		'''
		compile tissue metric dict for timeseries

		'''

		# lists to store data
		all_data, all_data_time_values, all_structure_labels, all_labels = [], [], [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):
			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset]['seg']

				# compute timepoint ids from time values
				timepoint_ids_to_compute = dataset_seg.timepoint_ids_from_time_values(time_values, time_units)

				# get timepoint vals
				dataset_time_vals = dataset_seg.timepoint_ids_to_time_series_axis(
					timepoint_ids=timepoint_ids_to_compute,
					time_units=time_units
				)

				# number of timepoints
				num_timepoints = len(timepoint_ids_to_compute)

				# compile into a 2d list
				dataset_metric_dict = {}

				# iterate through timepoints
				timepoint_metrics = []
				for timepoint_id, metric_list in sorted(dataset_dict.items()):
					for i, metric_val in  enumerate(metric_list, start=1):

						if i not in dataset_metric_dict:
							dataset_metric_dict[i] = [np.nan]*num_timepoints
			
						# t_idx is index of timepoint id in timepoint ids to compute
						t_idx = timepoint_ids_to_compute.index(timepoint_id)

						# place metric value
						dataset_metric_dict[i][t_idx] = metric_val




				# time values for dataset, needed even if there are no measurements
				d_time_vals = dataset_time_vals.copy()
				if self.alignment_type_cbox.currentText() != 'none':
					d_time_vals, _ = self.align_by(
						time_values=np.array(dataset_time_vals), 
						metric_array=np.full(num_timepoints, np.nan), 
						structure=structure,
						global_structure_id=None, 
						t_res=dataset_seg.configs['data_specs']['t_res'], 
						time_units=time_units,
						dataset_seg= dataset_seg,
						alignment_type=self.alignment_type_cbox.currentText(),
						timepoint_id_a=timepoint_ids_to_compute[0],
						timepoint_id_b=timepoint_ids_to_compute[-1],
						exclude_divisions=plot_configs['alignment - exclude divisions']
					)

				# compile data into final lists
				dataset_metric_array, dataset_structure_labels = [], []
				for id_, metric_list in sorted(dataset_metric_dict.items()):


					# copy the time values
					d_time_vals = dataset_time_vals.copy()

					# align by
					if self.alignment_type_cbox.currentText() != 'none':
						d_time_vals, metric_array = self.align_by(
							time_values=np.array(dataset_time_vals), 
							metric_array=np.array(metric_list), 
							structure=structure,
							global_structure_id=None, 
							t_res=dataset_seg.configs['data_specs']['t_res'], 
							time_units=time_units,
							dataset_seg= dataset_seg,
							alignment_type=self.alignment_type_cbox.currentText(),
							timepoint_id_a=timepoint_ids_to_compute[0],
							timepoint_id_b=timepoint_ids_to_compute[-1],
							exclude_divisions=plot_configs['alignment - exclude divisions']
						)




					dataset_metric_array.append(metric_list)
					dataset_structure_labels.append(f'Measurement {id_}')

				# append the raw data
				all_data.append(dataset_metric_array)
				all_data_time_values.append(d_time_vals)
				all_structure_labels.append(dataset_structure_labels)
				all_labels.append(f'{collection} - {dataset}')

		return all_data, all_data_time_values, all_structure_labels, all_labels


	
	def compile_per_timepoint_metric_dict_for_distribution_export(
		self,
		metric_dict,
		pool_across_datasets=False
	):

		'''
		compile per timepoint metric dict for distribution export
	
		'''

		# lists to store data and labels
		dataset_labels, data, structure_labels = [], [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):

			# pooled data
			pooled_collection_data, pooled_collection_structure_labels = [], []
			dataset_names = []

			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get labels for each structure  metric values
				dataset_structure_labels, dataset_metric_values = [], []
				for timepoint_id, timepoint_dict in sorted(dataset_dict.items()):
					for local_structure_id, metric_value in sorted(timepoint_dict.items()):
						dataset_structure_labels.append(f'{timepoint_id} - {local_structure_id}')
						dataset_metric_values.append(metric_value)

				# data and labels
				dataset_labels.append(f'{collection} - {dataset}')
				data.append(dataset_metric_values)
				structure_labels.append(dataset_structure_labels)

				# pooled data and labels
				pooled_collection_data += dataset_metric_values
				pooled_collection_structure_labels += [f'{dataset} - {label}' for label in dataset_structure_labels]

			# compile pooled data
			if pool_across_datasets:
				data.append(pooled_collection_data)
				structure_labels.append(pooled_collection_structure_labels)
				dataset_labels.append(f'{collection} - pooled across datasets')
			

		return dataset_labels, data, structure_labels


	def compile_per_lifetime_metric_dict_for_distribution_export(
		self,
		metric_dict,
		pool_across_datasets=False
	):

		'''
		compile per lifetime metric dict for distribution export
	
		'''

		# lists to store data and labels
		dataset_labels, data, structure_labels = [], [], []

		# iterate through collections and datasets
		for collection, collection_dict in sorted(metric_dict.items()):

			# pooled data
			pooled_collection_data, pooled_collection_structure_labels = [], []
			dataset_names = []

			for dataset, dataset_dict in sorted(collection_dict.items()):

				# get labels for each structure  metric values
				dataset_structure_labels, dataset_metric_values = [], []

				for global_structure_id, metric_value in sorted(dataset_dict.items()):
					dataset_structure_labels.append(f'{global_structure_id}')
					dataset_metric_values.append(metric_value)

				# data and labels
				dataset_labels.append(f'{collection} - {dataset}')
				data.append(dataset_metric_values)
				structure_labels.append(dataset_structure_labels)

				# pooled data and labels
				pooled_collection_data += dataset_metric_values
				pooled_collection_structure_labels += [f'{dataset} - {label}' for label in dataset_structure_labels]

			# compile pooled data
			if pool_across_datasets:
				data.append(pooled_collection_data)
				structure_labels.append(pooled_collection_structure_labels)
				dataset_labels.append(f'{collection} - pooled across datasets')
			

		return dataset_labels, data, structure_labels


	def display_per_lifetime_metric_plot(
		self,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
	):

		'''
		display per lifetime metric plot

		'''

		if plot_type == 'distribution':
	 	
			data, labels = self.compile_per_lifetime_metric_dict_for_distribution_plot(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# display
			self.display_distribution_plot(
				data=data,
				labels=labels,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=None,
				time_units=metric_configs['time units'],
				plot_configs=plot_configs,
				metric_configs=metric_configs
			)


	def display_tissue_metric_plot(
		self,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
	):

		'''
		display tissue metric plot

		'''

		if plot_type == 'time series':
	 	
			# compile metric dict for time series
			data, data_time_values, labels, error_bars = self.compile_tissue_metric_dict_for_timeseries_plot(
				metric_dict=metric_dict,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				plot_configs=plot_configs,
				aggregate=metrics[metric_type][structure][metric]['time series type']=='multiple measurement'
			)

			# display time series
			self.display_time_series_plot(
				data=data,
				data_time_values=data_time_values,
				labels=labels,
				error_bars=error_bars,
				metric_type=metric_type,
				structure=structure,
				metric=metric,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				exclude_aggregate_label=metrics[metric_type][structure][metric]['time series type'] == 'single measurement'
			)



	def display_per_timepoint_metric_plot(
		self,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
		second_metric=None,
		second_metric_dict=None,
		second_metric_configs=None,
	):

		'''
		display per timepoint metric plot

		'''

		if plot_type == 'distribution':

			# compile metric dict
			data, labels = self.compile_per_timepoint_metric_dict_for_distribution_plot(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# display
			self.display_distribution_plot(
				data=data,
				labels=labels,
				structure=structure,
				metric_type=metric_type,
				metric=metric,
				time_values=time_values,
				time_units=time_units,
				plot_configs=plot_configs,
				metric_configs=metric_configs
			)

		elif plot_type == 'correlation':
			
			# compile metric dict for both metrics
			data_x, labels_x = self.compile_per_timepoint_metric_dict_for_distribution_plot(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			data_y, labels_y = self.compile_per_timepoint_metric_dict_for_distribution_plot(
				metric_dict=second_metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# display
			self.display_correlation_plot(
				data_x=data_x,
				labels_x=labels_x,
				data_y=data_y,
				labels_y=labels_y,
				metric_x=metric,
				metric_y=second_metric,
				metric_type=metric_type,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				metric_x_configs=metric_configs,
				metric_y_configs=second_metric_configs,
				plot_configs=plot_configs
			)


		elif plot_type == 'binned bar':
			
			# compile metric dict for both metrics
			data_x, labels_x = self.compile_per_timepoint_metric_dict_for_distribution_plot(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			data_y, labels_y = self.compile_per_timepoint_metric_dict_for_distribution_plot(
				metric_dict=second_metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# display
			self.display_binned_bar_plot(
				data_x=data_x,
				labels_x=labels_x,
				data_y=data_y,
				labels_y=labels_y,
				metric_x=metric,
				metric_y=second_metric,
				metric_type=metric_type,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				metric_x_configs=metric_configs,
				metric_y_configs=second_metric_configs,
				plot_configs=plot_configs
			)


		elif plot_type == 'time series':
			
			# compile metric dict for time series
			data, data_time_values, labels, error_bars = self.compile_per_timepoint_metric_dict_for_timeseries_plot(
				metric_dict=metric_dict,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				plot_configs=plot_configs
			)

			# display time series
			self.display_time_series_plot(
				data=data,
				data_time_values=data_time_values,
				labels=labels,
				error_bars=error_bars,
				metric_type=metric_type,
				structure=structure,
				metric=metric,
				time_units=time_units,
				metric_configs=metric_configs,
				plot_configs=plot_configs
			)


	def export_per_lifetime_metric_data(
		self,
		outpath,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs
	):

		'''
		export per lifetime metric data

		'''

		if plot_type == 'distribution':

			dataset_labels, data, structure_labels = self.compile_per_lifetime_metric_dict_for_distribution_export(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# export 
			self.export_distribution_plot_data(
				outpath=outpath,
				data=data,
				dataset_labels=dataset_labels,
				structure_labels=structure_labels,
				structure=structure,
				time_values=None,
				time_units=metric_configs['time units'],
				metric_type=metric_type,
				metric=metric,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				structure_identifier_label=f'Global {structure} id',
			)


	def export_tissue_metric_data(
		self,
		outpath,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs
	):

		'''
		export tissue metric data

		'''

		if plot_type == 'time series':

			# compile metric dict for time series
			data, data_time_values, structure_labels, labels = self.compile_tissue_metric_dict_for_timeseries_export(
				metric_dict=metric_dict,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				plot_configs=plot_configs
			)

			# export 
			self.export_time_series_plot_data(
				outpath=outpath,
				data=data,
				data_time_values=data_time_values,
				data_structure_labels=structure_labels,
				labels=labels,
				time_values=time_values,
				time_units=time_units,
				metric_type=metric_type,
				metric=metric,
				structure=structure,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				exclude_aggregates=metrics[metric_type][structure][metric]['time series type'] == 'single measurement'
			)




	def export_per_timepoint_metric_data(
		self,
		outpath,
		metric_dict,
		plot_type,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		metric_configs,
		plot_configs,
		second_metric=None,
		second_metric_dict=None,
		second_metric_configs=None
	):

		'''
		export per timepoint metric data

		'''

		if plot_type == 'distribution':

			# compile metric dict
			dataset_labels, data, structure_labels = self.compile_per_timepoint_metric_dict_for_distribution_export(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# export 
			self.export_distribution_plot_data(
				outpath=outpath,
				data=data,
				dataset_labels=dataset_labels,
				structure_labels=structure_labels,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				metric_type=metric_type,
				metric=metric,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
				structure_identifier_label=f'Timepoint - Local {structure} id'
			)

		elif plot_type == 'correlation':
			
			# compile metric dict
			dataset_labels_x, data_x, structure_labels_x = self.compile_per_timepoint_metric_dict_for_distribution_export(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# compile metric dict
			dataset_labels_y, data_y, structure_labels_y = self.compile_per_timepoint_metric_dict_for_distribution_export(
				metric_dict=second_metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# export 
			self.export_correlation_plot_data(
				outpath=outpath,
				data_x=data_x,
				dataset_labels_x=dataset_labels_x,
				structure_labels_x=structure_labels_x,
				data_y=data_y,
				dataset_labels_y=dataset_labels_y,
				structure_labels_y=structure_labels_y,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				metric_type=metric_type,
				metric_x=metric,
				metric_y=second_metric,
				metric_x_configs=metric_configs,
				metric_y_configs=second_metric_configs,
				plot_configs=plot_configs
			)


		elif plot_type == 'binned bar':
			
			# compile metric dict
			dataset_labels_x, data_x, structure_labels_x = self.compile_per_timepoint_metric_dict_for_distribution_export(
				metric_dict=metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# compile metric dict
			dataset_labels_y, data_y, structure_labels_y = self.compile_per_timepoint_metric_dict_for_distribution_export(
				metric_dict=second_metric_dict,
				pool_across_datasets=plot_configs['pool across datasets']
			)

			# export 
			self.export_binned_bar_plot_data(
				outpath=outpath,
				data_x=data_x,
				dataset_labels_x=dataset_labels_x,
				structure_labels_x=structure_labels_x,
				data_y=data_y,
				dataset_labels_y=dataset_labels_y,
				structure_labels_y=structure_labels_y,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				metric_type=metric_type,
				metric_x=metric,
				metric_y=second_metric,
				metric_x_configs=metric_configs,
				metric_y_configs=second_metric_configs,
				plot_configs=plot_configs
			)


		elif plot_type == 'time series':
		
			# compile metric dict for time series
			data, data_time_values, structure_labels, labels = self.compile_per_timepoint_metric_dict_for_timeseries_export(
				metric_dict=metric_dict,
				structure=structure,
				time_values=time_values,
				time_units=time_units,
				plot_configs=plot_configs
			)

			
			# export 
			self.export_time_series_plot_data(
				outpath=outpath,
				data=data,
				data_time_values=data_time_values,
				data_structure_labels=structure_labels,
				labels=labels,
				time_values=time_values,
				time_units=time_units,
				metric_type=metric_type,
				metric=metric,
				structure=structure,
				metric_configs=metric_configs,
				plot_configs=plot_configs,
			)

		

	def display_binned_bar_plot(
		self,
		data_x,
		labels_x,
		data_y,
		labels_y,
		metric_x,
		metric_y,
		metric_type,
		structure,
		time_values,
		time_units,
		metric_x_configs,
		metric_y_configs,
		plot_configs
	):


		'''
		display binned bar plot

		'''

		# get aggregate function
		aggregate_function = plot_configs['aggregate function']

		# get number of bins
		num_bins = plot_configs['binned bar plot num bins']

		# get bins
		bin_min = plot_configs['binned bar plot bin min']
		bin_max = plot_configs['binned bar plot bin max']

		# check if metric_x is discrete (rate of change of a discrete metric is continuous)
		is_discrete = metrics[metric_type][structure][metric_x].get('discrete', False) and not self.is_rate_of_change(metric_type, structure, metric_x_configs)

		# generate bins
		if is_discrete:
			# for discrete metrics, create bins for each integer value
			# bin edges are at 0.5, 1.5, 2.5, etc. so integers map to their own bins
			integer_values = np.arange(int(bin_min), int(bin_max) + 1)
			bins = np.arange(int(bin_min) - 0.5, int(bin_max) + 1.5)
		else:
			# for continuous metrics, use linspace
			bins = np.linspace(bin_min, bin_max, num_bins+1)

		# error bars
		error_bars = plot_configs['error bars']


		# compile data
		bar_plot_data, bar_plot_labels, bar_plot_errors = [], [], []
		num_outside_bins, num_values = 0, 0
		for data_x_row, data_y_row, label in zip(data_x, data_y, labels_x):

			# mask out data that is not nan in both
			data_x_row, data_y_row = np.array(data_x_row), np.array(data_y_row)
			mask = ~np.isnan(data_x_row) & ~np.isnan(data_y_row)
			data_x_row, data_y_row = data_x_row[mask], data_y_row[mask]

			# bin metric a 
			bin_indices = np.digitize(data_x_row, bins)
			bin_indices[data_x_row == bins[-1]] = len(bins) - 1

			# count values that are not in any bin
			num_outside_bins += np.count_nonzero((bin_indices == 0) | (bin_indices == len(bins)))
			num_values += len(bin_indices)

			# for all structures in with metric in bin
			# aggregate other metric
			# loop through actual bins (1 to len(bins)-1)
			# rightmost bin includes values equal to bin_max
			aggregated = []
			errors = []
			for i in range(1, len(bins)):

				# extract second metric data for bin
				# for rightmost bin, include values equal to bin_max
				bin_metrics = data_y_row[bin_indices == i]

				# ignore if not elements in bin
				if len(bin_metrics) == 0:
					aggregated.append(0)
					errors.append(0)
					continue

				# aggregate second metric
				aggregated.append(utils.aggregate_metrics(bin_metrics, aggregate_function))

				if error_bars != 'none':
					errors.append(utils.aggregate_metrics(bin_metrics, error_bars))
				else:
					errors.append([])
			
			# append data
			bar_plot_data.append(aggregated)

			# append labels
			bar_plot_labels.append(label)

			# append errors
			bar_plot_errors.append(errors)

	
		# compile metric configs
		metric_x_config_names = sorted(metrics[metric_type][structure][metric_x]['configs'] + type_configs(metric_type, structure))
		metric_x_configs_string = ' | '.join([f'{metric_config_name}: {metric_x_configs[metric_config_name]}' for metric_config_name in metric_x_config_names])
	
		metric_y_config_names = sorted(metrics[metric_type][structure][metric_y]['configs'] + type_configs(metric_type, structure))
		metric_y_configs_string = ' | '.join([f'{metric_config_name}: {metric_y_configs[metric_config_name]}' for metric_config_name in metric_y_config_names])

		time_string = f'{self.time_values_to_string(time_values)} ({time_units})'

		# title
		title = f'Metrics: {metric_x} vs {metric_y}\nMetric (x) Configurations: {metric_x_configs_string}\nMetric (y) Configurations: {metric_y_configs_string}\nTime: {time_string}'
		if num_outside_bins > 0:
			title += f'\nNot shown (outside bin min and bin max): {num_outside_bins} of {num_values} values'
		
		# set x and y label
		x_units = self.get_units(metric_x, structure, metric_type, metric_configs=metric_x_configs)
		y_units = self.get_units(metric_y, structure, metric_type, metric_configs=metric_y_configs)

		if x_units is None:
			x_label = f'{metric_x}'
		else:
			x_label = f'{metric_x} ({x_units})'


		if y_units is None:
			y_label = f'{metric_y} - {aggregate_function}'
		else:
			y_label = f'{metric_y} ({y_units}) - {aggregate_function}'

		# display bar plot
		self.display_bar_plot(
			data=bar_plot_data,
			bins=bins,
			y_err=bar_plot_errors if error_bars != 'none' else None,
			labels=bar_plot_labels,
			title=title,
			x_label=x_label,
			y_label=y_label,
			fill=plot_configs['fill'],
			alpha=plot_configs['alpha'],
			legend=plot_configs['legend'],
			is_discrete=is_discrete
		)


	def display_bar_plot(
		self,
		data,
		bins,
		y_err=None,
		labels=None,
		title=None,
		x_label=None,
		y_label=None,
		fill=True,
		alpha=None,
		legend=False,
		is_discrete=False,
	):

		'''
		display bar plot


		'''


		# create figure and axis
		fig = plt.figure()
		ax = plt.gca()

		# compute x coordinates for bars
		# which is center of bins (no infinity bins)
		x = (bins[:-1] + bins[1:])/2
		bin_width = bins[1] - bins[0]
		width = 0.8 * bin_width / len(data)


		# iterate through bar plot data
		for i, group_bar_plot_data in enumerate(data):

			# compute offset
			offset = (i - len(data) / 2) * width + width / 2

			# bar plot
			plt.bar(
				x=x+offset,
				yerr=y_err[i] if y_err is not None else None,
				height=group_bar_plot_data,
				width=width,
				capsize=4,
				label=labels[i] if labels is not None else None,
				fill=fill,
				alpha=alpha
			)

		# create bin labels
		if is_discrete:
			# for discrete metrics, show integer values as labels
			tick_labels = [str(int(val)) for val in np.arange(int(bins[0] + 0.5), int(bins[-1] + 0.5))]
		else:
			# for continuous metrics, show intervals (no infinity bins)
			# leftmost bin: [bin_min, next_boundary)
			# rightmost bin: [last_boundary, bin_max]
			tick_labels = []
			for idx, (a, b) in enumerate(zip(bins[:-1], bins[1:])):
				if idx == len(bins) - 2:  # rightmost bin
					tick_labels.append(f'[{np.round(a,1)}, {np.round(b,1)}]')
				else:
					tick_labels.append(f'[{np.round(a,1)}, {np.round(b,1)})')

	
		# x ticks
		plt.xticks(
			ticks=x, 
			labels=tick_labels
		)
	
		# legend
		if legend:
			plt.legend()

		# title and label
		plt.title(title, fontsize=5)
		plt.xlabel(x_label, labelpad=20)
		plt.ylabel(y_label, labelpad=20)
		plt.tight_layout()
		plt.show()


	def compile_per_timepoint_metric_dict(
		self,
		structure_ids_dict,
		metric,
		metric_configs,
		structure,
		pool_across_datasets=False
	):

		'''
		compiles metrics dict

		'''


		# dict that maps dataset name
		# to metric and valid local structure ids
		metrics_dict = {}

		# iterate through collections
		for collection_name, collection_dict in sorted(structure_ids_dict.items()):

			# create dict for collections
			metrics_dict[collection_name] = {}

			# if pooled then create a pooled dataset
			if pool_across_datasets:
				dataset_names = sorted(collection_dict.keys())
				pooled_dataset_name = 'pooled - ' + ', '.join(dataset_names)
				metrics_dict[collection_name][pooled_dataset_name] = {}

			# iterate through datasets
			for dataset_name, local_structure_ids_dict in sorted(collection_dict.items()):

				# if not pooling then create dict
				if not pool_across_datasets:
					metrics_dict[collection_name][dataset_name] = {}

				# get dataset object
				dataset_seg = self.main_widget.datasets[dataset_name]['seg']

				# iterate through timepoint ids
				for timepoint_id, timepoint_structure_ids in sorted(local_structure_ids_dict.items()):

					# get timepoint
					timepoint = dataset_seg.get_timepoint(timepoint_id)

					# compute metric values
					metric_vals = timepoint.compute_structure_metric(
						structure=structure,
						local_structure_ids=timepoint_structure_ids,
						metric_name=metric,
						metric_configs=metric_configs
					)

					# store in metrics dict
					for metric_val, local_structure_id in zip(metric_vals, timepoint_structure_ids):

						if pool_across_datasets:
							metrics_dict[collection_name][pooled_dataset_name][f'{dataset_name}-{timepoint_id}-{local_structure_id}'] = metric_val
						else:
							metrics_dict[collection_name][dataset_name][f'{timepoint_id}-{local_structure_id}'] = metric_val

		return metrics_dict


	def display_correlation_plot(
		self,
		data_x,
		labels_x,
		data_y,
		labels_y,
		metric_x,
		metric_y,
		metric_type,
		structure,
		time_values,
		time_units,
		metric_x_configs,
		metric_y_configs,
		plot_configs,
	):


		'''
		displays correlation plot

		'''

		# compile histogram data
		scatter_plot_data, scatter_plot_labels = [], []
		for data_x_row, data_y_row, label in zip(data_x, data_y, labels_x):

			# mask out data that is not nan in both
			data_x_row, data_y_row = np.array(data_x_row), np.array(data_y_row)
			mask = ~np.isnan(data_x_row) & ~np.isnan(data_y_row)
			data_x_row, data_y_row = data_x_row[mask], data_y_row[mask]

			scatter_plot_data.append((data_x_row, data_y_row))
			scatter_plot_labels.append(label)

		# compile metric configs
		metric_x_config_names = sorted(metrics[metric_type][structure][metric_x]['configs'] + type_configs(metric_type, structure))
		metric_x_configs_string = ' | '.join([f'{metric_config_name}: {metric_x_configs[metric_config_name]}' for metric_config_name in metric_x_config_names])
	
		metric_y_config_names = sorted(metrics[metric_type][structure][metric_y]['configs'] + type_configs(metric_type, structure))
		metric_y_configs_string = ' | '.join([f'{metric_config_name}: {metric_y_configs[metric_config_name]}' for metric_config_name in metric_y_config_names])

		time_string = f'{self.time_values_to_string(time_values)} ({time_units})'

		# title
		title = f'Metrics: {metric_x} vs {metric_y}\nMetric (x) Configurations: {metric_x_configs_string}\nMetric (y) Configurations: {metric_y_configs_string}\nTime: {time_string}'
		
		# set x and y label
		x_units = self.get_units(metric_x, structure, metric_type, metric_configs=metric_x_configs)
		y_units = self.get_units(metric_y, structure, metric_type, metric_configs=metric_y_configs)

		if x_units is None:
			x_label = f'{metric_x}'
		else:
			x_label = f'{metric_x} ({x_units})'


		if y_units is None:
			y_label = f'{metric_y}'
		else:
			y_label = f'{metric_y} ({y_units})'



		# display scatter plot
		self.display_scatter_plot(
			data=scatter_plot_data,
			labels=scatter_plot_labels,
			x_label=x_label,
			y_label=y_label,
			title=title,
			legend=plot_configs['legend'],
			marker=plot_configs['marker - correlation'],
			correlation=plot_configs['display correlation']

		)


	def display_time_series_plot(
		self,
		data,
		data_time_values,
		labels,
		error_bars,
		metric_type,
		structure,
		metric,
		time_units,
		metric_configs,
		plot_configs,
		exclude_aggregate_label=False,
	):

		'''
		display time series plot

		'''


		# normalize by first timepoint
		if plot_configs['normalize by first timepoint']:
			data = [utils.normalize_time_series_by_first_valid_timepoint(data_row, exclude_if_no_data_in_first_timepoint=plot_configs['normalize by first timepoint - exclude if no data in first timepoint']) for data_row in data]


		# compile metric configs
		metric_config_names = sorted(metrics[metric_type][structure][metric]['configs'] + type_configs(metric_type, structure))
		metric_configs_string = ' | '.join([f'{metric_config_name}: {metric_configs[metric_config_name]}' for metric_config_name in metric_config_names])


		# axis labels
		if self.metric_type_cbox.currentText() == 'per timepoint' and self.alignment_type_cbox.currentText() != 'none':
			x_label = f'time ({time_units}) aligned by {self.alignment_type_cbox.currentText()}'

			if plot_configs['alignment - exclude divisions'] and not is_collection_derived_structure(structure):
				metric_configs_string += ' | exclude cell divisions'
		else:
			x_label = f'time ({time_units})'

		# title
		title = f'Metric: {metric}\nConfigurations: {metric_configs_string}'

		
		if self.is_rate_of_change(metric_type, structure, metric_configs):
			title += f'\nRate of Change'

		# units include rate of change
		metric_units = self.get_units(metric, structure, metric_type, metric_configs=metric_configs)
		if metric_units is None:
			y_label = f'{metric}'
		else:
			y_label = f'{metric} ({metric_units})'
		
		# aggregate
		if not exclude_aggregate_label and (plot_configs['aggregate'] or is_collection_derived_structure(structure)):
			y_label += f' - Aggregate: {plot_configs["aggregate function"]}' 
			title += f'\nAggregate Function: {plot_configs["aggregate function"]}'

		# normalized
		if plot_configs['normalize by first timepoint']:
			y_label += f' - Normalized' 
			title += f'\nNormalized by First Timepoint'
			if plot_configs['normalize by first timepoint - exclude if no data in first timepoint']:
				y_label += ' (excluded if no data in first timepoint)'
				title +=  ' (excluded if no data in first timepoint)'


		# create time series plot
		utils.display_line_plot(
			x=data_time_values,
			y=data,
			labels=labels if len(labels) < 20 else None,
			x_label=x_label,
			y_label=y_label,
			title=title,
			y_err=error_bars,	
			integer_time_labels_only=time_units=='timepoints',
			legend=plot_configs['legend'],
			marker=plot_configs['marker - time series'],
		)


	def time_values_to_string(self, time_values):

		'''
		create string from time values

		'''

		if time_values == 'all':
			return 'all'

		time_string = ''

		for i, time_value in enumerate(time_values):

			if i > 0:
				time_string += ','

			if len(time_value) == 2:
				time_string += f'{time_value[0]}-{time_value[1]}'
			else:
				time_string += f'{time_value[0]}'

		return time_string


	def display_distribution_plot(
		self,
		data,
		labels,
		structure,
		metric_type,
		metric,
		time_values,
		time_units,
		plot_configs,
		metric_configs,
	):


		'''
		display distribution plot

		'''

		# compile metric configs
		metric_config_names = sorted(metrics[metric_type][structure][metric]['configs'] + type_configs(metric_type, structure))
		metric_configs_string = ', '.join([f'{metric_config_name}={metric_configs[metric_config_name]}' for metric_config_name in metric_config_names])
	
		# title
		title = f'Metric: {metric}\nConfigurations: {metric_configs_string}'

		if time_values is not None:
			time_string = f'{self.time_values_to_string(time_values)} ({time_units})'
			title += f'\nTime: {time_string}'
		
		# data label
		units = self.get_units(metric, structure, metric_type=metric_type, metric_configs=metric_configs)
		data_label = f'{metric}' if units is None else f'{metric} ({units})'

		# discrete metric (rate of change of a discrete metric is continuous)
		discrete = metric_units(metric_type, structure, metric, metric_configs) == 'count' and not self.is_rate_of_change(metric_type, structure, metric_configs)

		# polar plot angle range and units can be different than the metric
		plot_type = self.distribution_plot_type_cbox.currentText()
		if plot_type == 'polar' and 'angle range' in metrics[metric_type][structure][metric]['configs'] and not self.is_rate_of_change(metric_type, structure, metric_configs):
			data = [
				utils.convert_angles_for_polar_plot(
					angles=data_row,
					metric_angle_range=metric_configs['angle range'],
					metric_angle_units=metric_configs['angle units'],
					angle_range=plot_configs['polar plot angle range'],
					angle_units=plot_configs['polar plot angle units']
				) for data_row in data
			]

		# display distribution plot
		utils.display_distribution_plot(
			plot_type=plot_type,
			data=data,
			labels=labels,
			title=title,
			data_label=data_label,
			normalize=plot_configs['normalize histogram'],
			bins=plot_configs['histogram bins - count'],
			bins_type=plot_configs['histogram bins - bin range type'],
			bins_min=plot_configs['histogram bins - min'],
			bins_max=plot_configs['histogram bins - max'],
			stacked=plot_configs['stack histogram'],
			fill=plot_configs['fill'],
			alpha=plot_configs['alpha'],
			legend=plot_configs['legend'],
			discrete=discrete,
			box_plot_orientation=plot_configs['box plot orientation'],
			box_plot_notch=plot_configs['box plot notch'],
			box_plot_display_outliers=plot_configs['box plot display outliers'],
			angle_range=plot_configs['polar plot angle range'],
			angle_units=plot_configs['polar plot angle units'],
		)




	def export_time_series_plot_data(
		self,
		outpath,
		data,
		data_time_values,
		data_structure_labels,
		labels,
		time_values,
		time_units,
		metric_type,
		metric,
		structure,
		metric_configs,
		plot_configs,
		exclude_aggregates=False,
	):

		'''
		export time series plot data

		'''



		# list to keep track of csv data
		csv_data = []

		# iterate through collections
		for data_collection, data_time_values_collection, structure_labels_collection, label in zip(data, data_time_values, data_structure_labels,labels):

			# add name of collection
			csv_data.append([label])

			# time values
			if self.metric_type_cbox.currentText() in self.align_by_dict and self.alignment_type_cbox.currentText() != 'none':
				csv_data.append(['', f'Time ({time_units}) - aligned by {self.alignment_type_cbox.currentText()}'] + data_time_values_collection.tolist())
			else:
				csv_data.append(['', f'Time ({time_units})'] + data_time_values_collection.tolist())

	
			# normalize by first timepoint
			if plot_configs['normalize by first timepoint']:
				if np.array(data_collection).ndim == 2:
					data_collection = [utils.normalize_time_series_by_first_valid_timepoint(data_row, exclude_if_no_data_in_first_timepoint=plot_configs['normalize by first timepoint - exclude if no data in first timepoint']).tolist() for data_row in data_collection]
				else:
					data_collection = utils.normalize_time_series_by_first_valid_timepoint(data_collection, exclude_if_no_data_in_first_timepoint=plot_configs['normalize by first timepoint - exclude if no data in first timepoint']).tolist()

	
			# compute aggregate
			if not exclude_aggregates and np.array(data_collection).ndim == 2:
				csv_data.append([])
				for agg_func in sorted(all_aggregate_functions):
					agg_metric = utils.aggregate_metrics(data_collection, agg_func)
					if not np.isscalar(agg_metric):
						agg_metric = agg_metric.tolist()
					else:
						agg_metric = [np.nan]
					csv_data.append(['', agg_func] + agg_metric)
			
				# space between aggregate and structure
				csv_data.append([])

			# iterate through structures
			for data_row, structure_label in zip(data_collection, structure_labels_collection): 
				csv_data.append(['', structure_label] + data_row)

			# add space 
			csv_data.append([])
		

	
		# compile metadata
		metadata = []
		metadata.append(['Metric', metric])
		for metric_config_name in sorted(metrics[metric_type][structure][metric]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_configs[metric_config_name]])

		# time string
		if time_values is not None:
			time_string = f'{self.time_values_to_string(time_values)} ({time_units})'
			metadata.append(['Time', time_string])
		
		if self.metric_type_cbox.currentText() == 'per timepoint' and self.alignment_type_cbox.currentText() != 'none':
			metadata.append(['Alignment', self.alignment_type_cbox.currentText()])
			if not is_collection_derived_structure(structure):
				metadata.append(['Exclude Cell Divisions', plot_configs['alignment - exclude divisions']])

		metadata.append(['Normalize By First Timepoint:', plot_configs['normalize by first timepoint']])
		if plot_configs['normalize by first timepoint']:
			metadata.append(['Exclude if no data in first timepoint:', plot_configs['normalize by first timepoint - exclude if no data in first timepoint']])

		# prepend metadata
		csv_data = metadata + [''] + csv_data
	
		# create dataframe
		df = pd.DataFrame(
			data=csv_data
		)

		# save csv
		df.to_csv(
			outpath,
			header=False,
			index=False,
			sep=',',
			encoding='UTF-8'
		)


	def export_distribution_plot_data(
		self,
		outpath,
		data,
		dataset_labels,
		structure_labels,
		structure,
		time_values,
		time_units,
		metric_type,
		metric,
		metric_configs,
		plot_configs,
		structure_identifier_label
	):

		'''
		export distribution plot data

		'''


		# list to keep track of csv data
		csv_data = []

		# get units for metric
		units = self.get_units(
	 		metric_name=metric, 
	 		structure_type=structure, 
	 		metric_type=metric_type,
	 		metric_configs=metric_configs
		)
	
		# first column is aggregate metrics
		csv_data.append([''] + sorted(all_aggregate_functions))

		# process data separately
		for data_row, dataset_label, structure_label_row in zip(data, dataset_labels, structure_labels):

			# first column for collection is collection name and structure id 
			csv_data.append([dataset_label] + ['']*len(all_aggregate_functions) + ['', structure_identifier_label] + structure_label_row)

			# second column for group is aggregate metrics and metrics
			aggregated_metrics = []
			for agg_func in sorted(all_aggregate_functions):
				aggregated_metrics.append(utils.aggregate_metrics(data_row, agg_func))
			csv_data.append([''] + aggregated_metrics + ['', metric] + data_row)


		# make each list the same size and transpose
		max_len = max(len(row) for row in csv_data)
		csv_data = [row + [None] * (max_len - len(row)) for row in csv_data]
		csv_data = list(zip(*csv_data))

		# compile metadata
		metadata = []
		metadata.append(['Metric', metric])
		for metric_config_name in sorted(metrics[metric_type][structure][metric]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_configs[metric_config_name]])

		# time values string
		if time_values is not None:
			time_string = f'{self.time_values_to_string(time_values)} ({time_units})'
			metadata.append(['Time:', time_string])

		# prepend metadata
		csv_data = metadata + [''] + csv_data

		# create dataframe
		df = pd.DataFrame(
			data=csv_data
		)

		# save csv
		df.to_csv(
			outpath,
			header=False,
			index=False,
			sep=',',
			encoding='UTF-8'
		)

	def export_binned_bar_plot_data(
		self,
		outpath,
		data_x,
		dataset_labels_x,
		structure_labels_x,
		data_y,
		dataset_labels_y,
		structure_labels_y,
		structure,
		time_values,
		time_units,
		metric_type,
		metric_x,
		metric_y,
		metric_x_configs,
		metric_y_configs,
		plot_configs,
	):

		'''
		export binned bar plot data
		

		'''

		# get aggregate function
		aggregate_function = plot_configs['aggregate function']

		# get number of bins
		num_bins = plot_configs['binned bar plot num bins']

		# get bins
		bin_min = plot_configs['binned bar plot bin min']
		bin_max = plot_configs['binned bar plot bin max']

		# check if metric_x is discrete (rate of change of a discrete metric is continuous)
		is_discrete = metrics[metric_type][structure][metric_x].get('discrete', False) and not self.is_rate_of_change(metric_type, structure, metric_x_configs)

		# generate bins
		if is_discrete:
			# for discrete metrics, create bins for each integer value
			# bin edges are at 0.5, 1.5, 2.5, etc. so integers map to their own bins
			bins = np.arange(int(bin_min) - 0.5, int(bin_max) + 1.5)
		else:
			# for continuous metrics, use linspace
			bins = np.linspace(bin_min, bin_max, num_bins+1)

		# list to keep track of csv data
		csv_data = []

		# first two rows are metric info
		csv_data.append([f'Binning Metric: {metric_x}'])
		csv_data.append([f'Aggregated Metric: {metric_y}'])
		csv_data.append([])


		# compile histogram data
		scatter_plot_data, scatter_plot_labels = [], []
		for data_x_row, data_y_row, structure_label_row, label in zip(data_x, data_y, structure_labels_x, dataset_labels_x):

			# mask out data that is not nan in both
			data_x_row, data_y_row, structure_label_row = np.array(data_x_row), np.array(data_y_row), np.array(structure_label_row)
			mask = ~np.isnan(data_x_row) & ~np.isnan(data_y_row)
			data_x_row, data_y_row, structure_label_row = data_x_row[mask], data_y_row[mask], structure_label_row[mask]


			# first group row is name, space and bins
			if is_discrete:
				# for discrete metrics, show integer values as labels
				bin_labels = [str(int(val)) for val in np.arange(int(bins[0] + 0.5), int(bins[-1] + 0.5))]
			else:
				# for continuous metrics, show intervals (no infinity bins)
				# leftmost bin: [bin_min, next_boundary)
				# rightmost bin: [last_boundary, bin_max]
				bin_labels = []
				for idx, (a, b) in enumerate(zip(bins[:-1], bins[1:])):
					if idx == len(bins) - 2:  # rightmost bin
						bin_labels.append(f'[{np.round(a,1)}, {np.round(b,1)}]')
					else:
						bin_labels.append(f'[{np.round(a,1)}, {np.round(b,1)})')
			csv_data.append([label, ''] +  bin_labels)

			# bin metric a
			bin_indices = np.digitize(data_x_row, bins)
			bin_indices[data_x_row == bins[-1]] = len(bins) - 1

			# one row for every aggregate function
			for agg_func in sorted(all_aggregate_functions):

				# for all structures in with metric in bin
				# aggregate other metric
				# loop through actual bins (1 to len(bins)-1)
				# rightmost bin includes values equal to bin_max
				aggregated_metric = []
				for i in range(1, len(bins)):

					# extract second metric data for bin
					# for rightmost bin, include values equal to bin_max
					bin_metrics = data_y_row[bin_indices == i]

					# ignore if no elements in bin
					if len(bin_metrics) == 0:
						aggregated_metric.append(np.nan)
						continue

					# aggregate second metric
					aggregated_metric.append(utils.aggregate_metrics(bin_metrics, agg_func))

				csv_data.append([''] + [agg_func] + aggregated_metric)

			# add space
			csv_data.append([])

			# export raw data
			# three rows for each bin
			# bin and structure id
			# metric x
			# metric y
			for bin_idx, (i, bin_label) in enumerate(zip(range(1, len(bins)), bin_labels)):
				mask = bin_indices == i
				csv_data.append(['', bin_label, f'Timepoint ID - Local {structure} ID'] + structure_label_row[mask].tolist())
				csv_data.append(['', '', metric_x] + data_x_row[mask].tolist())
				csv_data.append(['', '', metric_y] + data_y_row[mask].tolist())

			# add space between datasets
			csv_data.append([])



		# compile metadata
		metadata = []
		metadata.append(['Metric (x)', metric_x])
		for metric_config_name in sorted(metrics[metric_type][structure][metric_x]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_x_configs[metric_config_name]])
		metadata.append(['Metric (y)', metric_y])
		for metric_config_name in sorted(metrics[metric_type][structure][metric_y]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_y_configs[metric_config_name]])
		time_string = f'{self.time_values_to_string(time_values)} ({time_units})'
		metadata.append(['Time:', time_string])

		# prepend metadata
		csv_data = metadata + [''] + csv_data	
		
		# create dataframe
		df = pd.DataFrame(
			data=csv_data
		)

		# save csv
		df.to_csv(
			outpath,
			header=False,
			index=False,
			sep=',',
			encoding='UTF-8'
		)


	def export_correlation_plot_data(
		self,
		outpath,
		data_x,
		dataset_labels_x,
		structure_labels_x,
		data_y,
		dataset_labels_y,
		structure_labels_y,
		structure,
		time_values,
		time_units,
		metric_type,
		metric_x,
		metric_y,
		metric_x_configs,
		metric_y_configs,
		plot_configs,
	):

		'''
		export correlation plot data

		'''

		# list to keep track of csv data
		csv_data = []

		# first column is aggregate metrics
		csv_data.append([''] + sorted(all_aggregate_functions) + ['correlation coefficient (r)', 'coefficient of determination (r\u00B2)'])

		# compile histogram data
		scatter_plot_data, scatter_plot_labels = [], []
		for data_x_row, data_y_row, structure_label_row, label in zip(data_x, data_y, structure_labels_x, dataset_labels_x):

			# mask out data that is not nan in both
			data_x_row, data_y_row, structure_label_row = np.array(data_x_row), np.array(data_y_row), np.array(structure_label_row)
			mask = ~np.isnan(data_x_row) & ~np.isnan(data_y_row)
			data_x_row, data_y_row, structure_label_row = data_x_row[mask], data_y_row[mask], structure_label_row[mask]

			# append scatter plot data
			scatter_plot_data.append((data_x_row, data_y_row))
			scatter_plot_labels.append(label)


			# compute correlation
			r = np.nan
			if mask.sum() >= 2:
				r, _ = pearsonr(data_x_row, data_y_row)
			csv_data.append([label] + ['']*len(all_aggregate_functions) + [r, r**2] + ['', f'Timepoint - Local {structure} id'] + structure_label_row.tolist())

			# second column for group is aggregate metrics and metrics for first metric
			aggregated_metrics = []
			for agg_func in sorted(all_aggregate_functions):
				aggregated_metrics.append(utils.aggregate_metrics(data_x_row, agg_func))
			csv_data.append([''] + aggregated_metrics + ['', '', '', metric_x] + data_x_row.tolist())

			# third column for group is aggregate metrics and metrics for second metric
			aggregated_metrics = []
			for agg_func in sorted(all_aggregate_functions):
				aggregated_metrics.append(utils.aggregate_metrics(data_y_row, agg_func))
			csv_data.append([''] + aggregated_metrics + ['', '', '', metric_y] + data_y_row.tolist())

		

		# make each list the same size and transpose
		max_len = max(len(row) for row in csv_data)
		csv_data = [row + [None] * (max_len - len(row)) for row in csv_data]
		csv_data = list(zip(*csv_data))


		# compile metadata
		metadata = []
		metadata.append(['Metric (x)', metric_x])
		for metric_config_name in sorted(metrics[metric_type][structure][metric_x]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_x_configs[metric_config_name]])
		metadata.append(['Metric (y)', metric_y])
		for metric_config_name in sorted(metrics[metric_type][structure][metric_y]['configs'] + type_configs(metric_type, structure)):
			metadata.append([metric_config_name, metric_y_configs[metric_config_name]])
		time_string = f'{self.time_values_to_string(time_values)} ({time_units})'
		metadata.append(['Time:', time_string])

		# prepend metadata
		csv_data = metadata + [''] + csv_data

		# create dataframe
		df = pd.DataFrame(
			data=csv_data
		)

		# save csv
		df.to_csv(
			outpath,
			header=False,
			index=False,
			sep=',',
			encoding='UTF-8'
		)


	def display_scatter_plot(
		self,
		data,
		labels=None,
		x_label=None,
		y_label=None,
		title=None,
		legend=False,
		marker=None,
		correlation='none'
	):

		'''
		creates plot for distribution measurement

			- data is a list of tuples, where tuple is of size 2 where
			first element is list of x coordinates and second element is
			list of y coordinates
		
		'''

		# create figure and
		fig = plt.figure()
		ax = plt.gca()

		# plot scatter plot
		correlation_string = ''
		for i, data_group in enumerate(data):

			# add correlation to label
			if labels is None:
				label = None
			else:
				label = labels[i]
				if correlation != 'none':

					if len(data_group[0]) < 2 or len(data_group[1]) < 2:
						pass
					else:
						r, p_value = pearsonr(data_group[0], data_group[1])
						if correlation == f'correlation coefficient':
							label += f' (r={np.round(r, 3)})'
						elif correlation == 'coefficient of determination':
							label += f' (r\u00B2={np.round(r**2, 3)})'

			# create scatter plot
			plt.scatter(
				data_group[0],
				data_group[1], 
				label=label,
				marker=marker
			)

		# correlation
		if correlation != 'none':
			ax.text(
				1.02, 0.95,               
				correlation_string,
				transform=ax.transAxes,  
				fontsize=10,
				verticalalignment='top'
			)

		# flip y coord to put origin at top left
		if 'centroid y' in y_label:
			ax.invert_yaxis() 
			ax.xaxis.set_ticks_position('top')
		
		# legend
		if legend:
			plt.legend()

		# title and label
		plt.title(title, fontsize=5)
		plt.xlabel(x_label, labelpad=20)
		plt.ylabel(y_label, labelpad=20)
		plt.tight_layout()
		plt.show()


	def is_rate_of_change(self, metric_type, structure, metric_configs):

		'''
		true if rate of change of the metric is computed

		'''

		return 'rate of change' in type_configs(metric_type, structure) and metric_configs['rate of change']


	def get_units(
		self, 
		metric_name, 
		structure_type, 
		metric_type, 
		metric_configs
	):

		'''
		get units for metric, including the time units if rate of change is computed

		'''

		units = self.get_base_units(
			metric_name=metric_name,
			structure_type=structure_type,
			metric_type=metric_type,
			metric_configs=metric_configs
		)

		# rate of change is units per time
		if self.is_rate_of_change(metric_type, structure_type, metric_configs):
			return f'{"1" if units is None else units} / {metric_configs["rate of change - time units"]}'

		return units


	def get_base_units(
		self, 
		metric_name, 
		structure_type, 
		metric_type, 
		metric_configs
	):

		'''
		get units for metric without rate of change

		'''

		# get unit type from metric
		unit_type = metric_units(metric_type, structure_type, metric_name, metric_configs)

		# no unit
		if unit_type is None:
			return None

		# length unit
		if unit_type == 'length':
			length_unit = f'\u00b5m' if metric_configs['length units'] == 'microns' else metric_configs['length units']
			return length_unit

		# length squared
		if unit_type == 'length_squared':
			length_unit = metric_configs['length units']

			if length_unit == 'microns':
				length_unit = f'\u00b5m'
			elif length_unit == 'pixels':
				return '# pixels'

			return f'${length_unit}^2$'


		# angle
		if unit_type == 'angle':

			angle_unit = metric_configs['angle units']

			return angle_unit

		if unit_type == 'time':
			return metric_configs['time units']

		if unit_type == 'length per time rate':
			length_unit = f'\u00b5m' if metric_configs['length units'] == 'microns' else metric_configs['length units']
			time_unit = metric_configs['time units']
			return f'{length_unit} / {time_unit}'

		if unit_type == 'count':
			return 'count'

		# average of a count is continuous, so it is not a discrete metric
		if unit_type == 'count average':
			return 'count'

		if unit_type == 'dimensionless ratio':
			return 'ratio'

	
	def time_unit_y_label(self, time_unit_config):

		'''
		plot label for time

		'''

		if time_unit_config == 'timepoints':
			time_unit = 'timepoint'
		elif time_unit_config == 'seconds':
			time_unit = 's'
		elif time_unit_config == 'minutes':
			time_unit = 'm'
		elif time_unit_config == 'hours':
			time_unit = 'h'
		else:
			time_unit = None

		return time_unit


	def metric_help_btn_clicked(self):

		'''
		metric help btn clicked

		'''

		self.display_metric_help_message(self.metric_select_cbox.currentText())

	def metric_y_help_btn_clicked(self):

		'''
		metric y help btn clicked

		'''
	
		self.display_metric_help_message(self.second_metric_select_cbox.currentText())

	
	def display_metric_help_message(self, metric):

		'''
		display definition of selected metric

		'''

		# get metric type
		metric_type = self.metric_type_cbox.currentText()

		# get structure type
		structure = self.structure_select_cbox.currentText()

		# get text
		text_string = metrics[metric_type][structure][metric]['description']
	

		msg = QMessageBox()
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec()

		return