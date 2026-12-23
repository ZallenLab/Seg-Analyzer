from qtpy.QtWidgets import QFrame

class SeparatorWidget(QFrame):

	def __init__(self):

		# call parent constructor
		super().__init__()


		self.setFrameShape(QFrame.HLine)
		self.setFrameShadow(QFrame.Sunken)
		self.setStyleSheet('background-color: rgb(0,0,0)')  
		self.setLineWidth(1)
