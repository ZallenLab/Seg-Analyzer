from qtpy.QtWidgets import QPushButton, QHBoxLayout, QComboBox, QLineEdit, QMessageBox,  QSpinBox, QDoubleSpinBox
from qtpy.QtCore import Qt
from napari.utils.colormaps.standardize_color import transform_color

import napari

from custom_widget import CustomWidget


class TrimmedDoubleSpinBox(QDoubleSpinBox):

	'''
	double spinbox that doesn't display trailing zeros

	'''

	def textFromValue(self, value):

		'''
		text to display for value

		'''

		text = super().textFromValue(value)

		# remove trailing zeros after the decimal point
		decimal_point = self.locale().decimalPoint()
		if decimal_point in text:
			text = text.rstrip('0').rstrip(decimal_point)

		return text


class ConfigsWidget(CustomWidget):

	'''
	custom widget to update configurations

	'''

	def __init__(
		self, 
		main_widget,
		config_category,
		title='',
		display_title=False,
		set_contents_margin=True
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title,
			set_contents_margin=set_contents_margin
		)

		# store arguments
		self.config_category = config_category

		hlayout = QHBoxLayout()
		self.config_key_combobox = QComboBox()
		self.help_btn = QPushButton('?')
		self.config_value_line_edit = QLineEdit()
		self.config_value_combobox = QComboBox()
		self.config_value_int_spinbox = QSpinBox()
		self.config_value_int_spinbox.lineEdit().setAlignment(Qt.AlignCenter)
		self.config_value_float_spinbox = TrimmedDoubleSpinBox()
		self.config_value_float_spinbox.lineEdit().setAlignment(Qt.AlignCenter) 
		self.update_config_btn = QPushButton('Update')

		self.help_btn.setFixedWidth(20)
		self.update_config_btn.setFixedWidth(100)

		hlayout.addWidget(self.config_key_combobox)
		hlayout.addWidget(self.help_btn)
		hlayout.addWidget(self.config_value_line_edit)
		hlayout.addWidget(self.config_value_combobox)
		hlayout.addWidget(self.config_value_int_spinbox)
		hlayout.addWidget(self.config_value_float_spinbox)
		hlayout.addWidget(self.update_config_btn)

		self.layout().addLayout(hlayout)

		# update config keys in combo box
		self.update_keys()

		# display value in qline edit
		self.display_current_config_value()

		# formatting
		self.config_value_line_edit.setAlignment(Qt.AlignCenter) 

		# set up signals
		self.config_key_combobox.currentTextChanged.connect(self.display_current_config_value)
		self.help_btn.clicked.connect(self.help_btn_clicked)
		self.update_config_btn.clicked.connect(self.update_btn_clicked)

		self.update_config_btn.setStyleSheet(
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


	def update_keys(self):

		'''
		updates keys in combo box

		'''

		# clear config keys
		self.config_key_combobox.clear()

		# add all keys from configs dict
		keys = [' '.join(x.split('_')) + "     " for x in self.main_widget.configs[self.config_category]]
		self.config_key_combobox.addItems(keys)


	def display_current_config_value(self):

		'''
		displays whichever key value is selected
		
		'''

		# dont do anything if configs is none
		if self.main_widget.configs is None:
			return

		# get config key value
		config_key = self.config_key_combobox.currentText().strip()
		config_key = '_'.join(config_key.split(' '))

		# get data type
		try:
			config_type = self.main_widget.config_descriptions[self.config_category][config_key]['type']
		except:
			msg = QMessageBox()
			msg.setText(f'Configuration {config_key} in category {self.config_category} does not exist in config_descriptions.py file. Please add it and restart the program!')
			msg.exec_()
			return
		
		# get value
		config_value = self.main_widget.configs[self.config_category][config_key]

		# hide widgets
		self.config_value_line_edit.hide()
		self.config_value_combobox.hide()
		self.config_value_int_spinbox.hide()
		self.config_value_float_spinbox.hide()


		# choose which value editor to display
		if config_type in ['int']:
			self.config_value_int_spinbox.show()
		
			# set min and max
			if 'min' in self.main_widget.config_descriptions[self.config_category][config_key]:
				self.config_value_int_spinbox.setMinimum(int(self.main_widget.config_descriptions[self.config_category][config_key]['min']))
			else:
				self.config_value_int_spinbox.setMinimum(-2**31)

			if 'max' in self.main_widget.config_descriptions[self.config_category][config_key]:
				self.config_value_int_spinbox.setMaximum(int(self.main_widget.config_descriptions[self.config_category][config_key]['max']))
			else:
				self.config_value_int_spinbox.setMaximum(2**31 - 1)

			# set value
			self.config_value_int_spinbox.setValue(int(config_value))

		elif config_type in ['float']:

			self.config_value_float_spinbox.show()


			# set min and max
			if 'min' in self.main_widget.config_descriptions[self.config_category][config_key]:
				self.config_value_float_spinbox.setMinimum(float(self.main_widget.config_descriptions[self.config_category][config_key]['min']))
			else:
				self.config_value_float_spinbox.setMinimum(-1e308)

			if 'max' in self.main_widget.config_descriptions[self.config_category][config_key]:
				self.config_value_float_spinbox.setMaximum(float(self.main_widget.config_descriptions[self.config_category][config_key]['max']))
			else:
				self.config_value_float_spinbox.setMaximum(1e308)

			# set step to 1 by default
			# set to .1 if a 0-1 range
			self.config_value_float_spinbox.setSingleStep(1)
			if 'min' in self.main_widget.config_descriptions[self.config_category][config_key] and 'max' in self.main_widget.config_descriptions[self.config_category][config_key]:
				if float(self.main_widget.config_descriptions[self.config_category][config_key]['min']) == 0 and  float(self.main_widget.config_descriptions[self.config_category][config_key]['max']) == 1:
					self.config_value_float_spinbox.setSingleStep(.1)

			# the spinbox rounds to this many decimals, so keep it high enough
			# to not change precise values (e.g. xy resolution)
			self.config_value_float_spinbox.setDecimals(10)

			# set value
			self.config_value_float_spinbox.setValue(float(config_value))


		elif config_type in ['int_odd', 'string', 'color', 'default_float']:
			self.config_value_line_edit.setEnabled(True)
			self.config_value_line_edit.show()
			self.config_value_line_edit.setText(str(config_value))

			if 'not modifiable' in self.main_widget.config_descriptions[self.config_category][config_key]:
				self.config_value_line_edit.setEnabled(False)

		elif config_type in ['enum_int', 'enum_string']:
			self.config_value_combobox.show()
			self.config_value_combobox.clear()
			enums = config_type = self.main_widget.config_descriptions[self.config_category][config_key]['vals']
			self.config_value_combobox.addItems([str(x) for x in enums])
			self.config_value_combobox.setCurrentText(str(config_value))
		elif config_type in ['boolean']:
			self.config_value_combobox.show()
			self.config_value_combobox.clear()
			self.config_value_combobox.addItems(['true', 'false'])
			self.config_value_combobox.setCurrentText(str(config_value).lower())
	

	def help_btn_clicked(self):

		'''
		display config description

		'''

		# instantiate message box
		msg = QMessageBox()

		# get config key
		config_key_display = self.config_key_combobox.currentText().strip()
		config_key = '_'.join(config_key_display.split(' '))


		# set text
		msg_text = f'{config_key_display}: {self.main_widget.config_descriptions[self.config_category][config_key]["description"]}'
		msg.setText(msg_text)

		# display
		msg_exec = msg.exec_()


	def is_config_valid(self, config_type, config_key, old_config_val):

		'''
		checks if config val is valid for config type
		'''

		if config_type == 'int':
			new_config_val = self.config_value_int_spinbox.value()
		elif config_type == 'color':
			new_config_val = self.config_value_line_edit.text().strip()
			try:
				transform_color(new_config_val)
			except ValueError:
				msg = QMessageBox()
				msg.setText(f'Color {new_config_val} is not a valid color!')
				msg.exec()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False

		elif config_type == 'float':
			new_config_val = self.config_value_float_spinbox.value()
		elif config_type == 'int_odd':
			new_config_val = self.config_value_line_edit.text()

			try:
				new_config_val = int(new_config_val)

				if new_config_val % 2 == 0:
					msg = QMessageBox()
					msg_text = f'{config_key} must be an odd integer!'
					msg.setText(msg_text)
					msg_exec = msg.exec_()
					self.config_value_line_edit.setText(str(old_config_val))
					return None, False
			except:
				msg = QMessageBox()
				msg_text = f'{config_key} must be an odd integer!'
				msg.setText(msg_text)
				msg_exec = msg.exec_()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False

		elif config_type == 'boolean':
			new_config_val = self.config_value_combobox.currentText().strip()

			if new_config_val.lower() == 'false':
				new_config_val = False
			elif new_config_val.lower() == 'true':
				new_config_val = True
			else:
				msg = QMessageBox()
				msg_text = f'{config_key} must be either true or false!'
				msg.setText(msg_text)
				msg_exec = msg.exec_()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False

		elif config_type == 'enum_int':
			new_config_val = self.config_value_combobox.currentText().strip()

			# make sure input is an integer
			try:
				new_config_val = int(new_config_val)
			except:
				msg = QMessageBox()
				msg_text = f'{config_key} must be an integer!'
				msg.setText(msg_text)
				msg_exec = msg.exec_()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False
			
			enum_vals = self.main_widget.config_descriptions[self.config_category][config_key]['vals']
			
			# make sure input is in enumerated values
			if new_config_val not in enum_vals:
				msg = QMessageBox()
				msg_text = f'{config_key} must be one of the following values: {enum_vals}.'
				msg.setText(msg_text)
				msg_exec = msg.exec_()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False

		elif config_type == 'enum_string':

			new_config_val = self.config_value_combobox.currentText().strip()

			enum_vals = self.main_widget.config_descriptions[self.config_category][config_key]['vals']
			
			# make sure input is in enumerated values
			if new_config_val not in enum_vals:
				msg = QMessageBox()
				msg_text = f'{config_key} must be one of the following values: {enum_vals}.'
				msg.setText(msg_text)
				msg_exec = msg.exec_()
				self.config_value_line_edit.setText(str(old_config_val))
				return None, False

		elif config_type == 'default_float':

			new_config_val = self.config_value_line_edit.text().strip()

			if new_config_val == 'None':
				pass
			else:
				try:
					new_config_val = float(new_config_val)
				except:
					msg = QMessageBox()
					msg_text = f'{config_key} must be a float or None!'
					msg.setText(msg_text)
					msg_exec = msg.exec_()
					self.config_value_line_edit.setText(str(old_config_val))
					return None, False


		elif config_type == 'string':
			new_config_val = self.config_value_line_edit.text().strip()

		return new_config_val, True


	def update_btn_clicked(self):

		'''
		update configs

		'''

		# do nothing
		if self.main_widget.configs is None:
			return

		# get config type
		config_key = self.config_key_combobox.currentText().strip()
		config_key = '_'.join(config_key.split(' '))

		old_config_val = self.main_widget.configs[self.config_category][config_key]
		config_type = self.main_widget.config_descriptions[self.config_category][config_key]['type']

		# check if configuration valid
		new_config_val, is_valid = self.is_config_valid(config_type, config_key, old_config_val)
		if not is_valid:
			return

		# updating dataset name
		if config_key == 'dataset_name':

			# dont allow duplicate name
			if new_config_val in self.main_widget.datasets:
				self.main_widget.configs[self.config_category][config_key] = old_config_val
				self.config_value_line_edit.setText(str(old_config_val))
				msg = QMessageBox()
				msg.setText(f'Dataset {new_config_val} already exists!')
				msg_exec = msg.exec_()
				return

			# change dataset name
			self.main_widget.datasets[new_config_val] = self.main_widget.datasets.pop(old_config_val)
			self.main_widget.current_dataset_name = new_config_val

			# update dataset box
			self.main_widget.get_widget('Data Loader').update_current_dataset_cbox(
				current_dataset=new_config_val,
				suppress_dataset_updated_callback=True
			)

			# refresh all widgets so dataset selectors reflect the new name
			self.main_widget.set_widgets_data_loaded_state(suppress_display_instance_segmentation=True)


	

		# if config has a min or max then enforce it
		if 'min' in self.main_widget.config_descriptions[self.config_category][config_key]:
			min_val = float(self.main_widget.config_descriptions[self.config_category][config_key]['min'])
			
			if new_config_val < min_val:
				new_config_val = max(new_config_val, min_val)
				msg = QMessageBox()
				msg.setText(f'Configuration {config_key} in category {self.config_category} has a minimum value of {min_val}! The configuration value will be set to the minimum.')
				msg.exec_()

		if 'max' in self.main_widget.config_descriptions[self.config_category][config_key]:
			max_val = float(self.main_widget.config_descriptions[self.config_category][config_key]['max'])

			if new_config_val > max_val:
				new_config_val = min(new_config_val, max_val)
				msg = QMessageBox()
				msg.setText(f'Configuration {config_key} in category {self.config_category} has a maximum value of {max_val}! The configuration value will be set to the maximum.')
				msg.exec_()

		# dont allow segmentation channel to be too large
		if config_key == 'segmentation_channel':
			if new_config_val not in list(range(1, self.main_widget.num_channels() + 1)):
				new_config_val = old_config_val
				msg = QMessageBox()
				msg.setText(f'Segmentation channel must be between 1 and {self.main_widget.num_channels()}. Reverting segmentation channel back to {old_config_val}')
				msg.exec_()

		# raw contrast min must be less than max
		if config_key in ['raw_contrast_limits_min', 'raw_contrast_limits_max']:
			contrast_min = self.main_widget.configs[self.config_category]['raw_contrast_limits_min']
			contrast_max = self.main_widget.configs[self.config_category]['raw_contrast_limits_max']
			if config_key == 'raw_contrast_limits_min':
				contrast_min = new_config_val
			else:
				contrast_max = new_config_val

			# limits are None if there is no raw data
			if contrast_min is not None and contrast_max is not None and contrast_min >= contrast_max:
				msg = QMessageBox()
				msg.setText(f'Raw contrast limits min ({contrast_min}) must be less than raw contrast limits max ({contrast_max})! Reverting {config_key} back to {old_config_val}')
				msg.exec_()
				self.display_current_config_value()
				return

		# show message confirming update
		napari.utils.notifications.show_info(f'Updated {config_key} to {new_config_val}')
		
		# set config
		self.main_widget.configs[self.config_category][config_key] = new_config_val

		# tracking configs
		if config_key == 'iou_threshold':
			if hasattr(self.main_widget, 'seg'):
				self.main_widget.track()

		# validate tracking marker size
		if self.config_category == 'track_lifetimes_visualization':
			if self.main_widget.layer_exists('cell lifetimes visualization'):
				self.main_widget.get_widget('Tracking').display_track_lifetimes_visualization('cell')
			if self.main_widget.layer_exists('edge lifetimes visualization'):
				self.main_widget.get_widget('Tracking').display_track_lifetimes_visualization('edge')
			if self.main_widget.layer_exists('node lifetimes visualization'):
				self.main_widget.get_widget('Tracking').display_track_lifetimes_visualization('node')
	
		# re move path call back or add callback
		if config_key in ['node_radius', 'edge_width', 'node_color', 'edge_color']:
			if self.main_widget.node_edge_mode():
				self.main_widget.display_node_edge_segmentation()

		# update binary seg color
		if self.config_category == 'binary_segmentation' and config_key in ['color', 'prediction_color']:
			for layer in self.main_widget.viewer.layers:
				if layer.name in ['binary segmentation', 'binary segmentation prediction'] or layer.name.startswith('preview model'):
					layer.colormap = {
						1:self.main_widget.configs[self.config_category]['color'], 
						2:self.main_widget.configs[self.config_category]['prediction_color']
					}

		# update brush size
		if config_key in ['default_paint_brush_size', 'default_eraser_brush_size']:
			self.main_widget.set_brush_sizes_to_default(config_keys=[config_key])

		# update dataset name in data loader
		if config_key == 'dataset name':
			self.main_widget.get_widget('Data Loader').current_dataset_combobox.setText(new_config_val)

		# timepoint overlay
		if config_key == 'display_time_units':
			self.main_widget.update_timepoint_overlay_text()
		if config_key == 't_res':
			self.main_widget.update_timepoint_overlay_text()

		# update any colormap
		if config_key == 'display_timepoint_overlay':
			self.main_widget.update_timepoint_overlay_text()

		# update trajectories		
		if self.config_category == 'trajectories':
			self.main_widget.get_widget('Collections').update_trajectory_layers()


		# tracking vector field
		if self.config_category == 'tracking_vector_visualization':
			if self.main_widget.layer_exists('tracking vector field'):
				self.main_widget.get_widget('Tracking').display_tracking_vector_field(suppress_timepoint_updated_callback=True)

		# update instance segmentation
		if self.config_category == 'instance_segmentation':
			self.main_widget.display_instance_segmentation(
				source=f'config in instance segmentation category updated - {config_key}'
			)

		# visualization
		if self.config_category == 'visualization':
			if config_key in ['raw_opacity', 'raw_contrast_limits_max', 'raw_contrast_limits_min']:
				self.main_widget.display_raw_data()


		# save configs
		self.main_widget.save_configs()

		# update config display for current
		self.display_current_config_value()
