from qtpy.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox, QPushButton, QMessageBox
from qtpy.QtCore import Qt

from checkable_combobox_widget import CheckableComboBox
from custom_widget import CustomWidget


class CollectionSelectorWidget(CustomWidget):

	'''
	widget for collection selection	

	'''

	def __init__(
		self,
		main_widget,
		title='Collection Selector',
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

	
		# setup ui
		self.ui()

		# layout
		self.layout().setContentsMargins(0, 0, 0, 0) 

	
	def ui(self):

		'''
		set up ui
	
		'''

		h_layout = QHBoxLayout()
		self.collections_label = QLabel('Collections:')
		self.collections_combobox = CheckableComboBox(item_text='collection')
		self.collections_combobox.connect_data_changed_callback(self.collections_combobox_data_changed)
		self.select_all_collections_cbox = QCheckBox('all')
		self.select_all_collections_cbox.clicked.connect(self.select_all_collections_cbox_clicked)
		self.collections_combobox.setMinimumWidth(200)
		h_layout.addWidget(self.collections_label, 10)
		h_layout.addWidget(self.collections_combobox, 80)
		h_layout.addWidget(self.select_all_collections_cbox, 10)
		self.layout().addLayout(h_layout)


		# add stretch
		self.layout().addStretch(1)



	def collections_combobox_data_changed(self):

		'''
		data changed callback

		'''


		# if all checkbox is selected but not all are actually selected then uncheck all
		if self.select_all_collections_cbox.isChecked() and (self.collections_combobox.num_items_checked() != self.collections_combobox.num_checkboxes()):
			self.select_all_collections_cbox.setChecked(False)



	def num_collections(self):

		'''
		returns number of collections available

		'''

		return self.collections_combobox.num_checkboxes()


	def update(
		self, 
		dataset_names, 
		structure, 
		prev_selected_collections=None
	):

		'''
		update collections combobox

			- for all dataset names only show collections that are common

		'''


		# reset dataset selector
		self.collections_combobox.reset()


		# do nothing if no datasets are selected
		if len(dataset_names) == 0:
			return


		# ignore empty structure
		if structure == '':
			return

		# iterate through datasets and keep only collections
		# that are common to all the datasets
		common_collection_names = []
		for i, dataset_name in enumerate(dataset_names):

			# get dataset seg object
			dataset_seg = self.main_widget.datasets[dataset_name]['seg']

			# make sure seg object is not none
			if dataset_seg is None:
				continue

			# get collection names for specific structure
			dataset_collection_names = list(dataset_seg.collections[structure].keys())


			# include all for first to allow logic to work
			if i == 0:
				common_collection_names = dataset_collection_names
			else:
				# keep only common names
				common_collection_names = list(set(common_collection_names) & set(dataset_collection_names))

		# sorted
		common_collection_names = sorted(common_collection_names, key=str.lower)

		# place all structures collection first
		if f'all {structure}s' in common_collection_names:
			common_collection_names.remove(f'all {structure}s')
			common_collection_names = [f'all {structure}s'] + common_collection_names


		# all collection names
		self.collections_combobox.addItems(common_collection_names)

		# select all or current
		if self.select_all_collections_cbox.isChecked():
			self.collections_combobox.check_all_boxes()
		else:

			# check previous collections
			if prev_selected_collections is not None:
				collections_to_select = []
				for collection_name in prev_selected_collections:
					if collection_name in common_collection_names:
						collections_to_select.append(collection_name)
				self.select_collections(collections_to_select)


	def select_collections(self, collection_names):

		'''
		select collections

		'''

		self.collections_combobox.check_items(collection_names)




	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''

		# update datasets combobox
		self.update_collections_combobox()




	def collections_selected(self):

		'''
		returns list of selected collections
	
		'''

		return sorted(self.collections_combobox.checkboxes_selected(), key=str.lower)

	def num_collections_selected(self):

		'''
		num datasets selected

		'''

		return len(self.collections_selected())



	def disable(self):

		'''
		disable

		'''

		self.set_enabled(False)

	def enable(self):

		'''
		enable

		'''

		self.set_enabled(True)


	def set_enabled(self, enable):

		'''
		set enable

		'''

		self.collections_combobox.setEnabled(enable)
		self.select_all_collections_cbox.setEnabled(enable)
		self.collections_label.setEnabled(enable)

	def select_all_collections_cbox_clicked(self):

		'''
		select all collections

		'''

		# if check then check all boxes
		# otherwise just select current
		if self.select_all_collections_cbox.isChecked():

			# check all boxes
			self.collections_combobox.check_all_boxes()
		else:

			# uncheck boxes but suppress the signal to uncheck the all box
			# because it was already done
			self.collections_combobox.uncheck_all_boxes()

			# update text
			self.collections_combobox.update_text()




	def reset(self):

		'''
		reset

		'''

		self.collections_combobox.reset()

