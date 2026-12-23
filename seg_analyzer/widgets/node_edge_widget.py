from qtpy.QtWidgets import QHBoxLayout, QLabel, QPushButton, \
							QLineEdit, QCheckBox, QMessageBox, QComboBox
from qtpy.QtCore import Qt
from qtpy.QtGui import QGuiApplication, QIcon
from os.path import join, abspath, dirname, exists

from textwrap import dedent

from seg_analyzer.core import utils
from custom_widget import CustomWidget
from integer_range_line_edit import IntegerRangeLineEdit


class NodeEdgeWidget(CustomWidget):

	'''
	custom widget for node-edge

	'''

	def __init__(
		self, 
		main_widget,
		title='Node Edge',
		display_title=False
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title
		)

		# ui
		self.ui()

	def get_description(self):

		'''
		description of widget

		'''

		description = 'Tools to compute the node-edge segmentation.'

		return description
	
	##########
	### UI ###
	##########
	
	def ui(self):

		'''
		sets up ui

		'''


		# timepoint selector
		self.timepoint_selector = IntegerRangeLineEdit(
			label='Timepoints',
			main_widget=self.main_widget
		)
		self.layout().addWidget(self.timepoint_selector)	
	

		h_layout = QHBoxLayout()
		self.compute_node_edge_btn = QPushButton('Compute Node-Edge Segmentation')
		self.compute_node_edge_btn.clicked.connect(self.compute_node_edge_btn_clicked)

		self.keyboard_shortcuts_button = QPushButton()
		self.keyboard_shortcuts_button.clicked.connect(self.keyboard_shortcuts_button_clicked)
		icon = QIcon(join(dirname(abspath(__file__)), '..','icons', 'keyboard_shortcut_icon.png'))
		self.keyboard_shortcuts_button.setIcon(icon)
		self.keyboard_shortcuts_button.setToolTip('Keyboard Shortcuts')

		h_layout.addWidget(self.compute_node_edge_btn, 90)
		h_layout.addWidget(self.keyboard_shortcuts_button, 10)
		self.layout().addLayout(h_layout)


		self.compute_node_edge_btn.setStyleSheet(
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


	

	def set_tracking_updated_state(self):

		pass
		

	def set_initial_state(self):

		'''
		sets initial state

		'''

		self.compute_node_edge_btn.setEnabled(False)
		self.timepoint_selector.setEnabled(False)
	

	def set_data_loaded_state(self):

		'''
		sets data loaded state

		'''

		self.timepoint_selector.setEnabled(True)
		self.timepoint_selector.set_range_bounds(1, self.main_widget.num_timepoints())
		self.compute_node_edge_btn.setEnabled(self.main_widget.is_data_processed())



	def compute_node_edge_btn_clicked(self):

		'''
		signal for when compute node-edge button is clicked

		'''


		# get timepoint ids
		timepoint_ids = self.timepoint_selector.parse_range()

		# warn the user
		msg_box = QMessageBox()
		msg_box.setIcon(QMessageBox.Question)
		msg_box.setWindowTitle('Compute Node-Edge Segmentation')
		msg_box.setText(f'Are you sure you want to recompute the node-edge segmentation for the following timepoints? \n\n{timepoint_ids}\n\nThis can potentially undo any corrections you made in those timepoints.')
		msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
		msg_box.setDefaultButton(QMessageBox.No)
		response = msg_box.exec()
		if response == QMessageBox.No:
			return

		# compute node-edge segmentation
		self.compute_node_edge_segmentation(
			timepoint_ids=timepoint_ids
		)

		# turn on node-edge mode
		self.main_widget.node_edge_mode_checkbox.setChecked(True)


	def keyboard_shortcuts_button_clicked(self):

		'''
		list available keyboard shortcuts
		'''

		msg = QMessageBox()
		msg.setIcon(QMessageBox.Information)
		msg.setText(dedent("""
				To edit the node-edge segmentation, make sure 'Segmentation Corrections' is checked and you're on the node-edge layer. 
				
				- Move node: hold 'M', click and drag node
				- Collapse edge to node: hold 'C', click edge where you want the new node
				- Delete edge: hold 'D', click edge
				- Add edge: hold 'A', click and drag to create edge
				- Expand node (by cells): hold 'X', click on the two cells that you want the new edge between
				- Expand node (by nodes): hold 'N', place 2 points where you want the new nodes
				- Undo: press 'Shift'+'Z'
					 
				Further details available in the User Guide!
			""").strip())
		msg.exec()
		return


	def compute_node_edge_segmentation(self, timepoint_ids):

		'''
		compute node-edge segmentation

		'''

		# recompute node-edge
		self.main_widget.seg.compute_node_edge_segmentation(
			timepoint_ids=timepoint_ids,
			track=self.main_widget.tracking_mode(),
			progress_bar=True
		)

		# display node-edge segmentation
		self.main_widget.display_binary_segmentation(source='compute node-edge button clicked')
		self.main_widget.display_instance_segmentation(source='compute node-edge button clicked')
		self.main_widget.display_node_edge_segmentation(source='compute node-edge button clicked')

		# notify user
		timepoint_ids_string = ",".join([str(x) for x in timepoint_ids])
		msg = QMessageBox()
		msg.setText(f'Recomputed Node-Edge for the following timepoints: {timepoint_ids_string}.')
		msg.exec()
