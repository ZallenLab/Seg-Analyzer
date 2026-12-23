from qtpy.QtWidgets import QHBoxLayout, QComboBox, QPushButton, \
							QWidget, QVBoxLayout, QMessageBox, QApplication, QDialog
from custom_widget import CustomWidget
from qtpy.QtCore import Qt


class WindowDisplayWidget(CustomWidget):

	'''
	widget to handle selecting different widgets to 
	display in separate windows

	'''

	def __init__(
		self,
		main_widget,
		windows_dict,
		title='Widgets',
		separator_above=True,
		display_title=False,
	):


		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above,
			display_title=display_title
		)

		# attributes
		self.windows_dict = windows_dict

		# windows
		self.windows = {}

		# setup ui
		self.ui()



	def ui(self):

		'''
		setup ui

		'''

		h_layout = QHBoxLayout()
		
		self.window_cbox = QComboBox()
		self.window_cbox.addItems(self.windows_dict.keys())

		self.help_btn = QPushButton('?')
		self.help_btn.setFixedWidth(20)
		self.help_btn.clicked.connect(self.help_btn_clicked)
		
		self.display_window_btn = QPushButton('Display Widget')
		self.display_window_btn.clicked.connect(self.display_window_btn_clicked)

		self.help_btn.setFixedWidth(20)
		self.display_window_btn.setFixedWidth(140)

		self.display_window_btn.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)

		h_layout.addWidget(self.window_cbox)
		h_layout.addWidget(self.help_btn)
		h_layout.addWidget(self.display_window_btn)

		self.layout().addLayout(h_layout)


	def help_btn_clicked(self):

		'''
		help button clicked

		'''

		msg = QMessageBox()

		# get config key value
		widget_name = self.window_cbox.currentText()
	
		# set text
		msg_text = f'{widget_name}: {self.main_widget.get_widget(widget_name).get_description()}'
		msg.setText(msg_text)
		msg.exec()


	def display_window(self, window_name):

		'''
		display window

		'''

		# create window if needed
		if window_name not in self.windows:
			# create window
			window = WindowWidget(
				main_widget=self.main_widget,
				widgets=self.windows_dict[window_name],
				title=window_name
			)

			self.windows[window_name] = window

		# show window
		self.windows[window_name].show()

		# bring to front
		self.windows[window_name].raise_()
		self.windows[window_name].activateWindow()

	def display_window_btn_clicked(self):

		'''
		display window button clicked

		'''

		# get window in combobox
		window_name = self.window_cbox.currentText()

		# display the window
		self.display_window(window_name)

	

class WindowWidget(QWidget):

	'''
	widget to display widget in a separate window

	'''

	def __init__(
		self,
		main_widget,
		widgets,
		title
	):

		super().__init__(main_widget)

		self.main_widget = main_widget
		self.widgets = widgets
		self.title = title

		self.setWindowFlags(Qt.Window) 

		# window title
		self.setWindowTitle(title)

		# layout
		self.layout = QVBoxLayout()
		self.setLayout(self.layout)

		# display widgets
		for widget in self.widgets:
			self.layout.addWidget(widget)


	def closeEvent(self, event):

		'''
		closing window
		
		'''

		self.close_all_child_windows(self)

		event.accept()

	def close_all_child_windows(self, parent):

		'''
		close child windows

		'''

		for child in parent.findChildren(QWidget):

			self.close_all_child_windows(child)

			if isinstance(child, QDialog) and child.isVisible():
				child.close()
