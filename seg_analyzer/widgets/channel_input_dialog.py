from qtpy.QtWidgets import QDialog, QFormLayout, QDialogButtonBox, QComboBox


class ChannelInputDialog(QDialog):
   

    def __init__(self, num_channels):
    
        super().__init__()

        self.num_channels = num_channels
      
        self.setWindowTitle("Segmentation Channel")

        # Create a form layout
        layout = QFormLayout(self)

        # Create line edits for channels
        self.segmentation_channel_cbox = QComboBox(self)


        # add options
        num_channel_options = [str(x + 1) for x in range(self.num_channels)]
        self.segmentation_channel_cbox.addItems(num_channel_options)


        # Add widgets to the form layout
        layout.addRow("Segmentation Channel:", self.segmentation_channel_cbox)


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
            'segmentation channel': int(self.segmentation_channel_cbox.currentText()),
        }