from qtpy.QtWidgets import QPushButton, QMessageBox, QHBoxLayout, QLabel, QSpinBox, QComboBox
from qtpy.QtGui import QIcon
from textwrap import dedent

from custom_widget import CustomWidget
from integer_range_line_edit import IntegerRangeLineEdit
from skimage.morphology import skeletonize
import numpy as np

from os.path import join, abspath, dirname, exists
from os import listdir, mkdir



class InstanceSegmentationWidget(CustomWidget):

	'''
	custom widget for instance segmentation

	'''

	def __init__(
		self, 
		main_widget,
		title='Instance Segmentation',
		display_title=False
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title
		)


		self.setup_ui()

	def get_description(self):

		'''
		description of widget

		'''

		description = 'Tools to compute the instance segmentation.'

		return description

	
	##########
	### UI ###
	##########
	
	def setup_ui(self):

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

		self.compute_instance_segmentation_btn = QPushButton('Compute Instance Segmentation')
		self.compute_instance_segmentation_btn.clicked.connect(self.compute_instance_segmentation_btn_clicked)

		self.compute_instance_segmentation_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		
		self.keyboard_shortcuts_btn = QPushButton()
		icon = QIcon(join(dirname(abspath(__file__)), '..', 'icons', 'keyboard_shortcut_icon.png'))
		self.keyboard_shortcuts_btn.setIcon(icon)
		self.keyboard_shortcuts_btn.setToolTip('Keyboard Shortcuts')
		self.keyboard_shortcuts_btn.clicked.connect(self.keyboard_shortcuts_button_clicked)
		
		h_layout.addWidget(self.compute_instance_segmentation_btn, 90)
		h_layout.addWidget(self.keyboard_shortcuts_btn, 10)

		self.layout().addLayout(h_layout)

		# add stretch
		self.layout().addStretch(1)

	
	

	def set_initial_state(self):

		'''
		sets initial state

		'''

		self.timepoint_selector.setEnabled(False)
		self.compute_instance_segmentation_btn.setEnabled(False)


	def set_data_loaded_state(self):

		'''
		sets data loaded state

		'''

		self.timepoint_selector.setEnabled(True)
		self.timepoint_selector.set_range_bounds(1, self.main_widget.num_timepoints())
		self.compute_instance_segmentation_btn.setEnabled(True)



	def keyboard_shortcuts_button_clicked(self):

		'''
		list available keyboard shortcuts
		'''

		msg = QMessageBox()
		msg.setIcon(QMessageBox.Information)
		msg.setText(dedent("""
				Select cells to display in the instance segmentation from any layer. If node-edge mode is on, also displays selected cells' nodes and edges.
				
				- Add/remove structure: double left click
				- Return to default view (all cells): double right click
				- Add/remove multiple structures: hold shift, click and drag
									 
				Further details available in the User Guide!
			""").strip())
		msg.exec()
		return


	def compute_instance_segmentation(self):

		'''
		compute instance segmentation
	
		'''


		# get current dataset name
		current_dataset_name = self.main_widget.current_dataset_name

		#  must provide a binary segmentation
		if not self.main_widget.layer_exists('binary segmentation'):

			msg = QMessageBox()
			msg.setText(f'A binary segmentation must exist in order to compute the instance segmentation!')
			msg.exec()
			return False

		# get timepoint ids
		timepoint_ids = self.timepoint_selector.parse_range()

		# warn the user if the instance segmentation already exists
		if self.main_widget.layer_exists('instance segmentation'):
			msg_box = QMessageBox()
			msg_box.setIcon(QMessageBox.Question)
			msg_box.setWindowTitle('Compute Instance Segmentation')
			msg_box.setText(f'Are you sure you want to recompute the instance segmentation for the following timepoints? \n\n{timepoint_ids}\n\nThis will also recompute the node-edge segmentation and tracking for those timepoints (if they exist), which can undo any node-edge corrections you made.')
			msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
			msg_box.setDefaultButton(QMessageBox.No)
			response = msg_box.exec()
			if response == QMessageBox.No:
				return False
	

		# if seg doesnt exist then initialize the seg object
		# otherwise call the same function to update from binary segmentation correction
		if self.main_widget.datasets[current_dataset_name]['seg'] is None:

			# its possible user made changes to binary segmentation
			# via painting/erasing so current binary segmentation in layer
			# should be saved and stored in dictionary
			# save function saves from dictionary and not layer so make sure 
			# to store get data from layer and store in dictionary first

			# skeletonize all
			b_seg = []
			for b_seg_t in self.main_widget.get_layer('binary segmentation').data:
				b_seg.append(skeletonize(b_seg_t).astype(np.uint8))

			self.main_widget.datasets[current_dataset_name]['binary segmentation'] = np.array(b_seg)
			self.main_widget.save_binary_segmentation() 


			# create instance segmentation
			seg = self.main_widget.initialize_seg(
				name=current_dataset_name,
				input_segmentation_type='binary',
				timepoint_ids=timepoint_ids,
				segmentation=np.array(b_seg),
				binary_segmentation=np.array(b_seg),
				annotations=self.main_widget.datasets[self.main_widget.current_dataset_name]['annotations'],
				raw_data=self.main_widget.datasets[current_dataset_name]['raw']
			)

			# re update binary segmentation from the instance segmentation
			seg.update_binary_segmentation(
				timepoint_ids=timepoint_ids
			)

			
			# set seg object
			self.main_widget.datasets[self.main_widget.current_dataset_name]['seg'] = seg
			self.main_widget.seg = seg

			# if instance segmentation didnt exist then should write
			# the image to working directory for faster loading in the future
			# save as individual images
			seg.save_instance_segmentation()

			# set data loaded state
			self.main_widget.set_widgets_data_loaded_state()


			return True
		
		else:

			# call main widget function to update instance segmentation from binary
			self.main_widget.update_instance_segmentation_from_binary_segmentation(
				timepoint_ids=timepoint_ids
			)


	def compute_instance_segmentation_btn_clicked(self):

		'''
		compute instance segmentation button clicked

		'''

		# compute instance segmentation
		flag = self.compute_instance_segmentation()

		# not computed
		if not flag:
			return

		# re display binary, instance, node-edge segmentation
		self.main_widget.display_binary_segmentation()
		self.main_widget.display_instance_segmentation(source='compute instance segmentation')
		if self.main_widget.node_edge_mode():
			self.main_widget.display_node_edge_segmentation(source='compute instance segmentation')

		msg = QMessageBox()
		msg.setText(f'Instance segmentation successfully computed!')
		msg.exec()

