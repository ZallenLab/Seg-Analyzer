from qtpy.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, \
							QLabel, QMessageBox, QPushButton, QComboBox, QSpacerItem, \
							QSizePolicy, QDoubleSpinBox, QWidget, QCheckBox
from qtpy.QtCore import Qt

from configurations_dialog import ConfigurationsDialog
from seg_analyzer.core.metrics import metrics, metric_type_configs
from checkable_combobox_widget import CheckableComboBox

class AddCollectionDialog(QDialog):

	'''
	dialog box to add collection
	
	'''

	def __init__(self, main_widget, structure_type, metric_configs, parent=None):

		# parent constructor
		super().__init__(parent)

		# store main widget
		self.main_widget = main_widget
		self.structure_type = structure_type
		self.metric_configs = metric_configs

		# operators
		self.value_operators = ['<', '\u2264', '=', '\u2265', '>']
		self.percentile_operators = ['\u2264', '>']
		self.ranking_operators = ['highest', 'lowest']

		# set up ui
		self.ui()


		# update gui
		self.update_layouts()

	def get_parameters(self):

		'''
		validate and get parameters

		'''

		dialog_params = {
			'collection name': self.collection_name_line_edit.text(),
			'collection mode': self.mode_combo_box.currentText(),
			'source collection': self.collection_cbox.currentText(),
			'metric type': self.metric_selection_type_cbox.currentText(),
			'metric': self.metric_cbox.currentText(),
			'metric operator': self.metric_operator_combobox.currentText(),
			'metric threshold': self.metric_criteria_spinbox.value(),
			'metric threshold type': self.metric_criteria_type_cbox.currentText(),
			'time criteria': self.time_criteria_checkbox.isChecked(),
			'time operator': self.time_criteria_operator_combobox.currentText(),
			'time threshold': self.time_criteria_spinbox.value(),
			'metric configs': {k:v['value'] for k,v in self.metric_configs.items()},
			'homotypic': self.include_only_homotypic_strutucture_checkbox.isChecked(),
			'merge collections': self.merge_collections_selector.checkboxes_selected()
		}

		return dialog_params


	def toggle_layouts(self, layouts, hide):

		'''
		hide or show layouts

		'''

		# iterate through layouts
		for layout in layouts:

			# iterate through widgets in layout
			for i in range(layout.count()):

				# get widget
				item = layout.itemAt(i)
				widget = item.widget()
				
				# hide or show
				if widget is not None:
					
					if hide:
						widget.hide()
					else:
						widget.show()

	
	def update_layouts(self):

		'''
		updates all the dynamic layouts

		'''



		# hide all layouts
		self.toggle_layouts(self.dynamic_layouts, hide=True)

		# hide homotypic gui

		# show specific layouts based on mode
		mode = self.mode_combo_box.currentText()

		if mode == 'empty':
			self.toggle_layouts([self.empty_layout], hide=False)
		elif mode == 'all structures':
			self.toggle_layouts([self.all_structures_layout], hide=False)
		elif mode == 'from structure selector':
			self.toggle_layouts([self.selected_structures_layout], hide=False)
			self.update_from_structure_selector_gui()
		elif mode == 'metric criteria':
			self.update_from_metric_criteria_gui()
			self.update_collections_cbox(self.structure_type)
		elif mode == 'from cell collection':
			self.toggle_layouts([self.source_collection_layout, self.homotypic_layout], hide=False)
			self.update_from_collection_gui('cell')
	
		elif mode == 'from edge collection':
			self.toggle_layouts([self.source_collection_layout, self.homotypic_layout], hide=False)
			self.update_from_collection_gui('edge')
		elif mode == 'from node collection':
			self.toggle_layouts([self.source_collection_layout, self.homotypic_layout], hide=False)
			self.update_from_collection_gui('node')
		elif mode == 'merge':
			self.toggle_layouts([self.merge_layout], hide=False)

		# adjust size
		self.adjustSize()


	def time_criteria_checkbox_state_changed(self):

		'''
		time criteria state changed

		'''

		# toggle time criteria layout
		self.toggle_layouts([self.time_criteria_layout], hide=not self.time_criteria_checkbox.isChecked())




	def update_from_metric_criteria_gui(self):

		'''
		update from metric criteria gui

		'''

		# show layouts
		self.toggle_layouts([self.source_collection_layout, self.metric_type_layout, self.metric_layout, self.metric_criteria_layout], hide=False)

		# get metric type
		metric_type = self.metric_selection_type_cbox.currentText()

		# toggle time layout based on metric
		self.toggle_layouts([self.time_criteria_layout], hide=metric_type != 'per timepoint')

		# toggle time
		if metric_type == 'per timepoint':
			self.toggle_layouts([self.time_criteria_layout], hide=not self.time_criteria_checkbox.isChecked())

		# update time criteria
		self.time_criteria_checkbox.hide()
		if metric_type == 'per timepoint':
			self.time_criteria_checkbox.show()

		# update metric cbox
		self.update_metric_cbox()


	def update_from_structure_selector_gui(self):

		'''
		update from structure selector gui

		'''

		structure_ids, id_type = self.main_widget.get_widget(f'{self.structure_type.capitalize()} Selector').ids_selected()

		text = f'Selected {self.structure_type.capitalize()} ID Type: {id_type}\n'
		text += f'Selected {self.structure_type.capitalize()} ID(s): ' 
		text += 'all' if structure_ids == "all" else str(len(structure_ids)) + f' {self.structure_type}s'

		self.selected_structures_label.setText(text)


	def ui(self):

		'''
		set up ui

		'''

		# set window title
		self.setWindowTitle(f'Create {self.structure_type.capitalize()} Collection')
		
		# set layout
		self.setLayout(QVBoxLayout())

		# collection name
		h_layout = QHBoxLayout()
		self.collection_name_line_edit = QLineEdit()
		self.collection_name_line_edit.setAlignment(Qt.AlignCenter)
		h_layout.addWidget(QLabel('New Collection Name:'))
		h_layout.addWidget(self.collection_name_line_edit)
		self.layout().addLayout(h_layout)

	

		# combobox for modes
		h_layout = QHBoxLayout()
		self.mode_combo_box = QComboBox()
		self.mode_combo_box.setFixedWidth(200)
		modes = ['empty', 'all structures', 'from structure selector', 'metric criteria', 'merge']
		if self.structure_type == 'edge':
			modes += ['from cell collection', 'from node collection']
		elif self.structure_type == 'node':
			modes += ['from cell collection', 'from edge collection']
		elif self.structure_type == 'cell':
			modes += ['from edge collection', 'from node collection']
		self.mode_combo_box.addItems(['empty'] + sorted(mode for mode in modes if mode != 'empty'))
		self.mode_combo_box.currentTextChanged.connect(lambda current_text: self.mode_cbox_text_changed(current_text))
		self.mode_help_btn = QPushButton('?')
		self.mode_help_btn.setFixedWidth(20)
		self.mode_help_btn.clicked.connect(self.mode_help_btn_clicked)
		label = QLabel('Mode:')
		label.setFixedWidth(45)
		h_layout.addWidget(label)
		h_layout.addWidget(self.mode_combo_box)
		h_layout.addWidget(self.mode_help_btn)
		h_layout.addWidget(QWidget())
		self.layout().addLayout(h_layout)

		self.source_collection_layout = QHBoxLayout()
		self.collection_label = QLabel('Source Collection:')
		self.collection_label.setFixedWidth(130)
		self.collection_cbox = QComboBox()
		self.source_collection_layout.addWidget(self.collection_label)
		self.source_collection_layout.addWidget(self.collection_cbox)
		self.layout().addLayout(self.source_collection_layout)


		# checkbox for include
		self.homotypic_layout = QHBoxLayout()
		self.include_only_homotypic_strutucture_checkbox = QCheckBox('include only homotypic structures')
		self.homotypic_layout.addWidget(self.include_only_homotypic_strutucture_checkbox)
		self.homotypic_checkbox_help_btn = QPushButton('?')
		self.homotypic_checkbox_help_btn.setFixedWidth(20)
		self.homotypic_layout.addWidget(self.homotypic_checkbox_help_btn)
		self.homotypic_checkbox_help_btn.clicked.connect(self.homotypic_checkbox_help_btn_clicked)
		self.layout().addLayout(self.homotypic_layout)
		


		# currently selected structures
		self.selected_structures_layout = QHBoxLayout()
		self.selected_structures_label = QLabel()
		self.selected_structures_layout.addWidget(self.selected_structures_label)
		self.layout().addLayout(self.selected_structures_layout)


		# metric selection type
		self.metric_type_layout = QHBoxLayout()
		self.metric_selection_type_label = QLabel('Metric Type:')
		self.metric_selection_type_cbox = QComboBox()
		self.metric_selection_type_label.setFixedWidth(80)
		self.metric_selection_type_cbox.setFixedWidth(200)
		self.time_criteria_checkbox = QCheckBox('Time Criteria')
		# time criteria is optional so it is off by default. it is meaningless with a 
		# single timepoint so disable it. the dialog is created each time a collection
		# is added so this always reflects the currently loaded dataset
		single_timepoint = self.main_widget.seg.num_timepoints() <= 1
		self.time_criteria_checkbox.setChecked(False)
		self.time_criteria_checkbox.setEnabled(not single_timepoint)
		if single_timepoint:
			self.time_criteria_checkbox.setToolTip('Time criteria are not available for a dataset with a single timepoint.')
		self.time_criteria_checkbox.stateChanged.connect(self.time_criteria_checkbox_state_changed)
		self.metric_type_layout.addWidget(self.metric_selection_type_label)
		self.metric_type_layout.addWidget(self.metric_selection_type_cbox)
		self.metric_type_layout.addWidget(self.time_criteria_checkbox)
		self.metric_type_layout.addWidget(QWidget())
		self.layout().addLayout(self.metric_type_layout)


		self.metric_layout = QHBoxLayout()
		self.metric_label = QLabel('Metric:')
		self.metric_label.setFixedWidth(55)
		self.metric_cbox = QComboBox()
		self.metric_configs_btn = QPushButton('Metric Configurations')
		self.metric_configs_btn.clicked.connect(self.metric_configs_btn_clicked)
		self.metric_configs_btn.setFixedWidth(150)
		self.metric_layout.addWidget(self.metric_label)
		self.metric_layout.addWidget(self.metric_cbox)
		self.metric_layout.addWidget(self.metric_configs_btn)
		self.layout().addLayout(self.metric_layout)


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


		self.metric_selection_type_cbox.addItems(['per timepoint', 'per lifetime'])
		self.metric_selection_type_cbox.currentTextChanged.connect(self.metric_selection_type_cbox_text_changed)


		# metric criteria
		self.metric_criteria_layout = QHBoxLayout()
		self.metric_criteria_label = QLabel('Metric Criteria:')
		self.metric_operator_combobox = QComboBox()
		self.metric_operator_combobox.addItems(self.value_operators)
		self.metric_criteria_type_cbox = QComboBox()
		self.metric_criteria_type_cbox.addItems(['value', 'percentile', 'ranking'])
		self.metric_criteria_type_cbox.currentTextChanged.connect(self.metric_criteria_type_cbox_current_text_changed)
		self.metric_criteria_spinbox = QDoubleSpinBox()
		self.metric_criteria_spinbox.setDecimals(3)       
		self.metric_criteria_spinbox.setRange(-1e12, 1e12) 
		self.metric_criteria_spinbox.setAlignment(Qt.AlignCenter)
		self.metric_criteria_spinbox.setKeyboardTracking(False) 

		self.metric_criteria_label.setFixedWidth(95)
		self.metric_operator_combobox.setFixedWidth(120)
		self.metric_criteria_type_cbox.setFixedWidth(115)
		
		self.metric_criteria_layout.addWidget(self.metric_criteria_label)
		self.metric_criteria_layout.addWidget(self.metric_operator_combobox) 
		self.metric_criteria_layout.addWidget(self.metric_criteria_spinbox)
		self.metric_criteria_layout.addWidget(self.metric_criteria_type_cbox)
		self.layout().addLayout(self.metric_criteria_layout)


		# time criteria
		self.time_criteria_layout = QHBoxLayout()
		self.time_criteria_label = QLabel('Time Criteria:')
		self.time_criteria_operator_combobox = QComboBox()
		self.time_criteria_operator_combobox.addItems(self.value_operators)
		self.time_criteria_spinbox = QDoubleSpinBox()
		self.time_criteria_spinbox.setDecimals(3)       
		self.time_criteria_spinbox.setRange(0, 1e12) 
		self.time_criteria_spinbox.setKeyboardTracking(False) 
		self.time_criteria_spinbox.setAlignment(Qt.AlignCenter)
		self.time_criteria_units_combobox = QComboBox()
		self.time_criteria_units_combobox.addItems(['timepoints'])
		self.time_criteria_spinbox.setDecimals(0)

		# default to at least 1 timepoint (< 0 timepoints never matches anything)
		self.time_criteria_operator_combobox.setCurrentText('\u2265')
		self.time_criteria_spinbox.setValue(1)


		self.time_criteria_label.setFixedWidth(95)
		self.time_criteria_operator_combobox.setFixedWidth(70)

		self.time_criteria_layout.addWidget(self.time_criteria_label)
		self.time_criteria_layout.addWidget(self.time_criteria_operator_combobox)
		self.time_criteria_layout.addWidget(self.time_criteria_spinbox)
		self.time_criteria_layout.addWidget(self.time_criteria_units_combobox)

		self.layout().addLayout(self.time_criteria_layout)


		self.empty_layout = QHBoxLayout()
		self.empty_layout.addWidget(QWidget())
		self.layout().addLayout(self.empty_layout)
		self.all_structures_layout = QHBoxLayout()
		self.all_structures_layout.addWidget(QWidget())
		self.layout().addLayout(self.all_structures_layout)


		# merge layout
		self.merge_layout = QHBoxLayout()
		self.merge_label = QLabel('Collections:')
		self.merge_label.setFixedWidth(90)
		self.merge_collections_selector = CheckableComboBox(item_text='collection')
		collection_names = sorted(self.main_widget.seg.collections[self.structure_type].keys())
		all_collection_name = f'all {self.structure_type}s'
		if all_collection_name in collection_names:
			collection_names.remove(all_collection_name)
			collection_names = [all_collection_name] + collection_names
		self.merge_collections_selector.addItems(collection_names)
		self.merge_layout.addWidget(self.merge_label)
		self.merge_layout.addWidget(self.merge_collections_selector)
		self.layout().addLayout(self.merge_layout)



		# keep track of all layout that can be hidden
		self.dynamic_layouts = [
			self.empty_layout,
			self.all_structures_layout,
			self.source_collection_layout, 
			self.selected_structures_layout, 
			self.metric_type_layout, 
			self.metric_layout, 
			self.metric_criteria_layout,
			self.time_criteria_layout,
			self.homotypic_layout,
			self.merge_layout
		]




		# update and cancel buttons
		btn_layout = QHBoxLayout()
		self.update_btn = QPushButton("Create Collection")
		self.cancel_btn = QPushButton("Cancel")
		btn_layout.addWidget(self.update_btn, 75)
		btn_layout.addWidget(self.cancel_btn, 20)

		self.layout().addLayout(btn_layout)

		self.update_btn.setStyleSheet("""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		self.cancel_btn.setStyleSheet("""
			QPushButton {
			    background-color: #573b3b;
			}
			QPushButton:hover {
			    background-color: #6e4d4d;
			}
		""") 

		# callbacks
		self.update_btn.clicked.connect(self.accept)
		self.cancel_btn.clicked.connect(self.reject)

		self.layout().addStretch(1)


	def homotypic_checkbox_help_btn_clicked(self):

		'''
		homotypic help button clicked

		'''

		message = 'If selected, only includes structures with homotypic boundaries. (e.g. if creating an edge collection from a cell collection, then only edges whose incident cells all belong to the cell collection will be included).'

		msg = QMessageBox()
		msg.setText(message)
		msg.exec()
			

	def mode_help_btn_clicked(self):

		'''
		mode help button clicked

		'''

		# get mode type
		mode = self.mode_combo_box.currentText()

		if mode == 'all structures':
			message = f'Creates a collection containing all {self.structure_type}s in the segmentation. {self.structure_type.capitalize()}s can be removed manually later.'
		elif mode == 'empty':
			message = f'Creates an empty collection containing no {self.structure_type}s. {self.structure_type.capitalize()}s can be added manually later.'
		elif mode == 'from cell collection':
			message = f'Creates a collection containing {self.structure_type}s adjacent to the cells in the source collection.'
		elif mode == 'from edge collection':
			message = f'Creates a collection containing {self.structure_type}s adjacent to the edges in the source collection.'
		elif mode == 'from node collection':
			message = f'Creates a collection containing {self.structure_type}s adjacent to the nodes in the source collection.'
		elif mode == 'from structure selector':
			message = f'Creates a collection containing the {self.structure_type}s currently selected in the Structure Selector Widget.'
		elif mode == 'merge':
			message = f'Creates a collection containing all {self.structure_type}s from the selected collections.'
		elif mode == 'metric criteria':
			message = f'Creates a collection containing only the {self.structure_type}s that meet the specified metric criteria.'

		msg = QMessageBox()
		msg.setText(message)
		msg.exec()
			

	def metric_criteria_type_cbox_current_text_changed(self):

		'''
		metric criteria changed
	
		'''

		# get metric criteria
		metric_criteria_type = self.metric_criteria_type_cbox.currentText()

		# clear metric operator and populate
		self.metric_operator_combobox.clear()

		if metric_criteria_type in ['value']:
			self.metric_operator_combobox.addItems(self.value_operators)
			self.metric_criteria_spinbox.setRange(-1e12, 1e12)
			self.metric_criteria_spinbox.setDecimals(3)
		elif metric_criteria_type in ['percentile']:
			self.metric_operator_combobox.addItems(self.percentile_operators)
			self.metric_criteria_spinbox.setRange(0, 100)
			self.metric_criteria_spinbox.setDecimals(3)
		elif metric_criteria_type in ['ranking']:
			self.metric_operator_combobox.addItems(self.ranking_operators)
			self.metric_criteria_spinbox.setRange(1, 1e12)
			self.metric_criteria_spinbox.setDecimals(0)
	

	def metric_configs_btn_clicked(self):

		'''
		metric configs button clicked

		'''

		# get metric and structure
		metric_name = self.metric_cbox.currentText()
		metric_type = self.metric_selection_type_cbox.currentText()

		# get all valid config keys
		config_keys = sorted(metrics[metric_type][self.structure_type][metric_name]['configs'] + metric_type_configs[metric_type])

		# instantiate and display a configurations dialog
		configurations_dialog = ConfigurationsDialog(
			main_widget=self.main_widget,
			title=f'Metric Configurations - {metric_name}',
			configs=self.metric_configs,
			config_keys_to_display=config_keys,
			dataset_names=[self.main_widget.current_dataset_name],
			parent=self
		)

		# display dialog
		configurations_dialog.display()




	def local_threshold_type_cbox_text_changed(self):

		'''
		local threshold type text changed

		'''	

		# get local threshold type
		threshold_type = self.local_threshold_type_cbox.currentText()

		# change operators
		prev_operator = self.local_operator_combobox.currentText()
		self.local_operator_combobox.clear()
		if threshold_type == 'ranking':
			self.local_operator_combobox.addItems(self.ranking_operators)
		else:
			self.local_operator_combobox.addItems(self.value_operators)

			# reset operator
			if prev_operator in self.value_operators:
				self.local_operator_combobox.setCurrentText(prev_operator)


	def global_threshold_type_cbox_text_changed(self):

		'''
		local threshold type text changed

		'''	

		# get local threshold type
		threshold_type = self.global_threshold_type_cbox.currentText()

		# change operators
		prev_operator = self.global_operator_combobox.currentText()
		self.global_operator_combobox.clear()
		if threshold_type == 'ranking':
			self.global_operator_combobox.addItems(self.ranking_operators)
		else:
			self.global_operator_combobox.addItems(self.value_operators)

			# reset operator
			if prev_operator in self.value_operators:
				self.global_operator_combobox.setCurrentText(prev_operator)


	def metric_selection_type_cbox_text_changed(self):

		'''
		metric selection type text changed
	
		'''

		# update gui
		self.update_from_metric_criteria_gui()


	def update_metric_cbox(self):

		'''
		update metric cbox

		'''

		# get metric type
		metric_type = self.metric_selection_type_cbox.currentText()

		# update metric combox
		self.metric_cbox.clear()
		metric_names = sorted(metrics[metric_type][self.structure_type].keys())
		self.metric_cbox.addItems(metric_names)
		



	def update_from_collection_gui(self, structure=''):

		'''
		update from collection gui

		'''

		# update collections combobox
		self.update_collections_cbox(structure=structure)
	

	def update_collections_cbox(self, structure):

		'''
		update collections combobox

		'''

		# ignore if structure is invalid
		if structure not in self.main_widget.seg.collections:
			return

		# clear all collections
		self.collection_cbox.clear()

		# add collections
		collection_names = sorted(self.main_widget.seg.collections[structure].keys())

		# make sure all collection name is first
		all_collection_name = f'all {structure}s'
		if all_collection_name in collection_names:
			collection_names.remove(all_collection_name)
			collection_names = [all_collection_name] + collection_names

		# add collection names
		self.collection_cbox.addItems(collection_names)

		# set active collection to all structures
		self.collection_cbox.setCurrentText(f'all {structure}s')

	
	def mode_cbox_text_changed(self, current_text):

		'''
		mode text changed

		'''

		# update visible layouts
		self.update_layouts()


	def display(self):

		'''
		display

		'''

		# show the dialog
		result_flag = self.exec()

		return result_flag == QDialog.Accepted
	
		