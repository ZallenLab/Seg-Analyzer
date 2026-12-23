from qtpy.QtWidgets import QDialog, QVBoxLayout, QGridLayout, QLabel, QSpinBox, QComboBox, QDoubleSpinBox,\
							QPushButton, QMessageBox, QHBoxLayout, QWidget, QLineEdit, QCheckBox, QTableWidget,\
							QTableWidgetItem

from qtpy.QtCore import Qt

import numpy as np
import copy

from configurations_dialog import ConfigurationsDialog
from seg_analyzer.core.metrics import metric_type_descriptions, metrics, metric_configs, metric_type_configs
from seg_analyzer.core.colormaps import custom_discrete_colormaps
from separator_widget import SeparatorWidget
from qtpy.QtGui import QFont



class CollectionsColormapMetricDialog(QDialog):

	'''
	configuration dialog box
	
	'''

	def __init__(self, main_widget, structure, collection, parent=None, blocking=False):

		# parent constructor
		super().__init__(parent)

		# store attributes
		self.main_widget = main_widget
		self.structure = structure
		self.collection = collection
		self.blocking = blocking

		# allowed metric types
		self.valid_metric_types = [
			'per timepoint',
			'per lifetime'
		]


		# setup ui
		self.setup_ui()


		# set recompute metric flag to false
		self.recompute_metric = False


	def display(self):

		'''
		display
	
		'''

		if self.blocking:
			# show the dialog
			result_flag = self.exec()

			# if update isn't clicked then 
			if result_flag != QDialog.Accepted:
				return False, None, False

			# store the configurations
			self.main_widget.seg.collections[self.structure][self.collection]['colormap type'] = 'metric'
			self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type'] = self.metric_type_combobox.currentText()
			self.main_widget.seg.collections[self.structure][self.collection]['colormap metric'] = self.metric_combobox.currentText()
		
			return True, None, self.recompute_metric

		else:


			# if not blocking then just show the dialog
			self.show()

			return True, None, self.recompute_metric

		
	

	def setup_ui(self):

		'''
		setup ui

		'''

		# window title
		self.setWindowTitle(f'Metric Colormap - {self.structure} - {self.collection}')

		# define layout
		self.setLayout(QVBoxLayout())

		
		# get collection info
		metric = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric']
		metric_type = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type']
		collection_metric_configs = self.main_widget.seg.collections[self.structure][self.collection]['metric configs']
		colormap_range_min = self.main_widget.seg.collections[self.structure][self.collection]['colormap range min']
		colormap_range_max = self.main_widget.seg.collections[self.structure][self.collection]['colormap range max']


		# only show current visualization if not blocking
		if not self.blocking:
			# display current configurations
			label = QLabel(f'Current Metric Colormap')
			font = QFont()
			font.setBold(True)
			font.setUnderline(True)
			label.setFont(font)
			label.setAlignment(Qt.AlignCenter)
			self.layout().addWidget(label)
			self.current_viz_metric_type_label = QLabel()
			self.layout().addWidget(self.current_viz_metric_type_label)
			self.current_viz_metric_label = QLabel()
			self.layout().addWidget(self.current_viz_metric_label)
			self.current_viz_metric_configs_label = QLabel()
			self.layout().addWidget(self.current_viz_metric_configs_label)
			self.current_viz_colormap_limits_label = QLabel()
			self.layout().addWidget(self.current_viz_colormap_limits_label)
			self.view_collection_statistics_btn = QPushButton('View Collection Metric Statistics')
			self.view_collection_statistics_btn.clicked.connect(self.view_collection_statistics_btn_clicked)
			self.layout().addWidget(self.view_collection_statistics_btn)



			# separator widget
			self.layout().addWidget(SeparatorWidget())

			# update cur viz gui
			self.update_current_metric_visualization_gui()


			# modify colormap limits
			modify_colormap_limits_label = QLabel(f'Colormap Limits Selector')
			font = QFont()
			font.setBold(True)
			font.setUnderline(True)
			modify_colormap_limits_label.setFont(font)
			modify_colormap_limits_label.setAlignment(Qt.AlignCenter)
			self.layout().addWidget(modify_colormap_limits_label)

			h_layout = QHBoxLayout()
			self.colormap_range_min_spinbox = QDoubleSpinBox()
			self.colormap_range_min_spinbox.setRange(-1e308, 1e308)
			self.colormap_range_min_spinbox.setDecimals(5)
			self.colormap_range_max_spinbox = QDoubleSpinBox()
			self.colormap_range_max_spinbox.setRange(-1e308, 1e308)
			self.colormap_range_max_spinbox.setDecimals(5)
			self.colormap_range_type_help_btn = QPushButton('?')
			self.colormap_range_type_help_btn.setFixedWidth(20)
			if colormap_range_min != '':
				self.colormap_range_min_spinbox.setValue(float(colormap_range_min))
			if colormap_range_max != '':
				self.colormap_range_max_spinbox.setValue(float(colormap_range_max))
			self.reset_colormap_limits_btn = QPushButton('reset')
			self.reset_colormap_limits_btn.setFixedWidth(50)
			self.reset_colormap_limits_btn.clicked.connect(self.reset_colormap_limits_btn_clicked)
			self.reset_colormap_limits_btn.setStyleSheet("""
				QPushButton {
				    background-color: #573b3b;
				}
				QPushButton:hover {
				    background-color: #6e4d4d;
				}
			""") 
			self.reset_colormap_limits_help_btn = QPushButton('?')
			self.reset_colormap_limits_help_btn.setFixedWidth(20)
			self.reset_colormap_limits_help_btn.clicked.connect(self.reset_colormap_limits_help_btn_clicked)
			h_layout.addWidget(QLabel('Colormap Limits:'))
			h_layout.addWidget(self.colormap_range_min_spinbox)
			h_layout.addWidget(QLabel('to'))
			h_layout.addWidget(self.colormap_range_max_spinbox)
			h_layout.addWidget(self.colormap_range_type_help_btn)
			self.layout().addLayout(h_layout)

			h_layout = QHBoxLayout()
			self.update_colormap_limits_btn = QPushButton('Update Colormap Limits')
			self.update_colormap_limits_btn.clicked.connect(self.update_colormap_limits_btn_clicked)
			self.update_colormap_limits_btn.setStyleSheet(
				"""
				QPushButton {
					background-color: #2f455c;
				}
				QPushButton:hover {
					background-color: #3c5873;
				}
				"""
			)
			h_layout.addWidget(self.update_colormap_limits_btn)
			h_layout.addWidget(self.reset_colormap_limits_btn)
			h_layout.addWidget(self.reset_colormap_limits_help_btn)
			self.layout().addLayout(h_layout)

			# signal
			self.colormap_range_type_help_btn.clicked.connect(self.colormap_range_type_help_btn_clicked)

			# separator
			self.layout().addWidget(SeparatorWidget())

			modify_label = QLabel(f'Metric Selector')
			font = QFont()
			font.setBold(True)
			font.setUnderline(True)
			modify_label.setFont(font)
			modify_label.setAlignment(Qt.AlignCenter)
			self.layout().addWidget(modify_label)

		# metric type combobox
		h_layout = QHBoxLayout()
		self.metric_type_combobox = QComboBox()
		self.metric_type_combobox.addItems(self.valid_metric_types)
		self.metric_type_combobox.setFixedWidth(200)
		if metric_type is not None:
			self.metric_type_combobox.setCurrentText(metric_type)
		self.metric_type_help_btn = QPushButton('?')
		self.metric_type_help_btn.setFixedWidth(15)	
		self.metric_type_label = QLabel('Metric Type:')
		self.metric_type_label.setFixedWidth(85)
		h_layout.addWidget(self.metric_type_label)
		h_layout.addWidget(self.metric_type_combobox)
		h_layout.addWidget(self.metric_type_help_btn)
		h_layout.addWidget(QWidget())
		self.layout().addLayout(h_layout)


		# metric combobox
		h_layout = QHBoxLayout()
		self.metric_label = QLabel('Metric:')
		self.metric_label.setFixedWidth(50)
		self.metric_help_btn = QPushButton('?')
		self.metric_help_btn.setFixedWidth(15)
		self.metric_combobox = QComboBox()
		metric_type = self.metric_type_combobox.currentText()
		self.metric_combobox.addItems(sorted(metrics[metric_type][self.structure].keys()))
		self.display_metric_configs_btn = QPushButton('Metric Configurations')
		self.display_metric_configs_btn.setFixedWidth(150)
		self.display_metric_configs_btn.setStyleSheet(
			"""
			QPushButton {
				background-color: #444444;
			}
			QPushButton:hover {
				background-color: #666666;
			}
			"""
		)
		if metric is not None:
			self.metric_combobox.setCurrentText(metric)
		h_layout.addWidget(self.metric_label)
		h_layout.addWidget(self.metric_combobox)
		h_layout.addWidget(self.metric_help_btn)
		h_layout.addWidget(self.display_metric_configs_btn)
		self.layout().addLayout(h_layout)


	


		# update and cancel buttons
		# for blocking otherwise for non 
		# blocking just have an update button
		if self.blocking:
			btn_layout = QHBoxLayout()
			update_btn = QPushButton("Select Metric")
			cancel_btn = QPushButton("Cancel")
			btn_layout.addWidget(update_btn)
			btn_layout.addWidget(cancel_btn)
			self.layout().addLayout(btn_layout)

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
			update_btn.clicked.connect(self.accept)
			cancel_btn.clicked.connect(self.reject)

		else:
			self.update_btn = QPushButton('Update Metric')
			self.update_btn.clicked.connect(self.update_btn_clicked)
			self.layout().addWidget(self.update_btn)

			self.update_btn.setStyleSheet("""
			    QPushButton {
			        background-color: #3b5745;
			    }
			    QPushButton:hover {
			        background-color: #4d6e57;
			    }
				"""
			)
			

		# signals
		self.metric_type_combobox.currentTextChanged.connect(self.metric_type_combobox_current_text_changed)
		self.metric_type_help_btn.clicked.connect(self.metric_type_help_btn_clicked)
		self.metric_help_btn.clicked.connect(self.metric_help_btn_clicked)
		self.display_metric_configs_btn.clicked.connect(self.display_metric_configs_btn_clicked)
		self.metric_combobox.currentTextChanged.connect(self.metric_combobox_current_text_changed)


	def update_colormap_limits_btn_clicked(self):

		'''
		update colormap limits button clicked 

		'''
		self.update_colormap_limits()


	def update_colormap_limits(self):

		'''
		update the colormap limits from the values in the spinboxes

		'''

		# get colormap limits
		colormap_range_min = self.colormap_range_min_spinbox.value()
		colormap_range_max = self.colormap_range_max_spinbox.value()
		
		# min must be less than or equal to max
		if colormap_range_min > colormap_range_max:
			msg_text = 'Colormap range minimum must be less than or equal to colormap range maximum!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return


		# get metric type and metric
		metric_type = self.metric_type_combobox.currentText()
		metric = self.metric_combobox.currentText()

		# store the new configs
		self.main_widget.seg.collections[self.structure][self.collection]['colormap range min'] = colormap_range_min
		self.main_widget.seg.collections[self.structure][self.collection]['colormap range max'] = colormap_range_max
		
		# call the collections update
		self.main_widget.get_widget('Collections').update_collection_metric(
			collection_type=self.structure, 
			collection_name=self.collection,
			reset_colormap_limits=False,
			force_recompute_metric=False
		)

		# update the current viz
		self.update_current_metric_visualization_gui()

		# display success message
		msg = QMessageBox()
		msg.setText('Colormap limits updated!')
		msg.exec()


	def reset_colormap_limits_btn_clicked(self):

		'''
		reset colormap limits

		'''

		# get metric and metric type
		metric = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric']
		metric_type = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type']

		# get metric dict
		metric_dict = self.main_widget.seg.collection_metrics[self.structure][self.collection][metric_type][metric]
	

		# compute colormap range by compiling all metric values
		# if no metric values then set range to 0 and 0
		valid_metric_values = np.array([value for timepoint_metric_dict in metric_dict.values() for value in timepoint_metric_dict.values() if not np.isnan(value)])

		# if no metric values then set range min and max to 0
		# if min or max are none then compute min and max
		if len(valid_metric_values) == 0:
			min_value, max_value = 0, 0 
		else:
			min_value, max_value = np.min(valid_metric_values), np.max(valid_metric_values)
	

		# set the values
		self.colormap_range_min_spinbox.setValue(min_value)
		self.colormap_range_max_spinbox.setValue(max_value)

		# update the colormap limits
		self.update_colormap_limits()


	def reset_colormap_limits_help_btn_clicked(self):

		'''
		reset colormap limit help btn

		'''

		msg_text = 'Resets the colormap limits to the min and max values of the metric in the current visualization.'

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()

	def update_btn_clicked(self):

		'''
		update btn clicked

		'''

	
		# get metric type and metric
		metric_type = self.metric_type_combobox.currentText()
		metric = self.metric_combobox.currentText()

		# dont allow continuous metric to be used with a custom discrete colormap
		colormap = self.main_widget.seg.collections[self.structure][self.collection]['colormap'] 
		discrete_metric = ('discrete' in metrics[metric_type][self.structure][metric]) and metrics[metric_type][self.structure][metric]
		if colormap in custom_discrete_colormaps and not discrete_metric:
			msg_text = f'Cannot visualize a continuous metric ({metric}) with a custom discrete colormap ({colormap})! If you want to visualize this metric, choose a different colormap!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return


		# check if metric changes
		# because if so reset colormap limits
		prev_metric_type = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type']
		prev_metric = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric']


		# store the new configs
		self.main_widget.seg.collections[self.structure][self.collection]['colormap type'] = 'metric'
		self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type'] = metric_type
		self.main_widget.seg.collections[self.structure][self.collection]['colormap metric'] = metric
		
		# call the collections update
		self.main_widget.get_widget('Collections').update_collection_metric(
			collection_type=self.structure, 
			collection_name=self.collection,
			reset_colormap_limits=True, # always reset the colormap limits to max and min when the update button is clicked
			force_recompute_metric=True # always recompute the metric when the update button is clicked
		)

		# reset the colormap limit in the gui
		colormap_range_min = self.main_widget.seg.collections[self.structure][self.collection]['colormap range min']
		colormap_range_max = self.main_widget.seg.collections[self.structure][self.collection]['colormap range max']
		self.colormap_range_min_spinbox.setValue(float(colormap_range_min))
		self.colormap_range_max_spinbox.setValue(float(colormap_range_max))


		# update the current viz
		self.update_current_metric_visualization_gui()

		# display success message
		msg = QMessageBox()
		msg.setText('Metric updated!')
		msg.exec()



	def update_current_metric_visualization_gui(self):

		'''
		update current metric visualization gui

		''' 


		# get collection info
		metric = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric']
		metric_type = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type']
		collection_metric_configs = self.main_widget.seg.collections[self.structure][self.collection]['metric configs']
		colormap_range_min = self.main_widget.seg.collections[self.structure][self.collection]['colormap range min']
		colormap_range_max = self.main_widget.seg.collections[self.structure][self.collection]['colormap range max']

		self.current_viz_metric_type_label.setText(f'<b>Metric Type:</b> {metric_type}')
		self.current_viz_metric_label.setText(f'<b>Metric:</b> {metric}')
		
		metric_configs_text = ''
		count = 0
		for config_name in sorted(metrics[metric_type][self.structure][metric]['configs'] + metric_type_configs[metric_type]):
			if config_name in collection_metric_configs:
				if count != 0:
					metric_configs_text += f'<br>'
				metric_configs_text += f'&nbsp;&nbsp;&nbsp;&nbsp;<b>{config_name}:</b> {collection_metric_configs[config_name]["value"]}'
				count += 1
		self.current_viz_metric_configs_label.setText(metric_configs_text)

		self.current_viz_colormap_limits_label.setText(f'<b>Colormap Limits:</b> {colormap_range_min} to {colormap_range_max}')

			

	def view_collection_statistics_btn_clicked(self):

		'''
		view collection statistics button

		'''

		# create dialog
		dialog = QDialog(self)
		dialog.setWindowTitle(f'Collection Metric Statistics - {self.collection}')

		# set layout
		layout = QHBoxLayout()
		left_layout, right_layout = QVBoxLayout(), QVBoxLayout()
		spacer = QWidget()
		spacer.setFixedWidth(100)
		layout.addLayout(left_layout)
		layout.addWidget(spacer)
		layout.addLayout(right_layout)
		dialog.setLayout(layout)

		# get collection info
		metric = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric']
		metric_type = self.main_widget.seg.collections[self.structure][self.collection]['colormap metric type']

		# info about metric
		left_layout.addWidget(QLabel(f'<b>Metric Type:</b> {metric_type}'))
		left_layout.addWidget(QLabel(f'<b>Metric:</b> {metric}'))
		left_layout.addWidget(QLabel(''))

		# get metric values
		metric_dict = self.main_widget.seg.collection_metrics[self.structure][self.collection][metric_type][metric]

		# get all metric values
		all_metric_values = np.array([value for timepoint_metric_dict in metric_dict.values() for value in timepoint_metric_dict.values()])
		valid_metric_values = all_metric_values[~np.isnan(all_metric_values)]

		# show statistics
		left_layout.addWidget(QLabel(f'<b>count:</b> {len(all_metric_values)}'))
		left_layout.addWidget(QLabel(f'     <b>valid count:</b> {len(valid_metric_values)}'))
		left_layout.addWidget(QLabel(f'     <b>nan count:</b> {len(all_metric_values) - len(valid_metric_values)}'))
		left_layout.addWidget(QLabel(''))

	

		if len(valid_metric_values) > 0:
			left_layout.addWidget(QLabel(f'<b>minimum:</b> {np.min(valid_metric_values)}'))
			left_layout.addWidget(QLabel(f'<b>maximum:</b> {np.max(valid_metric_values)}'))
			left_layout.addWidget(QLabel(f'<b>mean:</b> {np.mean(valid_metric_values)}'))
			left_layout.addWidget(QLabel(f'<b>median:</b> {np.median(valid_metric_values)}'))
			left_layout.addWidget(QLabel(''))
			percentiles = np.arange(0, 101, 1)
			percentile_values = np.percentile(valid_metric_values, percentiles)

			# create table
			table = QTableWidget(101, 4)
			table.setHorizontalHeaderLabels(['percentile', 'value', 'update min', 'update max'])
			table.verticalHeader().setVisible(False)
			for row_idx, (p, v) in enumerate(zip(percentiles, percentile_values)):
				# 11, 12 and 13 end in th
				if p in [11, 12, 13]:
					item_percentile = QTableWidgetItem(f'{p}th')
				elif str(p)[-1] == '1':
					item_percentile = QTableWidgetItem(f'{p}st')
				elif str(p)[-1] == '2':
					item_percentile = QTableWidgetItem(f'{p}nd')
				elif str(p)[-1] == '3':
					item_percentile = QTableWidgetItem(f'{p}rd')
				else:
					item_percentile = QTableWidgetItem(f'{p}th')
				item_value = QTableWidgetItem(f'{v}')
				table.setItem(row_idx, 0, item_percentile)
				table.setItem(row_idx, 1, item_value)
				item_percentile.setFlags(item_percentile.flags() & ~Qt.ItemFlag.ItemIsEditable)
				item_value.setFlags(item_value.flags() & ~Qt.ItemFlag.ItemIsEditable)

				# Add first button (update min)
				btn_min = QPushButton("min")
				btn_min.clicked.connect(lambda checked, value=v: self.update_min_from_statistics_dialog(value))
				table.setCellWidget(row_idx, 2, btn_min)

				# Add second button (update max)
				btn_max = QPushButton("max")
				btn_max.clicked.connect(lambda checked, value=v: self.update_max_from_statistics_dialog(value))
				table.setCellWidget(row_idx, 3, btn_max)

			right_layout.addWidget(table)
	

		# show the dialog
		dialog.exec()


	def update_min_from_statistics_dialog(self, value):

		'''
		update min from statistics dialog

		'''

		# convert to float
		min_value = float(value)

		# make sure min less than max
		max_value = self.colormap_range_max_spinbox.value()

		# min must be less than or equal to max
		if min_value > max_value:
			msg_text = 'Colormap range minimum must be less than or equal to colormap range maximum!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return

		# set min value in metric colormap 
		self.colormap_range_min_spinbox.setValue(float(value))

		# automatically update colormap
		self.update_colormap_limits()



	def update_max_from_statistics_dialog(self, value):

		'''
		update max from statistics dialog

		'''

		# convert to float
		max_value = float(value)

		# make sure min less than max
		min_value = self.colormap_range_min_spinbox.value()

		# min must be less than or equal to max
		if min_value > max_value:
			msg_text = 'Colormap range minimum must be less than or equal to colormap range maximum!'
			msg = QMessageBox()
			msg.setText(msg_text)
			msg.exec()
			return

		# set min value in metric colormap 
		self.colormap_range_max_spinbox.setValue(float(value))

		# automatically update colormap
		self.update_colormap_limits()




	def metric_combobox_current_text_changed(self):

		'''
		metric combobox text changed

		'''

		pass



	def colormap_range_type_help_btn_clicked(self):

		'''
		colormap range type help button

		'''

		msg_text = 'The colormap range limits specify the minimum and maximum data values that are mapped to the endpoints of the colormap.'

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()





	def display_metric_configs_btn_clicked(self):

		'''
		display metric configs button clicked
	
		'''

		# get metric type and metric
		metric_type = self.metric_type_combobox.currentText()
		metric_name = self.metric_combobox.currentText()

		# get all valid config keys
		config_keys = sorted(metrics[metric_type][self.structure][metric_name]['configs'] + metric_type_configs[metric_type])

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Metric Configurations - {metric_name}',
			configs=self.main_widget.seg.collections[self.structure][self.collection]['metric configs'],
			config_keys_to_display=config_keys,
			dataset_names=[self.main_widget.current_dataset_name], 
			parent=self
		)

		# display dialog
		flag = configurations_dialog.display()


		# if non blocking then recompute metric
		# otherwise set flag
		if flag:
			self.recompute_metric = True

	

	def metric_type_combobox_current_text_changed(self):

		'''
		metric type combobox changed

		'''

		# clear metric combobox
		self.metric_combobox.clear()

		# get metric type
		metric_type = self.metric_type_combobox.currentText()

		# do nothing if not valid
		if metric_type == '':
			return

		# update metric combobox
		self.metric_combobox.addItems(sorted(metrics[metric_type][self.structure].keys()))




	def metric_help_btn_clicked(self):

		'''
		metric help button clicked

		'''
		# get metric type and structure
		metric_type = self.metric_type_combobox.currentText()
		metric = self.metric_combobox.currentText()

		# get text
		msg_text = metrics[metric_type][self.structure][metric]['description']
	

		# display message
		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()

	

	def metric_type_help_btn_clicked(self):

		'''
		metric type help button clicked

		'''

		# get metric type
		metric_type = self.metric_type_combobox.currentText()

		# get description
		msg_text = metric_type_descriptions[metric_type]

		msg = QMessageBox()
		msg.setText(msg_text)
		msg.exec()




