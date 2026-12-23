from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, \
						QCheckBox, QPushButton, QMessageBox, QComboBox
from qtpy.QtCore import Qt


class TimeRangeLineEdit(QWidget):

	def __init__(self, main_widget,label='Time', default='all'):

		# parent constructor
		super().__init__()

		self.label = label
		self.main_widget=main_widget
		self.default = default

		# timepoint changed
		self.main_widget.viewer.dims.events.current_step.connect(self.viewer_timepoint_updated)

		# setup ui
		self.ui()

		if self.default == 'current':
			self.current_checkbox.setChecked(True)
		elif self.default == 'all':
			self.all_checkbox.setChecked(True)
		self.line_edit.setEnabled(False)

		self.layout().setContentsMargins(0, 0, 0, 0) 


	
	def ui(self):

		'''
		set up ui
	
		'''

		# set layout to vertical
		self.setLayout(QVBoxLayout())

		h_layout = QHBoxLayout()
		self.label = QLabel(f'{self.label}:')
		self.line_edit = QLineEdit('all')
		self.line_edit.setAlignment(Qt.AlignCenter)
		self.time_units_cbox = QComboBox()
		self.time_units_cbox.addItems(['timepoints', 'seconds', 'minutes', 'hours'])
		self.time_units_cbox.currentTextChanged.connect(self.time_units_cbox_current_text_changed)
		self.all_checkbox = QCheckBox('all')
		self.all_checkbox.stateChanged.connect(self.all_checkbox_state_changed)
		self.current_checkbox = QCheckBox('current')
		self.current_checkbox.stateChanged.connect(self.current_checkbox_state_changed)
		self.help_btn = QPushButton('?')
		self.help_btn.clicked.connect(self.help_btn_clicked)
		h_layout.addWidget(self.label)
		h_layout.addWidget(self.line_edit)
		h_layout.addWidget(self.time_units_cbox)
		h_layout.addWidget(self.all_checkbox)
		h_layout.addWidget(self.current_checkbox)
		h_layout.addWidget(self.help_btn)
		self.time_units_cbox.setFixedWidth(125)
		self.layout().addLayout(h_layout)



		# add stretch
		self.layout().addStretch(1)


	def time_units_cbox_current_text_changed(self):

		'''
		time units cbox current text changed

		'''

		# get time units
		time_units = self.time_units_cbox.currentText()

		# if current is selected then update
		if self.current_checkbox.isChecked():
			self.update_time_to_current()

		if self.all_checkbox.isChecked():
			self.update_time_to_all()


	def update_time_to_current(self):

		'''
		update time to current

		'''

		# get current timepoint id
		current_timepoint_id = self.main_widget.current_timepoint_id()
		
		# convert to time
		time = self.timepoint_id_to_time(current_timepoint_id)
		
		# set line edit
		self.line_edit.setText(f'{time}')


	def update_time_to_all(self):

		'''
		update time to current

		'''

		# set line edit
		self.line_edit.setText(f'all')


	def help_btn_clicked(self):

		'''
		help button clicked

		'''

		text_string = f'Specify time ranges and/or individual times/timepoints, separated by commas. (e.g. 5-10, 12, 14, 17-19)'
		msg = QMessageBox()
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def viewer_timepoint_updated(self):

		'''
		viewer timepoint updated

		'''

		if self.current_checkbox.isChecked() and self.main_widget.seg is not None:
			self.update_time_to_current()

	def timepoint_id_to_time(self, timepoint_id):

		'''
		timepoint id to time, where t_res is in seconds

		'''

		time_units = self.time_units_cbox.currentText()
		t_res = self.main_widget.seg.configs['data_specs']['t_res']

		if time_units == 'timepoints':
			return timepoint_id
		elif time_units == 'seconds':
			return (timepoint_id-1)*t_res
		elif time_units == 'minutes':
			return (timepoint_id-1)*t_res / 60
		elif time_units == 'hours':
			return (timepoint_id-1)*t_res / 60 / 60
		elif time_units == 'days':
			return (timepoint_id-1)*t_res / 60 / 60 / 24




	def current_checkbox_state_changed(self):

		'''
		current checkbox state changed

		'''

		# if checking current then set line edit text
		if self.current_checkbox.isChecked():
			self.update_time_to_current()
			self.all_checkbox.setChecked(False)


		# if either checked disable line edit 
		self.line_edit.setEnabled(not self.current_checkbox.isChecked() and not self.all_checkbox.isChecked())


	def all_checkbox_state_changed(self):

		'''
		all checkbox state changed

		'''

		# if checking all then set text
		if self.all_checkbox.isChecked():
			self.update_time_to_all()
			self.current_checkbox.setChecked(False)


		# if either checked disable line edit 
		self.line_edit.setEnabled(not self.current_checkbox.isChecked() and not self.all_checkbox.isChecked())


	def set_enabled(self, enable):

		'''
		set enabled

		'''
		self.all_checkbox.setEnabled(enable)
		self.current_checkbox.setEnabled(enable)

		# if either checked disable line edit
		if enable: 
			self.line_edit.setEnabled(not self.current_checkbox.isChecked() and not self.all_checkbox.isChecked())
		else:
			self.line_edit.setEnabled(enable)

	def get_time_range(self):


		'''
		parses time text and returns a list of ranges
		and the time units

		'''

		# get time text with units
		timepoints_text = self.line_edit.text()
		time_units = self.time_units_cbox.currentText()

		# strip white space
		timepoints_text = timepoints_text.strip()

		# if all then return all along
		if timepoints_text == 'all':
			return 'all', time_units

		# separate based on comma
		time_values = []
		elements = timepoints_text.split(',')
		for element in elements:
			
			# can either be a range or a value
			if '-' in element:
				range_bounds = element.split('-')
				min_time_value, max_time_value = range_bounds[0], range_bounds[1]

				try: 
					min_time_value = float(min_time_value)
					max_time_value = float(max_time_value)

				# warning if not integer
				except ValueError:
					msg = QMessageBox()
					msg.setIcon(QMessageBox.Warning)
					msg.setText("Selected time values must be valid numbers. All timepoints will be used.")
					msg.exec()
					self.line_edit.setText('all')
					return 'all', 'timepoints'
				
				time_values.append([min_time_value, max_time_value])

			else:
				try:
					time_value = float(element)

				# warning if not integer
				except ValueError:
					msg = QMessageBox()
					msg.setIcon(QMessageBox.Warning)
					msg.setText("Selected time value must be a valid number. All timepoints will be used.")
					msg.exec()
					self.line_edit.setText('all')
					return 'all', 'timepoints'
				
				time_values.append([time_value])


		return time_values, time_units
