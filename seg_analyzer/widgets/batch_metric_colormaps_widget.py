from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, \
							QComboBox, QLineEdit, QCheckBox, QMessageBox, \
							QTableWidget, QDialog, QTableWidgetItem, QStyle, QInputDialog, \
							QDoubleSpinBox, QSpinBox, QHeaderView, QFileDialog
from qtpy.QtCore import Qt
from qtpy.QtGui import QGuiApplication
from qtpy.QtGui import QIcon, QFont
from qtpy.QtCore import Qt, QSize

import napari
import numpy as np
import pickle
import matplotlib as mpl
import copy
import shutil

from os.path import join, exists, abspath, dirname, isfile
from os import mkdir, listdir, rmdir

from seg_analyzer.core.colormaps import custom_discrete_colormaps
from custom_widget import CustomWidget
from separator_widget import SeparatorWidget
from dataset_selector_widget import DatasetSelectorWidget
from collection_selector_widget import CollectionSelectorWidget
from seg_analyzer.core.metrics import metrics, metric_configs, metric_plot_types, metric_type_descriptions, metric_type_configs
from configurations_dialog import ConfigurationsDialog


class BatchMetricColormapsWidget(CustomWidget):

	'''
	batch processing widget

	'''

	def __init__(
		self, 
		main_widget,
		title='Batch Metric Colormaps',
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

		# create a list that holds the metric configs
		# for each row in the metrics table
		self.metrics_table_metric_configs = []

		# setup ui
		self.ui()


	def get_description(self):

		'''
		description of widget
		'''

		description = 'Creates metric colormap visualizations in batch.'

		return description


	def ui(self):

		'''
		setup ui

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
		self.structure_select_cbox.addItems(['cell', 'edge', 'node'])
		self.structure_select_cbox.currentIndexChanged.connect(self.structure_select_cbox_index_changed)
		self.collections_selector = CollectionSelectorWidget(main_widget=self.main_widget)
		self.structure_select_cbox.setFixedWidth(95)
		h_layout.addWidget(self.structure_select_label)
		h_layout.addWidget(self.structure_select_cbox)
		h_layout.addWidget(self.collections_selector)
		self.layout().addLayout(h_layout)

		self.layout().addWidget(SeparatorWidget())

		# metric selection
		h_layout = QHBoxLayout()
		self.metric_type_label = QLabel('Metric Type:')
		self.metric_type_label.setFixedWidth(85)
		self.metric_type_selector = QComboBox()
		self.metric_type_selector.addItems(['per timepoint', 'per lifetime'])
		self.metric_type_selector.setCurrentText('per timepoint')
		self.metric_type_selector.currentIndexChanged.connect(self.metric_type_selector_current_index_changed)
		self.metric_type_selector.setFixedWidth(200)
		self.metric_label = QLabel('Metric:')
		self.metric_label.setFixedWidth(60)
		self.metric_selector = QComboBox()
		metric_names = sorted(metrics['per timepoint']['cell'].keys())
		self.metric_selector.addItems(metric_names)
		self.add_metric_btn = QPushButton('Add Metric')
		self.add_metric_btn.setFixedWidth(100)
		self.add_metric_btn.clicked.connect(self.add_metric_btn_clicked)
		self.add_metric_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #2f455c;
			}
			QPushButton:hover {
				background-color: #3c5873;
			}
			"""
		)
		h_layout.addWidget(self.metric_type_label)
		h_layout.addWidget(self.metric_type_selector)
		h_layout.addWidget(self.metric_label)
		h_layout.addWidget(self.metric_selector)
		h_layout.addWidget(self.add_metric_btn)
		self.layout().addLayout(h_layout)



		# metrics table
		self.metrics_table = QTableWidget()
		self.metrics_table_headers = ['Metric', 'Metric Type', 'Colormap','Colormap Limit Type', 'Colormap Limit Min', 'Colormap Limit Max', 'Colormap Opacity', 'Raw Opacity', 'Metric Configs', 'Delete']
		self.metrics_table.setColumnCount(len(self.metrics_table_headers))
		self.metrics_table.setHorizontalHeaderLabels(self.metrics_table_headers)
		self.metrics_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
		font = QFont()
		font.setBold(True)
		self.metrics_table.horizontalHeader().setFont(font)
		self.metrics_table.verticalHeader().setFont(font)
		self.metrics_table.setStyleSheet("""
			QHeaderView::section {
			color: gray;
			}
		""")
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Metric'), 150)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Colormap'), 150)
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Colormap Limit Type'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Colormap Limit Type'), 130)   
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Colormap Opacity'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Colormap Opacity'), 130)
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Raw Opacity'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Raw Opacity'), 100)
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Metric Type'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Metric Type'), 130) 
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Colormap Limit Min'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Colormap Limit Min'), 130) 
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Colormap Limit Max'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Colormap Limit Max'), 130) 
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Metric Configs'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Metric Configs'), 120) 
		self.metrics_table.horizontalHeader().setSectionResizeMode(self.metrics_table_col_idx('Delete'), QHeaderView.Fixed)
		self.metrics_table.setColumnWidth(self.metrics_table_col_idx('Delete'), 50) 
		self.metrics_table.setMinimumWidth(1000)

		self.layout().addWidget(self.metrics_table)



		# export visualization button
		self.export_batch_visualizations_btn = QPushButton('Export Metric Colormap Visualizations')
		self.export_batch_visualizations_btn.clicked.connect(self.export_batch_visualizations_btn_clicked)
		self.export_batch_visualizations_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.layout().addWidget(self.export_batch_visualizations_btn)


		# add stretch
		self.layout().addStretch(1)


	def metrics_table_col_idx(self, col_label):

		'''
		get index of column in table

		'''

		return self.metrics_table_headers.index(col_label)


	def metric_type_selector_current_index_changed(self):

		'''
		metric type cbox current index changed

		'''

		# get metric type
		metric_type = self.metric_type_selector.currentText()

		# ignore if on metric type
		if metric_type == '':
			return

		structure_type = self.structure_select_cbox.currentText()

		# update metric cbox
		self.metric_selector.clear()
		metric_names = sorted(metrics[metric_type][structure_type].keys())
		self.metric_selector.addItems(metric_names)


	def add_metric_btn_clicked(self):

		'''
		add metric button clicked

		'''

		# copy default metric configs
		self.metrics_table_metric_configs.append(copy.deepcopy(metric_configs))


		# insert a new row
		row_position = self.metrics_table.rowCount()
		self.metrics_table.insertRow(row_position)

		# metric name
		metric_label = QLabel(self.metric_selector.currentText())
		metric_label.setAlignment(Qt.AlignCenter)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Metric'), metric_label)

		# metric type
		metric_type_label = QLabel(self.metric_type_selector.currentText())
		metric_type_label.setAlignment(Qt.AlignCenter)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Metric Type'), metric_type_label)


		# Colormap (dropdown)
		colormap_combo = QComboBox()
		valid_colormaps = sorted(custom_discrete_colormaps.keys()) + sorted(mpl.colormaps())
		colormap_combo.addItems(valid_colormaps)
		colormap_combo.setCurrentText('Blues')
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Colormap'), colormap_combo)


		# colormap limit type
		colormap_limit_type_cbox = QComboBox()
		colormap_limit_type_cbox.addItems(['percentile', 'value'])
		colormap_limit_type_cbox.currentTextChanged.connect(self.colormap_limit_type_cbox_current_text_changed)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Colormap Limit Type'), colormap_limit_type_cbox)

		# Contrast Range Min and Max
		contrast_range_min_spinbox = QDoubleSpinBox()
		contrast_range_max_spinbox = QDoubleSpinBox()
		contrast_range_min_spinbox.setMinimum(0) 
		contrast_range_max_spinbox.setMinimum(0)   
		contrast_range_min_spinbox.setMaximum(100)  
		contrast_range_max_spinbox.setMaximum(100)  
		contrast_range_min_spinbox.setDecimals(3)  
		contrast_range_max_spinbox.setDecimals(3)  
		contrast_range_min_spinbox.lineEdit().setAlignment(Qt.AlignCenter)
		contrast_range_max_spinbox.lineEdit().setAlignment(Qt.AlignCenter)
		contrast_range_min_spinbox.setValue(0)
		contrast_range_max_spinbox.setValue(100)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Colormap Limit Min'), contrast_range_min_spinbox)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Colormap Limit Max'), contrast_range_max_spinbox)


		# colormap opacity
		colormap_opacity_spinbox = QDoubleSpinBox()
		colormap_opacity_spinbox.setMinimum(0)
		colormap_opacity_spinbox.setMaximum(1)
		colormap_opacity_spinbox.setDecimals(2)
		colormap_opacity_spinbox.setSingleStep(.1)
		colormap_opacity_spinbox.setValue(.3)

		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Colormap Opacity'), colormap_opacity_spinbox)

		# raw opacity
		raw_opacity_spinbox = QDoubleSpinBox()
		raw_opacity_spinbox.setMinimum(0)
		raw_opacity_spinbox.setMaximum(1)
		raw_opacity_spinbox.setDecimals(2)
		raw_opacity_spinbox.setSingleStep(.1)
		raw_opacity_spinbox.setValue(1)

		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Raw Opacity'), raw_opacity_spinbox)

 
		# metric configs button
		metric_configs_btn = QPushButton('Metric Configs')
		metric_configs_btn.clicked.connect(self.metric_configs_btn_clicked)
		metric_configs_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #444444;
			}
			QPushButton:hover {
				background-color: #666666;
			}
			"""
		)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Metric Configs'), metric_configs_btn)

		# Delete button
		delete_btn = QPushButton()
		icon = self.style().standardIcon(QStyle.SP_DialogCancelButton)
		delete_btn.setIcon(icon)
		delete_btn.clicked.connect(self.delete_metrics_table_row)
		self.metrics_table.setCellWidget(row_position, self.metrics_table_col_idx('Delete'), delete_btn)


	def metric_configs_btn_clicked(self):

		'''
		metric configs button clicked

		'''

		# Get the button that was clicked
		button = self.sender()
		if button is None:
			return

		# find which row contains this button
		for row in range(self.metrics_table.rowCount()):
			if self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Metric Configs')) == button:
				break

		structure = self.structure_select_cbox.currentText()
		metric = self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Metric')).text()
		metric_type = self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Metric Type')).text()


		# get all valid config keys
		config_keys = sorted(metrics[metric_type][structure][metric]['configs'] + metric_type_configs[metric_type])

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Metric Configurations - {metric}',
			configs=self.metrics_table_metric_configs[row],
			config_keys_to_display=config_keys,
			dataset_names=self.dataset_selector.datasets_selected(), 
			parent=self
		)

		# display dialog
		configurations_dialog.display()



	def colormap_limit_type_cbox_current_text_changed(self):

		'''
		colormap type text changed
	
		'''

		# get the button that was clicked
		button = self.sender()
		if button is None:
			return

		# Find which row contains this button
		for row in range(self.metrics_table.rowCount()):
			if self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Colormap Limit Type')) == button:
				break

		# get widgets
		colormap_type_cbox = self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Colormap Limit Type'))
		contrast_range_min_spinbox = self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Colormap Limit Min'))
		contrast_range_max_spinbox = self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Colormap Limit Max'))


		# change limits of min and max spinboxes
		colormap_type = colormap_type_cbox.currentText()

		if colormap_type == 'percentile':
			contrast_range_min_spinbox.setMinimum(0) 
			contrast_range_max_spinbox.setMinimum(0)   
			contrast_range_min_spinbox.setMaximum(100)  
			contrast_range_max_spinbox.setMaximum(100)  
			contrast_range_min_spinbox.setDecimals(3)  
			contrast_range_min_spinbox.setDecimals(3)  
		else:
			contrast_range_min_spinbox.setMinimum(-1e12) 
			contrast_range_max_spinbox.setMinimum(-1e12)   
			contrast_range_min_spinbox.setMaximum(1e12)  
			contrast_range_max_spinbox.setMaximum(1e12)  
			contrast_range_min_spinbox.setDecimals(3)  
			contrast_range_max_spinbox.setDecimals(3)  


	def delete_metrics_table_row(self):

		'''
		delete row in metrics table

		'''


		# Get the button that was clicked
		button = self.sender()
		if button is None:
			return

		# Find which row contains this button
		for row in range(self.metrics_table.rowCount()):
			if self.metrics_table.cellWidget(row, self.metrics_table_col_idx('Delete')) == button:
				self.metrics_table.removeRow(row)
				break

		# remove metric configs
		del self.metrics_table_metric_configs[row]


	def set_initial_state(self):

		'''
		sets initial state

		'''

		
		# reset dataset selector
		self.dataset_selector.reset()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.structure_select_cbox.currentText()
		)




	def set_data_loaded_state(self):

		'''
		sets state when data loaded

		'''

		# get previously selected collections
		prev_selected_collections = self.collections_selector.collections_selected()

		# update datasets displayed
		self.dataset_selector.set_data_loaded_state()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.structure_select_cbox.currentText(),
			prev_selected_collections=prev_selected_collections
		)



	def _collections_updated(self):

		'''
		collections updated
	
		'''

		# update collections selector 
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.structure_select_cbox.currentText()
		)


	def export_batch_visualizations_btn_clicked(self):

		'''
		export batch visualizations button clicked
	
		'''

		# get structure type
		structure = self.structure_select_cbox.currentText()

		# get datasets and collections
		datasets_selected = self.dataset_selector.datasets_selected()
		collections_selected = self.collections_selector.collections_selected()

		# make sure at least one dataset and one collection is selected
		if len(datasets_selected) == 0:
			msg_text = 'Must select at least one dataset!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return

		if len(collections_selected) == 0:
			msg_text = 'Must select at least one collection!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return

		# make sure the metrics table rows can be visualized
		error = self.validate_metrics_table(structure)
		if error is not None:
			msg = QMessageBox()
			msg.setText(error)
			msg.exec()
			return

		# ask user for output directory
		out_dir = QFileDialog.getExistingDirectory(
			self,
			'Select Output Directory'
		)

		# user cancelled
		if not out_dir:
			return

		# ask user for folder name
		folder_name, ok = QInputDialog.getText(
			self,
			"Folder Name",
			"Enter name for output folder:"
		)

		# make sure ok is pressed and
		# valid folder name is provided
		if not ok or not folder_name.strip():
			return

		# full path
		out_dir = join(out_dir, folder_name)

		# make sure doesnt already exist
		if exists(out_dir):
			msg_text = f'{out_dir} already exists!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return

		# make the directory
		mkdir(out_dir)

		print(f'Datasets: {datasets_selected}')
		print(f'Collections: {collections_selected}')

		# export batch visualization
		errors = self.export_batch_visualizations(
			out_dir=out_dir,
			structure=structure,
			datasets=datasets_selected,
			collections=collections_selected
		)

		# completion message
		msg_text = 'Completed exporting batch metric visualizations!'
		if len(errors) > 0:
			msg_text += '\n\n'
			msg_text += '\n'.join(errors)
		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()
		

	def validate_metrics_table(self, structure):

		'''
		check that every row in the metrics table can be visualized
		returns an error message or None if all rows are valid

		'''

		for row_idx in range(self.metrics_table.rowCount()):

			# extract metric info from table
			metric = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Metric')).text()
			metric_type = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Metric Type')).text()
			colormap = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap')).currentText()
			colormap_range_min = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Limit Min')).value()
			colormap_range_max = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Limit Max')).value()

			# min must be less than or equal to max
			if colormap_range_min > colormap_range_max:
				return f'Metric {row_idx + 1} ({metric}): Colormap limit minimum must be less than or equal to colormap limit maximum!'

			# dont allow continuous metric to be used with a custom discrete colormap
			discrete_metric = metrics[metric_type][structure][metric].get('discrete', False)
			if colormap in custom_discrete_colormaps and not discrete_metric:
				return f'Metric {row_idx + 1} ({metric}): Cannot visualize a continuous metric with a custom discrete colormap ({colormap})! Choose a different colormap!'

		return None


	def get_path_names(self, names):

		'''
		get names that can be used as folder/file names
		slashes would be read as subfolders so replace them,
		and add a number if that name is already used

		'''

		# names without slashes stay the same
		path_names = {name:name for name in names if '/' not in name and '\\' not in name}

		for name in names:
			if name in path_names:
				continue

			base_name = name.replace('/', '_').replace('\\', '_')
			path_name = base_name
			count = 2
			while path_name in path_names.values():
				path_name = f'{base_name}_{count}'
				count += 1
			path_names[name] = path_name

		return path_names


	def export_batch_visualizations(
		self,
		out_dir,
		structure,
		datasets,
		collections
	):

		'''
		export batch visualizations

		'''

		print('Export Batch Metric Colormaps')
		print(f'Output Directory: {out_dir}')

		# compile errors
		errors = []

		# compile metric info
		metric_info = []

		# folder/file names for collections and datasets
		collection_path_names = self.get_path_names(collections)
		dataset_path_names = self.get_path_names(datasets)

		# iterate through datasets
		for dataset_idx, dataset in enumerate(datasets):

			print(f'    Dataset: {dataset}')

			# switch to dataset in viewer
			self.main_widget.get_widget('Data Loader').current_dataset_combobox.setCurrentText(dataset)

			# make sure dataset is processed
			if self.main_widget.datasets[dataset]['seg'] is None:
				errors.append(f'Error: seg object does not exist for dataset {dataset}, likely due to the segmentation not having been computed')
				continue

			# get seg object
			dataset_seg = self.main_widget.datasets[dataset]['seg']

			# turn off visibility of all layers
			for layer in self.main_widget.viewer.layers:
				layer.visible = False

			# turn on raw visibility
			# opacity is set per metric row below
			self.main_widget.get_layer('raw').visible = True

			# iterate through collections
			for collection_idx, collection in enumerate(collections):

				print(f'    Collection: {collection}')

				# save collection information
				collection_copy = copy.deepcopy(dataset_seg.collections[structure][collection])

				# save cached metric values
				collection_metrics_copy = {metric_type:dict(metric_dicts) for metric_type, metric_dicts in dataset_seg.collection_metrics[structure][collection].items()}

				# always reset the collection, even if the export fails partway
				try:

					# iterate through metrics in the table
					for row_idx in range(self.metrics_table.rowCount()):

						# extract metric info from table
						metric = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Metric')).text()
						metric_type = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Metric Type')).text()
						colormap = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap')).currentText()
						colormap_range_type = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Limit Type')).currentText()
						colormap_range_min = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Limit Min')).value()
						colormap_range_max = self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Limit Max')).value()
						colormap_opacity =  self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Colormap Opacity')).value()
						raw_opacity =  self.metrics_table.cellWidget(row_idx, self.metrics_table_col_idx('Raw Opacity')).value()
					
						# extract metric configs from row in 
						metric_configs_row = self.metrics_table_metric_configs[row_idx]

						# set the collection information
						dataset_seg.collections[structure][collection]['colormap type'] = 'metric'
						dataset_seg.collections[structure][collection]['colormap'] = colormap
						dataset_seg.collections[structure][collection]['colormap metric type'] = metric_type
						dataset_seg.collections[structure][collection]['colormap metric'] = metric
						dataset_seg.collections[structure][collection]['colormap range min'] = colormap_range_min
						dataset_seg.collections[structure][collection]['colormap range max'] = colormap_range_max
						dataset_seg.collections[structure][collection]['colormap range type'] = colormap_range_type
						dataset_seg.collections[structure][collection]['metric configs'] = metric_configs_row

						# view the collection
						# always recompute the metric since metric values are cached per metric name,
						# so rows with the same metric but different configs would reuse the first row's values
						self.main_widget.get_widget('Collections').view_collection(
							collection_type=structure,
							collection_name=collection,
							force_recompute_metric=True
						)

						# set the opacity of the collection and raw layers
						self.main_widget.get_layer(f'{structure} collection - {collection}').opacity = colormap_opacity
						self.main_widget.get_layer('raw').opacity = raw_opacity


						# create the output directory for the metric
						metric_directory = join(out_dir, f'metric_{row_idx + 1}_{metric}')
						if not exists(metric_directory):
							mkdir(metric_directory)

						# create the output directory for the collection
						collection_directory = join(metric_directory, collection_path_names[collection])
						if not exists(collection_directory):
							mkdir(collection_directory)

						# export the visualization
						self.main_widget.get_widget('Export Visualizations').export_visualization_from_viewer(
							output_path=join(collection_directory, f'{dataset_path_names[dataset]}.tif'), 
							save_yaml=False,
							save_colormaps=False
						)

						# save colormaps and metric logs
						if dataset_idx == 0 and collection_idx == 0:
							self.main_widget.get_widget('Export Visualizations').save_colormaps(
								export_dir=metric_directory,
								out_filename='metric'
							)

							# get all files in the source directory
							src_dir = join(metric_directory, 'metric colormaps')
							dst_file = join(metric_directory, 'colormap.png')
							files = [f for f in listdir(src_dir) if isfile(join(src_dir, f)) and f.endswith('.png')]

							if len(files) == 1:
								src_file = join(src_dir, files[0])
								shutil.move(src_file, dst_file)

							# delete the original directory
							rmdir(src_dir)

							# save logs
							metric_info.append(f'Metric {row_idx+1}')
							metric_info.append(f'Metric: {metric}')
							metric_info.append(f'Metric Type: {metric_type}')
							metric_info.append('Metric Configs:')
							for metric_config_name in sorted(metrics[metric_type][structure][metric]['configs'] + metric_type_configs[metric_type]):
								metric_info.append(f'   {metric_config_name}: {metric_configs_row[metric_config_name]["value"]}')
							metric_info.append(f'Colormap: {colormap}')
							metric_info.append(f'Colormap Limit Type: {colormap_range_type}')
							metric_info.append(f'Colormap Limit Min: {colormap_range_min}')
							metric_info.append(f'Colormap Limit Max: {colormap_range_max}')
							metric_info.append(f'Colormap Opacity: {colormap_opacity}')
							metric_info.append(f'Raw Opacity: {raw_opacity}')
							metric_info.append('')

						# remove the collection layer
						self.main_widget.remove_layer(f'{structure} collection - {collection}')

				finally:

					# reset the collection information
					dataset_seg.collections[structure][collection] = collection_copy

					# reset the cached metric values so values from batch configs are not reused
					dataset_seg.collection_metrics[structure][collection] = collection_metrics_copy

		# export metric info
		with open(join(out_dir, 'metric_colormap_info.txt'), 'w') as f:
			for item in metric_info:
				f.write(f"{item}\n")


		# reset display for current dataset
		self.main_widget.display_dataset(self.main_widget.current_dataset_name)

		# disable all collection row in the collections table
		# these are turned on when viewing the collection
		self.main_widget.get_widget('Collections').disable_all_collection_rows()

		return errors




	def structure_select_cbox_index_changed(self):

		'''
		structure selector cbox changed

		'''


		# get current structure selected
		current_structure = self.structure_select_cbox.currentText()

		# update metric
		self.metric_selector.clear()
		metric_names = sorted(metrics[self.metric_type_selector.currentText()][current_structure].keys())
		self.metric_selector.addItems(metric_names)

		# get selected collections and reselect them
		collections_selected = self.collections_selector.collections_selected()

		# update collections
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=current_structure
		)

		# reselect collections
		self.collections_selector.select_collections(collections_selected)


		# clear metric configs
		self.metrics_table_metric_configs = []

		# reset
		self.metrics_table.setRowCount(0)

	

	def dataset_selector_data_changed(self):

		'''
		dataset selector data changed

		'''


		# update collections selector 
		self.collections_selector.update(
			dataset_names=self.dataset_selector.datasets_selected(), 
			structure=self.structure_select_cbox.currentText(),
			prev_selected_collections=self.collections_selector.collections_selected()
		)

		

	
