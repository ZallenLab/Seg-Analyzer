from qtpy.QtWidgets import QComboBox, QStyledItemDelegate
from qtpy.QtGui import QPalette, QFontMetrics, QStandardItem
from qtpy.QtCore import QEvent, Qt, QCoreApplication


class CheckableComboBox(QComboBox):

    # Subclass Delegate to increase item height
    class Delegate(QStyledItemDelegate):
        def sizeHint(self, option, index):
            size = super().sizeHint(option, index)
            size.setHeight(20)
            return size


    def __init__(
        self,
        item_text='item',
        item_type='string',
        display_num_selected=False,
        display_num_selected_text='',
        *args, 
        **kwargs
    ):

        super().__init__(*args, **kwargs)

        # store item text
        self.item_text = item_text
        self.item_type = item_type
        self.display_num_selected = display_num_selected
        self.display_num_selected_text = display_num_selected_text

        # Make the combo editable to set a custom text, but readonly
        self.setEditable(True)
        self.lineEdit().setReadOnly(True)
        # Make the lineedit the same color as QPushButton
        qApp = QCoreApplication.instance()
        palette = qApp.palette()
        palette.setBrush(QPalette.Base, palette.button())
        self.lineEdit().setPalette(palette)

        # Use custom delegate
        self.setItemDelegate(CheckableComboBox.Delegate())

        # Update the text when an item is toggled
        self.model().dataChanged.connect(self.update_text)

        # Hide and show popup when clicking the line edit
        self.lineEdit().installEventFilter(self)
        self.closeOnLineEditClick = False

        # Prevent popup from closing when clicking on an item
        self.view().viewport().installEventFilter(self)

        # keep track of items checks so dont need to iterate through always
        self.items_checked = set()


    def connect_data_changed_callback(self, callback_func):

        '''
        connect data changed callback
    
        '''

        self.model().dataChanged.connect(callback_func)


    def reset(self):

        '''
        resets
    
        '''

        self.model().clear()

        # reset items checked
        self.items_checked = set()

        # update text
        self.update_text()


    def disable(self):

        '''
        disable combobox

        '''

        # disable line edit
        self.setEnabled(False)


    def enable(self):

        '''
        enable combobox

        '''

        self.setEnabled(True)


    def resizeEvent(self, event):
        # Recompute text to elide as needed
        self.update_text()
        super().resizeEvent(event)
        

    def eventFilter(self, object, event):

        if object == self.lineEdit():

            # gets here if hovering over line edit

            if event.type() == QEvent.MouseButtonRelease:
                if self.closeOnLineEditClick:
                    self.hidePopup()
                else:
                    self.showPopup()
                return True
            return False

        if object == self.view().viewport():

            # gets here if hovering over dropdown
            
            if event.type() == QEvent.MouseButtonRelease:

                index = self.view().indexAt(event.pos())
                item = self.model().item(index.row())

                # check or uncheck item based on state
                if item.checkState() == Qt.Checked:
                    self.uncheck_item(item.text())
                else:
                    self.check_item(item.text())

                return True

        return False


    def showPopup(self):
        super().showPopup()
        # When the popup is displayed, a click on the lineedit should close it
        self.closeOnLineEditClick = True


    def hidePopup(self):

        super().hidePopup()
        # Used to prevent immediate reopening when clicking on the lineEdit
        self.startTimer(100)
        # Refresh the display text when closing
        self.update_text()


    def timerEvent(self, event):
        # After timeout, kill timer, and reenable click on line edit
        self.killTimer(event.timerId())
        self.closeOnLineEditClick = False


    def update_text(self):

        '''
        Update text displayed

        '''


        # if no items are checked then 
        if self.num_items_checked() == 0:
            self.lineEdit().setText(f'{self.model().rowCount()} {self.item_text}(s)')
            return

        # display number of selected 
        if self.display_num_selected:
            self.lineEdit().setText(f'{self.num_items_checked()} {self.display_num_selected_text}')
            return


        # sort items
        if self.item_type == 'string':
            items = sorted(list(self.items_checked))
        elif self.item_type == 'int':
            items = sorted(self.items_checked, key=int)
        elif self.item_type == 'int -':
            items = sorted([item.split(' - ')[0] for item in self.items_checked], key=int)

    
        # convert to list of ints, sort, and convert back to strings
        text = ", ".join(items)

        # Compute elided text (with "...")
        #metrics = QFontMetrics(self.lineEdit().font())
        #elidedText = metrics.elidedText(text, Qt.ElideRight, self.lineEdit().width())
    
        self.lineEdit().setText(text)


    def num_items_checked(self):

        '''
        gets number of items checked

        '''

        return len(self.items_checked)


    def num_checkboxes(self):

        '''
        returns number of checkboxes

        '''

        return self.model().rowCount()


    def get_all_items(self):

        '''
        get all items
        
        '''

        items = []
        for i in range(self.model().rowCount()):
            text = self.model().item(i).text()
            items.append(text)
        return items
    

    def get_item_statuses(self):

        '''
        get status of all items in dictionary
        '''

        status = {}
        for i in range(self.model().rowCount()):
            text = self.model().item(i).text()
            checked = self.model().item(i).checkState() == Qt.Checked
            status[text] = checked
        return status
    

    def item_checked(self, label):

        '''
        gets status of item

        '''

        # get item from label
        label = str(label)

        index = self.get_all_items().index(label)

        # return whether item is checked
        return self.model().item(index).checkState() == Qt.Checked
    

    def addItem(self, text, data=None):
        item = QStandardItem()
        item.setText(text)
        if data is None:
            item.setData(text)
        else:
            item.setData(data)
        item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
        item.setData(Qt.Unchecked, Qt.CheckStateRole)
        self.model().appendRow(item)


    def addItems(self, texts, datalist=None):

        for i, text in enumerate(texts):
            try:
                data = datalist[i]
            except (TypeError, IndexError):
                data = None
            self.addItem(text, data)

        # update text
        self.update_text()



    def currentData(self):
        
        # Return the list of selected items data
        res = []
        for i in range(self.model().rowCount()):
            if self.model().item(i).checkState() == Qt.Checked:
                res.append(self.model().item(i).data())
        return res
    

    def all_items_checked(self):

        '''
        true if all items are checked

        '''
        
        return self.num_items_checked() == self.num_checkboxes()

    def no_items_checked(self):

        '''
        return true if no items are checked

        '''

        return len(self.items_checked) == 0


    def check_all_boxes(self):

        '''
        check all boxes
        '''

        # block signals
        self.model().blockSignals(True)

        # iterate through items
        for i in range(self.model().rowCount()):
            item = self.model().item(i)

            # if not checked, check and add to list
            if item.checkState() != Qt.Checked:
                self.check_item(item.text())

        # unblock the signals
        self.model().blockSignals(False)

        # emit the data changed signals
        index = self.model().index(0,0)
        self.model().dataChanged.emit(index, index)


    def uncheck_all_boxes(self):

        '''
        uncheck all boxes

        '''

         # block signals
        self.model().blockSignals(True)

        # need to copy items checks since modifying it
        for item_label in self.items_checked.copy():
            self.uncheck_item(item_label)

        # unblock the signals
        self.model().blockSignals(False)

        # emit the data changed signals
        index = self.model().index(0,0)
        self.model().dataChanged.emit(index, index)


    def check_item(self, label):

        '''
        check a specific item

        '''

        # make sure label exists
        if str(label) not in self.get_all_items():
            return

         # remove items from items checked set
        self.items_checked.add(label)
        
        # get index of item and uncheck item
        index = self.get_all_items().index(str(label))
        self.model().item(index).setCheckState(Qt.Checked)

        # add to items checked
        self.items_checked.add(label)


    def check_items(self, items):

        '''
        check multiple items
    
        '''

        for item in items:
            self.check_item(item)
 

    def uncheck_item(self, label):

        '''
        uncheck a specific item

        '''

        # remove item from items checked
        self.items_checked.remove(label)
  
        # get index of item and uncheck item
        index = self.get_all_items().index(str(label))
        self.model().item(index).setCheckState(Qt.Unchecked)


    def checkboxes_selected(self):

        '''
        gets checkboxes selected

        '''
 
        return list(self.items_checked)
