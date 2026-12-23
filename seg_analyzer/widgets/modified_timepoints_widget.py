from qtpy.QtWidgets import QStackedWidget, QComboBox, QLabel, QFormLayout, QLineEdit, QHBoxLayout
from qtpy.QtCore import Qt

from separator_widget import SeparatorWidget
from custom_widget import CustomWidget

from seg_analyzer.core import utils


class ModifiedTimepointsWidget(CustomWidget):

	'''
	stacked custom widget to update configurations

	'''

	def __init__(
		self, 
		main_widget,
		title='Modified Timepoints',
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

		
		# setup ui
		self.ui()

	def ui(self):

		'''
		setup ui

		'''

		h_layout = QHBoxLayout()
		self.tracking_label = QLabel('segmentation updated without retracking:')
		self.tracking_line_edit = QLineEdit()
		self.tracking_line_edit.setReadOnly(True)
		self.tracking_line_edit.setAlignment(Qt.AlignCenter)   
		h_layout.addWidget(self.tracking_label)
		h_layout.addWidget(self.tracking_line_edit)
		self.layout().addLayout(h_layout)


		h_layout = QHBoxLayout()
		self.binary_segmentation_label = QLabel('binary segmentation modified without clicking enter to process:')
		self.binary_segmentation_line_edit = QLineEdit()
		self.binary_segmentation_line_edit.setReadOnly(True)
		self.binary_segmentation_line_edit.setAlignment(Qt.AlignCenter)   
		h_layout.addWidget(self.binary_segmentation_label)
		h_layout.addWidget(self.binary_segmentation_line_edit)
		self.layout().addLayout(h_layout)

		h_layout = QHBoxLayout()
		self.node_edge_label = QLabel('binary segmentation corrected without updating node-edge:')
		self.node_edge_line_edit = QLineEdit()
		self.node_edge_line_edit.setReadOnly(True)
		self.node_edge_line_edit.setAlignment(Qt.AlignCenter)   
		h_layout.addWidget(self.node_edge_label)
		h_layout.addWidget(self.node_edge_line_edit)
		self.layout().addLayout(h_layout)

		self.line_edit_widgets = {
			'tracking':self.tracking_line_edit,
			'binary segmentation':self.binary_segmentation_line_edit,
			'node edge': self.node_edge_line_edit
		}


		# add stretch
		self.layout().addStretch(1)

	def reset(self):

		'''
		reset all line edits 
	
		'''

		self.tracking_line_edit.setText('')
		self.binary_segmentation_line_edit.setText('')
		self.node_edge_line_edit.setText('')


	def update(self):

		'''
		update modified timepoints label

		'''

		# if seg doesnt exist then hide
		if self.main_widget.seg is None:
			self.reset()
			return

		# initialize display text
		txt = ''

		# iterate through modified timepoints
		for modified_type, data in self.main_widget.seg.modified_timepoints.items():

			# dont show if none
			if len(data) == 0:
				self.line_edit_widgets[modified_type].setText('')
				continue

			# extract timepoints
			timepoints = sorted(data)	

			# convert to compressed range string
			timepoints = utils.compress_integer_list(timepoints)

			self.line_edit_widgets[modified_type].setText(timepoints)

		# dont show tracking if one timepoint
		self.tracking_label.setVisible(self.main_widget.num_timepoints() > 1)
		self.tracking_line_edit.setVisible(self.main_widget.num_timepoints() > 1)
	



	def _segmentation_corrected(self):

		'''
		segmentation corrected

		'''

		self.update()



	def set_data_loaded_state(self):

		'''
		set data loaded state

		'''

		
		self.update()


	def set_node_edge_updated_state(self):

		'''
		node-edge mode state

		'''

		self.update()

	def set_tracking_updated_state(self):

		'''
		tracking updated state

		'''

		self.update()



