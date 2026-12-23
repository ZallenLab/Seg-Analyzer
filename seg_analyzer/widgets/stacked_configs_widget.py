from qtpy.QtWidgets import QStackedWidget, QComboBox, QLabel, QFormLayout
from qtpy.QtCore import Qt

from custom_widget import CustomWidget
from configs_widget import ConfigsWidget


class StackedConfigsWidget(CustomWidget):

	'''
	stacked custom widget to update configurations

	'''

	def __init__(
		self, 
		main_widget,
		config_categories,
		title='Dataset Configurations',
		display_title=True,
		separator_above=False
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title,
			separator_above=separator_above
		)

		# arguments
		self.config_categories = config_categories

		# form layout
		form_layout = QFormLayout()
		form_layout.setFormAlignment(Qt.AlignLeft)
  
  		# label
		config_category_label = QLabel('Configuration Category:')

		# combobox to select configuration category
		self.config_category_cbox = QComboBox()

		# add to form layout
		form_layout.addRow(config_category_label, self.config_category_cbox)
	
		# set up signaling
		self.config_category_cbox.currentIndexChanged.connect(self.config_category_index_changed)

		# create stacked widget
		self.stacked_widget =  QStackedWidget()


		# add all config categories
		for config_category in self.config_categories:

			# create config widget for category
			configs_widget = ConfigsWidget(
				main_widget=self.main_widget,
				config_category=config_category,
				title='',
				display_title=False,
			)

			# add to stacked widget
			self.stacked_widget.addWidget(configs_widget)

			# add to combobox
			self.config_category_cbox.addItem(' '.join(config_category.split('_')) + "     ")

		
		
		# add to layout
		self.layout().addLayout(form_layout)
		self.layout().addWidget(self.stacked_widget)



	def set_initial_state(self):

		'''
		initial state of widget on data load

		'''

		self.config_category_cbox.setEnabled(False)

		# disable update button for configs
		for i in range(self.stacked_widget.count()):
			widget = self.stacked_widget.widget(i)
			widget.update_config_btn.setEnabled(False)
			widget.config_value_line_edit.setEnabled(False)
			widget.config_value_combobox.setEnabled(False)
			widget.config_value_int_spinbox.setEnabled(False)
			widget.config_value_float_spinbox.setEnabled(False)
			widget.config_key_combobox.setEnabled(False)


	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''

		self.config_category_cbox.setEnabled(True)

		# update currently displayed configs
		self.update_currently_displayed_config()


		# enable update button for configs
		for i in range(self.stacked_widget.count()):
			widget = self.stacked_widget.widget(i)
			widget.update_config_btn.setEnabled(True)
			widget.config_value_line_edit.setEnabled(True)
			widget.config_value_combobox.setEnabled(True)
			widget.config_value_int_spinbox.setEnabled(True)
			widget.config_value_float_spinbox.setEnabled(True)
			widget.config_key_combobox.setEnabled(True)



	def update_currently_displayed_config(self):

		'''
		update currently displayed config

		'''

		# get current widget
		current_configs_widget = self.stacked_widget.currentWidget()

		# update value
		current_configs_widget.display_current_config_value()


	def config_category_index_changed(self, cbox_index):

		'''
		sets current widget

		'''

		self.stacked_widget.setCurrentIndex(cbox_index)

		# update displayed config when changing config category
		self.update_currently_displayed_config()



		





