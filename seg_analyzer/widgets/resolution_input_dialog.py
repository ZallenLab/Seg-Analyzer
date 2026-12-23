
from qtpy.QtWidgets import QDialog, QFormLayout, QLineEdit, QDialogButtonBox
from qtpy.QtCore import Qt


class ResolutionInputDialog(QDialog):
   

    def __init__(
        self, 
        configs, 
        include_time=True,
        parent=None
    ):
    
        super().__init__(parent)

        # store main widget
        self.configs = configs
        self.include_time = include_time

        self.setWindowTitle("Image Resolution")

        # Create a form layout
        layout = QFormLayout(self)

        # Create line edits for xy and t resolutions
        self.xy_input = QLineEdit(self)

        # align text in center
        self.xy_input.setAlignment(Qt.AlignCenter)

        # population with configs
        xy_res = '' if configs['data_specs']['xy_res'] is None else str(configs['data_specs']['xy_res'])
        self.xy_input.setText(xy_res)

        # Add widgets to the form layout
        layout.addRow("xy (\u03bcm)", self.xy_input)

        if self.include_time:
            self.t_input = QLineEdit(self)
            self.t_input.setAlignment(Qt.AlignCenter)
            t_res = '' if configs['data_specs']['t_res'] is None else str(configs['data_specs']['t_res'])
            self.t_input.setText(t_res)
            layout.addRow('t (s)', self.t_input)

        # Dialog buttons (OK and Cancel)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        # Add buttons to the layout
        layout.addRow(self.buttons)


    def get_values(self):
    
        '''
        return resolution values in dictionary

        '''
       
        return {
            'xy': self.xy_input.text(),
            't': self.t_input.text() if self.include_time else 1
        }