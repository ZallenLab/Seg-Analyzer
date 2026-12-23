from qtpy.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, \
							QFileDialog, QInputDialog, QMessageBox, QLineEdit, QDialog, QComboBox, QStyle
from qtpy.QtCore import Qt, QSize
from qtpy.QtGui import QFont

import napari
import tifffile as tif
import numpy as np
import yaml
import copy
import pickle
import shutil

from os import mkdir, rename, remove, rmdir, listdir
from os.path import exists, join, isdir, dirname
from skimage import io
from pathlib import Path

from custom_widget import CustomWidget
from resolution_input_dialog import ResolutionInputDialog
from channel_input_dialog import ChannelInputDialog
from seg_analyzer.core import utils


class DataLoaderWidget(CustomWidget):

	def __init__(
		self,
		main_widget,
		title='Data Loading',
		separator_above=False,
		display_title=False

	):

		# parent constructor
		super().__init__(
			main_widget=main_widget,
			title=title,
			separator_above=separator_above, 
			display_title=display_title
		)

		self.suppress_dataset_combobox_text_changed = False

		# whether loading, changing, and removing datasets is locked
		self.dataset_controls_locked = False

		# setup ui
		self.setup_ui()



	################################
	###### UI setup functions ######
	################################


	def setup_ui(self):

		'''
		setup ui

		'''

		# load data
		h_layout = QHBoxLayout()
		self.load_data_btn = QPushButton('Load Dataset(s)')
		self.load_data_btn.clicked.connect(self.load_data_btn_clicked)
		self.load_data_help_btn = QPushButton('?')
		self.load_data_help_btn.clicked.connect(self.load_data_help_btn_clicked)
		self.load_data_help_btn.setFixedWidth(20)
		h_layout.addWidget(self.load_data_btn)
		h_layout.addWidget(self.load_data_help_btn)
		self.layout().addLayout(h_layout)

		h_layout = QHBoxLayout()
		self.current_dataset_combobox = QComboBox()
		self.current_dataset_combobox.currentTextChanged.connect(self.current_dataset_combobox_text_changed)
		self.remove_dataset_btn = QPushButton()
		self.remove_dataset_btn.clicked.connect(self.remove_dataset_btn_clicked)
		self.remove_dataset_btn.setToolTip('Remove Dataset')
		icon = self.style().standardIcon(QStyle.SP_DialogCancelButton)
		self.remove_dataset_btn.setIcon(icon)
		h_layout.addWidget(QLabel('Current Dataset:'), 20)
		h_layout.addWidget(self.current_dataset_combobox, 70)
		h_layout.addWidget(self.remove_dataset_btn, 10)
		self.layout().addLayout(h_layout)

		self.load_data_btn.setStyleSheet(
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


	def set_current_dataset(self, dataset_name):

		'''
		set current dataset

		'''

		self.current_dataset_combobox.setCurrentText(dataset_name)

	def load_data_help_btn_clicked(self):

		'''
		adjust segmentation help button clicked

		'''


		text_string = f'If the directory selected contains a raw.tif file, then just that one dataset will be loaded. Otherwise, it will search the immediate subdirectories of the selected directory \
						and load each one that contains a raw.tif file (batch loading).'
		msg = QMessageBox(self)
		msg.setTextFormat(Qt.RichText)
		msg.setText(text_string)
		msg.exec_()


	def remove_dataset_btn_clicked(self):

		'''
		remove dataset button clicked

		'''


		# make sure dataset exists
		if self.main_widget.current_dataset_name is None:
			return

		# ask user to confirm
		reply = QMessageBox.question(
			self, 
			'Question', 
			f'Are you sure you want to remove the dataset: {self.main_widget.current_dataset_name} ?',
			QMessageBox.Yes | QMessageBox.No, 
			QMessageBox.No
		)

		if reply == QMessageBox.No:
			return
		
		# get dataset name
		dataset_name = self.main_widget.current_dataset_name
		
		# remove
		self.remove_dataset(dataset_name)


	def remove_all_datasets(self):

		'''
		remove all datasets

		'''
		
		while len(self.main_widget.datasets) > 0:
			self.remove_dataset(self.main_widget.current_dataset_name)


	def remove_dataset(self, dataset_name):

		'''
		remove dataset

		'''

		print(f'closing dataset - {dataset_name}')

		# if a raw layer already exists then just set to timepoint 1 to 
		# avoid some issues
		self.main_widget.set_viewer_to_timepoint(1)

		# clean up previous dataset if corrections made without updating
		if self.main_widget.datasets[dataset_name]['seg'] is not None:
			
			# track untracked timepoints
			if self.main_widget.datasets[dataset_name]['seg'].num_timepoints() > 1:
				timepoints = self.main_widget.datasets[dataset_name]['seg'].get_modified_timepoints('tracking')
				print(f'modified timepoints (tracking): {timepoints}')
				self.main_widget.datasets[dataset_name]['seg'].track(timepoints=timepoints)

			# computed node-edge for modified timepoints
			timepoints = self.main_widget.datasets[dataset_name]['seg'].get_modified_timepoints('node edge')
			print(f'modified timepoints (node-edge): {timepoints}')
			self.main_widget.datasets[dataset_name]['seg'].compute_node_edge_segmentation(timepoint_ids=timepoints)

		# delete dataset from dict 
		del self.main_widget.datasets[dataset_name]

		# update dataset combobox
		dataset_names = sorted(self.main_widget.loaded_dataset_names())
		self.current_dataset_combobox.clear()  
		self.current_dataset_combobox.addItems(dataset_names)

		# if no dataset
		if len(self.main_widget.datasets) == 0:
			self.main_widget.current_dataset_name = None
			self.main_widget.seg = None
			self.main_widget.configs = None
			self.main_widget.remove_all_layers()
			self.main_widget.set_widgets_initial_state()

		# update display
		self.main_widget.get_widget('Modified Timepoints').update()


	def current_dataset_combobox_text_changed(self):

		'''
		current dataset combobox text changed

		'''

		if self.suppress_dataset_combobox_text_changed:
			return

		# get current dataset name
		current_dataset_name = self.current_dataset_combobox.currentText()

		if current_dataset_name == '':
			return

		# update current dataset
		self.update_current_dataset()


	def set_dataset_controls_locked(self, locked):

		'''
		locks/unlocks loading, changing, and removing datasets
			- locked while a binary segmentation prediction or preview is open

		'''

		self.dataset_controls_locked = locked

		self.load_data_btn.setEnabled(not locked)
		self.current_dataset_combobox.setEnabled(not locked)
		self.remove_dataset_btn.setEnabled(not locked)


	def set_initial_state(self):

		'''
		initial state of widget on data load

		'''

		self.load_data_btn.setEnabled(not self.dataset_controls_locked)


	def set_data_loaded_state(self):

		'''
		state when data is loaded

		'''

		self.load_data_btn.setEnabled(not self.dataset_controls_locked)




	def load_configs(self, working_directory):

		'''
		handles logic to load configs

			- if local configs exists, takes loaded configs and modifies all 
			values to be those value in local configs if exists
			- otherwise load configs from default configs

		'''

		# get path to local configs in dataset folder
		local_configs_path = join(
			working_directory, 
			'configs.yml'
		)

		# always load default configs and then update with configs from local configs if it exists
		default_configs = self.main_widget.load_default_configs()

		# if local configs doesnt exist then copy default configs
		if not exists(local_configs_path):

			# use loaded configs as local configs
			local_configs = default_configs

			# set working directory
			local_configs['data_specs']['working_directory'] = working_directory

			# set dataset name to empty string
			local_configs['data_specs']['dataset_name'] = ''

		else:

			# local configs exists so load it but need to add/remove and categories
			# and keys that were modified in the default configs

			# dictionary to store local configs
			local_configs = {}

			# load the local configs
			with open(local_configs_path, 'r') as config_file:
				local_loaded_configs = yaml.safe_load(config_file)
			
			# iterate through default configs 
			# because these represent the valid configs in default configs
			# and only keep if in loaded configs
			for config_category, configs_dict in default_configs.items():

				# copy config category dict
				local_configs[config_category] = configs_dict

				# if config category doesnt exist then dont need to do anything
				# just keep all default values
				if config_category not in local_loaded_configs:
					continue

				# iterate through configs and keep value if exists in local loaded configs
				for config_key, config_val in configs_dict.items():
					if config_key in local_loaded_configs[config_category]:		
						local_configs[config_category][config_key] = local_loaded_configs[config_category][config_key]

		# set working directory to dataset directory
		local_configs['data_specs']['working_directory'] = working_directory

		# save configs
		self.save_configs(
			working_directory=working_directory, 
			configs_dict=local_configs
		)

		return local_configs


	def save_configs(
		self, 
		working_directory,
		configs_dict
	):

		'''
		save configs

		'''

		# get path to local configs
		local_configs_path = join(
			working_directory,
			'configs.yml'
		)

		# save configs to yml file 
		with open(local_configs_path, 'w') as outfile:
			yaml.dump(
				configs_dict, 
				outfile, 
				default_flow_style=False
			)


	def load_data_btn_clicked(self):

		'''
		load data button clicked

		'''

		# ask user for dataset directory
		dataset_directory = str(QFileDialog.getExistingDirectory(self, "Select Dataset Directory"))


		# dont load dataset if directory is empty
		if dataset_directory == '':
			return

		# if dataset directory contains a raw.tif  file then just load that
		# directory. Otherwise search through all subdirectories to load
		dir_contents = listdir(dataset_directory)

		dataset_dirs = []
		if 'raw.tif' in dir_contents:
			dataset_dirs.append(dataset_directory)
		else:
			sub_dirs = [join(dataset_directory, dir_name) for dir_name in dir_contents if isdir(join(dataset_directory, dir_name))]
			for sub_dir in sub_dirs:
				sub_dir_contents = listdir(sub_dir)
				if 'raw.tif' in sub_dir_contents:
					dataset_dirs.append(sub_dir)


		# no datasets dirs found
		if len(dataset_dirs) == 0:
			msg = QMessageBox(self)
			msg.setText('Aborting load. The directory loaded must either contain a raw.tif, or subdirectories that contain a raw.tif.')
			msg.exec()
			return


		# load all datasets
		messages = []
		for dataset_dir in dataset_dirs:
			flag, message = self.load_dataset(dataset_dir)
			messages.append(f'{Path(dataset_dir).name}: {message}')

		# complete message
		msg = QMessageBox(self)
		msg.setText('\n'.join(messages))
		msg.exec()
	

	def dimensions_dialog(
		self, 
		data_name,
		data_shape,
		valid_dimensions
	):

		'''
		asks user for dimensions

		'''

		# create dialog
		dialog = QDialog(self)
		dialog.setWindowTitle('Number of Timepoints and Channels')

		# set vertical layout
		layout = QVBoxLayout(dialog)
		
		# create string for combobox
		max_digits = max(len(str(s)) for s in data_shape)
		axes = [f"{s:>{max_digits}}   (axis {i+1})" for i, s in enumerate(data_shape)]

		h_layout = QHBoxLayout()
		h_layout.addWidget(QLabel(f'Specify the number of timepoints and the number of channels in the raw data.\n\nThe raw image has the following dimensions: {list(data_shape)}\n'))
		layout.addLayout(h_layout)

		# time axis
		h_layout = QHBoxLayout()
		label = QLabel("Number of Timepoints:")
		label.setFixedWidth(150)
		h_layout.addWidget(label)
		time_combo = QComboBox()
		time_combo.setFont(QFont("Courier", 10))
		time_combo.addItems(axes)
		h_layout.addWidget(time_combo)
		layout.addLayout(h_layout)

		# channel axis
		h_layout = QHBoxLayout()
		label = QLabel("Number of Channels:")
		label.setFixedWidth(150)
		h_layout.addWidget(label)
		channel_combo = QComboBox()
		channel_combo.setFont(QFont("Courier", 10))
		channel_combo.addItems(axes)
		h_layout.addWidget(channel_combo)
		layout.addLayout(h_layout)

		# guess the c and t dimensions
		# largest to guess as y and x
		# c is guessed to be smallest 
		# and t is second smallest
		data_shape_array = np.array(data_shape)
		sorted_indices = np.argsort(data_shape_array)
		c_index_guess = sorted_indices[0]
		t_index_guess = sorted_indices[1]
		time_combo.setCurrentIndex(t_index_guess)
		channel_combo.setCurrentIndex(c_index_guess)


		# OK button
		ok_button = QPushButton("OK")
		ok_button.setStyleSheet(
			"""
		    QPushButton {
		        background-color: #3b5745;
		    }
		    QPushButton:hover {
		        background-color: #4d6e57;
		    }
			"""
		)
		ok_button.clicked.connect(dialog.accept)
		layout.addWidget(ok_button)

		# Run dialog
		if dialog.exec_():
			time_axis_idx = time_combo.currentIndex()
			channel_axis_idx = channel_combo.currentIndex()

			# do not allow same index chosen for both 
			# time and channels
			if time_axis_idx == channel_axis_idx:
				return None,  'Aborting load. Must choose different axes for the number of timepoints and the number of channels!'
	
		else:

			# code gets here if user cancels out of dialog without
			# pressing the okay button
			return None,  'Aborting load. Number of timepoints and channels must be specified!'

		
		# create list of dimensions
		dimensions_list = ['', '', '', '']
		dimensions_list[time_axis_idx] = 't'
		dimensions_list[channel_axis_idx] = 'c'
		dim = 'y'
		for i, dim_in_list in enumerate(dimensions_list):
			if dim_in_list == '':
				dimensions_list[i] = dim
				dim = 'x'

		# convert list to string
		dimensions_string = ''.join(dimensions_list)

		return dimensions_string, ''
		

	def load_raw_data(
		self, 
		raw_path, 
		configs, 
		raw_dimensions_order=None
	):

		'''
		load raw data

		- 4d images are assumes to come in as t,c,y,x so swap t and c

		'''
		
		print('loading raw data...')


		# load .tif

		raw_data = utils.load_stack(raw_path)

		# if 2 or 3 dimension then expand
		if raw_data.ndim == 2:
			raw_data = np.expand_dims(raw_data, axis=0)
		if raw_data.ndim == 3:
			raw_data = np.expand_dims(raw_data, axis=0)

		if raw_dimensions_order is None:
			raw_dimensions = configs['data_specs']['raw_dimensions_order'] 

			# if raw dimension hasn't been set yet
			if raw_dimensions is None:

				# if there are two values of 1 then the dataset
				# is assumes to be one channel and one timepoint 
				# so no need to ask the user
				if np.sum(np.array(raw_data.shape) == 1) == 2:
					raw_dimensions = np.array(raw_data.shape)
					ct_indices = np.where(raw_dimensions == 1)[0]
					raw_dimensions_list = ['', '', '', '']
					raw_dimensions_list[ct_indices[0]] = 'c'
					raw_dimensions_list[ct_indices[1]] = 't'
					dim = 'y'
					for i, dim_in_list in enumerate(raw_dimensions_list):
						if dim_in_list == '':
							raw_dimensions_list[i] = dim
							dim = 'x'
					raw_dimensions = ''.join(raw_dimensions_list)
		
				else:

					# ask the user to specify how many 
					# channels and how many timepoints

					raw_dimensions, msg = self.dimensions_dialog(
						data_name='raw',
						data_shape=raw_data.shape,
						valid_dimensions = 'ctyx'
					)

				# if raw dimensions is still None
				# then return None to abort
				if raw_dimensions is None:
					return None, msg
				
			# store in configs
			configs['data_specs']['raw_dimensions_order'] = raw_dimensions
		else:
			configs['data_specs']['raw_dimensions_order'] = raw_dimensions_order
			raw_dimensions = raw_dimensions_order

	

		# reorder dimensions to be ctyx
		raw_data = np.transpose(
			raw_data, 
			(raw_dimensions.index('c'), raw_dimensions.index('t'), raw_dimensions.index('y'), raw_dimensions.index('x'))
		)

		return raw_data, ''

		
	def current_dataset_name(self):

		'''
		current dataset name

		'''

		return self.current_dataset_combobox.currentText()


	def update_current_dataset(self):

		'''
		updates current dataset

		'''

		# get previous dataset name and save changes
		# and make updates if needed
		prev_dataset_name = self.main_widget.current_dataset_name
		current_dataset_name = self.current_dataset_name()

		if prev_dataset_name == current_dataset_name:
			return
		
		print(f'changing dataset from "{prev_dataset_name}" to "{current_dataset_name}"')

		# if a raw layer already exists then just set to timepoint 1 to 
		# avoid some issues
		self.main_widget.set_viewer_to_timepoint(1)

		# clean up previous dataset if corrections made without updating
		if (prev_dataset_name is not None) and (prev_dataset_name in self.main_widget.datasets) and (self.main_widget.datasets[prev_dataset_name]['seg'] is not None):
			
			# track untracked timepoints
			if self.main_widget.datasets[prev_dataset_name]['seg'].num_timepoints() > 1:
				timepoints = self.main_widget.datasets[prev_dataset_name]['seg'].get_modified_timepoints('tracking')
				print(f'modified timepoints (tracking): {timepoints}')
				self.main_widget.datasets[prev_dataset_name]['seg'].track(timepoints=timepoints)

			# computed node-edge for modified timepoints
			timepoints = self.main_widget.datasets[prev_dataset_name]['seg'].get_modified_timepoints('node edge')
			print(f'modified timepoints (node-edge): {timepoints}')
			self.main_widget.datasets[prev_dataset_name]['seg'].compute_node_edge_segmentation(timepoint_ids=timepoints)


		# set main widget current dataset name, seg object, and configs
		self.main_widget.current_dataset_name = current_dataset_name
		self.main_widget.seg = self.main_widget.datasets[self.main_widget.current_dataset_name]['seg']
		self.main_widget.configs = self.main_widget.datasets[self.main_widget.current_dataset_name]['configs']

		# set brush sizes to defaults of dataset
		self.main_widget.set_brush_sizes_to_default()


		# update all widgets (calls set_data_loaded_state function for all widgets)
		self.main_widget.set_widgets_data_loaded_state(suppress_display_instance_segmentation=True)

		# display dataset in viewer
		self.main_widget.display_dataset(self.main_widget.current_dataset_name)
		

	def load_dataset(
		self, 
		dataset_directory,
		dataset_name=None,
		raw_dimensions_order=None,
		resolution=None,
		segmentation_channel=None,
		progress_bar=True
	):

		'''
		load dataset

		'''

		# if a raw layer already exists then just set to timepoint 1 to 
		# avoid some issues
		self.main_widget.set_viewer_to_timepoint(1)

		# make sure dataset directory exists
		# if it doesnt exist then dont load the data
		if not exists(dataset_directory):	
			return False, f'Dataset Directory {dataset_directory} does not exist!'

		# dont allow loading from already loaded working directory
		if dataset_directory in [dataset_dict['configs']['data_specs']['working_directory'] for dataset_name, dataset_dict in self.main_widget.datasets.items()]:
			return False, f'Already loaded a dataset from working directory: {dataset_directory}'

		# make sure raw data exists
		raw_path_tif = join(dataset_directory,'raw.tif')
		if not exists(raw_path_tif):
			return False, 'Aborting load. A raw.tif data file does not exist in dataset directory.'

		# load configs
		configs = self.load_configs(dataset_directory)
		print(f'Loading dataset from {dataset_directory}...')

		# ask user for dataset name
		if dataset_name is None:
			flag = self.ask_user_for_dataset_name(configs=configs)
			if not flag:
				return False, 'Aborting load. Dataset name must be provided!'
		else:
			configs['data_specs']['dataset_name'] = dataset_name

		# load raw data
		raw_data, msg = self.load_raw_data(
			raw_path=raw_path_tif,
			configs=configs, 
			raw_dimensions_order=raw_dimensions_order,
		)

		if raw_data is None: 
			return False, msg


		# set contrast limits
		if configs['visualization']['raw_contrast_limits_min'] is None:
			configs['visualization']['raw_contrast_limits_min'] = float(np.min(raw_data))

		if configs['visualization']['raw_contrast_limits_max'] is None:
			configs['visualization']['raw_contrast_limits_max'] = float(np.max(raw_data))

		# min must be less than max otherwise raw data cant be displayed,
		# so reset to the range of the raw data
		if configs['visualization']['raw_contrast_limits_min'] >= configs['visualization']['raw_contrast_limits_max']:
			configs['visualization']['raw_contrast_limits_min'] = float(np.min(raw_data))
			configs['visualization']['raw_contrast_limits_max'] = float(np.max(raw_data))

			# all pixels have the same value
			if configs['visualization']['raw_contrast_limits_min'] == configs['visualization']['raw_contrast_limits_max']:
				configs['visualization']['raw_contrast_limits_max'] += 1

		# num timepoints and channels
		num_channels = raw_data.shape[0]
		num_timepoints = raw_data.shape[1]
		img_height = raw_data.shape[2]
		img_width = raw_data.shape[3]

		# default t_final to the final timepoint
		if configs['data_specs']['t_final'] is None:
			configs['data_specs']['t_final'] = num_timepoints

		# if one timepoint then turn off tracking mode
		# otherwise turn on tracking mode
		if num_timepoints == 1:
			self.main_widget.tracking_mode_checkbox.setChecked(False)
			self.main_widget.tracking_mode_checkbox.setEnabled(False)


		# ask resolution info, channel info
		if resolution is None:
			flag = self.ask_user_for_resolution(configs=configs, include_time=num_timepoints > 1)
			if not flag:
				return False, 'Aborting load. Resolution must be specified!'
		else:
			configs['data_specs']['xy_res'] = resolution['xy_res']
			configs['data_specs']['t_res'] = resolution['t_res']

		if segmentation_channel is None:
			flag = self.ask_user_for_channel_info(num_channels=num_channels, configs=configs)
			if not flag:
				return False, 'Aborting load. Channel information must be specified!'
		else:
			configs['binary_segmentation']['segmentation_channel'] = segmentation_channel

		# get segmentation paths
		binary_segmentation_dir_path = join(dataset_directory, 'binary_segmentation')
		instance_segmentation_dir_path = join(dataset_directory, 'instance_segmentation')

		# if binary segmentation folder exists, then make sure there is a file for every timepoint
		if exists(binary_segmentation_dir_path):
			utils.normalize_timepoint_filenames(binary_segmentation_dir_path)
			bin_seg_files = listdir(binary_segmentation_dir_path)
			missing_timepoints = [t for t in range(1, num_timepoints + 1) if f't{t}.tif' not in bin_seg_files]
			if len(missing_timepoints) > 0:
				return False, f'Aborting load. A binary segmentation folder exists in the working directory but it is missing .tif files for the following timepoints - {missing_timepoints}'
		if exists(instance_segmentation_dir_path):
			utils.normalize_timepoint_filenames(instance_segmentation_dir_path)
			instance_seg_files = listdir(instance_segmentation_dir_path)
			missing_timepoints = [t for t in range(1, num_timepoints + 1) if f't{t}.tif' not in instance_seg_files]
			if len(missing_timepoints) > 0:
				return False, f'Aborting load. An instance segmentation folder exists in the working directory but it is missing .tif files for the following timepoints - {missing_timepoints}'

	
		# load annotations
		annotations = self.load_annotations(
			working_directory=configs['data_specs']['working_directory'],
		)


		# store configs in main widget
		previous_configs = self.main_widget.configs
		self.main_widget.configs = configs

		# load data
		seg, binary_segmentation, instance_segmentation = None, None, None
		if exists(binary_segmentation_dir_path) and exists(instance_segmentation_dir_path):

			print('both binary and instance segmentation exist...')

			# load binary segmentation
			print('loading binary segmentation...')
			binary_segmentation, errors = self.load_binary_segmentation(
				binary_segmentation_dir_path, 
				num_timepoints=num_timepoints, 
				img_shape=(img_height, img_width)
			)

			# dont load if doesnt match raw data, because the
			# binary segmentation files would be overwritten
			if len(errors) > 0:
				self.main_widget.configs = previous_configs
				return False, self.segmentation_mismatch_message('binary', errors, (img_height, img_width))

			# load instance segmentation
			print('loading instance segmentation...')
			instance_segmentation, errors = utils.load_stack_from_timepoints(
				instance_segmentation_dir_path, 
				progress_bar=self.main_widget.get_widget('Progress Bar') if progress_bar else None,
				progress_bar_msg='Load Instance Segmentation',
				num_timepoints=num_timepoints,
				img_shape=(img_height, img_width),
			)

			# dont load if doesnt match raw data, because the
			# instance segmentation files would be overwritten
			if len(errors) > 0:
				self.main_widget.configs = previous_configs
				return False, self.segmentation_mismatch_message('instance', errors, (img_height, img_width))

			# dont load if cell ids cannot be stored, because the
			# instance segmentation files would be overwritten with wrong ids
			invalid_timepoints = utils.invalid_cell_id_timepoints(instance_segmentation)
			if len(invalid_timepoints) > 0:
				self.main_widget.configs = previous_configs
				return False, f'Aborting load. Cell IDs in the instance segmentation must be whole numbers from 0 to {utils.MAX_CELL_ID}. The following timepoints have other values - {invalid_timepoints}'

			# load segmentation
			seg = self.main_widget.initialize_seg(
				name=configs['data_specs']['dataset_name'],
				input_segmentation_type='instance', 
				segmentation=instance_segmentation,
				binary_segmentation=binary_segmentation,
				annotations=annotations,
				raw_data=raw_data,
				progress_bar=progress_bar
			)

		elif exists(binary_segmentation_dir_path):
		
			# load binary segmentation
			print('loading binary segmentation...')
			binary_segmentation, errors = self.load_binary_segmentation(
				binary_segmentation_dir_path, 
				num_timepoints=num_timepoints, 
				img_shape=(img_height, img_width)
			)

			# dont load if doesnt match raw data, because the
			# binary segmentation files would be overwritten
			if len(errors) > 0:
				self.main_widget.configs = previous_configs
				return False, self.segmentation_mismatch_message('binary', errors, (img_height, img_width))

		elif exists(instance_segmentation_dir_path):
		
			# load instance segmentation
			print('loading instance segmentation...')
			instance_segmentation, errors = utils.load_stack_from_timepoints(
				instance_segmentation_dir_path,
				num_timepoints=num_timepoints,
				img_shape=(img_height, img_width)
			)

			# dont load if doesnt match raw data, because the
			# instance segmentation files would be overwritten
			if len(errors) > 0:
				self.main_widget.configs = previous_configs
				return False, self.segmentation_mismatch_message('instance', errors, (img_height, img_width))

			# dont load if cell ids cannot be stored, because the
			# instance segmentation files would be overwritten with wrong ids
			invalid_timepoints = utils.invalid_cell_id_timepoints(instance_segmentation)
			if len(invalid_timepoints) > 0:
				self.main_widget.configs = previous_configs
				return False, f'Aborting load. Cell IDs in the instance segmentation must be whole numbers from 0 to {utils.MAX_CELL_ID}. The following timepoints have other values - {invalid_timepoints}'

			# load segmentation
			seg = self.main_widget.initialize_seg(
				name=configs['data_specs']['dataset_name'],
				input_segmentation_type='instance', 
				segmentation=instance_segmentation,
				annotations=annotations,
				raw_data=raw_data,
				progress_bar=progress_bar
			)

			# get binary (computed from instance segmentation when seg is initialized)
			binary_segmentation = seg.binary_segmentation


		# add dataset to datasets
		dataset_name = configs['data_specs']['dataset_name']
		self.main_widget.datasets[dataset_name] = {
			'configs': configs,
			'raw': raw_data,
			'seg': seg,
			'binary segmentation': binary_segmentation,
			'instance segmentation': instance_segmentation,
			'annotations': annotations,
		}

		# update current dataset combobox
		dataset_names = sorted(self.main_widget.loaded_dataset_names())
		self.current_dataset_combobox.clear()  
		self.current_dataset_combobox.addItems(dataset_names) 
		self.current_dataset_combobox.setCurrentText(dataset_name) 


		# save configs
		self.save_configs(
			working_directory=configs['data_specs']['working_directory'],
			configs_dict=configs
		)

		return True, 'Dataset loaded successfully!'


	def update_current_dataset_cbox(
		self, 
		current_dataset, 
		suppress_dataset_updated_callback=False
	):

		'''
		update current dataset cbox

		'''

		if suppress_dataset_updated_callback:
			self.suppress_dataset_combobox_text_changed = True

		# update current dataset combobox
		dataset_names = sorted(self.main_widget.loaded_dataset_names())
		self.current_dataset_combobox.clear()  
		self.current_dataset_combobox.addItems(dataset_names) 
		self.current_dataset_combobox.setCurrentText(current_dataset) 

		self.suppress_dataset_combobox_text_changed = False




	def load_annotations(self, working_directory):

		'''
		load annotations
	
		'''

		# get annotations path
		annotations_path = join(
			working_directory, 
			'annotations.pkl'
		)

		# save empty dict if doesnt exist
		if not exists(annotations_path):
			with open(annotations_path, 'wb') as f:
			    pickle.dump({}, f)

		# load annotations
		with open(annotations_path, 'rb') as f:
			annotations = pickle.load(f)

		# fix shape types that dont match the number of vertices
		# (previously not updated when a vertex was added or removed)
		for annotation in annotations.values():
			if annotation['shape type'] == 'line' and len(annotation['data']) != 2:
				annotation['shape type'] = 'path'
			elif annotation['shape type'] == 'rectangle' and len(annotation['data']) != 4:
				annotation['shape type'] = 'polygon'

		return annotations

	

	def load_binary_segmentation_timepoint(self, timepoint_id):

		'''
		loads timepoint
	
		'''

		path = join(
			self.main_widget.configs['data_specs']['working_directory'],
			'binary_segmentation',
			f't{timepoint_id}.tif'
		)

		# load timepoint
		binary_segmentation = io.imread(path)

		# convert values to 1
		binary_segmentation[binary_segmentation > 0] = 1

		return binary_segmentation.astype(np.uint8)


	def load_binary_segmentation(
		self, 
		binary_segmentation_path, 
		num_timepoints, 
		img_shape
	):

		'''
		loads binary segmentation, also returns errors for
		timepoints that are missing or dont match the raw data

		'''

		# load image file
		binary_segmentation, errors = utils.load_stack_from_timepoints(
			binary_segmentation_path,
			num_timepoints=num_timepoints,
			img_shape=img_shape
		)

		# convert values to 1
		binary_segmentation[binary_segmentation > 0] = 1

		return binary_segmentation.astype(np.uint8), errors


	def segmentation_mismatch_message(self, segmentation_type, errors, img_shape):

		'''
		message for when segmentation files dont match the raw data

		'''

		error_txt = '\n'.join(errors)

		return f'Aborting load. The {segmentation_type} segmentation files must have the same height and width as the raw data {img_shape}, but the following do not match:\n\n{error_txt}\n\nYour files were not changed. Make sure the segmentation was made from this raw data and that the raw dimensions order is correct.'

	
	def ask_user_for_dataset_name(self, configs):

		'''
		ask user for dataset name

		'''

		# get loaded dataset names
		loaded_dataset_names = self.main_widget.loaded_dataset_names()

		# ask for dataset name
		while configs['data_specs']['dataset_name'] in ['', None] or configs['data_specs']['dataset_name'] in loaded_dataset_names:

			text, ok = QInputDialog.getText(self, 'Dataset Name', f'Enter a name for your dataset. \n\nThe raw data is located at the following path: {configs["data_specs"]["working_directory"]}\n')

			if not ok:
				return False
			
			if text == '':
				msg = QMessageBox(self)
				msg.setText(f'Dataset name cannot be empty!')
				msg.exec()
				continue

			elif text in loaded_dataset_names:
				msg = QMessageBox(self)
				msg.setText(f'A dataset with this name is already loaded. Please choose a different name!')
				msg.exec()
				continue

			# set value
			configs['data_specs']['dataset_name'] = text

		return True


	def ask_user_for_channel_info(self, num_channels, configs):

		'''
		ask user for channel info

		'''

		# if only 1 channel then set both channels to 0
		if num_channels == 1:
			configs['binary_segmentation']['segmentation_channel'] = 1
			return True

		# ask user for channels
		count = 0
		channel_options = list(range(1, num_channels + 1))
		while configs['binary_segmentation']['segmentation_channel'] not in channel_options:

			if count > 0:
				msg = QMessageBox(self)
				msg.setText(f'Please ensure all channel info values are numeric!')
				msg.exec()

			# instantiate dialog
			channel_dialog = ChannelInputDialog(num_channels=num_channels)

			# display dialog
			result = channel_dialog.exec_()

			if result == 1:
				# get values
				channel_values = channel_dialog.get_values()

				# set value
				configs['binary_segmentation']['segmentation_channel'] = int(channel_values['segmentation channel'])

				count += 1

			else:
				return False
			
		return True


	def ask_user_for_resolution(self, configs, include_time):

		'''
		asks user for resolution

		'''

		# if not including time then 
		# set t res to 1
		if not include_time:
			configs['data_specs']['t_res'] = 1

		# if resolution is already set then no need to ask user
		count = 0
		while not self.resolution_valid(configs):

			if count > 0:
				msg = QMessageBox(self)
				msg.setText(f'Please ensure all resolution values are positive numbers!')
				msg.exec()

			# instantiate dialog
			res_dialog = ResolutionInputDialog(configs, include_time)

			# display dialog
			result = res_dialog.exec_()

			if result == 1:
				# get values
				res_values = res_dialog.get_values()

				# set value
				configs['data_specs']['xy_res'] = res_values['xy']
				configs['data_specs']['t_res'] = res_values['t']

				count += 1

			else:
				return False

		# set value to float
		configs['data_specs']['xy_res'] = float(configs['data_specs']['xy_res'])
		configs['data_specs']['t_res'] = float(configs['data_specs']['t_res'])

		return True

	
	def resolution_valid(self, configs):

		'''
		checks if resolutions are valid

		'''
		
		try:
			xy_res = float(str(configs['data_specs']['xy_res']))
			assert xy_res > 0
		except:
			return False

		try:
			t_res = float(str(configs['data_specs']['t_res']))
			assert t_res > 0
		except:
			return False

		return True

	