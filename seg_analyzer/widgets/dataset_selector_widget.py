from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox, QPushButton, QMessageBox
from qtpy.QtCore import Qt

from checkable_combobox_widget import CheckableComboBox
from custom_widget import CustomWidget


class DatasetSelectorWidget(CustomWidget):

	'''
	widget for dataset selection	

	'''

	def __init__(
		self,
		main_widget,
		only_processed=False,
		title='Dataset Selector',
		separator_above=False,
		display_title=False

	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above, 
			display_title=display_title
		)

		# if true then only displays processed datasets
		self.only_processed = only_processed

	
		# setup ui
		self.ui()

		# layout
		self.layout().setContentsMargins(0, 0, 0, 0) 

	
	def ui(self):

		'''
		set up ui
	
		'''
		h_layout = QHBoxLayout()
		self.dataset_combobox = CheckableComboBox(item_text='dataset')
		self.dataset_combobox.connect_data_changed_callback(self.dataset_combobox_data_changed)
		self.select_all_datasets_cbox = QCheckBox('all')
		self.select_all_datasets_cbox.clicked.connect(self.select_all_datasets_cbox_clicked)
		self.select_current_dataset_cbox = QCheckBox('current')
		self.select_current_dataset_cbox.setChecked(True)
		self.dataset_combobox.disable()
		self.select_current_dataset_cbox.stateChanged.connect(self.select_current_dataset_cbox_state_changed)
		datasets_label = QLabel('Datasets:')
		datasets_label.setFixedWidth(65)
		self.select_all_datasets_cbox.setFixedWidth(50)
		self.select_current_dataset_cbox.setFixedWidth(75)
		h_layout.addWidget(datasets_label)
		h_layout.addWidget(self.dataset_combobox)
		h_layout.addWidget(self.select_all_datasets_cbox)
		h_layout.addWidget(self.select_current_dataset_cbox)
		self.layout().addLayout(h_layout)


		# add stretch
		self.layout().addStretch(1)



	def dataset_combobox_data_changed(self):

		'''
		data changed callback

		'''


		# if all checkbox is selected but not all are actually selected then uncheck all
		if self.select_all_datasets_cbox.isChecked() and (self.dataset_combobox.num_items_checked() != self.dataset_combobox.num_checkboxes()):
			self.select_all_datasets_cbox.setChecked(False)



	def num_datasets(self):

		'''
		returns number of datasets available

		'''

		return self.dataset_combobox.num_checkboxes()


	def update_datasets_combobox(self):

		'''
		update datasets combobox

		'''

		# reset dataset selector
		self.dataset_combobox.reset()

		# remove datasets that are not processed
		dataset_names = sorted([dataset_name for dataset_name in self.main_widget.datasets.keys() if self.main_widget.datasets[dataset_name]['seg'] is not None], key=str.lower)

		# add dataset
		self.dataset_combobox.addItems(dataset_names)

		# select all or current
		if self.select_all_datasets_cbox.isChecked():
			self.dataset_combobox.check_all_boxes()

		if self.select_current_dataset_cbox.isChecked():
			if self.main_widget.current_dataset_name in self.dataset_combobox.get_all_items():
				self.dataset_combobox.check_item(self.main_widget.current_dataset_name)



	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''

		# update datasets combobox
		self.update_datasets_combobox()



	def select_dataset(self, dataset_name):

		'''
		select dataset

		'''

		self.dataset_combobox.check_item(self.main_widget.current_dataset_name)


	def datasets_selected(self):

		'''
		returns list of selected datasets
	
		'''

		return sorted(self.dataset_combobox.checkboxes_selected(), key=str.lower)


	def num_datasets_selected(self):

		'''
		num datasets selected

		'''

		return len(self.datasets_selected())


	def select_current_dataset_cbox_state_changed(self):

		'''
		select current dataset cbox state changed

		'''

		# if current is checked then uncheck all
		# and select current

		# enable combobox
		self.dataset_combobox.enable()

		if self.select_current_dataset_cbox.isChecked():

			# uncheck all button
			self.select_all_datasets_cbox.setChecked(False)

			# uncheck all boxes
			self.dataset_combobox.uncheck_all_boxes()

			# check current dataset
			if self.main_widget.current_dataset_name is not None:
				self.dataset_combobox.check_item(self.main_widget.current_dataset_name)

			# disable combobox
			self.dataset_combobox.disable()



	def select_all_datasets_cbox_clicked(self):

		'''
		select all datasets

		'''


		# if check then check all boxes
		# otherwise just select current
		if self.select_all_datasets_cbox.isChecked():

			# unselect current
			self.select_current_dataset_cbox.setChecked(False)

			# check all boxes
			self.dataset_combobox.check_all_boxes()
		else:

			# uncheck boxes but suppress the signal to uncheck the all box
			# because it was already done
			self.dataset_combobox.uncheck_all_boxes()

			# update text
			self.dataset_combobox.update_text()




	def reset(self):

		'''
		reset

		'''

		self.dataset_combobox.reset()



