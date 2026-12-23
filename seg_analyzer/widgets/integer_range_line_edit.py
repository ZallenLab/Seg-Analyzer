from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox, QPushButton, QMessageBox
from qtpy.QtCore import Qt


class IntegerRangeLineEdit(QWidget):

	def __init__(self, label, main_widget, min_val=0, max_val=0, default='all', display_current_checkbox=True):

		# parent constructor
		super().__init__()

		self.label = label
		self.main_widget=main_widget
		self.min_val = min_val
		self.max_val = max_val
		self.default = default
		self.display_current_checkbox = display_current_checkbox

		# setup ui
		self.ui()

		# timepoint changed
		if self.display_current_checkbox:
			self.main_widget.viewer.dims.events.current_step.connect(self.viewer_timepoint_updated)

		if self.default == 'current' and self.display_current_checkbox:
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
		self.all_checkbox = QCheckBox('all')
		self.all_checkbox.stateChanged.connect(self.all_checkbox_state_changed)
		self.current_checkbox = QCheckBox('current')
		self.current_checkbox.stateChanged.connect(self.current_checkbox_state_changed)
		self.help_btn = QPushButton('?')
		self.help_btn.clicked.connect(self.help_btn_clicked)
		h_layout.addWidget(self.label)
		h_layout.addWidget(self.line_edit)
		h_layout.addWidget(self.all_checkbox)
		self.help_btn.setFixedWidth(20)
		if self.display_current_checkbox:
			h_layout.addWidget(self.current_checkbox)
		h_layout.addWidget(self.help_btn)
		self.layout().addLayout(h_layout)



		# add stretch
		self.layout().addStretch(1)


	def help_btn_clicked(self):

		'''
		help button clicked

		'''

		text_string = f'Specify integers and/or integer ranges, separated by commas. (e.g. 5-10, 12, 14, 17-19)'
		msg = QMessageBox()
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def viewer_timepoint_updated(self):

		'''
		viewer timepoint updated

		'''

		if self.current_checkbox.isChecked():
			self.line_edit.setText(f'{self.main_widget.current_t()}')


	def current_checkbox_state_changed(self):

		'''
		current checkbox state changed

		'''

		# if checking current then set line edit text
		if self.current_checkbox.isChecked():
			self.line_edit.setText(f'{self.main_widget.current_t()}')
			self.all_checkbox.setChecked(False)


		# if either checked disable line edit 
		self.line_edit.setEnabled(not self.current_checkbox.isChecked() and not self.all_checkbox.isChecked())


	def all_checkbox_state_changed(self):

		'''
		all checkbox state changed

		'''

		# if checking all then set text
		if self.all_checkbox.isChecked():
			self.line_edit.setText(f'{self.min_val}-{self.max_val}')
			self.current_checkbox.setChecked(False)


		# if either checked disable line edit 
		self.line_edit.setEnabled(not self.current_checkbox.isChecked() and not self.all_checkbox.isChecked())


	def set_range_bounds(self, min_val, max_val):

		'''
		sets range

		'''

		# set attributes
		self.min_val = min_val
		self.max_val = max_val

		# check all checkbox
		self.all_checkbox.setChecked(True)

		# set line edit text
		self.line_edit.setText(f'{self.min_val}-{self.max_val}')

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


	def parse_range(self):

		'''
		parse range

		'''

		# get timepoints text
		range_text = self.line_edit.text()

		# strip white space
		range_text = range_text.strip()

		if range_text == 'all':
			return list(range(self.min_val, self.max_val + 1))

		# separate based on comma
		vals = []
		elements = range_text.split(',')
		for element in elements:
			
			# can either be a range or a value
			if '-' in element:
				range_bounds = element.split('-')
				min_val, max_val = range_bounds[0], range_bounds[1]

				# convert to ints
				min_val, max_val = int(min_val), int(max_val)

				vals += list(range(min_val, max_val + 1))
			else:

				# single element
				vals.append(element)


		# convert to ints
		vals = [int(x) for x in vals]

		# remove duplicates
		vals = list(set(vals))

		# make sure all are valid
		invalid_timepoints = []
		for val in vals:
			if not (self.min_val <= val <= self.max_val):
				invalid_timepoints.append(val)
		
		if len(invalid_timepoints):
			text_string = f'Timepoint IDs: {invalid_timepoints} are invalid and will be removed!'
			msg = QMessageBox()
			msg.setText(text_string)
			msg.exec_()

		# only keep valid timepoints
		vals = [val for val in vals if val not in invalid_timepoints]
	

		# sort
		vals.sort()

		return vals