from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, \
							QComboBox, QLineEdit, QCheckBox, QMessageBox, QInputDialog, QMessageBox, \
							QTableWidget, QTableWidgetItem, QStyle, QDialog, QSizePolicy, QSpacerItem, QAbstractItemView, \
							QTextEdit, QDialogButtonBox, QHeaderView
from qtpy.QtGui import QGuiApplication, QIcon, QFontMetrics
from qtpy.QtCore import Qt, QSize

import napari
import matplotlib as mpl
import matplotlib.colors as colors

import numpy as np
import copy

from os.path import join, abspath, dirname, exists
from textwrap import dedent

from custom_widget import CustomWidget
from add_collection_dialog import AddCollectionDialog
from integer_range_line_edit import IntegerRangeLineEdit
from configurations_dialog import ConfigurationsDialog

from seg_analyzer.core.colormaps import custom_discrete_colormaps
from seg_analyzer.core.metrics import metrics, metric_configs, metric_type_configs
from seg_analyzer.core.plot_configs import plot_configs
from seg_analyzer.core import utils
from collections_colormap_metric_dialog import CollectionsColormapMetricDialog


import warnings
warnings.filterwarnings("ignore")


class CollectionsWidget(CustomWidget):

	'''
	custom widget for clusters

	'''

	def __init__(
		self, 
		main_widget,
		title='Collections',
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


		# default metric colormap
		self.default_metric_colormap = 'Blues'

		# colormaps
		self.uniform_colors = sorted([color for color in mpl.colors.CSS4_COLORS if not color.startswith('#')])
		self.colormaps = {
			'random': ['global', 'local'],
			'grayscale': ['global', 'local'],
			'uniform': self.uniform_colors,
			'metric': sorted(custom_discrete_colormaps.keys()) + sorted(mpl.colormaps()),
		}

		self.colormap_types = {
			'cell': ['random', 'grayscale', 'uniform', 'metric'],
			'edge': ['random', 'uniform', 'metric'],
			'node': ['random', 'uniform', 'metric']
		}

		# collection table columns
		self.collection_table_column_headers = {
			'cell':['Name', 'View', 'Colormap Type', 'Colormap', 'Metric Colormap', 'Trajectories', 'Trajectory Color', 'Trajectory Type', 'Transform', 'Rename', 'Remove', 'Info'],
			'node':['Name', 'View', 'Radius', 'Colormap Type', 'Colormap', 'Metric Colormap', 'Transform', 'Rename', 'Remove', 'Info'],
			'edge':['Name', 'View', 'Width', 'Colormap Type', 'Colormap', 'Metric Colormap', 'Transform', 'Rename', 'Remove', 'Info'],

		}

		# columns the user is not allowed to resize (fixed content like checkboxes and buttons)
		self.fixed_width_columns = {
			'View', 'Trajectories',
			'Transform', 'Rename', 'Remove', 'Info'
		}

		# info dialogs
		self.info_dialogs = {
			'cell':{},
			'edge':{},
			'node':{}
		}

		# edge width for cursor detection
		self.cursor_edge_width = 10
		self.cursor_node_radius = 5

		# setup ui
		self.ui()

		# tooltip
		self.initialize_tooltip()

		self.disable_color_change_callback = False

		# holding key flags
		self.holding_key_a = False
		self.holding_key_d = False



	def initialize_tooltip(self):

		'''
		initialize tooltip
	
		'''

		self.tooltip = QLabel(self.main_widget.viewer.window.qt_viewer.parent())
		self.tooltip.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
		self.tooltip.setAttribute(Qt.WA_ShowWithoutActivating)
		self.tooltip.setAlignment(Qt.AlignCenter)
		self.tooltip.sizePolicy().setHorizontalPolicy(QSizePolicy.Fixed)
		self.tooltip.setStyleSheet("color: white")
		self.tooltip.setStyleSheet("background-color: #383838")


		self.main_widget.viewer.events.mouse_over_canvas.connect(self.mouse_over_canvas)



	def mouse_over_canvas(self, event):

		'''
		call back when mouse moves in or out of viewer

		'''

		# event.value is a boolean of whether cursor is within viewer
		if not event.value:
			self.tooltip.hide()


	def ui(self):

		'''
		setup ui

		'''

		# add collection button
		self.add_collection_button = QPushButton('Create Collection')
		self.add_collection_button.clicked.connect(self.add_collection_button_clicked)
		self.add_collection_button.setFixedWidth(150) 

		self.add_collection_button.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		# keyboard shortcuts button
		self.keyboard_shortcuts_button = QPushButton()
		icon = QIcon(join(dirname(abspath(__file__)), '..', 'icons', 'keyboard_shortcut_icon.png'))
		self.keyboard_shortcuts_button.setIcon(icon)
		self.keyboard_shortcuts_button.setToolTip('Keyboard Shortcuts')
		self.keyboard_shortcuts_button.clicked.connect(self.keyboard_shortcuts_button_clicked)


		# collection type
		h_layout = QHBoxLayout()
		self.collection_type_label = QLabel('Collection Type:')
		self.collection_type_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
		self.collection_type_cbox = QComboBox()
		self.collection_type_cbox.clear()
		self.collection_type_cbox.addItems(['cell'])
		self.collection_type_cbox.setFixedWidth(100) 
		self.collection_type_cbox.currentIndexChanged.connect(self.collection_type_cbox_index_changed)
		self.collection_type_cbox.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
		self.global_selection_checkbox = QCheckBox('Global Selection')
		self.global_selection_checkbox.setChecked(True)
		h_layout.addWidget(self.collection_type_label)
		h_layout.addWidget(self.collection_type_cbox)
		h_layout.addWidget(self.add_collection_button)
		h_layout.addWidget(self.global_selection_checkbox)
		h_layout.addWidget(self.keyboard_shortcuts_button)
		h_layout.addSpacerItem(QSpacerItem(0,0, QSizePolicy.Expanding, QSizePolicy.Minimum))
		self.layout().addLayout(h_layout)


		# qtable widget
		self.collections_table = QTableWidget()
		self.layout().addWidget(self.collections_table)

		# add stretch
		self.layout().addStretch(1)


	def _viewer_timepoint_updated(self):

		'''
		callback when viewer timepoint is updated

		'''

		# update trajectories
		self.update_trajectory_layers()

		# update collection metric tooltip
		active_layer = self.main_widget.viewer.layers.selection.active
		if active_layer is not None:
			if 'collection - ' in active_layer.name and not active_layer.name.endswith('- shapes'):
				self.update_collections_tooltip(active_layer)


	def update_trajectory_layers(self):

		'''
		update trajectory layers

		'''

		# iterate through layers
		for layer in self.main_widget.viewer.layers:

			# if trajectory layer exists then update
			if layer.name.startswith('trajectories - ') and layer.ndim == 2:
				collection_name = layer.name.split(' - ')[1]
				self.display_trajectories(collection_name)

	def reset_collection_metric(self, collection_type, collection_name):

		'''
		reset collection metric

		'''

		# make sure seg exists
		if self.main_widget.seg is None:
			return

		# reset collection metric
		self.main_widget.seg.reset_collection_metric(
			collection_type=collection_type,
			collection_name=collection_name
		)


	def reset_collection_metrics(self):

		'''
		reset collection metrics

		'''
		
		if self.main_widget.seg is None:
			return

		self.main_widget.seg.reset_collection_metrics()


	def _collections_updated(self):

		'''
		collection updated

		'''

		self.update_info_dialogs()


	def _segmentation_corrected(self):

		'''
		called when segmentation is corrected

		'''

		# reset all collection metrics
		self.reset_collection_metrics()

		# update all visible collections
		self.update_all_collections_view()

		# update info dialogs
		self.update_info_dialogs()


	def update_info_dialogs(self):

		'''
		update info dialogs

		'''

		for structure, structure_dialog_dict in self.info_dialogs.items():
			for collection_name, dialog in structure_dialog_dict.items():
				self.update_info_dialog(structure, collection_name)


	def get_description(self):

		'''
		description of widget
		'''

		description = 'Tools to create, edit, and view groups of cells, edges, and nodes.'

		return description


	def set_initial_state(self):

		'''
		sets initial state

		'''

		# instantiate colormap metric dialogs
		self.metric_colormap_dialogs = {}

		# copy metric configs
		self.metric_configs = copy.deepcopy(metric_configs)

		# clear contents of table
		self.collections_table.clearContents()

		# global selection checkbox
		self.global_selection_checkbox.setEnabled(False)
		self.global_selection_checkbox.setChecked(False)

		# disable buttons
		self.add_collection_button.setEnabled(False)



	def set_data_loaded_state(self):

		'''
		sets state when data loaded

		'''

		# close all metric colormap dialogs
		self.close_all_metric_colormap_dialogs()

		# add dataset to colormap metric dialogs
		self.metric_colormap_dialogs = {'cell':{}, 'node':{}, 'edge':{}}

	

		self.collection_type_cbox.clear()
		if self.main_widget.node_edge_mode():
			self.collection_type_cbox.addItems(['cell', 'edge', 'node'])
		else:
			self.collection_type_cbox.addItems(['cell'])

		# update collections table
		self.update_collections_table(uncheck_all=True)

		# enable buttons
		self.add_collection_button.setEnabled(self.main_widget.is_data_processed())

		self.global_selection_checkbox.setChecked(self.main_widget.is_data_processed() and self.main_widget.seg.tracking_exists())
		self.global_selection_checkbox.setEnabled(self.main_widget.is_data_processed() and self.main_widget.seg.tracking_exists())


		# change metric configs last timepoint id
		if self.main_widget.seg is not None:
			self.metric_configs['timepoint ID last']['value'] = self.main_widget.seg.num_timepoints()

		# reset info dialogs
		self.reset_info_dialogs()

	def reset_info_dialogs(self):

		'''
		reset info dialogs
	
		'''

		# close all dialogs
		for structure, structure_dialog_dict in list(self.info_dialogs.items()):
			for collection_name, dialog in list(structure_dialog_dict.items()):
				dialog.close()


		# reset dict
		self.info_dialogs = {
			'cell':{},
			'edge':{},
			'node':{}
		}
	
	def annotations_updated(self):

		'''
		annotations updated
		'''

		pass

	def num_collections(self, collection_type):

		'''
		num_collections

		'''

		return len(self.main_widget.seg.collections[collection_type])


	def set_node_edge_updated_state(self):

		'''
		node-edge mode updated

		'''

		# clear collection type cbox
		self.collection_type_cbox.clear()

		if self.main_widget.node_edge_mode():
			self.collection_type_cbox.addItems(['cell', 'edge', 'node'])
		else:
			self.collection_type_cbox.addItems(['cell'])

			# remove all layers thats are node or edge collection
			layer_names = [layer.name for layer in self.main_widget.viewer.layers]
			for layer_name in layer_names:
				if layer_name.startswith('edge collection - ') or layer_name.startswith('node collection - '):
					self.main_widget.remove_layer(layer_name)


		# update all cell collections so all have exclude incomplete node-edge to be false
		if not self.main_widget.node_edge_mode():
			for collection_name, collection_dict in self.main_widget.seg.collections['cell'].items():
				collection_dict['metric configs']['exclude incomplete node-edge structures']['value'] = False



	def set_tracking_updated_state(self):

		'''
		tracking mode updated 

		'''

		
		# reset all collection metrics
		self.reset_collection_metrics()

		# update all visible collections
		self.update_all_collections_view()


		self.global_selection_checkbox.setChecked(self.main_widget.tracking_mode())
		self.global_selection_checkbox.setEnabled(self.main_widget.tracking_mode())


	def collection_type_selected(self):

		'''
		get collection type selected

		'''

		return self.collection_type_cbox.currentText()
	

	def collection_type_cbox_index_changed(self):

		'''
		collection type cbox index changed

		'''

		# dont do anything if selection is empty string
		if self.collection_type_cbox.currentText() == '':
			return

		# update collections table
		self.update_collections_table()

		# close metric colormap dialogs
		self.close_all_metric_colormap_dialogs()

	
	def update_collections_table(self, uncheck_all=False):

		'''
		update collections table

		'''

		# make sure it exists
		if not self.main_widget.is_data_processed():
			self.collections_table.setColumnCount(0) 
			self.collections_table.setRowCount(0) 
			self.collections_table.clear()
			return

		# get collection type
		collection_type = self.collection_type_selected()

		# get collection names
		collection_names = list(self.main_widget.seg.collections[collection_type].keys())

		# set number of rows to be number of collection
		self.collections_table.setRowCount(len(collection_names))  

		# set column headers
		table_column_headers = self.collection_table_column_headers[collection_type]

		# set column count and headers
		self.collections_table.setColumnCount(len(table_column_headers))
		self.collections_table.setHorizontalHeaderLabels(table_column_headers)

		# set table headers
		self.collections_table.verticalHeader().setVisible(False)

		# sort collection names with 'all' collection always first
		collection_names = list(self.main_widget.seg.collections[collection_type].keys())
		all_collection_name = f'all {collection_type}s'
		if all_collection_name in collection_names:
			collection_names.remove(all_collection_name)
			collection_names = [all_collection_name] + sorted(collection_names, key=str.lower)
		else:
			collection_names = sorted(collection_names, key=str.lower) 

		# fill table
		collections_to_enable = []
		for row_idx, collection_name in enumerate(collection_names):

			# collection data
			collection_data = self.main_widget.seg.collections[collection_type][collection_name]

			# column index
			col_idx = 0

			# collection name
			name_item = QTableWidgetItem(collection_name)
			name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
			name_item.setTextAlignment(Qt.AlignCenter)
			self.collections_table.setItem(row_idx, col_idx, name_item)
			col_idx += 1
		
			# view checkbox
			view_checkbox = QCheckBox()
			view_checkbox_cell = QWidget()
			layout = QHBoxLayout(view_checkbox_cell)
			layout.addWidget(view_checkbox, alignment=Qt.AlignCenter) 
			layout.setContentsMargins(0, 0, 0, 0)
			
			# set the view checkbox if layer is in viewer
			view_checkbox.setChecked(False)
			if uncheck_all:
				view_checkbox.setChecked(False)
			elif self.main_widget.layer_exists(f'{collection_type} collection - {collection_name}'):
				view_checkbox.setChecked(True)
				collections_to_enable.append(collection_name)
		
		
			view_checkbox.stateChanged.connect(lambda state, collection_name=collection_name: self.view_checkbox_state_changed(state, collection_name))
			self.collections_table.setCellWidget(row_idx, col_idx, view_checkbox_cell) 
			col_idx += 1

			# edge width and node radius
			if self.collection_type_selected() == 'edge':
				edge_width_line_edit = QLineEdit()
				edge_width_line_edit.setText(str(float(collection_data['width'])))
				edge_width_line_edit.setAlignment(Qt.AlignCenter)
				edge_width_line_edit.returnPressed.connect(lambda collection_name=collection_name: self.edge_width_enter_pressed(collection_name))
				self.collections_table.setCellWidget(row_idx, col_idx, edge_width_line_edit) 
				edge_width_line_edit.setEnabled(False)
				col_idx += 1
			elif self.collection_type_selected() == 'node':
				node_radius_line_edit = QLineEdit()
				node_radius_line_edit.setText(str(float(collection_data['radius'])))
				node_radius_line_edit.setAlignment(Qt.AlignCenter)
				node_radius_line_edit.returnPressed.connect(lambda collection_name=collection_name: self.node_radius_enter_pressed(collection_name))
				self.collections_table.setCellWidget(row_idx, col_idx, node_radius_line_edit) 
				node_radius_line_edit.setEnabled(False)
				col_idx += 1


			# colormap type combobox
			colormap_type_combobox = QComboBox()
			colormap_type_combobox.addItems(self.colormap_types[collection_type])
			colormap_type_combobox.setCurrentText(collection_data['colormap type'])
			colormap_type_combobox.currentTextChanged.connect(lambda state, collection_name=collection_name: self.colormap_type_combobox_text_changed(state, collection_name))
			colormap_type_combobox.setEnabled(False)
			self.collections_table.setCellWidget(row_idx, col_idx, colormap_type_combobox) 
			col_idx += 1

			# colormap combobox
			color_combobox = QComboBox()
			colormap_type = collection_data['colormap type']
			colormaps = self.colormaps[colormap_type]
			if colormap_type == 'metric' and collection_type == 'cell':
				colormaps = ['Grayscale (Metric Value)'] + colormaps
			color_combobox.addItems(colormaps)
			if collection_data['colormap'] in colormaps:
				color_combobox.setCurrentText(collection_data['colormap'])
			color_combobox.currentTextChanged.connect(lambda state, collection_name=collection_name: self.color_combobox_text_changed(state, collection_name))
			color_combobox.setEnabled(False)
			self.collections_table.setCellWidget(row_idx, col_idx, color_combobox) 
			col_idx += 1


			# metrics colormap button
			metric_colormap_btn = QPushButton()
			metric_colormap_btn.setEnabled(colormap_type_combobox.currentText() == 'metric' and collection_name in collections_to_enable)
			metric_colormap_btn.setEnabled(False)
			if collection_data['colormap type'] == 'metric':
				metric_colormap_btn.setText(collection_data['colormap metric'])
			self.collections_table.setCellWidget(row_idx, col_idx, metric_colormap_btn) 
			metric_colormap_btn.clicked.connect(lambda state, collection_name=collection_name: self.metric_colormap_btn_clicked(state, collection_name))
			col_idx += 1


			# view trajectory
			if self.collection_type_selected() == 'cell':
				view_circle_trajectories_checkbox = QCheckBox()
				view_circle_trajectories_checkbox_cell = QWidget()
				layout = QHBoxLayout(view_circle_trajectories_checkbox_cell)
				layout.addWidget(view_circle_trajectories_checkbox, alignment=Qt.AlignCenter) 
				layout.setContentsMargins(0, 0, 0, 0)
				view_circle_trajectories_checkbox.setEnabled(self.main_widget.seg.num_timepoints() > 1)
				if uncheck_all:
					view_circle_trajectories_checkbox.setChecked(False)
				elif self.main_widget.layer_exists(f'trajectories - {collection_name}'):
					view_circle_trajectories_checkbox.setChecked(True)
				else:
					view_circle_trajectories_checkbox.setChecked(False)
				view_circle_trajectories_checkbox.stateChanged.connect(
					lambda state, collection_name=collection_name: self.view_trajectories_checkbox_state_changed(state, collection_name)
				)

				self.collections_table.setCellWidget(row_idx, col_idx, view_circle_trajectories_checkbox_cell) 
				col_idx += 1


				trajectory_color_combobox = QComboBox()
				trajectory_color_combobox.addItems(['random'] + self.uniform_colors)
				trajectory_color_combobox.setCurrentText(collection_data['trajectory color'])
				trajectory_color_combobox.setEnabled(view_circle_trajectories_checkbox.isChecked())
				trajectory_color_combobox.currentTextChanged.connect(lambda state, collection_name=collection_name: self.trajectory_color_combobox_text_changed(state, collection_name))
				self.collections_table.setCellWidget(row_idx, col_idx, trajectory_color_combobox) 
				col_idx += 1

				trajectory_type_combobox = QComboBox()
				trajectory_type_combobox.addItems(['circles', 'lines'])
				trajectory_type_combobox.setCurrentText(collection_data['trajectory type'])
				trajectory_type_combobox.setEnabled(view_circle_trajectories_checkbox.isChecked())
				trajectory_type_combobox.currentTextChanged.connect(lambda state, collection_name=collection_name: self.trajectory_type_combobox_text_changed(state, collection_name))
				self.collections_table.setCellWidget(row_idx, col_idx, trajectory_type_combobox)
				col_idx += 1


			# transform
			transform_button = QPushButton()
			icon = QIcon(join(dirname(abspath(__file__)), '..','icons', 'wand_icon.png'))
			transform_button.setIcon(icon)
			transform_button.setIconSize(QSize(15,15))
			transform_button.clicked.connect(lambda state, collection_name=collection_name: self.transform_button_clicked(state, collection_name))
			self.collections_table.setCellWidget(row_idx, col_idx, transform_button)
			col_idx += 1 

			# rename button
			rename_button = QPushButton()
			icon = QIcon(join(dirname(abspath(__file__)), '..','icons', 'edit_icon.png'))
			rename_button.setIcon(icon)
			rename_button.setIconSize(QSize(15, 15))
			rename_button.clicked.connect(lambda state, collection_name=collection_name: self.rename_button_clicked(state, collection_name))
			self.collections_table.setCellWidget(row_idx, col_idx, rename_button)
			if collection_name in ['all cells', 'all edges', 'all nodes']:
				rename_button.setEnabled(False)
			col_idx += 1

			# remove
			remove_button = QPushButton()
			icon = self.style().standardIcon(QStyle.SP_DialogCancelButton)
			remove_button.setIcon(icon)
			remove_button.clicked.connect(lambda state, collection_name=collection_name: self.remove_button_clicked(state, collection_name))
			self.collections_table.setCellWidget(row_idx, col_idx, remove_button)
			if collection_name in ['all cells', 'all edges', 'all nodes']:
				remove_button.setEnabled(False)
			col_idx += 1

			# info
			info_button = QPushButton()
			icon = self.style().standardIcon(QStyle.SP_MessageBoxInformation)
			info_button.setIcon(icon)
			info_button.clicked.connect(lambda state, collection_name=collection_name: self.info_button_clicked(state, collection_name))
			self.collections_table.setCellWidget(row_idx, col_idx, info_button)
			col_idx += 1


		# enable collections
		for collection_name in collections_to_enable:
			self.set_collection_row_enabled(collection_type, collection_name, enable=True)


		# resize some columns
		for col_idx, col_name in enumerate(table_column_headers):
			self.collections_table.resizeColumnToContents(col_idx)

		# fit metric colormap column to its buttons (resizeColumnToContents ignores cell widgets)
		metric_col_idx = self.collections_table_col_idx('Metric Colormap')
		metric_col_width = self.collections_table.columnWidth(metric_col_idx)
		for r in range(self.collections_table.rowCount()):
			btn = self.collections_table.cellWidget(r, metric_col_idx)
			if btn is not None:
				metric_col_width = max(metric_col_width, btn.sizeHint().width() + 10)
		self.collections_table.setColumnWidth(metric_col_idx, metric_col_width)

		# only allow user to resize columns with variable content
		# (fixed columns can still be resized programmatically)
		header = self.collections_table.horizontalHeader()
		for col_idx, col_name in enumerate(table_column_headers):
			if col_name in self.fixed_width_columns:
				header.setSectionResizeMode(col_idx, QHeaderView.Fixed)
			else:
				header.setSectionResizeMode(col_idx, QHeaderView.Interactive)

		# set width and height of table
		screen_width = QGuiApplication.primaryScreen().geometry().width()
		screen_height = QGuiApplication.primaryScreen().geometry().height()
		self.collections_table.setFixedHeight(min(int(self.table_height()*1.08), int(screen_height*.75)))
		self.collections_table.setFixedWidth(min(int(self.table_width()*1.08), int(screen_width*.75)))

		self.collections_table.setSelectionMode(QAbstractItemView.NoSelection)
	

	def metric_colormap_btn_clicked(self, state, collection_name):

		'''
		transform collection button clicked

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# display dialog
		result_flag, message, force_recompute_metric = self.display_metric_colormap_dialog(
			collection_type=collection_type,
			collection_name=collection_name
		)


	def update_collection_metric(
		self, 
		collection_type, 
		collection_name, 
		reset_colormap_limits=False,
		force_recompute_metric=False
	):

		'''
		update collection metric
	
		'''

		# set text of button
		metric = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric']
		row_idx =  self.collection_row_idx(collection_name)
		self.set_metric_colormap_button_text(row_idx, metric)

		# if current colormap is a metric colormap then keep it
		# otherwise set to Grayscale (Metric Value)
		colormap = self.main_widget.seg.collections[collection_type][collection_name]['colormap']
		colormaps = ['Grayscale (Metric Value)'] + self.colormaps['metric'] if collection_type == 'cell' else self.colormaps['metric']
		if colormap not in colormaps:
			self.main_widget.seg.collections[collection_type][collection_name]['colormap'] = self.default_metric_colormap
			col_idx = self.collections_table_col_idx('Colormap')
			self.collections_table.cellWidget(row_idx, col_idx).setCurrentText(self.default_metric_colormap)

		# view the collection since the colormap changed
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			force_recompute_metric=force_recompute_metric,
			reset_colormap_limits=reset_colormap_limits,
			source='update collection metric'
		)

		# save collections
		self.save_collections()



	def hide_all_collections(self):

		'''
		hide all collections

		'''

		col_idx = self.collections_table_col_idx('View')
		for row_idx in range(self.collections_table.rowCount()):
			self.collections_table.cellWidget(row_idx, col_idx).findChild(QCheckBox).setChecked(False)


	def set_collection_view_checkboxes(self, collection_names, view):

		'''
		check or uncheck view boxes

		'''

		for collection_name in collection_names:
			self.set_collection_view_checkbox(collection_name, view)

	def set_collection_view_checkbox(self, collection_name, view):

		'''
		set view checkbox for collection

		'''

		row_idx = self.collection_row_idx(collection_name)
		col_idx = self.collections_table_col_idx('View')
		self.collections_table.cellWidget(row_idx, col_idx).findChild(QCheckBox).setChecked(view)


	def collection_row_idx(self, collection_name):

		'''
		gets row index

		'''

		# get row with collection
		for row in range(self.collections_table.rowCount()):
			item = self.collections_table.item(row, 0)
			if item and item.text() == collection_name:
				return row
	
		return None

	def collections_table_col_idx(self, column_name):

		'''
		gets row index

		'''

		column_count = self.collections_table.columnCount()
		for col in range(column_count):

			if self.collections_table.horizontalHeaderItem(col) is None:
				continue

			if self.collections_table.horizontalHeaderItem(col).text() == column_name:
				return col
				
		return None



	def table_width(self):

		'''
		gets table width

		'''
		total_width = 0
		column_count = self.collections_table.columnCount()
		for col in range(column_count):
			total_width += self.collections_table.columnWidth(col)

		total_width += self.collections_table.verticalHeader().width()  

		return total_width


	def set_metric_colormap_button_text(self, row_idx, text):

		'''
		sets text of metric colormap button and resizes
		the column (and table) so the text is not cut off

		'''

		col_idx = self.collections_table_col_idx('Metric Colormap')
		button = self.collections_table.cellWidget(row_idx, col_idx)
		button.setText(text)

		# resize column to fit the widest button (and header)
		header_width = self.collections_table.horizontalHeader().sectionSizeHint(col_idx)
		widest = header_width
		for r in range(self.collections_table.rowCount()):
			btn = self.collections_table.cellWidget(r, col_idx)
			if btn is not None:
				widest = max(widest, btn.sizeHint().width() + 10)
		self.collections_table.setColumnWidth(col_idx, widest)

		# resize table width to fit columns
		screen_width = QGuiApplication.primaryScreen().geometry().width()
		self.collections_table.setFixedWidth(min(int(self.table_width()*1.08), int(screen_width*.75)))


	def table_height(self):

		'''
		gets table width

		'''
		total_height = 0
		row_count = self.collections_table.rowCount()
		for row in range(row_count):
			total_height += self.collections_table.rowHeight(row)

		total_height += self.collections_table.horizontalHeader().height()  

		return total_height



	def display_global_ids(self):

		'''
		display global ids checkbox
		'''

		return self.main_widget.get_widget('Visualization Options').is_checked('global ids')


	def display_global_ids_checkbox_state_changed(self):

		'''
		display global ids checkbox state changed

		'''

		self.update_all_collections_view()


	def add_collection_button_clicked(self):

		'''
		add collection button clicked

		'''

		# get collection type
		collection_type = self.collection_type_selected()


		# create dialog
		add_collection_dialog = AddCollectionDialog(
			self.main_widget, 
			structure_type=collection_type, 
			metric_configs=self.metric_configs,
			parent=self
		)

		# display dialog
		result_flag = add_collection_dialog.display()

		# if not accepted
		if not result_flag:
			return

		# get parameters
		dialog_params = add_collection_dialog.get_parameters()

		# validate
		flag, message = self.validate_collection_name(
			collection_type=collection_type,
			collection_name=dialog_params['collection name']
		)

		# display 
		if not flag:
			msg = QMessageBox()
			msg.setText(message)
			msg.exec()
			return


		# add collection
		self.add_collection(
			collection_type=collection_type,
			collection_name=dialog_params['collection name'],
			collection_mode=dialog_params['collection mode'],
			collection_params=dialog_params
		)

		# update collections table
		self.update_collections_table()

		# check view collection box
		row_idx = self.collection_row_idx(dialog_params['collection name'])
		col_idx = self.collections_table_col_idx('View')
		self.collections_table.cellWidget(row_idx, col_idx).findChild(QCheckBox).setChecked(True)


		# save collection dictionary
		self.main_widget.seg.save_collections()

		# turn off all layers except collections
		self.activate_collection_view()


	def validate_collection_name(
		self,
		collection_type,
		collection_name
	):

		'''
		validate collection name

		'''

		# cant be blank
		if len(collection_name) == 0:
			return False, 'Collection name cannot be blank.'

		# if name already exists dont allow
		if collection_name in self.main_widget.seg.collections[collection_type]:
			return False, f'{collection_name} already exists!'


		# dont allow -
		if '-' in collection_name:
			return False, 'Collection name cannot include -.'
	

		return True, ''




	
	def keyboard_shortcuts_button_clicked(self):

		'''
		list available keyboard shortcuts
		'''

		msg = QMessageBox()
		msg.setIcon(QMessageBox.Information)
		msg.setText(dedent("""
				To add or remove structures in an existing collection, select the collection layer in the layer list and use one of the tools described below.

				If 'Global Selection' is checked, the structure will be added/removed from every timepoint it is tracked in.
				
				- Add Single Structure: mouse double left click on structure
				- Remove Single Structure: mouse double right click on structure
				- Drag-to-Add Multiple Structures: Hold the 'A' key, click and drag with the left mouse button
				- Drag-to-Remove Multiple Structures: Hold the 'D' key, click and drag with the left mouse button
				- Add/Remove Structures In Region: Press the 'S' key. Draw shapes in the newly created shapes layer. Press the 'A' key to add structures under the region in the current timepoint. Press the 'D' key to remove structures in the region in the current timepoint. Press the 'Shift-A' keys to add structures under the region in all timepoints. Press the 'Shift-D' keys to remove structures under the region in all timepoints.
			
		 
				See the user guide for more details!
			""").strip())
		msg.exec()
		return


	def rename_button_clicked(self, state, collection_name):

		'''
		rename collection button clicked
	
		'''


		# get collection type
		collection_type = self.collection_type_selected()

		# prompt user for name
		new_collection_name, valid = QInputDialog.getText(self, 'Rename Collection', f'Rename {collection_name} to:')

		if not valid:
			return

		# close dialog
		if collection_name in self.info_dialogs[collection_type]:
			self.info_dialogs[collection_type][collection_name].close()

		# validate collection name
		flag, message = self.validate_collection_name(
			collection_type=collection_type,
			collection_name=new_collection_name
		)

		if not flag:
			msg = QMessageBox()
			msg.setText(message)
			msg.exec()
			return




		# rename collection
		self.main_widget.seg.collections[collection_type][new_collection_name] = self.main_widget.seg.collections[collection_type].pop(collection_name)
		self.main_widget.seg.collection_metrics[collection_type][new_collection_name] = self.main_widget.seg.collection_metrics[collection_type].pop(collection_name)

		# rename collection  in table
		row_idx = self.collection_row_idx(collection_name)
		col_idx = self.collection_table_column_headers[collection_type].index('Name')
		self.collections_table.item(row_idx, col_idx).setText(new_collection_name)

		# if layer is visible then remove and re show
		collection_layer_name = f'{collection_type} collection - {collection_name}'
		if self.main_widget.layer_exists(collection_layer_name):
			self.main_widget.remove_layer(collection_layer_name)
			self.view_collection(
				collection_type=collection_type,
				collection_name=new_collection_name,
				source='rename button clicked'
			)

		# remove trajectories
		self.remove_trajectory_layers(collection_name)

		# update collections table
		self.update_collections_table()

		# save collection
		self.main_widget.seg.save_collections()

		# set collections updated state
		self.main_widget.collections_updated()


		# close metric dialog
		self.close_metric_colormap_dialog(collection_type, collection_name)

		# remove from colormap metric
		if collection_name in self.metric_colormap_dialogs[collection_type]:
			del self.metric_colormap_dialogs[collection_type][collection_name]


		# message to user
		msg = QMessageBox()
		msg.setText(f'Renamed {collection_name} to {new_collection_name}!')
		msg.exec()





	def transform_button_clicked(self, state, collection_name):

		'''
		transform collection button clicked
	
		'''

		# create dialog box asking for name and transform type
		dialog = QDialog(self)
		dialog.setWindowTitle('Transform Collection')
		layout = QVBoxLayout(dialog)

		# new collection name
		h_layout = QHBoxLayout()
		self.collection_name_line_edit = QLineEdit()
		self.collection_name_line_edit.setAlignment(Qt.AlignCenter)
		self.collection_name_line_edit.setMinimumWidth(100)
		h_layout.addWidget(QLabel('New Collection Name:'))
		h_layout.addWidget(self.collection_name_line_edit)
		layout.addLayout(h_layout)

		self.collection_label = QLineEdit(collection_name)
		self.collection_label.setAlignment(Qt.AlignCenter)
		self.collection_label.setMinimumWidth(200)
		self.collection_label.setReadOnly(True)   
		self.collection_label.setEnabled(False)
		self.second_collection_cbox = QComboBox()
		collection_names = sorted(self.main_widget.seg.collections[self.collection_type_selected()].keys(), key=str.lower)
		all_collection_name = f'all {self.collection_type_selected()}s'
		if all_collection_name in collection_names:
			collection_names.remove(all_collection_name)
			collection_names = [all_collection_name] + collection_names
		self.second_collection_cbox.addItems(collection_names)
		self.second_collection_cbox.setMinimumWidth(200)
		self.transform_type_cbox = QComboBox()
		self.transform_type_cbox.addItems(['duplicate', 'invert', 'union', 'intersection', 'difference', 'bordering'])
		self.transform_type_cbox.currentIndexChanged.connect(self.transform_type_cbox_index_changed)

		label = QLabel('Transformation:')
		label.setFixedWidth(100)
		h_layout = QHBoxLayout()
		h_layout.addWidget(label)
		h_layout.addWidget(self.transform_type_cbox)
		layout.addLayout(h_layout)

		h_layout = QHBoxLayout()
		collection_a_label = QLabel('Collection A:')
		collection_a_label.setFixedWidth(80)
		h_layout.addWidget(collection_a_label)
		h_layout.addWidget(self.collection_label)
		self.collection_b_label = QLabel('Collection B:')
		self.collection_b_label.setFixedWidth(80)
		h_layout.addWidget(self.collection_b_label)
		h_layout.addWidget(self.second_collection_cbox)
		layout.addLayout(h_layout)

		# timepoint selector for transform


		# create timepoint selector to show in transform dialog
		self.transform_timepoint_selector = IntegerRangeLineEdit(
			'Timepoint(s)', 
			self.main_widget,
			min_val=1,
			max_val=self.main_widget.num_timepoints(),
			default='all',
			display_current_checkbox=False
		)
		h_layout = QHBoxLayout()
		h_layout.addWidget(self.transform_timepoint_selector)
		layout.addLayout(h_layout)

		
		self.second_collection_cbox.setVisible(False)
		self.collection_b_label.setVisible(False)
		

		# update and cancel buttons
		btn_layout = QHBoxLayout()
		update_btn = QPushButton("Transform Collection")
		cancel_btn = QPushButton("Cancel")
		btn_layout.addWidget(update_btn)
		btn_layout.addWidget(cancel_btn)

		layout.addLayout(btn_layout)

		update_btn.setStyleSheet("""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		cancel_btn.setStyleSheet("""
			QPushButton {
			    background-color: #573b3b;
			}
			QPushButton:hover {
			    background-color: #6e4d4d;
			}
		""") 

		# callbacks
		update_btn.clicked.connect(dialog.accept)
		cancel_btn.clicked.connect(dialog.reject)

		# Set the layout for the dialog
		dialog.setLayout(layout)


		# Show the dialog
		result_flag = dialog.exec()

		if result_flag != QDialog.Accepted:
			return

		self.transform_ok_button_clicked(
			collection_a_name=collection_name, 
			collection_b_name=self.second_collection_cbox.currentText()
		)



	def transform_type_cbox_index_changed(self):

		'''
		transform type cbox index changed
		'''

		self.second_collection_cbox.setVisible(self.transform_type_cbox.currentText() in ['union', 'intersection', 'difference', 'bordering'])
		self.collection_b_label.setVisible(self.transform_type_cbox.currentText() in ['union', 'intersection', 'difference', 'bordering'])



	def transform_ok_button_clicked(self, collection_a_name, collection_b_name):

		'''
		perform transformation
		
		'''

		# collection name and type
		collection_type = self.collection_type_selected()
		new_collection_name = self.collection_name_line_edit.text()

		# validate collection name
		flag, message = self.validate_collection_name(
			collection_type=collection_type,
			collection_name=new_collection_name
		)

		if not flag:
			msg = QMessageBox()
			msg.setText(message)
			msg.exec()
			return


		# get parameters
		transform_type = self.transform_type_cbox.currentText()
	
		

		# add collection
		self.add_collection(
			collection_type=collection_type,
			collection_name=new_collection_name
		)

		# update new collection with transformation
		self.transform_collection(
			collection_type=collection_type,
			new_collection_name=new_collection_name,
			collection_a_name=collection_a_name,
			collection_b_name=collection_b_name,
			transform_type=transform_type,
			timepoint_ids=self.transform_timepoint_selector.parse_range()
		)

		# update collections table
		self.update_collections_table()

		# check collection in table
		self.set_collection_view_checkbox(collection_name=new_collection_name, view=True)

		# save collection dictionary
		self.main_widget.seg.save_collections()

		# message to user
		msg = QMessageBox()
		msg.setText(f'Transformed {collection_a_name} to {new_collection_name}!')
		msg.exec()


	def transform_collection(
		self,
		collection_type,
		new_collection_name,
		collection_a_name,
		collection_b_name,
		transform_type,
		timepoint_ids
	):
		
		'''
		transform collection

		'''


		# get original collection ids dict
		collection_a_ids = self.main_widget.seg.collections[collection_type][collection_a_name]['ids']
		if collection_b_name is not None:
			collection_b_ids = self.main_widget.seg.collections[collection_type][collection_b_name]['ids']
			
		# iterate through timepoints and perform transformation
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.main_widget.seg.get_timepoint(timepoint_id)

			# get structure ids for timepoint
			collection_a_ids_timepoint = set(collection_a_ids[timepoint_id-1])
			if collection_b_name is not None:
				collection_b_ids_timepoint = set(collection_b_ids[timepoint_id-1])

			# compute structure ids to include in new collection
			if transform_type == 'duplicate':
				new_collection_ids_timepoint = copy.deepcopy(collection_a_ids_timepoint)		
			elif transform_type == 'invert':
				all_structure_ids_timepoint = set(timepoint.structure_ids(collection_type))
				new_collection_ids_timepoint = all_structure_ids_timepoint.difference(collection_a_ids_timepoint)
			elif transform_type == 'union': 
				new_collection_ids_timepoint = collection_a_ids_timepoint.union(collection_b_ids_timepoint)
			elif transform_type == 'intersection':
				new_collection_ids_timepoint = collection_a_ids_timepoint.intersection(collection_b_ids_timepoint)
			elif transform_type == 'difference':
				new_collection_ids_timepoint = collection_a_ids_timepoint.difference(collection_b_ids_timepoint)
			elif transform_type == 'bordering':

				new_collection_ids_timepoint = []
				for structure_id in collection_a_ids_timepoint:

					# get structure object
					structure = timepoint.get_structure(collection_type, structure_id)

					# get adjacent structures of structure in collection a
					if collection_type == 'cell':
						adj_structure_ids = set(structure.compute_adjacent_cell_ids())
					else:
						adj_structure_ids = set(structure.first_degree_ids())

					# if any adjacent cells overlap with second collection
					# add original cell to bordering collection
					if not adj_structure_ids.isdisjoint(collection_b_ids_timepoint):
						new_collection_ids_timepoint.append(structure_id)

		
			# add the structures to the new collection
			# the update collection function will ensure the structure
			# will be included in all tracked timepoints
			for structure_id in new_collection_ids_timepoint:
				self.update_collection(
					structure_type=collection_type, 
					collection_name=new_collection_name, 
					timepoint_id=timepoint_id, 
					local_structure_id=structure_id,
					mode='add'
				)


	def update_info_dialog(self, collection_type, collection_name):

		'''
		update info dialog
	
		'''

		# make sure dialog is showing
		if collection_name not in self.info_dialogs[collection_type]:
			return

		# get global ids in collection
		global_ids = self.main_widget.seg.global_ids_in_collection(
			collection_type=collection_type, 
			collection_name=collection_name
		)

		# get collection
		collection = self.main_widget.seg.collections[collection_type][collection_name]

		# number of structures in each timepoint that arent tracked
		num_untracked = {}
		for t_id, local_ids in enumerate(collection['ids'], start=1):
			timepoint = self.main_widget.seg.get_timepoint(t_id)
			count = sum(timepoint.get_structure(collection_type, local_id).global_id is None for local_id in local_ids)
			if count > 0:
				num_untracked[t_id] = count

		# string to hold message
		lines = [f'Global {collection_type.capitalize()}s: {len(global_ids)}']

		# iterate through global ids 
		# to determine if missing any timepoints
		structure_lines = []
		incomplete_structure_lines = []
		num_incomplete_strutures = 0
		for global_id in global_ids:

			# get local structure dict
			local_id_dict = self.main_widget.seg.get_structure(collection_type, global_id).local_id_dict

			# iterate through dict
			missing_timepoints = []
			for t_id, local_cell_id in local_id_dict.items():
				if local_cell_id not in collection['ids'][t_id-1]:
					missing_timepoints.append(str(t_id))

			# create missing timepoint string or complete
			if missing_timepoints:
				status = f'incomplete - {", ".join(missing_timepoints)}'
				num_incomplete_strutures += 1

				# append line
				incomplete_structure_lines.append(f"Global ID: {global_id}: {status}")
			else:
				status = f'complete - # timepoints: {len(local_id_dict)}'

				# append line
				structure_lines.append(f"Global ID: {global_id}: {status}")

		# add lines
		lines.append(f'# Incomplete Structures: {num_incomplete_strutures}\n\n')

		# structures that arent tracked
		if num_untracked:
			lines.append(f'Not tracked: {sum(num_untracked.values())}')
			lines.extend([f'Timepoint {t_id}: {count}' for t_id, count in num_untracked.items()])
			lines.append('')
		
		if len(incomplete_structure_lines):
			lines.extend(incomplete_structure_lines)
			lines.append('')

		lines.extend(structure_lines)

		# get the dialog
		dialog = self.info_dialogs[collection_type][collection_name]

		# set text
		dialog.text_edit.setPlainText("\n".join(lines))

		# refresh
		dialog.text_edit.update()
		dialog.update()


	def info_button_clicked(self, state, collection_name):

		'''
		info collection clicked

		'''

		# get collection type
		collection_type = self.collection_type_selected()


		# if already is showing dont show again
		if collection_name in self.info_dialogs[collection_type]:
			return

		# create a dialog and show

		# create dialog box
		dialog = QDialog(self)
		dialog.setWindowTitle(f"Collection Info - {collection_name}")
		dialog.resize(500, 400)

		# vertical layout
		layout = QVBoxLayout(dialog)

		# text edit to display information
		text_edit = QTextEdit()
		text_edit.setReadOnly(True)
		layout.addWidget(text_edit)
		dialog.text_edit = text_edit

		# closing callback
		dialog.finished.connect(lambda _: self.info_dialog_closed(collection_type, collection_name))

		# store in info dialog
		self.info_dialogs[collection_type][collection_name] = dialog

		# show the dialog
		dialog.show()

		# update the dialog
		self.update_info_dialog(collection_type, collection_name)



	def info_dialog_closed(self, collection_type, collection_name):

		'''
		info dialog closed

		'''

		if collection_name in self.info_dialogs[collection_type]:
			del self.info_dialogs[collection_type][collection_name]


	def remove_button_clicked(self, state, collection_name):

		'''
		remove collection clicked

		'''

		collection_type = self.collection_type_selected()

		# warn user that this may modify node-edge corrections
		delete_reply = QMessageBox.question(
			self, 
			'Remove Collection', 
			f'Are you sure you want to delete {collection_type} collection - {collection_name}?', 
			QMessageBox.No | QMessageBox.Yes, 
			QMessageBox.No
		)

		# dont delete
		if delete_reply == QMessageBox.No:
			return

		# close dialog
		if collection_name in self.info_dialogs[collection_type]:
			self.info_dialogs[collection_type][collection_name].close()

		# remove collection
		del self.main_widget.seg.collections[collection_type][collection_name]

		# remove from metric collections
		del self.main_widget.seg.collection_metrics[collection_type][collection_name]

		# save collections
		self.main_widget.seg.save_collections()

		# update combobox
		self.update_collections_table()

		# remove layer if it exists
		if self.main_widget.layer_exists(f'{collection_type} collection - {collection_name}'):
			self.main_widget.remove_layer(f'{collection_type} collection - {collection_name}')

		# remove the trajectories layer, otherwise it outlives the collection and
		# the next timepoint change tries to read settings from a row that is gone
		self.remove_trajectory_layers(collection_name)

		# deactivate collection view
		if len(self.collections_in_viewer()) == 0:
			self.main_widget.set_all_layers_visible()


		# set collections updated state
		self.main_widget.collections_updated()

		# close metric dialog
		self.close_metric_colormap_dialog(collection_type, collection_name)

		# remove from colormap metric
		if collection_name in self.metric_colormap_dialogs[collection_type]:
			del self.metric_colormap_dialogs[collection_type][collection_name]



	def trajectory_color_combobox_text_changed(self, color, collection_name):

		'''
		trajectory color combobox changed

		'''

		# store on the collection so the trajectories can still be redisplayed
		# when the table is showing a collection type without trajectory columns
		self.main_widget.seg.collections['cell'][collection_name]['trajectory color'] = color
		self.main_widget.seg.save_collections()

		# make sure layer exists
		if not self.main_widget.layer_exists(f'trajectories - {collection_name}'):
			return

		# display trajectories
		self.display_trajectories(collection_name)


	def trajectory_type_combobox_text_changed(self, trajectory_type, collection_name):

		'''
		trajectory type combobox changed

		'''

		# store on the collection, see trajectory_color_combobox_text_changed
		self.main_widget.seg.collections['cell'][collection_name]['trajectory type'] = trajectory_type
		self.main_widget.seg.save_collections()

		# make sure layer exists
		if not self.main_widget.layer_exists(f'trajectories - {collection_name}'):
			return

		# display trajectories
		self.display_trajectories(collection_name)


	def update_colormap_cbox(self, collection_name, colormap_type):

		'''
		update the colormap combobox

		'''


		# collection type
		collection_type = self.collection_type_selected()

		# get the colormaps for the colormap type
		colormaps = self.colormaps[colormap_type]

		# grayscale metric value for metric
		if colormap_type == 'metric' and collection_type == 'cell':
			colormaps = ['Grayscale (Metric Value)'] + colormaps

		# get row index and column index in table
		row_idx = self.collection_row_idx(collection_name)
		col_idx = self.collection_table_column_headers[collection_type].index('Colormap')
		colormap_cbox = self.collections_table.cellWidget(row_idx, col_idx)
		
		# clear the combobox
		colormap_cbox.clear()

		# add the colormaps
		colormap_cbox.addItems(colormaps)

		# if current colormap is a metric colormap then keep it
		if colormap_type == 'metric':
			colormap = self.main_widget.seg.collections[collection_type][collection_name]['colormap']
			if colormap not in colormaps:
				self.main_widget.seg.collections[collection_type][collection_name]['colormap'] = self.default_metric_colormap
				col_idx = self.collections_table_col_idx('Colormap')
				self.collections_table.cellWidget(row_idx, col_idx).setCurrentText(self.default_metric_colormap)

		# get selected colormap
		colormap = colormap_cbox.currentText()

		# update collection data
		self.main_widget.seg.collections[collection_type][collection_name]['colormap'] = colormap


	def colormap_type_combobox_text_changed(self, colormap_type, collection_name):

		'''
		color combobox text changed

		'''

		# disable some callbacks
		self.disable_color_change_callback = True

		# collection type
		collection_type = self.collection_type_selected()

		# get row index for collection
		row_idx = self.collection_row_idx(collection_name)

		# by default dont force recompute metric
		force_recompute_metric = False

		# if metric is selected then display metric colormap window if
		# a colormap is not already selected
		if colormap_type == 'metric':

			# get collection metric before
			metric = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric']

			# if metric not already selected then prompt user
			if metric is None:

				# display the colormap metric dialog
				result_flag, message, force_recompute_metric = self.display_metric_colormap_dialog(
					collection_type, 
					collection_name, 
					blocking=True
				)

				# if not successful then resort back to default colormap
				# disable the button
				if not result_flag:
					col_idx = self.collections_table_col_idx('Colormap Type')
					colormap_type_combobox = self.collections_table.cellWidget(row_idx, col_idx)
					colormap_type_combobox.setCurrentText('random')

					col_idx = self.collections_table_col_idx('Metric Colormap')
					metric_colormap_btn = self.collections_table.cellWidget(row_idx, col_idx)
					metric_colormap_btn.setEnabled(False)


					# display message
					if message is not None:
						msg = QMessageBox()
						msg.setText(message)
						msg.exec()

					return


				# get collection metric after being changed
				metric = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric']
				metric_type = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric type']


			# activate the metric colormap button and set text
			col_idx = self.collections_table_col_idx('Metric Colormap')
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(True)
			self.set_metric_colormap_button_text(row_idx, metric)


		else:


			# close metric colormap dialog
			self.close_metric_colormap_dialog(collection_type, collection_name)

			# deactivate the metric colormap button and clear its text
			col_idx = self.collections_table_col_idx('Metric Colormap')
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(False)
			self.set_metric_colormap_button_text(row_idx, '')

			# clear stored metric colormap info
			collection_dict = self.main_widget.seg.collections[collection_type][collection_name]
			collection_dict['colormap metric'] = None
			collection_dict['colormap metric type'] = None
			collection_dict['colormap range min'] = None
			collection_dict['colormap range max'] = None


		# update collection data
		self.main_widget.seg.collections[collection_type][collection_name]['colormap type'] = colormap_type


		# update the colormap cbox
		self.update_colormap_cbox(
			collection_name=collection_name,
			colormap_type=colormap_type
		)


		# view the collection since the colormap changed
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			force_recompute_metric=force_recompute_metric,
			source='color type combobox text changed'
		)

		# save collections
		self.save_collections()


		# if metric then display
		if colormap_type == 'metric':
			self.display_metric_colormap_dialog(collection_type, collection_name, blocking=False)


		# enable the callbacks
		self.disable_color_change_callback = False
	



	def display_metric_colormap_dialog(self, collection_type, collection_name, blocking=False):

		'''
		display metric colormap window

		'''

		# If blocking then asking user to choose metric. This occurs when user first selects a metric colormap.
		# If not blocking then get dialog from dict or create it

		if blocking:

			# keep track of previous metric configs just in case canceled
			prev_metric_configs = copy.deepcopy(self.main_widget.seg.collections[collection_type][collection_name]['metric configs'])

			# instantiate the dialog
			metric_colormap_dialog = CollectionsColormapMetricDialog(
				main_widget=self.main_widget,
				structure=collection_type,
				collection=collection_name,
				parent=self,
				blocking=True
			)

			# display dialog
			flag, message, recompute_metric = metric_colormap_dialog.display()

			# if not accepted then revert metric configs
			if not flag:
				self.main_widget.seg.collections[collection_type][collection_name]['metric configs'] = prev_metric_configs


		else:

			# if dialog doesnt exist then create it
			if collection_name not in self.metric_colormap_dialogs[collection_type]:
	
				# create dialog
				metric_colormap_dialog = CollectionsColormapMetricDialog(
					main_widget=self.main_widget,
					structure=collection_type,
					collection=collection_name,
					parent=self,
					blocking=False
				)

				# store dialog
				self.metric_colormap_dialogs[collection_type][collection_name] = metric_colormap_dialog


			# get dialog
			metric_colormap_dialog = self.metric_colormap_dialogs[collection_type][collection_name]

			# display
			flag, message, recompute_metric = metric_colormap_dialog.display()

			# bring to front
			metric_colormap_dialog.raise_()
			metric_colormap_dialog.activateWindow()



		return flag, message, recompute_metric


	def close_metric_colormap_dialog(self, collection_type, collection_name):

		'''
		close metric colormap dialog

		'''

		# make sure dialog exists
		if collection_name not in self.metric_colormap_dialogs[collection_type]:
			return

		# get dialog
		dialog = self.metric_colormap_dialogs[collection_type][collection_name]

		# close the dialog
		dialog.close()


	def close_all_metric_colormap_dialogs(self):

		'''
		close all metric colormap dialogs

		'''

		for collection_type, collection_type_dict in self.metric_colormap_dialogs.items():
			for collection_name, dialog in collection_type_dict.items():
				dialog.close()



	def color_combobox_text_changed(self, color_name, collection_name):

		'''
		color combobox text changed

		'''

	
		# dont allow color change callback 
		if self.disable_color_change_callback:
			return
		
		# collection type
		collection_type = self.collection_type_selected()

		# get info
		colormap_type = self.main_widget.seg.collections[collection_type][collection_name]['colormap type'] 
		metric_type = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric type'] 
		metric = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric'] 

		# get prev colormap
		prev_colormap = self.main_widget.seg.collections[collection_type][collection_name]['colormap'] 

		# dont allow continuous metric to be used with a custom discrete colormap
		if colormap_type == 'metric':
			discrete_metric = ('discrete' in metrics[metric_type][collection_type][metric]) and metrics[metric_type][collection_type][metric]
			if color_name in custom_discrete_colormaps and not discrete_metric:

				# reset the combobox
				row_idx =  self.collection_row_idx(collection_name)
				col_idx = self.collections_table_col_idx('Colormap')
				self.collections_table.cellWidget(row_idx, col_idx).setCurrentText(prev_colormap)
		
				msg_text = f'Cannot visualize a continuous metric with a custom discrete colormap! If you want to use the {color_name} colormap, change the metric visualized!'
				msg = QMessageBox()
				msg.setText(msg_text)
				msg.exec()
				return


		# update collection
		self.main_widget.seg.collections[collection_type][collection_name]['colormap'] = color_name

		# save collection
		self.save_collections()

		# get collection layer name
		collection_layer_name = f'{collection_type} collection - {collection_name}'

		# dont update if layer doesnt exist
		if not self.main_widget.layer_exists(collection_layer_name):
			return

		# view collection
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			source='color combobox text'
		)

		



	def edge_width_enter_pressed(self, collection_name):

		'''
		edge width enter pressed

		'''

		# get idx
		collection_type = self.collection_type_selected()
		idx = self.collection_row_idx(collection_name)

		# get edge width
		edge_width_col_idx = self.collection_table_column_headers[collection_type].index('Width')
		edge_width = self.collections_table.cellWidget(idx, edge_width_col_idx).text()

		# try to convert to float
		try:
			edge_width = float(edge_width)
		except:
			return

		# set edge width 
		self.main_widget.seg.collections['edge'][collection_name]['width'] = edge_width

		# save collection
		self.main_widget.seg.save_collections()


		# get collection layer name
		collection_layer_name = f'edge collection - {collection_name}'

		# if layer doesnt exist then no need to update layer
		if not self.main_widget.layer_exists(collection_layer_name):
			return

		# update edge width
		self.main_widget.get_layer(collection_layer_name).edge_width = edge_width
		self.main_widget.get_layer(collection_layer_name).refresh()



	def node_radius_enter_pressed(self, collection_name):

		'''
		node radius enter pressed

		'''

		# get idx
		collection_type = self.collection_type_selected()
		idx = self.collection_row_idx(collection_name)

		# get edge width
		node_radius_col_idx = self.collection_table_column_headers[collection_type].index('Radius')
		node_radius = self.collections_table.cellWidget(idx, node_radius_col_idx).text()

		# try to convert to float
		try:
			node_radius = float(node_radius)
		except:
			return

		# set edge width 
		self.main_widget.seg.collections['node'][collection_name]['radius'] = node_radius

		# save collection
		self.main_widget.seg.save_collections()


		# get collection layer name
		collection_layer_name = f'node collection - {collection_name}'

		# if layer doesnt exist then no need to update layer
		if not self.main_widget.layer_exists(collection_layer_name):
			return

		# re view collection 
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			source='node radius changed'
		)

	

			
	def tracking_mode_changed(self, tracking=False):

		'''
		update global checkboxes when main widget tracking mode checkbox toggled

		'''

		self.global_selection_checkbox.setChecked(tracking)
		self.global_selection_checkbox.setEnabled(tracking)


	def view_trajectories_checkbox_state_changed(self, state, collection_name):

		'''
		view trajectories checkbox state changed

		'''

		# enable or disable trajectory comboboxes
		self.set_collection_row_trajectory_comboboxes_enabled(collection_name, state != 0)

		# checkbox turned off so remove layer
		if state == 0:

			self.remove_trajectory_layers(collection_name)

			return


		# display trajectories
		self.display_trajectories(collection_name)


	def remove_trajectory_layers(self, collection_name=None):

		'''
		removes trajectory layers, all of them if no collection name is given

		'''

		for layer in list(self.main_widget.viewer.layers):

			if not layer.name.startswith('trajectories - '):
				continue

			if collection_name is None or layer.name == f'trajectories - {collection_name}':
				self.main_widget.remove_layer(layer.name)


	def display_trajectories(self, collection_name, trajectory_type=None, ndim=2):

		'''
		display trajectories for a collection

		'''


		# get parameters from the collection rather than the table, so trajectories
		# can stay displayed while the table is showing a collection type that has
		# no trajectory columns. a layer for a collection that no longer exists
		# cannot be redisplayed, so remove it
		collection = self.main_widget.seg.collections['cell'].get(collection_name)

		if collection is None:
			self.remove_trajectory_layers(collection_name)
			return

		color = collection['trajectory color']

		# if no trajectory type provided then get from collection
		if trajectory_type is None:
			trajectory_type = collection['trajectory type']


		# view the trajectories
		if trajectory_type == 'circles':
			self.main_widget.get_widget('Tracking').display_trajectory_circles(
				collection_name=collection_name,
				color=color,
				ndim=ndim,
			)
		elif trajectory_type == 'lines':
			self.main_widget.get_widget('Tracking').display_trajectory_lines(
				collection_name=collection_name,
				color=color
			)

	def view_checkbox_state_changed(self, state, collection_name):

		'''
		view checkbox

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# remove layer
		if state == 0:
			self.main_widget.remove_layer(f'{collection_type} collection - {collection_name}')

			# deactivate collection view
			if len(self.collections_in_viewer()) == 0:
				self.main_widget.set_all_layers_visible()

			# deactivate collection
			self.set_collection_row_enabled(collection_type, collection_name, False)

			return

	
		# view collection
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			source='view checkbox state changed'
		)


		# turn off all layers except collections if first collection
		if len(self.collections_in_viewer()) == 1:
			self.activate_collection_view()


	def disable_all_collection_rows(self):

		'''
		disable all collections rows

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# iterate through collections
		for collection_name in self.main_widget.seg.collections[collection_type]:
			self.set_collection_row_enabled(collection_type, collection_name, False)


	def set_collection_row_enabled(self, collection_type, collection_name, enable):

		'''
		set collection row enabled in collections table

		'''

		# get collection row idx
		row_idx = self.collection_row_idx(collection_name)

		if row_idx is None:
			return

		# enable/disable items
		columns = ['Colormap Type', 'Colormap', 'Width', 'Radius', 'Reset']
		for column in columns:
			col_idx = self.collections_table_col_idx(column)

			# if column doesnt exist dont do anything
			if col_idx is None:
				continue

			# enable.disable widget
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(enable)

		# if view turned on then only enable metric colormap if metric colormap selected
		col_idx = self.collections_table_col_idx('Metric Colormap')
		if enable and self.main_widget.seg.collections[collection_type][collection_name]['colormap type'] == 'metric':
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(True)

		# if view turned off then always disable
		if not enable:
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(False)




	def set_collection_row_trajectory_comboboxes_enabled(self, collection_name, enable):

		'''
		set collection trajectory comboboxes enabled

		'''

		# get collection row idx
		row_idx = self.collection_row_idx(collection_name)

		if row_idx is None:
			return

		# enable/disable items
		columns = ['Trajectory Color', 'Trajectory Type']
		for column in columns:
			col_idx = self.collections_table_col_idx(column)

			# if column doesnt exist dont do anything
			if col_idx is None:
				continue

			# enable.disable widget
			self.collections_table.cellWidget(row_idx, col_idx).setEnabled(enable)


	def activate_collection_view(self):

		'''
		turn off all layer except for raw and collections

		'''

		for layer in self.main_widget.viewer.layers:

			if 'collection - ' in layer.name or layer.name == 'raw':
				layer.visible = True
			elif 'trajectories - ' in layer.name:
				layer.visible = True
			else:
				layer.visible = False


	def collection_layer_names_visible(self):

		'''
		get list of collection names visible

		'''

		collection_layer_names = []

		# iterate through all layer
		for layer in self.main_widget.viewer.layers:

			if 'collection - ' in layer.name:
				collection_layer_names.append(layer.name)

		return collection_layer_names


	def update_collections_in_viewer(self):

		'''
		update collections in viewer

		'''

		# iterate through collections and update
		for collection_name, collection_type in self.collections_in_viewer().items():
			self.update_collection_layer(collection_type, collection_name)
	
	
	def collections_in_viewer(self):

		'''
		gets list of collection names in viewer

		'''

		collection_names = {}
		for layer in self.main_widget.viewer.layers:
			if ' collection - ' in layer.name:
				collection_type, collection_name = layer.name.split(' collection - ')
				collection_names[collection_name] = collection_type

		return collection_names


	def create_cell_collection_layer(
		self,
		collection_name,
		force_recompute_metric=False,
		opacity=.3,
		reset_colormap_limits=False
	):

		'''
		creates cell collection layer

		'''

		# create layer name
		layer_name = f'cell collection - {collection_name}'

		# remove layer if it exists
		# save the previous opacity
		if self.main_widget.layer_exists(layer_name):
			opacity = self.main_widget.get_layer(layer_name).opacity
			self.main_widget.remove_layer(layer_name)

		# get collection info
		colormap_type = self.main_widget.seg.collections['cell'][collection_name]['colormap type']
		colormap = self.main_widget.seg.collections['cell'][collection_name]['colormap']
	
		# 2d layer if grayscale colormap type or metric type and grayscale metric value
		grayscale_layer = colormap_type == 'grayscale' or (colormap_type == 'metric' and colormap == 'Grayscale (Metric Value)')

		# get image shape
		# for three d add a color dimension
		image_shape = (self.main_widget.seg.timepoint_height(), self.main_widget.seg.timepoint_width())
		image_shape = image_shape if grayscale_layer else tuple(list(image_shape) + [3])

		# create image layer
		collection_layer = napari.layers.Image(
			data=np.zeros(image_shape),
			name=layer_name,
			opacity=opacity,
			rgb=not grayscale_layer,
			blending='additive'
		)

		# compute cell collection image and set layer data
		collection_image = self.main_widget.seg.create_cell_collection_image(
			collection_name, 
			force_recompute_metric=force_recompute_metric,
			reset_colormap_limits=reset_colormap_limits
		)

		# set contrast
		# for 2d layer set to min and max of metric val
		# for rgb layer 
		if grayscale_layer:
			
			# get min and max metric value
			min_val, max_val = np.nanmin(collection_image), np.nanmax(collection_image)
		
			# max val must be higher than min
			if max_val <= min_val:
				max_val += 1

			# make sure min and max arent nan
			if not np.isnan(min_val) and not np.isnan(max_val):
				collection_layer.contrast_limits_range = (min_val, max_val)
				collection_layer.contrast_limits = (min_val, max_val)
		else:
			collection_layer.contrast_limits_range = (0, 255)
			collection_layer.contrast_limits = (0, 255)

		# set layer data
		collection_layer.data = collection_image

		return collection_layer

	


	def create_node_edge_collection_layer(
		self,
		collection_type,
		collection_name,
		force_recompute_metric=False,
		opacity=1,
		reset_colormap_limits=False
	):

		'''
		creates node or edge collection layer

		'''

		# create layer name
		layer_name = f'{collection_type} collection - {collection_name}'

		# remove layer if it exists
		# save the previous opacity
		if self.main_widget.layer_exists(layer_name):
			opacity = self.main_widget.get_layer(layer_name).opacity
			self.main_widget.remove_layer(layer_name)

		# get collection info
		colormap = self.main_widget.seg.collections[collection_type][collection_name]['colormap']

		# create shapes layer
		collection_layer = napari.layers.Shapes(
			name=layer_name,
			face_color=colormap,
			edge_color=colormap,
			edge_width=self.main_widget.seg.collections[collection_type][collection_name]['width'] if collection_type == 'edge' else 0,
			ndim=3,
			opacity=opacity
		)


		# compile node-edge collection data
		shape_data, shape_colors =self.compile_node_edge_collection_data(
			collection_type=collection_type, 
			collection_name=collection_name,
			force_recompute_metric=force_recompute_metric,
			reset_colormap_limits=reset_colormap_limits
		)

		# add shapes to layer
		if collection_type == 'edge':

			collection_layer.add_lines(
				data=shape_data,
				edge_color=shape_colors,
				edge_width=self.main_widget.seg.collections[collection_type][collection_name]['width']
			)

		elif collection_type == 'node':

			collection_layer.add_ellipses(
				data=shape_data,
				face_color=shape_colors,
				edge_width=0
			)

		return collection_layer


	def compile_node_edge_collection_data(
		self,
		collection_type,
		collection_name,
		force_recompute_metric=False,
		reset_colormap_limits=False
	):

		'''
		compiles node-edge collection data

		'''

		# compile shape data dict that maps timepoints to structure ids to shape data
		shape_data_dict = self.main_widget.seg.compile_collection_node_edge_shape_data_dict(
			collection_type=collection_type, 
			collection_name=collection_name
		)


		# compile shape colors
		shape_colors_dict = self.main_widget.seg.compile_node_edge_collection_shape_colormap_dict(
			shape_data_dict=shape_data_dict,
			collection_type=collection_type,
			collection_name=collection_name,
			force_recompute_metric=force_recompute_metric,
			reset_colormap_limits=reset_colormap_limits
		)


		# compile data into lists
		shape_data, shape_colors = [], []
		for t_id in sorted(shape_data_dict.keys()):

			# get timepoint dicts
			shape_data_dict_timepoint = shape_data_dict[t_id]
			shape_colors_dict_timepoint = shape_colors_dict[t_id]

			# iterate through structure ids
			for local_structure_id in sorted(shape_data_dict_timepoint.keys()):

				# get shape info
				local_structure_color = shape_colors_dict_timepoint[local_structure_id]
				local_structure_shape_data = shape_data_dict_timepoint[local_structure_id]

				# ignore if color is nan
				if np.any(np.isnan(local_structure_color)):
					continue

				# append to lists
				shape_data.append(local_structure_shape_data)
				shape_colors.append(local_structure_color)

		return shape_data, shape_colors



	def view_collection(
		self, 
		collection_type, 
		collection_name, 
		force_recompute_metric=False, 
		reset_colormap_limits=False,
		source='unknown'
	):

		'''
		view collection

		'''

		print(f'view collection - {collection_name}: {source}')

		# activate collection row in gui
		self.set_collection_row_enabled(collection_type, collection_name, True)

		# create the layer
		if collection_type == 'cell':
			collection_layer = self.create_cell_collection_layer(
				collection_name=collection_name,
				force_recompute_metric=force_recompute_metric,
				reset_colormap_limits=reset_colormap_limits
			)

		elif collection_type in ['edge', 'node']:
			collection_layer = self.create_node_edge_collection_layer(
				collection_type=collection_type,
				collection_name=collection_name,
				force_recompute_metric=force_recompute_metric,
				reset_colormap_limits=reset_colormap_limits,
			)


		# add layer to top of viewer
		self.main_widget.add_layer_to_viewer(
			collection_layer, 
			position='top'
		)

		# register callbacks
		if collection_name not in ['all cells', 'all nodes', 'all edges']:
			self.register_drag_add_remove_keypress_callback(collection_layer.name)
			self.register_drag_add_remove_callback(collection_layer.name)
			self.register_mouse_click_select_deselect_callback(collection_layer.name)
			self.register_s_shape_select_callback(collection_layer.name)
		
		# always register tooltip callbacks
		self.register_tooltip_callbacks(collection_layer.name)
		self.main_widget.register_press_b_callback(collection_layer.name)


	def save_collections(self):

		'''
		save collections

		'''

		self.main_widget.seg.save_collections()


	def update_all_collections_view(self):
		
		'''
		update visualization for all visible collections

		'''


		# get all collections visible
		collection_layer_names_visible = self.collection_layer_names_visible()
		
		# iterate through all collections visible
		# remove layer and re show
		for collection_layer_name in collection_layer_names_visible:

			# extract collection type and name
			collection_type = collection_layer_name.split(' collection - ')[0]
			collection_name = collection_layer_name.split(' - ')[-1]

			# re show
			self.view_collection(
				collection_type=collection_type,
				collection_name=collection_name,
				source='update all collections view'
			)


	def collection_metric_computed(self, collection_type, collection_name, metric_type, metric_name):

		'''
		true if collection metric computed

		'''

		return self.main_widget.seg.collection_metrics[collection_type][collection_name][metric_type][metric_name] is not None
	

	def get_currently_selected_local_structure_ids(self, structure_type):

		'''
		gets currently selected structure ids

			- if local then returns list of local cell ids for each timepoint

		'''

		# get cell ids in cell selector
		structure_ids, id_type = self.main_widget.get_widget(f'{structure_type.capitalize()} Selector').ids_selected()

		# create list of sets where each set is local cell ids in frame
		local_structure_ids = [set() for _ in range(self.main_widget.seg.num_timepoints())]

		# if local then return either all cell ids or cell ids in selector
		# if global need to get local cell ids in each frame
		if id_type == 'local':

			# get current timepoint
			timepoint = self.main_widget.current_timepoint()

			# update set
			local_structure_ids[timepoint.id-1].update(timepoint.structure_ids(structure_type) if structure_ids == 'all' else structure_ids)


		elif id_type == 'global':

			if structure_ids == 'all':
				structure_ids = self.main_widget.seg.structure_ids(structure_type)

			# iterate through global cell ids
			for global_structure_id in structure_ids:

				# gets all local cells ids for global cell
				timepoint_id_map = self.main_widget.seg.global_structure_id_to_all_local_structure_ids(structure_type, global_structure_id)

				# add to collection
				for timepoint_id, local_structure_id in timepoint_id_map.items():
					local_structure_ids[timepoint_id-1].add(local_structure_id)

		return local_structure_ids
	

	def get_currently_selected_global_structure_ids(self, structure_type):

		'''
		gets currently selected structure ids

		'''

		# get cell ids in cell selector
		structure_ids, id_type = self.main_widget.get_widget(f'{structure_type.capitalize()} Selector').ids_selected()
		
		if id_type == 'local':
			timepoint = self.main_widget.current_timepoint()

			if structure_ids == 'all':
				local_structure_ids = timepoint.structure_ids(structure_type)
			else: local_structure_ids = list(structure_ids)

			structure_ids = self.main_widget.seg.local_structure_ids_to_global_structure_ids(timepoint.id, structure_type, local_structure_ids)
			
		return structure_ids


	def add_collection(
		self, 
		collection_type,
		collection_name, 
		collection_mode='empty', 
		collection_params=None,
	):

		'''
		add collection

		'''

		# initialize new collection
		self.main_widget.seg.create_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			colormap_type='random',
			colormap='global' if self.main_widget.tracking_mode() else 'local'
		)

		# different modes
		if collection_mode == 'empty':

			# do nothing
			pass

		elif collection_mode == 'all structures':

			# populate collection with all structure ids
			self.main_widget.seg.populate_collection_with_all_structure_ids(
				collection_type=collection_type,
				collection_name=collection_name
			)
	
		elif collection_mode == 'from structure selector':
			
			# get selected local cell ids
			local_structure_ids = self.get_currently_selected_local_structure_ids(structure_type=collection_type)

			# update collection
			for timepoint_id, timepoint_local_structure_ids in enumerate(local_structure_ids, start=1):
				self.main_widget.seg.collections[collection_type][collection_name]['ids'][timepoint_id-1].update(timepoint_local_structure_ids)

		
		elif collection_mode == 'metric criteria':

			# metric type
			metric_type = collection_params['metric type']

			if metric_type == 'per timepoint':
				if collection_params['time criteria']:
					self.add_collection_per_timepoint_metric_with_time_criteria(
						collection_name=collection_name,
						collection_params=collection_params
					)
				else:
					self.add_collection_per_timepoint_metric(
						collection_name=collection_name,
						collection_params=collection_params
					)
			elif metric_type == 'per lifetime':
				self.add_collection_per_lifetime_metric(
					collection_name=collection_name,
					collection_params=collection_params
				)


		elif collection_mode == 'from cell collection':

			# get collection to compute from 
			from_collection_name = collection_params['source collection']
			from_collection = self.main_widget.seg.collections['cell'][from_collection_name]
			
			# get all structures
			for t, timepoint_set in enumerate(from_collection['ids']):
				timepoint = self.main_widget.seg.get_timepoint(t+1)
				for cell_id in timepoint_set:

					# get structure ids from timepoint
					if collection_type == 'edge':
						structure_ids = timepoint.get_cell(cell_id).edge_ids()
					if collection_type == 'node':
						structure_ids = timepoint.get_cell(cell_id).node_ids()

					# only keep homotypic structures
					if collection_params['homotypic']:
						structure_ids = [structure_id for structure_id in structure_ids if timepoint.get_structure(collection_type, structure_id).is_homotypic('cell', from_collection_name)]

					for structure_id in structure_ids:
						self.update_collection(
							structure_type=collection_type,
							collection_name=collection_name,
							timepoint_id=t+1,
							local_structure_id=structure_id,
							mode='add'
						)


		elif collection_mode == 'from edge collection':
			# get collection to compute from 
			from_collection_name = collection_params['source collection']
			from_collection = self.main_widget.seg.collections['edge'][from_collection_name]
			
			# get all structures
			for t, timepoint_set in enumerate(from_collection['ids']):
				timepoint = self.main_widget.seg.get_timepoint(t+1)
				for edge_id in timepoint_set:

					if collection_type == 'cell':
						structure_ids = timepoint.get_edge(edge_id).cell_ids()
					if collection_type == 'node':
						structure_ids = timepoint.get_edge(edge_id).node_ids()

					# only keep homotypic structures
					if collection_params['homotypic']:
						structure_ids = [structure_id for structure_id in structure_ids if timepoint.get_structure(collection_type, structure_id).is_homotypic('edge', from_collection_name)]

					for structure_id in structure_ids:
						self.update_collection(
							structure_type=collection_type,
							collection_name=collection_name,
							timepoint_id=t+1,
							local_structure_id=structure_id,
							mode='add'
						)


		elif collection_mode == 'from node collection':
			# get collection to compute from 
			from_collection_name = collection_params['source collection']
			from_collection = self.main_widget.seg.collections['node'][from_collection_name]
			
			# get all structures
			for t, timepoint_set in enumerate(from_collection['ids']):
				timepoint = self.main_widget.seg.get_timepoint(t+1)
				for node_id in timepoint_set:

					if collection_type == 'edge':
						structure_ids = timepoint.get_node(node_id).edge_ids()
					if collection_type == 'cell':
						structure_ids = timepoint.get_node(node_id).cell_ids()

					# only keep homotypic structures
					if collection_params['homotypic']:
						structure_ids = [structure_id for structure_id in structure_ids if timepoint.get_structure(collection_type, structure_id).is_homotypic('node', from_collection_name)]

					for structure_id in structure_ids:
						self.update_collection(
							structure_type=collection_type,
							collection_name=collection_name,
							timepoint_id=t+1,
							local_structure_id=structure_id,
							mode='add'
						)

		elif collection_mode == 'merge':

			# get collections
			collections_to_merge = collection_params['merge collections']

			# iterate through
			for collections_to_merge in collections_to_merge:
				
				# get local structure ids
				local_structure_ids = self.main_widget.seg.collections[collection_type][collections_to_merge]['ids']

				# iterate through timepoint ids and compute union
				for timepoint_id, timepoint_local_structure_ids in enumerate(local_structure_ids, start=1):
					self.main_widget.seg.collections[collection_type][collection_name]['ids'][timepoint_id-1].update(timepoint_local_structure_ids)

		# save collection dictionary
		self.main_widget.seg.save_collections()

		# set collections updated state
		self.main_widget.collections_updated()


	def add_collection_per_timepoint_metric(
		self,
		collection_name,
		collection_params
	):


		'''
		add collection from per timepoint metric

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# get params
		source_collection = collection_params['source collection']
		metric_operator = collection_params['metric operator']
		metric_threshold = collection_params['metric threshold']
		metric_threshold_type = collection_params['metric threshold type']


		# compile per timepoint metric dict
		local_structure_metric_dict = self.main_widget.seg.compile_per_timepoint_metric_dict(
			structure=collection_type,
			collection=source_collection,
			timepoint_ids='all',
			metric=collection_params['metric'],
			metric_configs=collection_params['metric configs'],
		)


		# compute metric threshold based on type
		# for value dont do anything just take value
		if metric_threshold_type == 'value':
			pass
		elif metric_threshold_type == 'percentile':

			# get all metric values
			all_metric_values = [metric_val for t_id, timepoint_dict in local_structure_metric_dict.items() for metric_val in timepoint_dict.values()]

			# compute percentile
			metric_threshold = np.nanpercentile(all_metric_values, metric_threshold, method='nearest')

		elif metric_threshold_type == 'ranking':
			
			# get all metric values removing nan
			# get unique values
			all_metric_values = [metric_val for t_id, timepoint_dict in local_structure_metric_dict.items() for metric_val in timepoint_dict.values()]
			unique_metric_values = np.unique([v for v in all_metric_values if not np.isnan(v)])


		# get source ids
		source_collection_structure_ids = self.main_widget.seg.collections[collection_type][source_collection]['ids']

		# iterate through all structure in the source collection 
		# and add the structure it meets the criteria
		for t_id, timepoint_local_structure_ids in enumerate(source_collection_structure_ids, start=1):
			for local_id in timepoint_local_structure_ids:

				# get metric
				metric_value = local_structure_metric_dict[t_id][local_id]

				# check if metric value meets criteria

				if metric_threshold_type == 'value':
					if metric_operator == '<':
						add_structure = metric_value < metric_threshold
					elif metric_operator == '\u2264':
						add_structure = metric_value <= metric_threshold
					elif metric_operator == '=':
						add_structure = metric_value == metric_threshold
					elif metric_operator == '\u2265':
						add_structure = metric_value >= metric_threshold
					elif metric_operator == '>':
						add_structure = metric_value > metric_threshold
				elif metric_threshold_type == 'ranking':
					if metric_operator == 'lowest':
						add_structure = metric_value in unique_metric_values[:int(metric_threshold)]
					elif metric_operator == 'highest':
						add_structure = metric_value in unique_metric_values[-int(metric_threshold):]
				elif metric_threshold_type == 'percentile':
					if metric_operator == '\u2264':
						add_structure = metric_value <= metric_threshold
					elif metric_operator == '>':
						add_structure = metric_value > metric_threshold



				# add the structure
				if add_structure:
					self.update_collection(
						structure_type=collection_type,
						collection_name=collection_name,
						timepoint_id=t_id,
						local_structure_id=local_id,
						mode='add'
					)

	def add_collection_per_timepoint_metric_with_time_criteria(
		self,
		collection_name,
		collection_params
	):


		'''
		add collection from per timepoint metric with time criteria

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# get params
		source_collection = collection_params['source collection']
		metric_operator = collection_params['metric operator']
		metric_threshold = collection_params['metric threshold']
		metric_threshold_type = collection_params['metric threshold type']
		time_operator = collection_params['time operator']
		time_threshold = collection_params['time threshold']


		# compile per timepoint metric dict
		local_structure_metric_dict = self.main_widget.seg.compile_per_timepoint_metric_dict(
			structure=collection_type,
			collection=source_collection,
			timepoint_ids='all',
			metric=collection_params['metric'],
			metric_configs=collection_params['metric configs']
		)


		# compute metric threshold based on type
		# for value dont do anything just take value
		if metric_threshold_type == 'value':
			pass
		elif metric_threshold_type == 'percentile':

			# get all metric values
			all_metric_values = [metric_val for t_id, timepoint_dict in local_structure_metric_dict.items() for metric_val in timepoint_dict.values()]

			# compute percentile
			metric_threshold = np.nanpercentile(all_metric_values, metric_threshold, method='nearest')

		elif metric_threshold_type == 'ranking':
			
			# get all metric values removing nan
			# get unique values
			all_metric_values = [metric_val for t_id, timepoint_dict in local_structure_metric_dict.items() for metric_val in timepoint_dict.values()]
			unique_metric_values = np.unique([v for v in all_metric_values if not np.isnan(v)])


		# get source ids
		source_collection_structure_ids = self.main_widget.seg.collections[collection_type][source_collection]['ids']

		# iterate through all structure in the source collection 
		# and add the structure it meets the criteria
		global_metric_dict = {}
		num_untracked = 0
		for t_id, timepoint_local_structure_ids in enumerate(source_collection_structure_ids, start=1):
			for local_id in timepoint_local_structure_ids:

				# get global id
				global_id = self.main_widget.seg.local_structure_id_to_global_structure_id(t_id, collection_type, local_id) 

				# ignore if no global id (not tracked)
				if global_id is None:
					num_untracked += 1
					continue

				# get metric
				metric_value = local_structure_metric_dict[t_id][local_id]

				# keep track of metric values
				if global_id not in global_metric_dict:
					global_metric_dict[global_id] = {'metric values':[metric_value], 'local ids':[local_id], 'timepoint ids':[t_id]}
				else:
					global_metric_dict[global_id]['metric values'].append(metric_value)
					global_metric_dict[global_id]['local ids'].append(local_id)
					global_metric_dict[global_id]['timepoint ids'].append(t_id)


		# iterate through global ids
		for global_id in global_metric_dict:

			# get metric values
			metric_values = np.array(global_metric_dict[global_id]['metric values'])

	
			# check if metric value meets criteria
			if metric_threshold_type == 'value':
				if metric_operator == '<':
					metric_values_mask = metric_values < metric_threshold
				elif metric_operator == '\u2264':
					metric_values_mask = metric_values <= metric_threshold
				elif metric_operator == '=':
					metric_values_mask = metric_values == metric_threshold
				elif metric_operator == '\u2265':
					metric_values_mask = metric_values >= metric_threshold
				elif metric_operator == '>':
					metric_values_mask = metric_values > metric_threshold
			elif metric_threshold_type == 'ranking':
				if metric_operator == 'lowest':
					metric_values_mask = np.isin(metric_values, unique_metric_values[:int(metric_threshold)])
				elif metric_operator == 'highest':
					metric_values_mask = np.isin(metric_values, unique_metric_values[-int(metric_threshold):])
			elif metric_threshold_type == 'percentile':
				if metric_operator == '\u2264':
					metric_values_mask = metric_values <= metric_threshold
				elif metric_operator == '>':
					metric_values_mask = metric_values > metric_threshold


			# check time criteria
			if time_operator == '<':
				add_structure = np.sum(metric_values_mask) < time_threshold
			elif time_operator == '\u2264':
				add_structure = np.sum(metric_values_mask) <= time_threshold
			elif time_operator == '=':
				add_structure = np.sum(metric_values_mask) == time_threshold
			elif time_operator == '\u2265':
				add_structure = np.sum(metric_values_mask) >= time_threshold
			elif time_operator == '>':
				add_structure = np.sum(metric_values_mask) > time_threshold
			
			# add the structure for all timepoint
			if add_structure:
				local_ids, timepoint_ids = global_metric_dict[global_id]['local ids'], global_metric_dict[global_id]['timepoint ids']
				for t_id, local_id in zip(timepoint_ids, local_ids):

					# make sure local id is in the source collection
					if local_id in source_collection_structure_ids[t_id-1]:
						self.update_collection(
							structure_type=collection_type,
							collection_name=collection_name,
							timepoint_id=t_id,
							local_structure_id=local_id,
							mode='add'
						)

		# notify user if any structures were left out
		self.show_untracked_message(collection_type, num_untracked)

	def add_collection_per_lifetime_metric(
		self,
		collection_name,
		collection_params
	):


		'''
		add collection from per lifetime metric

		'''

		# get collection type
		collection_type = self.collection_type_selected()

		# get params
		source_collection = collection_params['source collection']
		metric_operator = collection_params['metric operator']
		metric_threshold = collection_params['metric threshold']
		metric_threshold_type = collection_params['metric threshold type']


		# compile per lifetime metric dict
		global_structure_metric_dict = self.main_widget.seg.compile_per_lifetime_metric_dict(
			structure=collection_type,
			collection=source_collection,
			metric=collection_params['metric'],
			metric_configs=collection_params['metric configs']
		)


		# compute metric threshold based on type
		# for value dont do anything just take value
		if metric_threshold_type == 'value':
			pass
		elif metric_threshold_type == 'percentile':

			# get all metric values
			all_metric_values = list(global_structure_metric_dict.values())

			# compute percentile
			metric_threshold = np.nanpercentile(all_metric_values, metric_threshold, method='nearest')

		elif metric_threshold_type == 'ranking':
			
			# get all metric values removing nan
			# get unique values
			unique_metric_values = np.unique([v for v in global_structure_metric_dict.values() if not np.isnan(v)])


		# get source ids
		source_collection_structure_ids = self.main_widget.seg.collections[collection_type][source_collection]['ids']

		# iterate through all structure in the source collection 
		# and add the structure it meets the criteria
		num_untracked = 0
		for t_id, timepoint_local_structure_ids in enumerate(source_collection_structure_ids, start=1):
			for local_id in timepoint_local_structure_ids:
				global_id = self.main_widget.seg.local_structure_id_to_global_structure_id(t_id, collection_type, local_id) 

				# ignore if no global id
				if global_id is None:
					num_untracked += 1
					continue

				# get metric
				metric_value = global_structure_metric_dict[global_id]

				# check if metric value meets criteria

				if metric_threshold_type == 'value':
					if metric_operator == '<':
						add_structure = metric_value < metric_threshold
					elif metric_operator == '\u2264':
						add_structure = metric_value <= metric_threshold
					elif metric_operator == '=':
						add_structure = metric_value == metric_threshold
					elif metric_operator == '\u2265':
						add_structure = metric_value >= metric_threshold
					elif metric_operator == '>':
						add_structure = metric_value > metric_threshold
				elif metric_threshold_type == 'ranking':
					if metric_operator == 'lowest':
						add_structure = metric_value in unique_metric_values[:int(metric_threshold)]
					elif metric_operator == 'highest':
						add_structure = metric_value in unique_metric_values[-int(metric_threshold):]
				elif metric_threshold_type == 'percentile':
					if metric_operator == '\u2264':
						add_structure = metric_value <= metric_threshold
					elif metric_operator == '>':
						add_structure = metric_value > metric_threshold



				# add the structure
				if add_structure:
					self.update_collection(
						structure_type=collection_type,
						collection_name=collection_name,
						timepoint_id=t_id,
						local_structure_id=local_id,
						mode='add'
					)

		# notify user if any structures were left out
		self.show_untracked_message(collection_type, num_untracked)


	def show_untracked_message(self, collection_type, num_untracked):

		'''
		notifies user if structures were left out of a collection because they arent tracked

		'''

		if num_untracked == 0:
			return

		msg = QMessageBox()
		msg.setIcon(QMessageBox.Warning)
		msg.setText(f'{num_untracked} {collection_type}s (summed over all timepoints) are not tracked, so they were not added to the collection. Time criteria and per lifetime metrics can only be used with tracked {collection_type}s.')
		msg.exec()


	def add_global_structure_to_collection(self, collection_type, collection_name, global_structure_id):

		'''
		adds global cell to collection by adding local id to timepoints

		'''

		# get all local cell ids
		timepoint_local_id_map = self.main_widget.seg.global_structure_id_to_all_local_structure_ids(collection_type, global_structure_id=global_structure_id)

		# add cell to each timepoint
		for timepoint_id, local_structure_id in timepoint_local_id_map.items():

			# get collection ids for timepoint
			self.main_widget.seg.collections[collection_type][collection_name]['ids'][timepoint_id-1].add(local_structure_id)



	def update_collection(
		self, 
		structure_type, 
		collection_name, 
		timepoint_id, 
		local_structure_id,
		mode
	):

		'''
		updates collection by adding or removing ids

		'''


		# if global selection is checked then add all 
		# local structures of global structure to collection
		# otherwise just add the local structure in the timepoint
		if self.global_selection_checkbox.isChecked():

			# get global cell id
			global_structure_id = self.main_widget.seg.local_structure_id_to_global_structure_id(
				timepoint_id=timepoint_id, 
				structure_type=structure_type,
				structure_id=local_structure_id
			)

			# make sure global id is not none, sometimes it is None
			# due to corrupted dataset
			if global_structure_id is None:
				timepoint_local_id_map = {timepoint_id: local_structure_id}
			else:
				# get all local cell ids
				timepoint_local_id_map = self.main_widget.seg.global_structure_id_to_all_local_structure_ids(
					structure_type=structure_type,
					global_structure_id=global_structure_id
				)
		else:
			timepoint_local_id_map = {timepoint_id: local_structure_id}

		# iterate through map and either turn on or off 
		# based on whether cell click is on or off
		for timepoint_id, local_structure_id in timepoint_local_id_map.items():

			# get collection ids for timepoint
			collection_timepoint = self.main_widget.seg.collections[structure_type][collection_name]['ids'][timepoint_id-1]

			if mode == 'add':
				if local_structure_id != 0:
					collection_timepoint.add(local_structure_id)
			elif mode == 'remove':
				if local_structure_id in collection_timepoint:
					collection_timepoint.remove(local_structure_id)

		# reset metric collections
		self.main_widget.seg.reset_collection_metric(structure_type, collection_name)


		# update collection info dialog
		self.update_info_dialog(structure_type, collection_name)


	def update_collection_layer(self, collection_type, collection_name):

		'''
		update collection layer
	
		'''

		# get layer name and layer
		layer_name = f'{collection_type} collection - {collection_name}'
		layer = self.main_widget.get_layer(layer_name)

		# get collection
		collection = self.main_widget.seg.collections[collection_type][collection_name]

		# replacing shapes while one is hovered or selected leaves napari
		# highlighting a shape index that no longer exists, which raises
		# when it tries to draw the outline of the missing shape
		if collection_type in ['node', 'edge']:
			layer.selected_data = set()
			layer._value = (None, None)


		if collection_type == 'cell':

			# get cell collection image
			collection_image = self.main_widget.seg.create_cell_collection_image(collection_name)

			if collection['colormap'] == 'grayscale': 
				layer.reset_contrast_limits()
	
			# update layer
			layer.data = collection_image

		elif collection_type == 'edge':
			
			# get data and colors
			edge_data, edge_colors = self.compile_node_edge_collection_data(collection_type, collection_name)


			# update data
			layer.data = edge_data

			# set edge width
			layer.edge_width = collection['width']
			layer.edge_color = edge_colors

			# refresh
			layer.refresh()

		elif collection_type == 'node':

			# get data and colors
			node_data, node_colors = self.compile_node_edge_collection_data(collection_type, collection_name)

			# add_ellipses appends, so the data has to be replaced or removed
			# nodes stay drawn. replacing it in one assignment keeps the
			# ellipse shape type and never leaves the layer momentarily
			# empty, which napari faults on while a shape is highlighted.
			# an empty layer has no shape type to keep, so going from empty
			# has to add the ellipses back explicitly
			if len(node_data) > 0 and len(layer.data) > 0:
				layer.data = node_data
				layer.face_color = node_colors

				# shapes that napari creates for the new data take its
				# default edge width, which draws a border around them
				layer.edge_width = 0
			else:
				layer.data = []
				if len(node_data) > 0:
					layer.add_ellipses(
						data=node_data,
						face_color=node_colors,
						edge_width=0
					)
		
			
			# refresh
			layer.refresh()




	def set_tooltip(self, tooltip_text, x_size=200, y_size=50, padding=8):

		'''
		sets tooltip text 

		'''
		
		with warnings.catch_warnings():
			warnings.simplefilter("ignore")

			self.tooltip.setWordWrap(True)
			self.tooltip.setText(str(tooltip_text))

			# Let Qt compute the ideal size
			self.tooltip.adjustSize()

			# Add padding
			size = self.tooltip.size()
			self.tooltip.resize(
				size.width() + padding,
				size.height() + padding
			)

			pos = self.main_widget.viewer.window.qt_viewer.cursor().pos()
			self.tooltip.move(pos.x() + 20, pos.y() + 20)
			self.tooltip.show()



	def register_tooltip_callbacks(self, layer_name):

		'''
		register tooltip callbacks

		'''


		@self.main_widget.get_layer(layer_name).mouse_move_callbacks.append
		def mouse_moved(layer, event):

			'''
			mouse move callback

			'''


			self.update_collections_tooltip(layer)

	
	def update_collections_tooltip(self, layer):

		'''
		update collections tooltip
	
		'''

		# display tooltip configs
		if not self.main_widget.configs['visualization']['display_collections_tooltip']:
			self.tooltip.hide()
			return

		# get info to display
		collection_type = layer.name.split(' collection - ')[0]
		collection_name = layer.name.split(' - ')[-1]

		# collection info
		text = f'Structure: {collection_type}'
		text += f'\nCollection: {collection_name}'

		# get cursor
		timepoint_id, cursor_x, cursor_y = self.main_widget.cursor_position()
	
		# width and radius
		edge_width = self.main_widget.seg.collections[collection_type][collection_name]['width'] if collection_type == 'edge' else None
		node_radius = self.main_widget.seg.collections[collection_type][collection_name]['radius'] if collection_type == 'node' else None

		# check if cursor is over structure
		local_structure_id = self.main_widget.cursor_over_structure(
			structure_type=collection_type,
			timepoint_id=timepoint_id,
			cursor_x=cursor_x,
			cursor_y=cursor_y,
			edge_width=edge_width,
			node_radius=node_radius
		)

		# local structure id
		if local_structure_id is not None:
			text += f'\nLocal {collection_type.capitalize()} ID: {local_structure_id}'

			# global structure id 
			global_structure_id = self.main_widget.seg.local_structure_id_to_global_structure_id(
				timepoint_id=timepoint_id, 
				structure_type=collection_type, 
				structure_id=local_structure_id
			)

			if global_structure_id is not None:
				text += f'\nGlobal {collection_type.capitalize()} ID: {global_structure_id}'


		# dont show if not in collection
		if local_structure_id not in self.main_widget.seg.collections[collection_type][collection_name]['ids'][timepoint_id-1]:
			self.tooltip.hide()
			return

		# display metric value if it exists
		if self.main_widget.seg.collections[collection_type][collection_name]['colormap type'] == 'metric':
			metric_type = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric type'] 
			metric = self.main_widget.seg.collections[collection_type][collection_name]['colormap metric'] 
			if metric_type is not None and metric is not None:
				if self.main_widget.seg.collection_metric_computed(collection_type, collection_name, metric_type, metric):
					metric_value = self.main_widget.seg.collection_metrics[collection_type][collection_name][metric_type][metric][timepoint_id][local_structure_id]
					if not np.isnan(metric_value):
						text += f'\nMetric Type: {metric_type}'
						text += f'\nMetric: {metric}'
						text += f'\nMetric Value: {utils.round_metric(metric_value)}'

		# show tooltip
		self.set_tooltip(text)



	def register_mouse_click_select_deselect_callback(self, layer_name):

		'''
		register mouse click select deselect callback

		'''


		@self.main_widget.get_layer(layer_name).mouse_double_click_callbacks.append
		def mouse_double_click_select_deselect(layer, event):

			'''
			mouse click to select deselect

			'''

			self.add_delete_cell_on_click_callback(layer, event)

			
			

	def add_delete_cell_on_click_callback(self, layer, event):

		'''

		add delete cell on click callback

		'''

		# dont allow update when not visible
		if not layer.visible:
			return
		
		# extract collection type and name
		collection_type = layer.name.split(' collection - ')[0]
		collection_name = layer.name.split(' - ')[-1]

		# get cursor position and timepoint
		_, timepoint_idx, cursor_y, cursor_x = event.position
		timepoint_id, cursor_x, cursor_y = int(timepoint_idx) + 1, int(np.round(cursor_x)), int(np.round(cursor_y))

		# get timepoint
		timepoint = self.main_widget.seg.get_timepoint(timepoint_id)

		# make sure cursor is in valid location
		if not timepoint.is_coord_valid(cursor_x, cursor_y):
			return


		if collection_type == 'cell':

			# get local cell id based on cursor location
			local_structure_id = int(timepoint.labeled_image[cursor_y, cursor_x])

			# zero is not a cell
			if local_structure_id == 0 or local_structure_id is None:
				return

		elif collection_type == 'edge':

			# get edge id cursor is over
			local_structure_id = self.main_widget.cursor_over_edge(timepoint.id, cursor_x, cursor_y, edge_width=self.cursor_edge_width)

			if local_structure_id == 0 or local_structure_id is None:
				return

		elif collection_type == 'node':
			
			# get edge id cursor is over
			local_structure_id = self.main_widget.cursor_over_node(timepoint.id, cursor_x, cursor_y, node_radius=self.cursor_node_radius)

			if local_structure_id == 0 or local_structure_id is None:
				return

		if event.button == 1:
			mode = 'add'
		elif event.button == 2:
			mode  = 'remove'
		
		# update collection
		self.update_collection(
			structure_type=collection_type,
			collection_name=collection_name,
			timepoint_id=timepoint_id,
			local_structure_id=local_structure_id,
			mode=mode
		)

	
		# update collection layer
		self.update_collection_layer(
			collection_type=collection_type,
			collection_name=collection_name
		)

		# save collections
		self.main_widget.seg.save_collections()

		# update trajectory
		if self.main_widget.layer_exists(f'trajectories - {collection_name}'):
			self.display_trajectories(collection_name)
		
	
			
	def register_s_shape_select_callback(self, layer_name):

		'''
		press s to shape select

		'''

		@self.main_widget.get_layer(layer_name).bind_key('S', overwrite=True)
		def s_pressed(viewer):

			'''
			s pressed

			'''

			# clicked


			yield

			# released


			# dont allow press again
			if self.main_widget.layer_exists(f'{layer_name} - shapes'):
				return

			# create shapes layer and display
			shapes_layer = napari.layers.Shapes(
				name=f'{layer_name} - shapes',
				opacity=.5
			)

			self.main_widget.add_layer_to_viewer(
				shapes_layer, 
				position='above', 
				relative_position_layer_name=layer_name
			)

			# add enter callback
			self.register_shapes_key_pressed_callbacks(layer_name=f'{layer_name} - shapes')


	def register_shapes_key_pressed_callbacks(self, layer_name):

		'''
		register shapes key pressed callback

		'''

		@self.main_widget.get_layer(layer_name).bind_key('A', overwrite=True)
		def region_add_callback(viewer):

			''' 
			add structures under region

			'''
		
			self.add_remove_structures_under_region_from_shapes_layer(layer_name, mode='add')

		@self.main_widget.get_layer(layer_name).bind_key('D', overwrite=True)
		def region_remove_callback(viewer):

			''' 
			remove structures under region

			'''
		
			self.add_remove_structures_under_region_from_shapes_layer(layer_name, mode='remove')

		@self.main_widget.get_layer(layer_name).bind_key('Shift-A', overwrite=True)
		def region_add_all_timepoints_callback(viewer):

			''' 
			add structures under region in all timepoints

			'''
		
			self.add_remove_structures_under_region_from_shapes_layer(layer_name, mode='add - all timepoints')

		@self.main_widget.get_layer(layer_name).bind_key('Shift-D', overwrite=True)
		def region_remove_all_timepoints_callback(viewer):

			''' 
			remove structures under region in all timepoints

			'''
		
			self.add_remove_structures_under_region_from_shapes_layer(layer_name, mode='remove - all timepoints')


	def add_remove_structures_under_region_from_shapes_layer(self, layer_name, mode):

		'''
		add or remove structure under region from shapes layer
		
		'''

		# get collection name
		collection_type = layer_name.split(' collection - ')[0]
		collection_name = layer_name.split(' - ')[-2]
		collection_layer_name = ' - '.join(layer_name.split(' - ')[:-1])

		# get shapes layer
		shapes_layer = self.main_widget.get_layer(layer_name)

		# if no shapes are created then dont do anything
		if len(shapes_layer.data) == 0:
			self.main_widget.remove_layer(layer_name)
			self.main_widget.set_active_layer(collection_layer_name)
			return

		# get masks and reduce to one mask
		masks = shapes_layer.to_masks((self.main_widget.seg.timepoint_height(), self.main_widget.seg.timepoint_width()))
		mask = np.bitwise_or.reduce(masks)

		# if all timepoint then repeat for all timepoints
		# otherwise just use the current timepoint
		if 'all timepoints' in mode:
			timepoint_ids = self.main_widget.seg.timepoint_ids()
		else:
			timepoint_ids = [self.main_widget.current_timepoint_id()]

		# iterate through all timepoint ids
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.main_widget.seg.get_timepoint(timepoint_id)

			# skip timepoints without node-edge
			if collection_type in ['node', 'edge'] and not timepoint.node_edge_exists():
				continue
		
			# get structure ids under mask
			if collection_type == 'cell':
				local_structure_ids = np.unique(timepoint.labeled_image[mask])
			elif collection_type == 'edge':
				# if one node is in mask then include edge
				local_structure_ids = []
				for edge_id, edge in timepoint.edges.items():
					if mask[int(edge.node_a.y), int(edge.node_a.x)] or mask[int(edge.node_b.y), int(edge.node_b.x)]:
						local_structure_ids.append(edge_id)
			elif collection_type == 'node':
				local_structure_ids = []
				for node_id, node in timepoint.nodes.items():
					if mask[int(node.y), int(node.x)]:
						local_structure_ids.append(node_id)
			
			# iterate through all structure ids and update collection
			for local_structure_id in local_structure_ids:

				# ignore zero structure id
				if local_structure_id == 0:
					continue

				self.update_collection(
					structure_type=collection_type,
					collection_name=collection_name,
					timepoint_id=timepoint.id,
					local_structure_id=local_structure_id,
					mode='add' if 'add' in mode else 'remove'
				)

		# view collection
		self.view_collection(
			collection_type=collection_type,
			collection_name=collection_name,
			source='add/remove structures in region'
		)


		# save collections
		self.save_collections()

		# update trajectory 
		if self.main_widget.layer_exists(f'trajectories - {collection_name}'):
			self.display_trajectories(collection_name)

		# remove layer
		self.main_widget.remove_layer(layer_name)
		self.main_widget.set_active_layer(collection_layer_name)


		
	def register_drag_add_remove_keypress_callback(self, layer_name):

		'''
		register drag add remove keypress

		'''

		@self.main_widget.get_layer(layer_name).bind_key('A', overwrite=True)
		def hold_a(viewer):
			
			# attribute keep track of holding a
			self.holding_key_a = True

			yield  # wait until key is released
			
			# remove callback
			self.holding_key_a = False

		@self.main_widget.get_layer(layer_name).bind_key('D', overwrite=True)
		def hold_d(viewer):
		
			# attribute keep track of holding d
			self.holding_key_d = True

			yield  # wait until key is released
			
			# remove callback
			self.holding_key_d = False


	def register_drag_add_remove_callback(self, layer_name):

		'''
		register drag add remove callback

		'''

		@self.main_widget.get_layer(layer_name).mouse_drag_callbacks.append
		def mouse_click(layer, event):

			'''
			mouse click function if A or D is pressed to add or remove cells quickly

			'''

			# extract collection type and name
			collection_type = layer_name.split(' collection - ')[0]
			collection_name = layer_name.split(' - ')[-1]

			# if not holding keys then return
			if not self.holding_key_a and not self.holding_key_d:
				return

			# to prevent panning
			event.handled = True

			yield
	
			# set mode
			mode = 'add' if self.holding_key_a else 'remove'
		
			prev_local_id = None		
			while event.type == 'mouse_move':

				# update flag
				update = True
	
				# parse cursor position
				_, timepoint_idx, cursor_y, cursor_x = event.position
				timepoint_id, cursor_x, cursor_y = int(timepoint_idx) + 1, int(np.round(cursor_x)), int(np.round(cursor_y))
					
				# check if cursor over structure
				local_structure_id = self.main_widget.cursor_over_structure(
					structure_type=collection_type,
					timepoint_id=timepoint_id,
					cursor_x=cursor_x,
					cursor_y=cursor_y,
					edge_width=self.cursor_edge_width,
					node_radius=self.cursor_node_radius
				)


				# ignore zero
				if local_structure_id == 0:
					update = False

				if local_structure_id is None:
					update = False

				# update collection
				if update:
					# update collection
					self.update_collection(
						structure_type=collection_type,
						collection_name=collection_name,
						timepoint_id=timepoint_id,
						local_structure_id=local_structure_id,
						mode=mode,
					)

					# update layer
					self.update_collection_layer(
						collection_type=collection_type,
						collection_name=collection_name,
					)
					
				
				yield


			# save collections
			self.save_collections()

