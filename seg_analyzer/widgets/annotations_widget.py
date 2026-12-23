from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, \
							QComboBox, QLineEdit, QCheckBox, QMessageBox, \
							QTableWidget, QDialog, QTableWidgetItem, QStyle, QInputDialog, QDoubleSpinBox, QSpinBox
from qtpy.QtCore import Qt
from qtpy.QtGui import QGuiApplication
from qtpy.QtGui import QIcon
from qtpy.QtCore import Qt, QSize

import napari
import numpy as np
import pickle
import matplotlib as mpl

from os.path import join, exists, abspath, dirname

from custom_widget import CustomWidget
from separator_widget import SeparatorWidget


class AnnotationsWidget(CustomWidget):

	'''
	custom widget to for visualization options

	'''

	def __init__(
		self, 
		main_widget,
		title='Annotations',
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

		# excluded names
		self.excluded_names = ['horizontal', 'vertical', 'center']

		# unform colors
		self.uniform_colors = sorted([color for color in mpl.colors.CSS4_COLORS if not color.startswith('#')])

		# setup ui
		self.ui()


	def get_description(self):

		'''
		description of widget
		'''

		description = 'Tools to create annotations.'

		return description


	def ui(self):

		'''
		setup ui

		'''

		# region annotations table
		self.region_annotations_table = QTableWidget()
		self.layout().addWidget(self.region_annotations_table)

		# display region annotations
		self.display_region_annotation_layer_button = QPushButton('Display Annotations Layer')
		self.display_region_annotation_layer_button.clicked.connect(self.display_region_annotations_layer_button_clicked)
		self.layout().addWidget(self.display_region_annotation_layer_button)

		self.display_region_annotation_layer_button.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		# add stretch
		self.layout().addStretch(1)

	def annotations(self):

		'''
		gets current region annotations
	
		'''

		if self.main_widget.current_dataset_name is None:
			return {}


		# if seg is none then get from dataset dict
		if self.main_widget.seg is None:
			return self.main_widget.datasets[self.main_widget.current_dataset_name]['annotations']

		return self.main_widget.seg.annotations


	def set_initial_state(self):

		'''
		sets initial state

		'''

		# update region annotations table
		self.update_region_annotations_table()

		self.display_region_annotation_layer_button.setEnabled(False)


	def region_annotations_layer_modifed(self, event):

		'''
		region annotations layer modified

		'''

		# get region annotations layer
		region_annotations_layer = self.main_widget.get_layer('annotations')


		if event.action == 'added':

			# ask for name
			dialog = QDialog(self)
			dialog.setWindowTitle('Create Annotation')
			layout = QVBoxLayout()
			label = QLabel("Enter a name for your new annotation:", dialog)
			layout.addWidget(label)
			text_input = QLineEdit(dialog)
			text_input.setAlignment(Qt.AlignCenter)
			layout.addWidget(text_input)
			h_layout = QHBoxLayout()
			cur_timepoint_id = self.main_widget.current_timepoint_id()
			timepoint_spinbox_start = QSpinBox()
			timepoint_spinbox_end = QSpinBox()
			timepoint_spinbox_start.setMinimum(1)
			timepoint_spinbox_start.setMaximum(self.main_widget.num_timepoints())
			timepoint_spinbox_end.setMinimum(1)
			timepoint_spinbox_end.setMaximum(self.main_widget.num_timepoints())
			timepoint_spinbox_start.setValue(int(cur_timepoint_id))
			timepoint_spinbox_end.setValue(int(cur_timepoint_id))
			h_layout.addWidget(QLabel('Timepoints:'))
			h_layout.addWidget(timepoint_spinbox_start)
			h_layout.addWidget(QLabel('to'))
			h_layout.addWidget(timepoint_spinbox_end)
			layout.addLayout(h_layout)
			ok_button = QPushButton("OK", dialog)
			ok_button.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
			layout.addWidget(ok_button)
			dialog.setLayout(layout)
			ok_button.clicked.connect(lambda: dialog.close())
			dialog.exec()
			region_annotation_name = text_input.text()


			# dont allow empty label annotation name
			if region_annotation_name == '':
				msg = QMessageBox()
				msg.setText(f'Annotation name cannot be empty!')
				msg.exec()
				self.display_region_annotations_layer(display_if_empty=True)
				return

			# excluded
			if region_annotation_name in self.excluded_names:
				msg = QMessageBox()
				msg.setText(f'Annotation name cannot be one of {self.excluded_names}!')
				msg.exec()
				self.display_region_annotations_layer(display_if_empty=True)
				return

			# dont allow label annotation with same name
			if region_annotation_name in self.region_annotations_names():
				msg = QMessageBox()
				msg.setText(f'Annotation name {region_annotation_name} already exists!')
				msg.exec()
				self.display_region_annotations_layer(display_if_empty=True)
				return

			# get start and end timepoints
			tp_a, tp_b = timepoint_spinbox_start.value(), timepoint_spinbox_end.value()

			if tp_b < tp_a:
				msg = QMessageBox()
				msg.setText(f'The beginning timepoint must be less than or equal to the ending timepoint!')
				msg.exec()
				self.display_region_annotations_layer(display_if_empty=True)
				return


			# add to region annotation for each timepoint
			self.annotations()[region_annotation_name] = {
				'data':self.main_widget.get_layer('annotations').data[-1],
				'shape type': self.main_widget.get_layer('annotations').shape_type[-1],
				'color': self.main_widget.get_layer('annotations').current_edge_color,
				'edge width': self.main_widget.get_layer('annotations').current_edge_width,
				'timepoints': (tp_a, tp_b)
			}	



			# update table
			self.update_region_annotations_table(regions_to_check_view=self.region_annotations_view_checked())

			# set view checkbox for newly added region
			region_annotation_idx = self.region_annotation_index(region_annotation_name)
			self.region_annotations_table.cellWidget(region_annotation_idx, 1).findChild(QCheckBox).setChecked(True)

	
			# set mode to pan zoom
			self.main_widget.get_layer('annotations').mode = 'pan_zoom'

			# save region annotations
			self.save_region_annotations()

			# display text
			self.main_widget.get_layer('annotations').text.visible = True

			# redisplay annotations layer
			self.display_region_annotations_layer()

			# update ref axis comboboxes
			self.main_widget.get_widget('Metrics').annotations_updated()
			self.main_widget.get_widget('Collections').annotations_updated()

		
		elif event.action == 'changed':

			# removing a vertex from a shape with too few vertices removes the entire shape,
			# dont allow removal so only save if all shapes still exist
			if len(region_annotations_layer.data) == len(region_annotations_layer.features):

				# iterate through changed regions
				for idx in event.data_indices:

					# get name of changed region
					region_name = region_annotations_layer.features['text'][idx]

					# change data and shape type (adding or removing a vertex can change 
					# the shape type, line -> path and rectangle -> polygon)
					self.annotations()[region_name]['data'] = region_annotations_layer.data[idx]
					self.annotations()[region_name]['shape type'] = region_annotations_layer.shape_type[idx]

				# save annotations
				self.save_region_annotations()

			# display text
			self.main_widget.get_layer('annotations').text.visible = True

			# re display
			self.display_region_annotations_layer()

			# update ref axis comboboxes
			self.main_widget.get_widget('Metrics').annotations_updated()
			self.main_widget.get_widget('Collections').annotations_updated()

		elif event.action == 'removed':

			# dont allow removal

			# re display
			self.display_region_annotations_layer()


			# display text
			self.main_widget.get_layer('annotations').text.visible = True

			# update ref axis comboboxes
			self.main_widget.get_widget('Metrics').annotations_updated()
			self.main_widget.get_widget('Collections').annotations_updated()

		elif event.action == 'adding':
			
			# dont display text
			self.main_widget.get_layer('annotations').text.visible=False
	

	def save_region_annotations(self):

		'''
		save region annotations

		'''

		# check if working directory exists
		if not self.main_widget.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Annotation cannot be saved because dataset directory {self.main_widget.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# get label annotations path
		region_annotations_path = join(
			self.main_widget.configs['data_specs']['working_directory'], 
			'annotations.pkl'
		)

		# save label annotations
		with open(region_annotations_path, 'wb') as f:
		    pickle.dump(self.annotations(), f)
			

	def set_data_loaded_state(self):

		'''
		sets state when data loaded

		'''

		# update label annotations table
		self.update_region_annotations_table()

		# update ref axis comboboxes
		self.main_widget.get_widget('Metrics').annotations_updated()
		self.main_widget.get_widget('Collections').annotations_updated()

		self.display_region_annotation_layer_button.setEnabled(True)
		

	def display_region_annotations_layer_button_clicked(self):

		'''
		display button clicked

		'''

		self.display_region_annotations_layer(display_if_empty=True)



	def region_annotations_view_checked(self):

		'''
		gets list of region annotation that are checked

		'''


		# iterate through region annotation stable
		checked_region_annotations = []
		for row in range(self.region_annotations_table.rowCount()):
		
			# get name
			name = self.region_annotations_table.item(row, 0).text()

			if self.region_annotations_table.cellWidget(row, 1).findChild(QCheckBox).isChecked():
				checked_region_annotations.append(name)

		return sorted(checked_region_annotations)


	def display_region_annotations_layer(self, display_if_empty=False):

		'''
		iterate through table and get all region label names to be viewed
		
		'''

		# get list of region annotations checked
		checked_region_annotations = self.region_annotations_view_checked()

		# remove layer
		self.main_widget.remove_layer('annotations')

		# if empty dont create new layer
		if len(checked_region_annotations) == 0 and not display_if_empty:
			return

		# sort checked regions
		checked_region_annotations.sort()

		# compile all data for layer (need to iterate through timepoints)
		shape_data, shape_types, edge_colors, edge_widths, text_names = [], [], [], [], []
		for region_annotation_name in checked_region_annotations:

			# get region annotation data
			region_annotation_data = self.annotations()[region_annotation_name]

			# iterate through timepoints
			tp_a, tp_b = region_annotation_data['timepoints']
			for tp in range(tp_a, tp_b + 1):
				region_annotation_data_tp = region_annotation_data['data'].copy()
				region_annotation_data_tp[:,0] = tp-1
				shape_data.append(region_annotation_data_tp)
				shape_types.append(region_annotation_data['shape type'])
				edge_colors.append(region_annotation_data['color'])
				edge_widths.append(region_annotation_data['edge width'])
				text_names.append(region_annotation_name)

	
		# create new layer
		region_annotations_layer = napari.layers.Shapes(
			data=shape_data,
			text={'string': '{text}'},
			features={'text': text_names},
			shape_type=shape_types,
			edge_color=edge_colors,
			face_color='#00000000',
			edge_width=edge_widths,
			name='annotations',
			ndim=3,
		)

		# set properties
		region_annotations_layer.current_face_color = '#00000000'
		region_annotations_layer.current_edge_color = 'green'
		region_annotations_layer.current_edge_width = 3

		
		# add layer to viewer
		self.main_widget.add_layer_to_viewer(
			region_annotations_layer,
			position='top'
		)


		# register callback for shapes added
		region_annotations_layer.events.data.connect(self.region_annotations_layer_modifed)

		# recheck regions that were checked
		for region_annotation_name in checked_region_annotations:
			idx = self.region_annotation_index(region_annotation_name)
			self.region_annotations_table.cellWidget(idx, 1).findChild(QCheckBox).setChecked(True)


	def uncheck_all_annotation_checkboxes(self):

		'''
		uncheck all check boxes

		'''

		for row in range(self.region_annotations_table.rowCount()):
			self.region_annotations_table.cellWidget(row, 1).findChild(QCheckBox).setChecked(False)

	def check_annotation_view_checkbox(self, annotation_name):

		'''
		check annotation view checkbox

		'''

		idx = self.region_annotation_index(annotation_name)
		self.region_annotations_table.cellWidget(idx, 1).findChild(QCheckBox).setChecked(True)

	def region_annotation_index(self, region_annotation_name):

		'''
		index of collections
	
		'''

		region_annotation_names = sorted(list(self.annotations().keys()))

		return region_annotation_names.index(region_annotation_name)


	def view_region_annotation_checkbox_state_changed(self, state, region_annotation_name):

		'''
		view region annotation

		'''

		self.display_region_annotations_layer()

	
	def update_region_annotations_table(self, regions_to_check_view=None):

		'''
		update region annotations table

		'''

		# get names
		region_annotation_names = sorted(self.annotations().keys())

		# horizontal header labels
		column_labels = ['Name', 'View', 'Timepoints', 'Color', 'Line Width', 'Rename', 'Remove']

		self.region_annotations_table.setRowCount(len(region_annotation_names))  
		self.region_annotations_table.setColumnCount(len(column_labels))

		# set table headers
		self.region_annotations_table.setHorizontalHeaderLabels(column_labels)
		self.region_annotations_table.verticalHeader().setVisible(False)

		# fill table
		for row_idx, (region_annotation_name, region_annotation_data) in enumerate(sorted(self.annotations().items())):

			# label annotation name
			name_item = QTableWidgetItem(region_annotation_name)
			name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
			name_item.setTextAlignment(Qt.AlignCenter)
			self.region_annotations_table.setItem(row_idx, 0, name_item)

			# view checkbox
			view_checkbox = QCheckBox()
			view_checkbox_cell = QWidget()
			layout = QHBoxLayout(view_checkbox_cell)
			layout.addWidget(view_checkbox, alignment=Qt.AlignCenter) 
			layout.setContentsMargins(0, 0, 0, 0)
			if regions_to_check_view is not None and region_annotation_name in regions_to_check_view:
				view_checkbox.setChecked(True)
			view_checkbox.stateChanged.connect(lambda state, region_annotation_name=region_annotation_name: self.view_region_annotation_checkbox_state_changed(state, region_annotation_name))
			self.region_annotations_table.setCellWidget(row_idx, 1, view_checkbox_cell) 

			# timepoints
			tp_item = QTableWidgetItem(f'{region_annotation_data["timepoints"][0]}-{region_annotation_data["timepoints"][1]}')
			tp_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
			tp_item.setTextAlignment(Qt.AlignCenter)
			self.region_annotations_table.setItem(row_idx, 2, tp_item)

			# color combobox
			color_combobox = QComboBox()
			color_combobox.addItems(self.uniform_colors)
			color_combobox.setCurrentText(region_annotation_data['color'])
			color_combobox.currentTextChanged.connect(lambda state, region_annotation_name=region_annotation_name: self.region_annotation_color_combobox_text_changed(state, region_annotation_name))
			self.region_annotations_table.setCellWidget(row_idx, 3, color_combobox) 

			# edge width
			edge_width_spinbox = QDoubleSpinBox()
			edge_width_spinbox.setRange(.01, 1e9)
			edge_width_spinbox.setDecimals(2)
			edge_width_spinbox.lineEdit().setAlignment(Qt.AlignCenter)
			edge_width_spinbox.setValue(float(region_annotation_data['edge width']))
			edge_width_spinbox.editingFinished.connect(lambda region_annotation_name=region_annotation_name: self.edge_width_editing_finished(region_annotation_name))
			self.region_annotations_table.setCellWidget(row_idx, 4, edge_width_spinbox) 

			# rename button
			rename_button = QPushButton()
			icon = QIcon(join(dirname(abspath(__file__)), '..','icons', 'edit_icon.png'))
			rename_button.setIcon(icon)
			rename_button.setIconSize(QSize(15, 15))
			rename_button.clicked.connect(lambda state, region_annotation_name=region_annotation_name: self.rename_region_annotation_button_clicked(state, region_annotation_name))
			self.region_annotations_table.setCellWidget(row_idx, 5, rename_button) 


			# remove
			remove_button = QPushButton()
			icon = self.style().standardIcon(QStyle.SP_DialogCancelButton)
			remove_button.setIcon(icon)
			remove_button.clicked.connect(lambda state, region_annotation_name=region_annotation_name: self.remove_region_annotation_button_clicked(state, region_annotation_name))
			self.region_annotations_table.setCellWidget(row_idx, 6, remove_button) 

	
		# resize some columns
		self.region_annotations_table.resizeColumnToContents(0)
		self.region_annotations_table.resizeColumnToContents(1)
		self.region_annotations_table.resizeColumnToContents(2)
		self.region_annotations_table.resizeColumnToContents(3)
		self.region_annotations_table.resizeColumnToContents(4)
		self.region_annotations_table.resizeColumnToContents(5)
		self.region_annotations_table.resizeColumnToContents(6)


		# set width and height of table
		screen_width = QGuiApplication.primaryScreen().geometry().width()
		screen_height = QGuiApplication.primaryScreen().geometry().height()
		self.region_annotations_table.setFixedHeight(min(int(self.table_height(self.region_annotations_table)*1.03), int(screen_height*.75)))
		self.region_annotations_table.setFixedWidth(min(int(self.table_width(self.region_annotations_table)*1.03), int(screen_width*.75)))
		

	def edge_width_editing_finished(self, region_annotation_name):

		'''
		edge width enter pressed
	
		'''

		# get idx
		idx = self.region_annotation_index(region_annotation_name)

		# get edge width
		edge_width = self.region_annotations_table.cellWidget(idx, 4).value()

		# set edge width 
		self.annotations()[region_annotation_name]['edge width'] = edge_width

		# update table
		self.update_region_annotations_table(regions_to_check_view=self.region_annotations_view_checked())

		# re display
		self.display_region_annotations_layer()



	def region_annotation_color_combobox_text_changed(self, color_name, region_annotation_name):

		'''
		region annotation color combobox changed
	
		'''

		# update region annotation
		self.annotations()[region_annotation_name]['color'] = color_name

		# save
		self.save_region_annotations()

		# re display layer
		self.display_region_annotations_layer()



	def remove_region_annotation_button_clicked(self, state, region_annotation_name):

		'''
		remove region annotation 

		'''
		# warn user that this may modify node-edge annotations
		delete_reply = QMessageBox.question(
			self, 
			'Remove Region Annotation', 
			f'Are you sure you want to delete region annotation - {region_annotation_name}?', 
			QMessageBox.No | QMessageBox.Yes, 
			QMessageBox.No
		)

		# dont delete
		if delete_reply == QMessageBox.No:
			return

		# remove collection
		del self.annotations()[region_annotation_name]

		# save collections
		self.save_region_annotations()

		# update combobox
		self.update_region_annotations_table(regions_to_check_view=self.region_annotations_view_checked())

		# re display
		self.display_region_annotations_layer()

		# update ref axis comboboxes
		self.main_widget.get_widget('Metrics').annotations_updated()
		self.main_widget.get_widget('Collections').annotations_updated()


	def region_annotations_names(self):

		'''
		get region annotation names

		'''

		return sorted(self.annotations().keys())


	def table_width(self, table):

		'''
		gets table width

		'''
		total_width = 0
		column_count = table.columnCount()
		for col in range(column_count):
			total_width += table.columnWidth(col)

		total_width += table.verticalHeader().width()  

		return total_width

	def table_height(self, table):

		'''
		gets table width

		'''
		total_height = 0
		row_count = table.rowCount()
		for row in range(row_count):
			total_height += table.rowHeight(row)

		total_height += table.horizontalHeader().height()  

		return total_height


	def rename_region_annotation_button_clicked(self, state, region_annotation_name):

		'''
		rename region annotation button clicked
	
		'''

		# prompt user for name
		new_region_annotation_name, valid = QInputDialog.getText(self, 'Input Dialog', 'New Region Annotation Name:')

		if not valid:
			return

		# if name already exists dont allow
		if new_region_annotation_name in self.annotations():
			msg = QMessageBox()
			msg.setText(f'Cannot rename region annotation {region_annotation_name} to {new_region_annotation_name} because {new_region_annotation_name} already exists!')
			msg.exec()
			return

		# dont allow horizontal or vertical
		if new_region_annotation_name in self.excluded_names:
			msg = QMessageBox()
			msg.setText(f'Annotation name cannot be one of {self.excluded_names}!')
			msg.exec()
			return

		# rename collection
		self.annotations()[new_region_annotation_name] = self.annotations().pop(region_annotation_name)

	
		# update collections table
		regions_to_check = self.region_annotations_view_checked()
		if region_annotation_name in regions_to_check:
			regions_to_check.append(new_region_annotation_name)
		self.update_region_annotations_table(regions_to_check_view=regions_to_check)

		# save collection
		self.save_region_annotations()

		# display region annotation layer
		self.display_region_annotations_layer()

		# update ref axis comboboxes
		self.main_widget.get_widget('Metrics').annotations_updated()
		self.main_widget.get_widget('Collections').annotations_updated()

		# message to user
		msg = QMessageBox()
		msg.setText(f'Renamed {region_annotation_name} to {new_region_annotation_name}!')
		msg.exec()

