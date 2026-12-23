import skimage.io as io
import numpy as np
import torchvision.transforms as transforms
import os
import warnings

from torch.utils.data import Dataset


class Stack(Dataset):

    def __init__(
        self, 
        raw_data=None, 
        path=None, 
        device='cpu', 
        progress_bar_widget=None, 
        transforms=transforms.Compose([transforms.ToTensor()]),
        display_progress_bar=False
    ):

        self.raw_data = raw_data
        self.path = path
        self.transforms = transforms
        self.device = device
        self.progress_bar_widget=progress_bar_widget
        self.display_progress_bar=display_progress_bar

    def eval_mode(self):
        #Convert data type
        self.timepoint = self.timepoint.astype(np.float32) 
        
        #Make dimensions a power of two
        if len(self.shape) == 3:
            row_buffer = Stack.next_dim_up(self.shape[1]) - self.shape[1]
            col_buffer = Stack.next_dim_up(self.shape[2]) - self.shape[2]   
            self.timepoint = np.pad(self.timepoint, ((0,row_buffer), (0,col_buffer)))
        elif len(self.shape) ==2:
            row_buffer = Stack.next_dim_up(self.shape[0]) - self.shape[0]
            col_buffer = Stack.next_dim_up(self.shape[1]) - self.shape[1]   
            self.timepoint = np.pad(self.timepoint, ((0,row_buffer), (0,col_buffer)))
        
        #Normalize
        self.timepoint = self.timepoint/np.max(self.timepoint)
        
        #Swap axes
        self.timepoint = self.timepoint[:,:, None]

        #Transform to torch
        self.timepoint= self.transforms(self.timepoint)
        
        #Add new axis 
        self.timepoint = self.timepoint[:, None, :, :]
        
        #transfer to device
        self.timepoint.to(self.device)
        
        return self.timepoint
    
    def predict(self, model, timepoint_indices=None, save_path=None):


        '''
        predict

        '''

        self.shape = self.raw_data.shape
        
        if len(self.shape) == 2: 
            print('Predicting...')
            timepoint_number = 0
            self.timepoint = io.imread(self.path)
            self.timepoint = self.eval_mode()
            this_prediction = model(self.timepoint)
            this_prediction = this_prediction[:, : , :self.shape[0], :self.shape[1]]
            if save_path is not None:
                self.save_timepoint(this_prediction, timepoint_number, save_path)
           
        elif len(self.shape) == 3:
            prediction = []

            # if no timepoint indices provided then
            # predict every timepoint
            if timepoint_indices is None:
                timepoint_indices = np.arange(len(self.raw_data))

            # prepare progress bar
            if self.display_progress_bar:
                self.progress_bar_widget.prepare(
                    min_val=0,
                    max_val=len(self.raw_data)+1,
                    process=f'Compute Binary Segmentation Prediction'
                )

            # iterate through timepoints
            for timepoint_id, timepoint in enumerate(self.raw_data, start=1):

                # dont iterate through timepoints not in indices
                if timepoint_id-1 not in timepoint_indices:
                    continue

                # update progress bar
                if self.display_progress_bar:
                    self.progress_bar_widget.set_value(timepoint_id)
                    self.progress_bar_widget.set_text(f'Compute Binary Segmentation Prediction (Timepoint {timepoint_id}/{len(self.raw_data)})')
                
                # get timepoint
                self.timepoint = timepoint
                self.timepoint = self.eval_mode()

                # predict using model
                this_prediction = model(self.timepoint)

                # process prediction
                this_prediction = this_prediction[:, : , :self.shape[1], :self.shape[2]]
                prediction_timepoint = this_prediction.detach().numpy()[0, 0, :, :]
             
                # append prediction
                prediction.append(prediction_timepoint)

                if save_path is not None:
                    self.save_timepoint(this_prediction, timepoint_number, save_path)

            # reset progress bar
            if self.display_progress_bar:
                self.progress_bar_widget.reset()

        return np.array(prediction)
                
    def save_timepoint(self, prediction, timepoint_number, save_path):
        warnings.filterwarnings("ignore")

        if not os.path.exists(save_path):
            os.makedirs(save_path)
        
        timepoint = prediction.detach().numpy()[0, 0, :, :]

        io.imsave(save_path+"/timepoint_"+str(timepoint_number)+".tif", timepoint)

    @staticmethod
    def next_dim_up(dimension):
        power = 0
        value = 2**power
        while value < dimension:
            power += 1
            value = 2**power
        return value
    