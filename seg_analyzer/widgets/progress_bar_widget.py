from qtpy.QtWidgets import QProgressBar

import time

from custom_widget import CustomWidget


class ProgressBarWidget(CustomWidget):

	'''
	custom widget to for visualization options
	'''

	def __init__(
		self, 
		main_widget,
		title='Tracking',
		display_title=False,
		separator_above=True
	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			display_title=display_title,
			separator_above=separator_above
		)

		self.TIME_DELAY = .01

		self.ui()



	def ui(self):

		'''
		ui
		'''
	
		self.progress_bar = QProgressBar()
		self.progress_bar.setFormat('Progress Bar')
		self.layout().addWidget(self.progress_bar)



	def prepare(self, min_val, max_val, process):

		'''
		update progress bar
		'''

		# set minimum and maximum
		self.progress_bar.setMinimum(min_val)
		self.progress_bar.setMaximum(max_val)

		# set label
		self.progress_bar.setFormat(f'{process}')

		# set value to minimum value
		self.progress_bar.setValue(min_val)
		self.progress_bar.repaint() 



	def set_value(self, value):

		'''
		sets value
		'''

		# fixes bug where update not occuring
		time.sleep(self.TIME_DELAY)

		# set value
		self.progress_bar.setValue(value)


	def increment(self, text=None):

		'''
		sets value
		'''

		# fixes bug where update not occuring
		time.sleep(self.TIME_DELAY)

		# get current value
		current_value = self.progress_bar.value()

		# reset if done
		if current_value == self.progress_bar.maximum():
			self.reset()
			return

		# set text
		if text is not None:
			self.progress_bar.setFormat(text)

		# increment value
		self.progress_bar.setValue(current_value + 1)

		# repaint
		self.progress_bar.repaint() 



	def set_text(self, text):

		'''
		sets text
		'''
		# fixes bug where update not occuring
		time.sleep(self.TIME_DELAY)


		self.progress_bar.setFormat(text)
		self.progress_bar.repaint() 


	def reset(self):

		'''
		reset
		'''

		# fixes bug where update not occuring
		time.sleep(self.TIME_DELAY)

		# set progress bar to be full
		self.progress_bar.setMinimum(0)
		self.progress_bar.setMaximum(1)
		self.progress_bar.setFormat('Progress Bar')
		self.progress_bar.setValue(1)


		# update gui
		self.progress_bar.repaint()


