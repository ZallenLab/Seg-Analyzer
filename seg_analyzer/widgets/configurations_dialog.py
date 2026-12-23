from qtpy.QtWidgets import QDialog, QVBoxLayout, QGridLayout, QLabel, QSpinBox, QComboBox, QDoubleSpinBox,\
							QPushButton, QMessageBox, QHBoxLayout, QWidget

class ConfigurationsDialog(QDialog):

	'''
	configuration dialog box
	
	'''

	def __init__(self, main_widget, title, configs, config_keys_to_display, dataset_names=None, parent=None):

		# parent constructor
		super().__init__(parent)

		# store attributes
		self.main_widget = main_widget
		self.title = title
		self.configs = configs
		self.config_keys_to_display = config_keys_to_display
		self.dataset_names = dataset_names

		# set up ui
		self.setup_ui()


	def display(self):

		'''
		display
	
		'''

		# if accepted the update configs and return true
		if self.exec() == QDialog.Accepted:
			self.update_configs()
			return True

	
		return False


	def update_configs(self):

		'''
		update configs

		'''
		# update configs
		for config_key, config_widget in self.config_widgets.items():

			config_type = self.configs[config_key]['type']

			if config_type == 'int':
				self.configs[config_key]['value'] = int(config_widget.value())
			elif config_type == 'boolean':
				self.configs[config_key]['value'] = config_widget.currentText() == 'true'
			elif config_type == 'float':
				self.configs[config_key]['value'] = float(config_widget.value())
			elif config_type in ['reference axis', 'reference axis - projection', 'annotated reference axis', 'enum string', 'reference point']:
				self.configs[config_key]['value'] = config_widget.currentText()



		msg_box = QMessageBox(self)
		msg_box.setText('Configurations updated!')
		msg_box.exec()


	def setup_ui(self):

		'''
		setup ui

		'''

		# window title
		self.setWindowTitle(self.title)

		# define layout
		self.setLayout(QVBoxLayout())
		
		grid_layout = QGridLayout()

		# display all configurations
		self.config_widgets = {}
		for i, config_key in enumerate(self.config_keys_to_display):

			# dont 
			if config_key == 'exclude incomplete node-edge structures' and not self.main_widget.node_edge_mode():
				continue

			grid_layout.addWidget(QLabel(f'{config_key}:'), i, 0)
			config_type = self.configs[config_key]['type']
			config_value = self.configs[config_key]['value']

			if config_type == 'int':
				spinbox = QSpinBox()
				if 'min' in self.configs[config_key]:
					spinbox.setMinimum(self.configs[config_key]['min'])
				if 'max' in self.configs[config_key]:
					spinbox.setMaximum(self.configs[config_key]['max'])
				else:
					spinbox.setMaximum(int(1e9))
				spinbox.setValue(int(config_value))   
				grid_layout.addWidget(spinbox, i, 1)
				self.config_widgets[config_key] = spinbox

			elif config_type == 'boolean':
				combobox = QComboBox()
				combobox.addItems(['true', 'false'])
				combobox.setCurrentText(str(config_value).lower())
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox

			elif config_type == 'float':
				spinbox = QDoubleSpinBox()
				if 'min' in self.configs[config_key]:
					spinbox.setMinimum(self.configs[config_key]['min'])   
				if 'max' in self.configs[config_key]:
					spinbox.setMaximum(self.configs[config_key]['max']) 
				else:
					spinbox.setMaximum(1e9) 
				spinbox.setSingleStep(0.1)
				spinbox.setValue(float(config_value))
				grid_layout.addWidget(spinbox, i, 1)
				self.config_widgets[config_key] = spinbox

			elif config_type == 'enum string':
				combobox = QComboBox()
				combobox.addItems(self.configs[config_key]['enum values'])
				combobox.setCurrentText(str(config_value))
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox

			elif config_type == 'reference axis':
				combobox = QComboBox()
				ref_axis_names = self.main_widget.reference_axes_common_to_datasets(self.dataset_names)

				# add perpendicular
				ref_axis_names += [f'{ref_name} (\u22A5)' for ref_name in ref_axis_names]

				# add default
				ref_axis_names = ['horizontal', 'vertical'] + sorted(ref_axis_names)
				combobox.addItems(ref_axis_names)
				combobox.setCurrentText(str(config_value))
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox

			elif config_type == 'annotated reference axis':
				combobox = QComboBox()

				# only axes drawn in the datasets (no horizontal, vertical or perpendicular)
				ref_axis_names = sorted(self.main_widget.reference_axes_common_to_datasets(self.dataset_names))
				combobox.addItems(ref_axis_names)
				combobox.setCurrentText(str(config_value))
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox

			elif config_type == 'reference axis - projection':
				combobox = QComboBox()
				ref_axis_names = self.main_widget.reference_axes_common_to_datasets(self.dataset_names)

				# add perpendicular
				ref_axis_names += [f'{ref_name} (\u22A5)' for ref_name in ref_axis_names]

				# add default
				ref_axis_names = ['none', 'horizontal', 'vertical'] + sorted(ref_axis_names)
				combobox.addItems(ref_axis_names)
				combobox.setCurrentText(str(config_value))
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox

			elif config_type == 'reference point':
				combobox = QComboBox()
				reference_point_names = self.main_widget.reference_points_common_to_datasets(self.dataset_names)

				# add default
				reference_point_names = ['center'] + sorted(reference_point_names)
				combobox.addItems(reference_point_names)
				combobox.setCurrentText(str(config_value))
				grid_layout.addWidget(combobox, i, 1)
				self.config_widgets[config_key] = combobox


			# help button
			help_btn = QPushButton('?')

			def help_btn_clicked(state, msg):
				msg_box = QMessageBox(self)
				msg_box.setText(msg)
				msg_box.exec()

			help_btn.clicked.connect(
				lambda checked=False, text=self.configs[config_key]['description']: help_btn_clicked(state=checked, msg=text)
        	)

			grid_layout.addWidget(help_btn, i, 2)

		grid_layout.setColumnStretch(1, 1)
		self.layout().addLayout(grid_layout)

		# Buttons
		btn_layout = QHBoxLayout()
		update_btn = QPushButton("Update")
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

		# Button connections
		update_btn.clicked.connect(self.accept)
		cancel_btn.clicked.connect(self.reject)





