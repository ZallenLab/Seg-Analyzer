from qtpy.QtWidgets import QWidget, QVBoxLayout, QLabel

from separator_widget import SeparatorWidget


class CustomWidget(QWidget):

	def __init__(
		self,
		main_widget,
		title,
		display_title=True,
		set_contents_margin=True,
		separator_above=False
	):

		# parent constructor
		super().__init__()

		# store arguments
		self.main_widget = main_widget
		self.title = title
		self.display_title = display_title
		self.set_contents_margin = set_contents_margin
		self.separator_above = separator_above

		# set layout
		self.setLayout(QVBoxLayout())

		# set content margins
		if self.set_contents_margin:
			self.layout().setContentsMargins(0, 0, 0, 0)

		# separator above
		if self.separator_above:
			self.layout().addWidget(SeparatorWidget())

		# title label
		if self.display_title:
			title_label = QLabel(title)
			title_label.setStyleSheet('text-decoration: underline')
			self.layout().addWidget(title_label)

			self.title_label = title_label
	

	def _collections_updated(self):

		'''
		collections updated
	
		'''

		pass

	def _segmentation_corrected(self):

		'''
		called when segmentation is corrected

		'''

		pass


	def _viewer_timepoint_updated(self):

		'''
		called when viewer timepoint is updated

		'''

		pass

	def set_correction_mode_updated_state(self):

		'''
		set correction mode updated state

		'''

		pass

	def set_node_edge_updated_state(self):

		'''
		node-edge mode updated

		'''

		pass



	def set_initial_state(self):

		'''
		sets initial enabled state to be implemented by subclasses

		'''

		pass


	def set_data_loaded_state(self):

		'''
		sets state after data is loaded

		'''

		pass

	def set_tracking_updated_state(self):

		'''
		set state after tracking updated

		'''

		pass

	def get_description(self):

		'''
		description of widget

		'''

		description = 'No description provided.'

		return description
