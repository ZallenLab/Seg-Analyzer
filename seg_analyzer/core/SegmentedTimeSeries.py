from qtpy.QtWidgets import QMessageBox

import random
import numpy as np
import tifffile as tif
import sys
import json
import pickle
import shutil
import math
import copy
import matplotlib.colors as colors

from skimage.morphology import skeletonize

from skimage.io import imread
import matplotlib as mpl
import matplotlib.pyplot as plt
from os import listdir, mkdir, rename, remove
from os.path import exists, join, isdir
from scipy.stats import mode
from queue import PriorityQueue
from itertools import combinations
from collections import defaultdict


from .colormaps import custom_discrete_colormaps
from .metrics import metric_configs as METRIC_CONFIGS
from .metrics import metrics
from .GlobalCell import GlobalCell
from .GlobalNode import GlobalNode
from .GlobalEdge import GlobalEdge
from .SegmentedTimepoint import SegmentedTimepoint
from . import utils


np.set_printoptions(threshold=sys.maxsize)

'''
class to represent a time series of segmented timepoints

'''

class SegmentedTimeSeries:

	def __init__(
		self, 
		name,
		configs,
		segmentation_type,
		segmentation,
		timepoint_ids,
		binary_segmentation=None,
		annotations=None,
		correction_mode=False,
		load_node_edge=False,
		load_tracking=False,
		progress_bar_widget=None,
		raw_data=None,
	):

		# store variables
		self.name = name
		self.configs = configs
		self.segmentation_type = segmentation_type
		self.segmentation = segmentation
		self.progress_bar_widget = progress_bar_widget
		self.annotations = annotations

		# raw image data as (channel, timepoint, y, x)
		# may be None if no raw data was loaded
		self.raw_data = raw_data

		# default cosine similarity threshold
		self.default_cosine_similarity_threshold = -1


		# initialize tracking structures
		self.cells = {}
		self.nodes, self.edges = None, None
		self.cosine_similarity_thresholds = None
		self.forced_tracks = None
		self.tracking_vectors = None

		# initialize binary segmentation
		self.binary_segmentation = binary_segmentation
		if segmentation_type == 'binary':
			self.binary_segmentation = segmentation

		# process timepoints from segmentation
		self.timepoints = self.process_timepoints(
			timepoint_ids=timepoint_ids,
			progress_bar=progress_bar_widget is not None
		)

		# keep track of timepoints that have been modified and
		# not processed (e.g. 'node-edge' set contains all timepoints
		# where a modification was made without updating the node-edge segmentation)
		self.modified_timepoints = {
			'tracking': set(),
			'binary segmentation': set(),
			'node edge': set()
		}
			
		# dictionary to store data for correction undo
		# maps timepoint id to list that will store dictionaries that will
		# store the state of the timepoint and the binary segmentation
		self.undo_correction_dict = {timepoint_id:[] for timepoint_id in self.timepoint_ids()}

		# if only an instance segmentation was provided then compute the binary
		# segmentation from it (must be before node-edge is loaded, because
		# computing node-edge requires the binary segmentation)
		if segmentation_type == 'instance' and self.binary_segmentation is None:
			self.update_binary_segmentation(to_skeletonize=True)

		# always try to load tracking when seg time series initialized
		# this will first check if cell tracking array exists
		# if it doesnt exist then nothing will happen
		# if it does exist then all other tracking info will be loaded and 
		# if they dont exist then they will be initialized and saved
		if load_tracking:
			self.load_tracking()

		# always try to laod node-edge when seg time series initialized
		# this will first check if nodes and edge exists
		# if it doesnt then nothing will happen
		# if it does exist then nodes and edges will be loaded
		# dont update collections if computing for first time
		if load_node_edge:
			corrupted_timepoint_ids = self.load_node_edge_segmentation(track=load_tracking, update_collections=False)

			# notify user if node-edge is corrupted
			if len(corrupted_timepoint_ids) > 0:
				msg = QMessageBox()
				msg.setIcon(QMessageBox.Warning)
				msg.setText(f'The node-edge segmentation was corrupted and was recomputed for the following timepoints: {corrupted_timepoint_ids}.')
				msg.exec()


		# load collections
		self.load_collections()

		# save binary segmentation
		if binary_segmentation is not None:
			self.save_binary_segmentation()

		# save instance segmentation
		self.save_instance_segmentation()


	def initialize_collection_metrics(self):

		'''
		initialize collection metrics so dont have to recompute

		'''

		# dictionary will be same structure as collections
		# and initially set to None which will map metric names to metric dict

		self.collection_metrics = {}

		for structure in self.collections:
			self.collection_metrics[structure] = {}
			for collection_name in self.collections[structure]:
				self.initialize_collection_metrics_for_collection(structure, collection_name)
		

	def initialize_collection_metrics_for_collection(self, collection_type, collection_name):

		'''
		initialize collection metrics for collection

		'''

		self.collection_metrics[collection_type][collection_name] = {}
		for metric_type in metrics.keys():
			self.collection_metrics[collection_type][collection_name][metric_type] = {metric_name:None for metric_name in metrics[metric_type][collection_type].keys()}


	def reset_collection_metric(self, collection_type, collection_name):

		'''
		reset collection metric for a collection

		'''

		for metric_type in metrics.keys():
			self.collection_metrics[collection_type][collection_name][metric_type] = {metric_name:None for metric_name in metrics[metric_type][collection_type].keys()}


	def reset_collection_metrics(self):

		'''
		reset collection metrics
	
		'''

		self.initialize_collection_metrics()
	
	def get_modified_timepoints(self, type):

		'''
		get modified timepoints of type
	
		'''

		return sorted(list(self.modified_timepoints[type]))


	def reset_modified_timepoints(self, type):

		'''
		resets modified timepoints of type

		'''

		self.modified_timepoints[type] = set()

	
	def timepoint_ids_to_time_series_axis(
		self, 
		timepoint_ids, 
		time_units, 
		align_by='none'
	):

		'''
		converts numpy array of timepoint ids to timepoint axis value
		based on t res and timepoints
		
		'''

		# convert to numpy array
		timepoint_ids = np.array(timepoint_ids)

		# align by appearance should map first timepoint to 0
		# align by disappearance should reverse by still have 1 be smallest value
		timepoint_vals = timepoint_ids.astype(int)
		if align_by == 'appearance':
			timepoint_vals = timepoint_vals - 1
		elif align_by == 'disappearance':
			timepoint_vals = timepoint_vals[::-1]


		# if converting to time unit	
		if time_units != 'timepoints':

			# get t res
			t_res = self.configs['data_specs']['t_res']

			# convert to float
			timepoint_vals = timepoint_vals.astype(float)

			# shift to start at 0 if not already aligned
			if align_by == 'none':
				timepoint_vals = timepoint_vals - 1

			# convert
			if time_units == 'seconds':
				timepoint_vals = timepoint_vals * t_res
			elif time_units == 'minutes':
				timepoint_vals = timepoint_vals * (t_res / 60)
			elif time_units == 'hours':
				timepoint_vals = timepoint_vals * (t_res/ 60 / 60)
			elif time_units == 'days':
				timepoint_vals = timepoint_vals * (t_res / 60 / 60 / 24)

		return timepoint_vals


	def save_data_from_state_dict(
		self, 
		timepoint_id, 
		state_dict
	):

		'''
		saves data from state dict
	
		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if node-edge is in state dict then save it
		if ('node edge' in state_dict) and (state_dict['node edge'] is not None):
			node_edge_path = join(self.configs['data_specs']['working_directory'], 'node_edge', f't{timepoint_id}.pkl')
			with open(node_edge_path, 'wb') as f:
				pickle.dump(state_dict['node edge'], f)

		# save binary segmentation
		binary_segmentation_path = join(self.configs['data_specs']['working_directory'], 'binary_segmentation', f't{timepoint_id}.tif')
		binary_segmentation = state_dict['binary segmentation'].copy()
		binary_segmentation[binary_segmentation > 0] = 255
		tif.imwrite(
			binary_segmentation_path,
			binary_segmentation.astype(np.uint8),
			imagej=True
		)

		# save instance segmentation
		instance_segmentation_path = join(self.configs['data_specs']['working_directory'], 'instance_segmentation', f't{timepoint_id}.tif')
		tif.imwrite(
			instance_segmentation_path, 
			state_dict['instance segmentation'],
			imagej=True
		)


	def collapse_small_edges(
		self, 
		timepoint_ids,
		minimum_edge_length,
	):

		'''
		collapse small edges

		'''

		# collapse edges for all timepoints
		for timepoint_id in timepoint_ids:
			self.get_timepoint(timepoint_id).collapse_small_edges(minimum_edge_length=minimum_edge_length)


	def undo_correction(
		self, 
		timepoint_id,
		track=False
	):

		'''
		undo correction

		'''

		# pop previous state
		correction_type, prev_state_dict = self.undo_correction_dict[timepoint_id].pop()


		print(f'undo correction - timepoints: {timepoint_id} - correction type: {correction_type}')

		# save data from previous state
		self.save_data_from_state_dict(
			timepoint_id=timepoint_id, 
			state_dict=prev_state_dict
		)


		# update binary segmentation in time series object
		self.binary_segmentation[timepoint_id-1] = 	prev_state_dict['binary segmentation']

		# check if node-edge exists before undo
		node_edge_exists = self.get_timepoint(timepoint_id).node_edge_exists()

		# create new timepoint 
		timepoint = SegmentedTimepoint(
			input_segmentation_type='instance',
			segmented_timepoint_array=prev_state_dict['instance segmentation'],
			timepoint_id=timepoint_id,
			time_series=self,
			configs=self.configs
		)

		# place timepoint in timepoints array
		self.timepoints[timepoint_id-1] = timepoint

		# set binary segmentation
		timepoint.binary_segmentation = self.binary_segmentation[timepoint_id-1]


		# update node-edge segmentation
		if prev_state_dict['node edge'] is not None:
			timepoint.load_node_edge_segmentation(from_state_dict=prev_state_dict['node edge'])

		# if node-edge was computed after the correction then recompute
		elif node_edge_exists:
			self.compute_node_edge_segmentation(
				timepoint_ids=[timepoint_id],
				progress_bar=False,
				update_collections=False
			)

		# remove forced tracks for cells that no longer exist
		if self.tracking_exists():
			self.remove_forced_tracks_for_modified_timepoints(timepoint_ids=[timepoint_id])

		# track cells
		# track nodes and edges if nodes edge state exists
		if track:
			self.track(
				timepoints=[timepoint_id],
				track_nodes_and_edges=timepoint.node_edge_exists()
			)

		# if not tracking but tracking exists then store timepoint
		elif self.tracking_exists():
			self.modified_timepoints['tracking'].add(timepoint_id)

		# update collections
		self.update_collections(timepoints=[timepoint_id])


		return prev_state_dict

	
	def update_binary_segmentation(
		self, 
		timepoint_ids=None,
		to_skeletonize=False,
		ignore_previous_binary_segmentation=False,
		affected_cell_ids=None
	):

		'''
		update binary segmentation from instance segmentation

		'''

		print(f'update binary segmentation (seg time series) - timepoints: {timepoint_ids if timepoint_ids is not None else "all"}')

		# if timepoints is none use all timepoints
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()

		# create binary segmentation
		if self.binary_segmentation is None:
			self.binary_segmentation = np.zeros((self.num_timepoints(), self.timepoint_height(), self.timepoint_width()), dtype=np.uint8)
	
		# iterate through timepoints
		for t_id in timepoint_ids:

			# get timepoints
			timepoint = self.get_timepoint(t_id)

			# call update binary segmentation
			timepoint.update_binary_segmentation(
				affected_cell_ids=affected_cell_ids[t_id] if affected_cell_ids is not None and t_id in affected_cell_ids else None,
				ignore_previous_binary_segmentation=ignore_previous_binary_segmentation,
				to_skeletonize=to_skeletonize
			)


	def save_binary_segmentation(self, timepoint_ids=None):

		'''
		save binary segmentation
	
		'''

		print(f'save binary segmentation - timepoints: {timepoint_ids if timepoint_ids is not None else "all"}')


		# if no timepoints then save all
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()

		# create output directory 
		out_dir_path = join(
			self.configs['data_specs']['working_directory'], 
			'binary_segmentation'
		)
		if not exists(out_dir_path):
			mkdir(out_dir_path)


		# iterate through timepoint ids 
		for timepoint_id in timepoint_ids:

			# get binary segmentation timepoint from layer
			binary_seg_timepoint = self.binary_segmentation[timepoint_id-1].copy()

			# make sure has value 255 for display
			binary_seg_timepoint[binary_seg_timepoint > 0] = 255

			# get binary segmentation path
			binary_segmentation_path = join(
				out_dir_path,
				f't{timepoint_id}.tif'
			)
		
			# save binary segmentation
			tif.imwrite(
				binary_segmentation_path, 
				binary_seg_timepoint, 
				imagej=True
			)


	def process_timepoints(self, timepoint_ids, progress_bar=True):

		'''
		processes the timepoints of the segmentation

		'''

		# timepoint ids not specified
		if timepoint_ids is None:
			timepoint_ids = list(range(1, len(self.segmentation) + 1))
	
		# list to store timepoints
		timepoints = []

		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=0,
				max_val=len(self.segmentation)+1,
				process='Process Segmentation'
			)

		# iterate through timepoints
		for timepoint_id, timepoint_array in enumerate(self.segmentation, start=1):

			# progress bar update
			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint_id-1)
				self.progress_bar_widget.set_text(f'Process Segmentation - Timepoint {timepoint_id}/{len(self.segmentation)}')

			# create segmented timepoint object
			timepoint = SegmentedTimepoint(
				input_segmentation_type=self.segmentation_type,
				segmented_timepoint_array=timepoint_array,
				timepoint_id=timepoint_id,
				time_series=self,
				configs=self.configs,
				compute_instance_seg=timepoint_id in timepoint_ids
			)

			# if binary segmentation is not none then set it
			if self.binary_segmentation is not None:
				timepoint.binary_segmentation = self.binary_segmentation[timepoint_id-1]
		
			# append to timepoint array
			timepoints.append(timepoint)

			
		# reset progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()

	
		return timepoints
	

	def recompute_instance_segmentation_from_binary_segmentation(
		self, 
		timepoints, 
		updated_binary_segmentation,
		progress_bar=True
	):

		'''
		re process timepoints from binary segmentation
			- for cells that havent changed at all keep their local ids the same

		'''

		print(f'recompute instance segmentation from binary segmentation - timepoints: {timepoints}')

		# progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=0,
				max_val=self.num_timepoints()+1,
				process=f'Recompute Instance Segmentation'
			)

		# keep track of new cell ids
		new_cell_ids = {}

		# process timepoints
		for timepoint_id in timepoints:

			# store new cells ids
			new_cell_ids[timepoint_id] = set()

			# update progress bar
			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint_id)

			# get segmented timepoint object
			timepoint = self.get_timepoint(timepoint_id)

			# create new segmented timepoint object
			self.timepoints[timepoint_id-1] = SegmentedTimepoint(
				input_segmentation_type='binary',
				segmented_timepoint_array=updated_binary_segmentation[timepoint_id-1],
				timepoint_id=timepoint_id,
				time_series=self,
				configs=self.configs,
				prev_cells=timepoint.cells,
				prev_labeled_image=timepoint.labeled_image,
				prev_cell_colors=timepoint.cell_color_map(),
				prev_nodes=timepoint.nodes,
				prev_edges=timepoint.edges
			)

			# update new cell ids after binary segmentation update
			new_cell_ids[timepoint_id].update(self.timepoints[timepoint_id-1].new_cell_ids_after_binary_segmentation_update)

			# remove from modified timepoints
			if timepoint_id in self.modified_timepoints['binary segmentation']:
				self.modified_timepoints['binary segmentation'].remove(timepoint_id)

		# save instance segmentation
		self.save_instance_segmentation(timepoints=timepoints)

		# reset progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()

		return new_cell_ids


	def save_instance_segmentation(self, timepoints=None):

		'''
		save instance segmentation

		'''

		print(f'save instance segmentation - timepoints: {timepoints if timepoints is not None else "all"}')

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if no timepoint ids provided then save all
		if timepoints is None:
			timepoints = self.timepoint_ids()

		# iterate through timepoint ids 
		for timepoint_id in timepoints:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# get instance segmentation
			instance_segmentation = timepoint.labeled_image

			# get binary segmentation path
			instance_segmentation_path = join(
				self.configs['data_specs']['working_directory'], 
				'instance_segmentation',
				f't{timepoint_id}.tif'
			)
		
			# save binary segmentation
			tif.imwrite(
				instance_segmentation_path, 
				instance_segmentation.astype(np.uint16), 
				imagej=True
			)



	def remove_forced_track(
		self,
		forced_track_type,
		timepoint_id,
		local_cell_id
	):

		'''
		remove forced track
	
		'''


		if forced_track_type in ['start', 'end']:
			self.forced_tracks[forced_track_type][timepoint_id].remove(local_cell_id)
		elif forced_track_type in ['link','divide']:
			del self.forced_tracks[forced_track_type][timepoint_id][local_cell_id]


		# save forced tracks
		self.save_forced_tracks()


	def remove_forced_tracks_for_modified_timepoints(self, timepoint_ids):

		'''
		for specified timepoints removed forced tracks for invalid cells

		'''


		print(f'remove forced tracks for timepoints - timepoints: {timepoint_ids}')


		# keep list of tracks removed
		forced_tracks_removed = []

		# iterate through provided timepoints
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# iterate through copy of start tracks
			for local_cell_id in self.forced_tracks['start'][timepoint_id][:]:
				if not timepoint.is_cell_id_valid(local_cell_id):
					self.forced_tracks['start'][timepoint_id].remove(local_cell_id)
					forced_tracks_removed.append([timepoint_id, local_cell_id, 'start'])

			# iterate through copy of end tracks
			for local_cell_id in self.forced_tracks['end'][timepoint_id][:]:
				if not timepoint.is_cell_id_valid(local_cell_id):
					self.forced_tracks['end'][timepoint_id].remove(local_cell_id)
					forced_tracks_removed.append([timepoint_id, local_cell_id, 'end'])


			# remove forced track associations
			# need to remove for current and next
			# need to remove for prev and current
			track_timepoint_ids = []
			if timepoint_id != self.num_timepoints(): track_timepoint_ids.append(timepoint_id)
			if timepoint_id != 1: track_timepoint_ids.append(timepoint_id-1)

			# iterate through timepoints
			for t_id in track_timepoint_ids:
				prev_timepoint, next_timepoint = self.get_timepoint(t_id), self.get_timepoint(t_id+1)
	
				# link tracks
				for prev_local_cell_id in list(self.forced_tracks['link'][t_id].keys()):
					next_local_cell_id = self.forced_tracks['link'][t_id][prev_local_cell_id]
					if (not prev_timepoint.is_cell_id_valid(prev_local_cell_id)) or not (next_timepoint.is_cell_id_valid(next_local_cell_id)):
						del self.forced_tracks['link'][t_id][prev_local_cell_id]
						forced_tracks_removed.append([t_id, prev_local_cell_id, next_local_cell_id, 'link'])


				# divide tracks
				for prev_local_cell_id in list(self.forced_tracks['divide'][t_id].keys()):
					next_local_cell_ids = self.forced_tracks['divide'][t_id][prev_local_cell_id]
					if (not prev_timepoint.is_cell_id_valid(prev_local_cell_id)) or not (next_timepoint.is_cell_id_valid(next_local_cell_ids[0])) or not (next_timepoint.is_cell_id_valid(next_local_cell_ids[1])):
						del self.forced_tracks['divide'][t_id][prev_local_cell_id]
						forced_tracks_removed.append([t_id, prev_local_cell_id, next_local_cell_ids, 'divide'])


	


		# save forced tracks
		self.save_forced_tracks()

		return forced_tracks_removed


	def fix_tracking_data_directories(self):

		'''
		fix tracking directories from previous version of code

		'''

		# files to move
		# source name : dest name
		# if dest name is None then use source name
		to_move = {
			'tracking_array.npy':'cell_tracking_array.npy',
			'forced_tracks.json':None,
			'tracking_vectors':None,
			'cosine_similarity_thresholds':None
		}

		# create tracking dir if doesnt exist
		tracking_dir = join(
			self.configs['data_specs']['working_directory'],
			'tracking'
		)

		if not exists(tracking_dir):
			mkdir(tracking_dir)

		# iterate through files/dirs to move
		for source_name, dest_name in to_move.items():
			source_full_path = join(self.configs['data_specs']['working_directory'], source_name)
			dest_full_path = join(tracking_dir, source_name if dest_name is None else dest_name)
			if exists(source_full_path):
				shutil.move(source_full_path, dest_full_path)


	def load_cell_tracking_dict(self):

		'''
		load cell tracking dict

		'''

		# if cell tracks dict doesnt exist then retrack
		cell_tracking_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'cell_tracks.json'
		)

		# load json
		with open(cell_tracking_path, 'r') as f:
			cell_tracks_dict_temp = json.load(f)

		# convert all keys to ints
		cell_tracks_dict = {}
		for global_cell_id, timepoint_dict in cell_tracks_dict_temp.items():
			cell_tracks_dict[int(global_cell_id)] = {}
			for timepoint_id, local_cell_id in timepoint_dict.items():
				cell_tracks_dict[int(global_cell_id)][int(timepoint_id)] = int(local_cell_id)

		return cell_tracks_dict
	

	def convert_tracking_array_to_dict(self, cell_tracking_array):

		'''
		convert tracking array

		'''

		# dict to store tracking
		cell_tracking_dict = {}

		# iterate through all columns starting at 1
		for global_cell_id in range(1, cell_tracking_array.shape[1]):

			# get column
			global_cell_tracking_array = cell_tracking_array[:, global_cell_id]

			# create global cell dict
			cell_tracking_dict[int(global_cell_id)] = {}

			# iterate through and if non zero then store
			for timepoint_id, local_cell_id in enumerate(global_cell_tracking_array):

				if int(local_cell_id) <= 0:
					continue

				# store ids
				cell_tracking_dict[int(global_cell_id)][int(timepoint_id)] = int(local_cell_id)

		# save tracking json
		cell_tracks_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'cell_tracks.json'
		)
		# save cell tracks to json
		with open(cell_tracks_path, "w") as json_file:
			json.dump(cell_tracking_dict, json_file, indent=4)



	def load_tracking(self):

		'''
		load tracking

		'''

		# fix tracking directories from previous version
		self.fix_tracking_data_directories()

		# get path for cell tracking array
		cell_tracking_array_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'cell_tracking_array.npy'
		)

		# convert tracking array from previous version
		if exists(cell_tracking_array_path):
			cell_tracking_array = np.load(cell_tracking_array_path)
			self.convert_tracking_array_to_dict(cell_tracking_array)

			# remove tracking array
			remove(cell_tracking_array_path)

		# if cell tracks dict doesnt exist then retrack
		cell_tracking_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'cell_tracks.json'
		)

		if not exists(cell_tracking_path):
			print('cell tracking doesnt exist so track...')
			self.track(recompute_tracking_vectors=True)
			return
			
		print('load tracking...')

		# progress bar
		if self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=1,
				max_val=3,
				process=f'Load Tracking'
			)
			self.progress_bar_widget.set_value(1)
			self.progress_bar_widget.set_value(2)


		# load forced tracks, tracking vectors, cosine similarity thresholds
		# all of this info needed to run tracking algorithm
		self.load_forced_tracks()
		self.load_tracking_vectors()	
		self.load_cosine_similarity_thresholds()

		# load cell tracking array
		cell_tracks_dict = self.load_cell_tracking_dict()

		# make sure tracking array is valid
		is_valid, invalid_timepoints = self.is_tracking_dict_valid(cell_tracks_dict)
		if is_valid:

			print('cell tracking dict loaded successfully...')

			# global cells
			self.cells = {}
			for global_cell_id, local_id_dict in cell_tracks_dict.items():
				
				# create global cell object
				self.cells[global_cell_id] = GlobalCell(
					global_id=global_cell_id,
					local_id_dict=local_id_dict,
					seg=self
				)

				# update local cell global ids
				for timepoint_id, local_cell_id in local_id_dict.items():
					self.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id = global_cell_id
	
			# compute global colors
			self.compute_cell_colors()
			
		else:
			print(f'tracking dict loaded but is corrupted in timepoints {invalid_timepoints} so retrack...')
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'The tracking data was loaded but was corrupted in timepoints {invalid_timepoints}, so the cells will be retracked.')
			msg.exec()

			# re track cells
			self.track_cells(progress_bar=True)

			# save tracking
			self.save_tracking()



		# reset progress bar
		if self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()
	

	def load_forced_tracks(self):

		'''
		load forced tracks

		'''

		# load forced tracks
		forced_tracks_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'forced_tracks.json'
		)


		# start and end are dicts that map timepoint id to list of local ids
		# track is a dict that maps timepoint id to dict that maps local id in current timepoint
		# to local id in next timepoint
		self.forced_tracks = {
			'start':{timepoint_id:[] for timepoint_id in self.timepoint_ids()},
			'link':{timepoint_id:{} for timepoint_id in self.timepoint_ids()[:-1]},
			'end':{timepoint_id:[] for timepoint_id in self.timepoint_ids()},
			'divide':{timepoint_id:{} for timepoint_id in self.timepoint_ids()}
		}

		# if doesnt exist create and save
		if not exists(forced_tracks_path):
			self.save_forced_tracks()
			return

		# load forced tracks
		# and make sure not corrupted
		# if corrupted then fix and re track
		with open(forced_tracks_path, 'r') as json_file:
			forced_tracks = json.load(json_file)



		# if old version of forced tracks need to convert
		if 'track' in forced_tracks:

			forced_tracks_converted = {
				'start':{timepoint_id:[] for timepoint_id in self.timepoint_ids()},
				'link':{timepoint_id:{} for timepoint_id in self.timepoint_ids()[:-1]},
				'end':{timepoint_id:[] for timepoint_id in self.timepoint_ids()},
				'divide':{timepoint_id:{} for timepoint_id in self.timepoint_ids()}
			}

			# convert start
			for start_forced_track_dict in forced_tracks['start']:
				timepoint_id = int(list(start_forced_track_dict.keys())[0])
				local_cell_id = int(list(start_forced_track_dict.values())[0])
				forced_tracks_converted['start'][timepoint_id].append(local_cell_id)

			# convert end
			for end_forced_track_dict in forced_tracks['end']:
				timepoint_id = int(list(end_forced_track_dict.keys())[0])
				local_cell_id = int(list(end_forced_track_dict.values())[0])
				forced_tracks_converted['end'][timepoint_id].append(local_cell_id)


			# convert track to links
			for track_dict in forced_tracks['track']:

				# iterate through track dict
				for timepoint_id, local_cell_id in track_dict.items():
					if str(int(timepoint_id) + 1) in track_dict:
						cur_cell_id = int(local_cell_id)
						next_cell_id = int(track_dict[str(int(timepoint_id) + 1)])
						forced_tracks_converted['link'][int(timepoint_id)][cur_cell_id] = next_cell_id

			forced_tracks = forced_tracks_converted

		# divide
		if 'divide' not in forced_tracks:
			forced_tracks['divide'] = {timepoint_id:{} for timepoint_id in self.timepoint_ids()}


		# flag to ensure forced tracks valid
		valid = True

		# make sure all start and end tracks have valid local ids
		start_forced_tracks = {}
		for timepoint_id, start_track_timepoint_list in forced_tracks['start'].items():
			start_forced_tracks[int(timepoint_id)] = []
			timepoint = self.get_timepoint(int(timepoint_id))
			for local_cell_id in start_track_timepoint_list:
				if int(local_cell_id) not in timepoint.cells:
					flag = True
					continue
				start_forced_tracks[int(timepoint_id)].append(int(local_cell_id))
		self.forced_tracks['start'] = start_forced_tracks

		end_forced_tracks = {}
		for timepoint_id, end_track_timepoint_list in forced_tracks['end'].items():
			end_forced_tracks[int(timepoint_id)] = []
			timepoint = self.get_timepoint(int(timepoint_id))
			for local_cell_id in end_track_timepoint_list:
				if int(local_cell_id) not in timepoint.cells:
					flag = True
					continue
				end_forced_tracks[int(timepoint_id)].append(int(local_cell_id))
		self.forced_tracks['end'] = end_forced_tracks


		# handle link tracks
		link_forced_tracks = {}
		for timepoint_id, link_timepoint_dict in forced_tracks['link'].items():
			link_forced_tracks[int(timepoint_id)] = {}
			cur_timepoint = self.get_timepoint(int(timepoint_id))
			next_timepoint = self.get_timepoint(int(timepoint_id)+1)
			for local_cell_id_cur, local_cell_id_next in link_timepoint_dict.items():
				if (int(local_cell_id_cur) not in cur_timepoint.cells) or (int(local_cell_id_next) not in next_timepoint.cells):
					flag = True
					continue
				link_forced_tracks[int(timepoint_id)][int(local_cell_id_cur)] = int(local_cell_id_next) 
		self.forced_tracks['link'] = link_forced_tracks

		# handle divide 
		divide_forced_tracks = {}
		for timepoint_id, divide_timepoint_dict in forced_tracks['divide'].items():
			divide_forced_tracks[int(timepoint_id)] = {}
			cur_timepoint = self.get_timepoint(int(timepoint_id))
			next_timepoint = self.get_timepoint(int(timepoint_id)+1)
			for local_cell_id_cur, local_cell_ids_next in divide_timepoint_dict.items():
				if (int(local_cell_id_cur) not in cur_timepoint.cells) or (int(local_cell_ids_next[0]) not in next_timepoint.cells) or (int(local_cell_ids_next[1]) not in next_timepoint.cells):
					flag = True
					continue
				divide_forced_tracks[int(timepoint_id)][int(local_cell_id_cur)] = [int(local_cell_ids_next[0]), int(local_cell_ids_next[1])]
		self.forced_tracks['divide'] = divide_forced_tracks


		# save forced tracks
		self.save_forced_tracks()


		# if invalid
		if not valid:
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText("Invalid cell IDs were found in the forced tracks, so the cells will be retracked.")
			msg.exec()



				
	def load_tracking_vectors(self):

		'''
		load tracking vectors 

		'''

		tracking_vectors_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'tracking_vectors'
		)

		# create dictionary for tracking vectors
		self.tracking_vectors = {}


		# rename files that start with "frame"
		# to make compatible with old versions
		if exists(tracking_vectors_path):
			frame_filenames = [x for x in listdir(tracking_vectors_path) if x.startswith('frame_')]
			for frame_filename in frame_filenames:
				timepoint_id = frame_filename[:-4].split('_')[1]
				old_name = join(tracking_vectors_path, frame_filename)
				new_name = join(tracking_vectors_path, f't{timepoint_id}.npy')
				rename(old_name,  new_name)

		# if doesnt exist then create
		if not exists(tracking_vectors_path):
			mkdir(tracking_vectors_path)
			
			# numpy array for tracking vectors
			tracking_vectors = np.zeros((2, self.timepoint_height(), self.timepoint_width())).astype(np.float32)

			# update dictionary (ignore last timepoint id)
			for timepoint_id in self.timepoint_ids()[:-1]:
				self.tracking_vectors[timepoint_id] = tracking_vectors.copy()

			# save 
			self.save_cosine_similarity_thresholds()
			
			return


		# load all tracking vector timepoints
		for timepoint_tracking_vectors_filename in listdir(tracking_vectors_path):

			# parse frame id
			timepoint_id = int(timepoint_tracking_vectors_filename[:-4][1:])

			# load 
			timepoint_vectors_path = join(tracking_vectors_path, timepoint_tracking_vectors_filename)
			self.tracking_vectors[timepoint_id] = np.load(timepoint_vectors_path).astype(np.float32)



	def load_cosine_similarity_thresholds(self):

		'''
		load cosine similarity thresholds 

		'''

		thresholds_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'cosine_similarity_thresholds'
		)

		# create dictionary to map timepoint id to threshold array
		self.cosine_similarity_thresholds = {}


		# rename files that start with "frame"
		# to make compatible with old versions
		if exists(thresholds_path):
			frame_filenames = [x for x in listdir(thresholds_path) if x.startswith('frame_')]
			for frame_filename in frame_filenames:
				timepoint_id = frame_filename[:-4].split('_')[1]
				old_name = join(thresholds_path , frame_filename)
				new_name = join(thresholds_path, f't{timepoint_id}.npy')
				rename(old_name,  new_name)


		# if doesnt exist create path and files
		if not exists(thresholds_path):
			mkdir(thresholds_path)
			threshold_array = np.zeros((self.timepoint_height(), self.timepoint_width()), dtype=np.float32)

			# set to default
			threshold_array += self.default_cosine_similarity_threshold

			# update dictionary
			for timepoint_id in self.timepoint_ids():
				self.cosine_similarity_thresholds[timepoint_id] = threshold_array.copy()

			# save 
			self.save_cosine_similarity_thresholds()
			return
		

		# load all cosine similarity thresholds
		for timepoint_thresholds_filename in listdir(thresholds_path):

			# parse frame id
			timepoint_id = int(timepoint_thresholds_filename[:-4][1:])

			# load 
			timepoint_thresholds_path = join(thresholds_path , timepoint_thresholds_filename)
			self.cosine_similarity_thresholds[timepoint_id] = np.load(timepoint_thresholds_path).astype(np.float32)



	def load_collections(self):

		'''
		load collections

		'''

		# create path
		collections_path = join(self.configs['data_specs']['working_directory'], 'collections.pkl')

		# if doesnt exist empty dict
		if not exists(collections_path):
			collections = {'cell':{}, 'node':{}, 'edge':{}}
		else:

			# load the data back using pickle
			with open(collections_path, 'rb') as f:
				collections = pickle.load(f)

		# store collections as attribute
		self.collections = collections

		# validate collections
		self.validate_collections()

		# initialize collection metrics
		self.initialize_collection_metrics()

		# remove and create new all collections
		for structure_type, collections_dict in collections.items():

			# name for all collection
			all_collection_name = f'all {structure_type}s'

			# remove collection
			if all_collection_name in collections_dict:
				del collections_dict[all_collection_name]

			# create new collection with all structure ids
			self.create_collection(
				collection_type=structure_type,
				collection_name=all_collection_name
			)

			# population collection with all ids
			self.populate_collection_with_all_structure_ids(
				collection_type=structure_type,
				collection_name=all_collection_name
			)


		# save collections
		self.save_collections()

		return collections


	def validate_collections(self):

		'''
		validates collection has all fields

		'''


		# remove any - from names
		for structure_type, structure_dict in self.collections.items():
			self.collections[structure_type] = {name.replace('-', ':'): value for name, value in structure_dict.items()
		}

		# keep track of collections that have ids removed
		invalid_ids_string = ''

		# iterate through collections
		for collection_type in self.collections:
			for collection_name, collection_dict in self.collections[collection_type].items():

				if ('colormap type' not in collection_dict) or ('colormap' not in collection_dict):
					collection_dict['colormap type'] = 'random'
					collection_dict['colormap'] = 'global'

				if 'colormap metric type' not in collection_dict:
					collection_dict['colormap metric type'] = None

				# a collection saved with a metric type that no longer exists cannot be colored by that
				# metric, so reset it to a random colormap rather than failing to load the collection
				if collection_dict['colormap metric type'] is not None and collection_dict['colormap metric type'] not in metrics:
					collection_dict['colormap metric type'] = None
					collection_dict['colormap metric'] = None
					collection_dict['colormap type'] = 'random'
					collection_dict['colormap'] = 'global'

				if 'colormap metric' not in collection_dict:
					collection_dict['colormap metric'] = None

				if 'colormap range min' not in collection_dict:
					collection_dict['colormap range min'] = None

				if 'colormap range max' not in collection_dict:
					collection_dict['colormap range max'] = None

				# trajectory settings used to live only in the collections table, so
				# collections saved before that moved here have no value for them
				if 'trajectory color' not in collection_dict:
					collection_dict['trajectory color'] = 'random'

				if 'trajectory type' not in collection_dict:
					collection_dict['trajectory type'] = 'circles'

				if 'metric configs' not in collection_dict:
					collection_dict['metric configs'] = {}

				# iterate though all metric configs
				# and copy the default metric config if it doesnt exist
				for metric_config in METRIC_CONFIGS:
					if metric_config not in collection_dict['metric configs']:
						collection_dict['metric configs'][metric_config] = copy.deepcopy(METRIC_CONFIGS[metric_config])

				# make sure metric is valid
				if collection_dict['colormap type'] == 'metric':
					if collection_dict['colormap metric'] not in metrics[collection_dict['colormap metric type']][collection_type]:
						collection_dict['colormap metric'] = None
						collection_dict['colormap metric type'] = None
						collection_dict['colormap type'] = 'random'

				# iterate through timepoints
				for timepoint_id, local_structure_id_set in enumerate(collection_dict['ids'], start=1):
					timepoint = self.get_timepoint(timepoint_id)

					# iterate through structure ids
					for local_structure_id in list(local_structure_id_set):
						if not timepoint.is_structure_id_valid(collection_type, local_structure_id):
							collection_dict['ids'][timepoint_id-1].remove(local_structure_id)
							invalid_ids_string += f'{collection_type} - {collection_name} - Timepoint: {timepoint_id} -> {local_structure_id}\n'

		# save collections in case removed ids
		if len(invalid_ids_string) > 0:
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Removed the following invalid collection IDs:\n\n{invalid_ids_string}')
			msg.exec()


		# save collections
		self.save_collections()



	def create_collection(
		self,
		collection_type,
		collection_name,
		colormap_type='random',
		colormap='global',
		edge_width=3,
		node_radius=2,
	):

		'''
		creates a collection

		'''

		# copy metric configs
		# and set last timepoint id 
		metric_configs = copy.deepcopy(METRIC_CONFIGS)
		metric_configs['timepoint ID last']['value'] = self.num_timepoints()


		# add collection to dictionary
		self.collections[collection_type][collection_name] = {
			'colormap metric type': None,
			'colormap type': colormap_type,
			'colormap': colormap, 
			'colormap metric': None, 
			'colormap range min': None,
			'colormap range max': None,
			'trajectory color': 'random',
			'trajectory type': 'circles',
			'metric configs': metric_configs
		}

		# extra params for node/edge
		if collection_type == 'edge':
			self.collections[collection_type][collection_name]['width'] = edge_width
		elif collection_type == 'node':
			self.collections[collection_type][collection_name]['radius'] = node_radius


		# initialize ids
		self.collections[collection_type][collection_name]['ids'] = [set() for _ in range(self.num_timepoints())]

		# initialize metric for collection
		self.initialize_collection_metrics_for_collection(collection_type, collection_name)
		


	def populate_collection_with_all_structure_ids(
		self,
		collection_type,
		collection_name
	):

		'''
		populate collection with all structure ids

		'''

		# for each timepoint all structures
		for timepoint in self.timepoints:
			self.collections[collection_type][collection_name]['ids'][timepoint.id-1] = set(timepoint.structure_ids(collection_type))


	def working_directory_exists(self):

		'''
		check if working directory path still exists
		'''

		return isdir(self.configs['data_specs']['working_directory'])


	def save_collections(self):

		'''
		save collections

		'''
		
		# create path
		collections_path = join(self.configs['data_specs']['working_directory'], 'collections.pkl')

		with open(collections_path, 'wb') as f:
			pickle.dump(self.collections, f)


	def save_tracking(
		self, 
		timepoints=None
	):

		'''
		saves tracking info

		'''

		print(f'save tracking - timepoints: {timepoints if timepoints is not None else "all"}')

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# create tracking dir path
		tracking_dir_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking'
		)
		if not exists(tracking_dir_path):
			mkdir(tracking_dir_path)

		# save tracking json
		cell_tracks_path = join(
			tracking_dir_path,
			'cell_tracks.json'
		)

		# create dictionary of tracking data
		cell_tracks = {global_cell_id:global_cell.local_id_dict for global_cell_id, global_cell in self.cells.items()}


		# make sure all values are int
		cell_tracks = {
			int(k): {int(inner_k): int(inner_v) for inner_k, inner_v in v.items()} for k, v in cell_tracks.items()
		}

		# save cell tracks to json
		with open(cell_tracks_path, "w") as json_file:
			json.dump(cell_tracks, json_file, indent=4)

		# save tracking info
		self.save_forced_tracks()
		self.save_tracking_vectors(timepoints=timepoints)
		self.save_cosine_similarity_thresholds(timepoints=timepoints)


	def is_structure_id_valid(self, structure_type, structure_id):

		'''
		checks if structure id is valid

		'''

		if structure_type == 'cell':
			return structure_id in self.cells
		elif structure_type == 'edge':
			return structure_id in self.edges
		elif structure_type == 'node':
			return structure_id in self.nodes


	def is_cell_id_valid(self, cell_id):

		'''
		check if cell is valid

		'''

		return cell_id in self.cells 


	def invalid_structure_ids(self, structure_type, structure_ids, id_type, timepoint_id):

		'''
		returns invalid cell ids

		'''

		if structure_ids == 'all':
			return []

		invalid_ids = []

		# if global then check if structure valid in time series
		# otherwise check if structure is valid in timepoint
		if id_type == 'global':
			obj = self
		elif id_type == 'local':
			obj = self.get_timepoint(timepoint_id)

		for structure_id in structure_ids:
			if not obj.is_structure_id_valid(structure_type, structure_id):
				invalid_ids.append(structure_id)

		return invalid_ids


	def cell_edge_ids(self, global_cell_id):
		
		'''
		given a global cell id, returns all global edge ids for that cell

		'''
		
		# iterate through local cells, get edges, and convert back to global
		global_edge_ids = []
		for timepoint_id, local_cell_id in self.cells[global_cell_id].local_id_dict.items():

			# get local edges ids for cell in timepoint
			local_edge_ids = self.get_timepoint(timepoint_id).get_cell(local_cell_id).edge_ids()

			# get global ids for local edges and append to global edge ids 
			global_edge_ids += self.local_edge_ids_to_global_edge_ids(timepoint_id, local_edge_ids)

		# remove duplicated
		global_edge_ids = list(set(global_edge_ids))

		# remove none
		global_edge_ids = [edge_id for edge_id in global_edge_ids if edge_id is not None]

		# sort
		global_edge_ids.sort()

		return global_edge_ids


	def get_structure(self, structure_type, structure_id):

		'''
		gets structure

		'''

		if structure_type == 'cell':
			return self.get_cell(structure_id)
		elif structure_type == 'edge':
			return self.get_edge(structure_id)
		elif structure_type == 'node':
			return self.get_node(structure_id)
	

	def get_cell(self, structure_id):

		'''
		get global cell

		'''

		return self.cells[structure_id]


	def get_edge(self, structure_id):

		'''
		get global edge

		'''

		return self.edges[structure_id]


	def get_node(self, structure_id):

		'''
		get global node

		'''

		return self.nodes[structure_id]


	def get_cell_local_edge_ids_in_timepoint(self, timepoint_id, global_cell_id):

		'''
		edge ids

		'''

		# get local cell
		local_cell_id = self.global_cell_id_to_local_cell_id(timepoint_id, global_cell_id)

		# get cell
		if local_cell_id > 0:
			cell = self.get_timepoint(timepoint_id).get_cell(local_cell_id)
			return cell.edge_ids()
		else: 
			return []


	def get_cell_local_node_ids_in_timepoint(self, timepoint_id, global_cell_id):

		'''
		node ids

		'''

		# get local cell
		local_cell_id = self.global_cell_id_to_local_cell_id(timepoint_id, global_cell_id)

		# get cell
		if local_cell_id > 0:
			cell = self.get_timepoint(timepoint_id).get_cell(local_cell_id)
			return cell.node_ids()
		else:
			return []
		

	def cell_node_ids(self, cell_id):

		'''
		gets all node ids for cell

		'''


		# iterate through local cells, get nodes, and convert back to global
		global_node_ids = []
		for timepoint_id, local_cell_id in self.cells[cell_id].local_id_dict.items():

			# get local edges ids for cell in timepoint
			local_node_ids = self.get_timepoint(timepoint_id).get_cell(local_cell_id).node_ids()

			# get global ids for local edges and append to global edge ids 
			global_node_ids += self.local_node_ids_to_global_node_ids(timepoint_id, local_node_ids)

		# remove duplicated and sort
		global_node_ids = list(set(global_node_ids))
		global_node_ids.sort()

		return global_node_ids

	def add_division_forced_track(
		self,
		forced_track_dict
	):

		'''
		add division forced track

		'''

		# extract forced track info
		timepoint_ids = sorted(forced_track_dict.keys())
		timepoint_id_parent, timepoint_id_children = timepoint_ids[0], timepoint_ids[1]
		cell_id_parent = forced_track_dict[timepoint_id_parent][0]
		cell_id_child_a, cell_id_child_b = forced_track_dict[timepoint_id_children][0], forced_track_dict[timepoint_id_children][1]


		# dont allow if division already exists for parent
		if cell_id_parent in self.forced_tracks['divide'][timepoint_id_parent]:
			return False, f'Divide Forced Track Failed: Cell id {cell_id_parent} in Timepoint {timepoint_id_parent} already has a divide track!'

		# dont allow if child cell is a child cell of another division
		for p_cell_id, c_cell_ids in self.forced_tracks['divide'][timepoint_id_parent].items():
			if cell_id_child_a in c_cell_ids:
				return False, f'Divide Forced Track Failed: Cell ID {cell_id_child_a} is already a daughter cell in a divide track in Timepoint {timepoint_id_children}!'

			if cell_id_child_b in c_cell_ids:
				return False, f'Divide Forced Track Failed: Cell ID {cell_id_child_b} is already a daughter cell in a divide track in Timepoint {timepoint_id_children}!'

		# remove any link tracks between parent
		if cell_id_parent in self.forced_tracks['link'][timepoint_id_parent]:
			del self.forced_tracks['link'][timepoint_id_parent][cell_id_parent]

		# remove any link for children
		self.forced_tracks['link'][timepoint_id_parent] = {k: v for k, v in self.forced_tracks['link'][timepoint_id_parent].items() if v not in [cell_id_child_a, cell_id_child_b]}
	


		# add to forced tracks
		self.forced_tracks['divide'][timepoint_id_parent][cell_id_parent] = [cell_id_child_a, cell_id_child_b]

		
		# save forced tracks
		self.save_forced_tracks()

		return True, f'Divide Forced Track Success!\n\nParent Timepoint ID: {timepoint_id_parent}\nParent Local Cell ID: {cell_id_parent}\n\nChildren Timepoint ID: {timepoint_id_children}\nChildren Local Cell IDs: {[cell_id_child_a, cell_id_child_b]}'
	

	def add_link_forced_track(
		self,
		forced_track
	):

		'''
		add start/end start tracks

		'''

		valid_forced_tracks, invalid_forced_tracks = [], []

		# get minimum timepoint id
		timepoint_id = min(forced_track.keys())

		# iterate through timepoints
		for timepoint_id in sorted(forced_track.keys()):

			# get next timepoint
			next_timepoint_id = timepoint_id + 1

			# if next timepoint not in forced track then break
			if next_timepoint_id not in forced_track:
				break

			# get local cell id
			cur_local_cell_id = forced_track[timepoint_id]
			next_local_cell_id = forced_track[next_timepoint_id]

			# remove any forced tracks that are conflicting
			# delete division forced track
			if cur_local_cell_id in self.forced_tracks['divide'][timepoint_id]:
				del self.forced_tracks['divide'][timepoint_id][cur_local_cell_id]

			# delete division forced track if next cell is one of its daughters
			for parent_cell_id, daughter_cell_ids in list(self.forced_tracks['divide'][timepoint_id].items()):
				if next_local_cell_id in daughter_cell_ids:
					del self.forced_tracks['divide'][timepoint_id][parent_cell_id]

			# delete conflicting link forced track
			if cur_local_cell_id in self.forced_tracks['link'][timepoint_id]:
				del self.forced_tracks['link'][timepoint_id][cur_local_cell_id]
	
			# delete conflicting forced track for with next cell id
			for c_cell_id, n_cell_id in list(self.forced_tracks['link'][timepoint_id].items()):
				if n_cell_id == next_local_cell_id:
					del self.forced_tracks['link'][timepoint_id][c_cell_id]

			# delete conflicting end track
			if cur_local_cell_id in self.forced_tracks['end'][timepoint_id]:
				self.forced_tracks['end'][timepoint_id].remove(cur_local_cell_id)
			
			# delete conflicting start track
			if next_local_cell_id in self.forced_tracks['start'][next_timepoint_id]:
				self.forced_tracks['start'][next_timepoint_id].remove(next_local_cell_id)
		
			# add forced
			valid_forced_tracks.append([timepoint_id, cur_local_cell_id, next_local_cell_id])
			self.forced_tracks['link'][timepoint_id][cur_local_cell_id] = next_local_cell_id

		
		# save forced tracks
		if len(valid_forced_tracks) > 0:
			self.save_forced_tracks()


		return valid_forced_tracks, invalid_forced_tracks


	def add_start_end_forced_tracks(
		self,
		forced_tracks,
		forced_track_type
	):

		'''
		add start/end start tracks

		'''

		valid_forced_tracks, invalid_forced_tracks = [], []


		# forced tracks is a list of lists
		for forced_track_list in forced_tracks:

			# extract from forced track list
			timepoint_id, local_cell_id = forced_track_list

			# dont allow duplicate start track
			if forced_track_type == 'start' and local_cell_id in self.forced_tracks['start'][timepoint_id]:
				invalid_forced_tracks.append([timepoint_id, local_cell_id, 'start forced track already exists'])
				continue

			# dont allow duplicate end track
			if forced_track_type == 'end' and local_cell_id in self.forced_tracks['end'][timepoint_id]:
				invalid_forced_tracks.append([timepoint_id, local_cell_id, 'end forced track already exists'])
				continue

			# remove conflicting link track for start tracks
			if forced_track_type == 'start' and timepoint_id > 1:
				for c_cell_id, n_cell_id in list(self.forced_tracks['link'][timepoint_id-1].items()):
					if n_cell_id == local_cell_id:
						del self.forced_tracks['link'][timepoint_id-1][c_cell_id]
			
			# remove conflicting link track for end tracks
			# last timepoint has no links because there is no next timepoint
			if forced_track_type == 'end' and timepoint_id < self.num_timepoints() and (local_cell_id in self.forced_tracks['link'][timepoint_id]):
				del self.forced_tracks['link'][timepoint_id][local_cell_id]
		
			valid_forced_tracks.append([timepoint_id, local_cell_id])

			# add forced track
			self.forced_tracks[forced_track_type][timepoint_id].append(local_cell_id)


		# save forced tracks
		if len(valid_forced_tracks) > 0:
			self.save_forced_tracks()


		return valid_forced_tracks, invalid_forced_tracks




	def timepoints_of_cell(self, global_cell_id):

		'''
		gets list of timepoints that global cell id appears in

		'''

		return self.cells[global_cell_id].timepoint_ids()
	

	def save_forced_tracks(self):

		'''
		save forced tracks

		'''	

		print('save forced tracks...')

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		out_path_forced_tracks = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'forced_tracks.json'
		)
		
		with open(out_path_forced_tracks, 'w') as json_file:
			json.dump(self.forced_tracks, json_file, indent=4)
	


	def is_tracking_dict_valid(self, tracking_dict, timepoint_ids=None):

		'''
		checks if tracking arrays is valid by ensuring
			- each local cell appears exactly once

		'''

		if self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=0,
				max_val=2,
				process=f'Validate Tracking'
			)
			self.progress_bar_widget.set_value(1)


		# by default check all timepoints
		timepoint_ids = self.timepoint_ids()


		# create dictionary from tracking dict that maps timepoint 
		# ids to a list of local cell ids
		tracking_timepoint_dict = {timepoint_id: [] for timepoint_id in self.timepoint_ids()}
		for global_cell_id, timepoint_dict in tracking_dict.items():
			for timepoint_id, local_cell_id in timepoint_dict.items():
				tracking_timepoint_dict[timepoint_id].append(local_cell_id)
			

		# iterate through all timepoints
		# and makes sure tracking array has all cell ids
		invalid_timepoints = []
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# check if the array contains exactly the cell ids
			cell_id_set = set(timepoint.cell_ids())

			# if all local cells ids set doesnt match from timepoint dict
			if cell_id_set != set(tracking_timepoint_dict[timepoint_id]):
				invalid_timepoints.append(timepoint_id)
				continue

		# reset progress bar
		if self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()

		# return true if no invalid timepoints

		return len(invalid_timepoints) == 0, invalid_timepoints

	


	def tracking_pre_computed(self):

		'''
		checks if tracking was pre computed

		'''


		tracking_array_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking_array.npy'
		)

		return exists(tracking_array_path)


	def tracking_exists(self):

		'''
		true if tracking array exists

		'''

		return len(self.cells) > 0


	def edge_tracking_exists(self):

		'''
		check if edge tracking exists

		'''

		return self.edges is not None


	def node_tracking_exists(self):

		'''
		check if node tracking exists 

		'''

		return self.nodes is not None


	def untracked_nodes_or_edges_exist(self):

		'''
		true if any node or edge doesnt have a global id

		'''

		# iterate through timepoints with node-edge segmentation
		for timepoint in self.timepoints:
			if timepoint.node_edge_exists():
				for structure in [*timepoint.nodes.values(), *timepoint.edges.values()]:
					if structure.global_id is None:
						return True

		return False

	

	def create_cell_tracking_iou(
		self,
		timepoint_id_prev, 
		timepoint_id_cur
	):

		'''
		compute iou between all cells in previous timepoint and their overlapping cells 
		in the current timepoint and store in a list of lists where each
		element is [iou, prev_cell_id, cur_cell_id] and sort by iou

		'''

		# get timepoints
		timepoint_prev, timepoint_cur = self.get_timepoint(timepoint_id_prev), self.get_timepoint(timepoint_id_cur)

		# get cell ids for both timepoints
		cell_ids_prev, cell_ids_cur = timepoint_prev.cell_ids(), timepoint_cur.cell_ids()

		# initialize iou list
		iou_list = []

		# iterate through all cells in prev timepoint
		for cell_id_prev in cell_ids_prev:

			# if cell id prev is an end track then dont allow it
			# to be tracked to next timepoint so continue
			if cell_id_prev in self.forced_tracks['end'][timepoint_id_prev]:
				continue

			# if cell id prev is a parent in divide track
			# to be tracked to next timepoint so continue
			if cell_id_prev in self.forced_tracks['divide'][timepoint_id_prev]:
				continue

			# get coordinates from previous cell
			cell_prev_coords = timepoint_prev.get_cell(cell_id_prev).coords

			# apply mask to current timepoint to get overlapping cell ids
			overlapping_cell_ids_cur = timepoint_cur.labeled_image[cell_prev_coords[:,1], cell_prev_coords[:,0]]

			# compile all children of divide tracks
			divide_cell_ids_children = {child_cell_id for child_cell_id_list in self.forced_tracks['divide'][timepoint_id_prev].values() for child_cell_id in child_cell_id_list}

			# iterate through all overlapping cells from current timepoint
			for cell_id_cur in np.unique(overlapping_cell_ids_cur):

				# ignore cell id of 0 which
				# is background in instance segmentation
				if cell_id_cur == 0:
					continue

				# ignore cell with forced start track
				if cell_id_cur in self.forced_tracks['start'][timepoint_id_cur]:
					continue

				# ignore cells that are children of division
				if cell_id_cur in divide_cell_ids_children:
					continue

				# get cell coordinates
				cell_cur_coords = timepoint_cur.get_cell(cell_id_cur).coords
				
				# compute intersection and union
				intersection = (overlapping_cell_ids_cur == cell_id_cur).sum()
				union = len(cell_prev_coords) + len(cell_cur_coords) - intersection
				iou = intersection / union

				# ignore all ious less than threshold if threshold is mathematically relevant
				if (self.configs['tracking']['iou_threshold'] > 0) and (iou < self.configs['tracking']['iou_threshold']):
					continue
			
				# store in list
				iou_list.append([iou, int(cell_id_prev), int(cell_id_cur)])


		# manipulate ious dict for forced track
		# to indicate these cells must be associated force to iou=2
		for prev_cell_id, cur_cell_id in self.forced_tracks['link'][timepoint_id_prev].items():
			iou_list.append([2, prev_cell_id, cur_cell_id])
		
		# sort by increasing iou
		iou_list.sort(key=lambda x: x[0], reverse=True)

		return iou_list


	def get_end_forced_tracks(self):

		'''
		get end forced tracks

		'''

		# store in list of tuples (timepoint id, local cell id)
		end_forced_tracks = []

		# iterate through forced tracks
		for forced_track in self.forced_tracks:
			if 'type' in forced_track and forced_track['type'] == 'end':
				timepoint_id = [key for key in list(forced_track.keys()) if key != 'type'][0]
				cell_id = forced_track[timepoint_id]
				end_forced_tracks.append((timepoint_id, cell_id))

		return end_forced_tracks

	def get_start_forced_tracks(self):

		'''
		get start forced tracks

		'''

		# store in list of tuples (timepoint id, local cell id)
		start_forced_tracks = []

		# iterate through forced tracks
		for forced_track in self.forced_tracks:
			if 'type' in forced_track and forced_track['type'] == 'start':
				timepoint_id = [key for key in list(forced_track.keys()) if key != 'type'][0]
				cell_id = forced_track[timepoint_id]
				start_forced_tracks.append((timepoint_id, cell_id))

		return start_forced_tracks


	def node_edge_corrected(
		self, 
		timepoint_ids,
		track,
		affected_cell_ids=None,
		update_binary_segmentation_and_instance_segmentation=True
	):

		'''
		update after node-edge correction made
	
		'''

		print(f'node-edge corrected (seg time series) - timepoints: {timepoint_ids}')

		#  iterate through timepoints
		for t_id in timepoint_ids:

			# get timepoints
			timepoint = self.get_timepoint(t_id)

			# save node-edge segmentation
			timepoint.save_node_edge_segmentation()

			# update instance and binary segmentation

			# update binary and instance segmentation
			if update_binary_segmentation_and_instance_segmentation:

				# get affected cell ids for timepoints
				affected_cell_ids_timepoint = affected_cell_ids[t_id] if affected_cell_ids is not None and t_id in affected_cell_ids else None
				
				# update the instance and binary segmentation
				timepoint.update_instance_and_binary_segmentation_after_node_edge_correction(
					cell_ids=affected_cell_ids_timepoint
				)	


		# remove forced tracks if tracking exists
		forced_tracks_removed = []
		if self.tracking_exists():
			forced_tracks_removed = self.remove_forced_tracks_for_modified_timepoints(
				timepoint_ids=timepoint_ids
			)

		# re track if needed else
		# add to modified timepoints 
		if track:
			self.track(
				timepoints=timepoint_ids,
				track_nodes_and_edges=True
			)
		else:
			self.modified_timepoints['tracking'].update(timepoint_ids)


		# update collections
		self.update_collections(timepoints=timepoint_ids)

		return forced_tracks_removed


	def node_edge_exists(self):

		'''
		node-edge segmentation exists if for at least one timepoint
		node and edge are not none
		
		'''

		# iterate through timepoints
		for timepoint in self.timepoints:
			if timepoint.node_edge_exists():
				return True

		return False

	def track(	
		self, 
		timepoints=None,
		recompute_tracking_vectors=False,
		progress_bar=True,
		track_nodes_and_edges=False
	):

		'''
		track

		'''


		# if timepoints is empty dont do anything
		if timepoints is not None and len(timepoints) == 0:
			return

		print(f'track - timepoints: {timepoints if timepoints is not None else "all"}')

		# create output dir
		tracking_dir = join(self.configs['data_specs']['working_directory'], 'tracking')
		if not exists(tracking_dir):
			mkdir(tracking_dir)

		# try to load all other tracking information
		if self.cosine_similarity_thresholds is None:
			self.load_cosine_similarity_thresholds()
		if self.tracking_vectors is None:
			self.load_tracking_vectors()
		if self.forced_tracks is None:
			self.load_forced_tracks()

		# timepoints to save tracking info for
		timepoints_to_save = timepoints

		if timepoints is not None:

			# if other timepoints were modified without being tracked then track all modified
			# timepoints first so that all timepoints have up to date global ids
			if len(self.modified_timepoints['tracking'] - set(timepoints)) > 0:
				modified_timepoints = self.get_modified_timepoints('tracking')
				self.track_cells(
					timepoint_ids=modified_timepoints,
					progress_bar=progress_bar
				)
				timepoints_to_save = sorted(set(timepoints) | set(modified_timepoints))

		# track cells
		self.track_cells(
			timepoint_ids=timepoints,
			recompute_tracking_vectors=recompute_tracking_vectors,
			progress_bar=progress_bar
		)


		# save tracking info
		self.save_tracking(timepoints=timepoints_to_save)


		# track nodes
		if self.node_edge_exists() and track_nodes_and_edges:
			self.track_nodes(progress_bar=progress_bar)
			self.track_edges(progress_bar=progress_bar)


	def track_cells_process_iou_list(
		self,
		iou_list,
		timepoint_id,
		tracking_vectors=None,
	):

		'''
		processes iou lis for tracking

		'''

		# get timepoint objects
		prev_timepoint, cur_timepoint = self.get_timepoint(timepoint_id - 1), self.get_timepoint(timepoint_id)

		# create tracking dict for timepoint
		timepoint_tracking_dict_prev_to_cur = {}
		timepoint_tracking_dict_cur_to_prev = {}

		# iterate through iou list
		for iou_candidate in iou_list:

			# extract cell ids
			iou, prev_cell_id, cur_cell_id  = iou_candidate

			# prev cell id cant appear more than once
			if prev_cell_id in timepoint_tracking_dict_prev_to_cur:
				continue

			# cur cell cant appear more than once
			if cur_cell_id in timepoint_tracking_dict_cur_to_prev:
				continue

			# if using tracking vectors
			if tracking_vectors is not None:

				# get cells
				prev_cell, cur_cell = prev_timepoint.get_cell(prev_cell_id), cur_timepoint.get_cell(cur_cell_id)

				# compute displacement between their centroids
				displacement = np.array(cur_cell.centroid()) - np.array(prev_cell.centroid())

				# get vector from tracking field for previous timepoint cells centroid
				prev_cell_x, prev_cell_y = prev_cell.centroid(pixel_coords=True)
				tracking_vector_field_vector = tracking_vectors[:, prev_cell_y, prev_cell_x]

				# get cosine similarity threshold
				cosine_similarity_threshold = self.cosine_similarity_thresholds[prev_timepoint.id][prev_cell_y, prev_cell_x]

				# compute cosine similarity
				cosine_similarity = utils.cosine_similarity(
					tracking_vector_field_vector, 
					displacement
				)
			
				# if cosine similarity is less than threshold
				# and not a forced track (max iou <=1 ) then dont track
				if (cosine_similarity < cosine_similarity_threshold) and (iou <= 1):
					continue

			# store in dictionary
			timepoint_tracking_dict_prev_to_cur[int(prev_cell_id)] = int(cur_cell_id)
			timepoint_tracking_dict_cur_to_prev[int(cur_cell_id)] = int(prev_cell_id)

		return timepoint_tracking_dict_prev_to_cur, timepoint_tracking_dict_cur_to_prev



	def reset_tracking_for_timepoints(self, timepoint_ids):

		'''
		for all timepoints specified to track
		reset the global id attribute and remove 
		from global cells except for case when
		cell hasn't changed and starts in the timepoint

		'''


		# iterate through all timepoints
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# iterate through global cells
			# and remove trace of any local cell in timepoint
			for global_cell_id in list(self.cells.keys()):

				# get global cell object
				global_cell = self.cells[global_cell_id]

				# do nothing if doesnt exist in timepoint
				if not global_cell.exists_in_timepoint(timepoint_id):
					continue

				# if at least one timepoint exists after the current timepoint then
				# create a new cell
				forward_cell_dict = global_cell.local_id_dict_from_timepoint(timepoint_id=timepoint_id+1, direction='forward')
				if len(forward_cell_dict) > 0:
					new_global_cell = self.create_cell(forward_cell_dict)

				# remove forward timepoint from global cell
				global_cell.local_id_dict = global_cell.local_id_dict_from_timepoint(timepoint_id=timepoint_id-1, direction='backward')

				# if no timepoints left then delete current globalcell
				if global_cell.num_timepoints() == 0:
					del self.cells[global_cell_id]

			# iterate through each cell in timepoint
			# and create a new cell global cell
			for local_cell_id, local_cell in timepoint.cells.items():
				self.create_cell({timepoint_id:local_cell_id})


	def track_cells(
		self, 
		timepoint_ids=None,
		recompute_tracking_vectors=False,
		progress_bar=True
	):

		'''
		tracks cells across timepoints 

		'''

		print(f'track cells - timepoints: {timepoint_ids if timepoint_ids is not None else "all"}')

		# if timepoint ids not provided then track all timepoints
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()

		# setup progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=1,
				max_val=len(self.timepoint_ids()),
				process=f'Track Cells'
			)

		# for all timepoints specified to track
		# reset the global id attribute and remove 
		# from global cells
		self.reset_tracking_for_timepoints(timepoint_ids=timepoint_ids)

		# always need to add the next timepoint id since tracking algorithm
		# makes association between timepoint and previous timepoint, so need 
		# to also force association between next timepoint and timepoint
		# also remove invalid timepoint
		timepoint_ids_corrected = sorted(timepoint_ids)
		timepoint_ids = sorted(set(timepoint_ids + [x + 1 for x in timepoint_ids if x <= self.num_timepoints()]))

	
		# store tracking in dictionary that maps timepoint ids to another dictionary
		# that maps previous local cell id to current local cell id
		# reversed tracking maps global id to local id
		tracking_dict_prev_to_cur = {}
		tracking_dict_cur_to_prev = {}

		# iterate through all timepoints to retrack
		for timepoint_id in timepoint_ids:

			# set progress bar
			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint_id)
				self.progress_bar_widget.set_text(f'Track Cells - Timepoint {timepoint_id}')

			# remove timepoint from modified timepoints
			if timepoint_id in self.modified_timepoints['tracking']:
				self.modified_timepoints['tracking'].remove(timepoint_id)

			# if timepoint is greater than last because tracking last timepoint
			# then just create an empty dict
			timepoint_tracking_dict_prev_to_cur = {}
			timepoint_tracking_dict_cur_to_prev = {}

			# get current timepoint
			cur_timepoint = self.get_timepoint(timepoint_id)

			# do nothing for timepoint 1
			if timepoint_id == 1:
				continue

			# get previous timepoint
			prev_timepoint = self.get_timepoint(timepoint_id-1)

			# compute associations between timepoints
			if timepoint_id < (self.num_timepoints() + 1):


				# for each cell in the current timepoint
				# compute its iou with its overlapping cells in the previous
				# timepoint and store in list of lists where each
				# inner list is [iou, prev_cell_id, cur_cell_id]
				iou_list = self.create_cell_tracking_iou(
					timepoint_id_prev=timepoint_id-1, 
					timepoint_id_cur=timepoint_id
				)

				# recompute tracking vectors if flag set or doesnt exist
				# otherwise take stored tracking vectors
				tracking_vectors = None if recompute_tracking_vectors or (prev_timepoint.id not in self.tracking_vectors) else self.tracking_vectors[prev_timepoint.id]
			
				# process iou list to associate cells
				timepoint_tracking_dict_prev_to_cur, timepoint_tracking_dict_cur_to_prev = self.track_cells_process_iou_list(
					iou_list=iou_list,
					timepoint_id=timepoint_id,
					tracking_vectors=tracking_vectors
				)

				# if tracking vectors is none then 
				# need to recompute tracking vectors
				# and repeat processing
				if tracking_vectors is None:

					# compute tracking vectors for timepoint
					tracking_vectors = self.compute_tracking_vectors_for_timepoint(
						timepoint_prev=prev_timepoint,
						timepoint_cur=cur_timepoint,
						timepoint_tracking_dict_prev_to_cur=timepoint_tracking_dict_prev_to_cur,
						save=True
					)

					# process iou list with tracking vectors
					timepoint_tracking_dict_prev_to_cur, timepoint_tracking_dict_cur_to_prev = self.track_cells_process_iou_list(
						iou_list=iou_list,
						timepoint_id=timepoint_id,
						tracking_vectors=tracking_vectors
					)

				# store timepoint tracking dict
				tracking_dict_prev_to_cur[timepoint_id] = timepoint_tracking_dict_prev_to_cur
				tracking_dict_cur_to_prev[timepoint_id] = timepoint_tracking_dict_cur_to_prev



		# make connections between cells
		for timepoint_id, timepoint_tracking_dict_prev_to_cur in tracking_dict_prev_to_cur.items():

			# get timepoint objects
			prev_timepoint = self.get_timepoint(timepoint_id - 1)
			cur_timepoint = self.get_timepoint(timepoint_id)

			# iterate through all previous cells
			for prev_local_cell_id in prev_timepoint.cell_ids():

				# update if connection made
				if prev_local_cell_id in timepoint_tracking_dict_prev_to_cur:

					# get global id and cur local cell id
					prev_global_cell_id = prev_timepoint.get_cell(prev_local_cell_id).global_id
					prev_global_cell = self.cells[prev_global_cell_id]
					
					# get current cell
					cur_local_cell_id = timepoint_tracking_dict_prev_to_cur[prev_local_cell_id]
					cur_global_cell_id = cur_timepoint.get_cell(cur_local_cell_id).global_id


					# store future of prev
					prev_future_local_id_dict = prev_global_cell.local_id_dict_from_timepoint(timepoint_id, direction='forward')

					# update future of prev cell with future of cur cell
					cur_global_cell = self.cells[cur_global_cell_id]
					cur_future_local_id_dict = cur_global_cell.local_id_dict_from_timepoint(timepoint_id, direction='forward')
			
					# update prev global cell
					prev_global_cell.update(cur_future_local_id_dict)
			
					# remove cur cell
					del self.cells[cur_global_cell_id]				

		
		# handle start and end tracks
		for timepoint_id, start_track_timepoint_list in self.forced_tracks['start'].items():
			for local_cell_id in start_track_timepoint_list:
			
				# get global cell
				global_cell_id = self.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id
				global_cell = self.cells[global_cell_id]

				# remove past cells from start cell and create new cell if needed for past
				past_cell_dict = global_cell.local_id_dict_from_timepoint(timepoint_id-1, direction='backward')
				global_cell.local_id_dict = global_cell.local_id_dict_from_timepoint(timepoint_id, direction='forward')

				if len(past_cell_dict) > 0:
					self.create_cell(past_cell_dict)

		for timepoint_id, end_track_timepoint_list in self.forced_tracks['end'].items():
			for local_cell_id in end_track_timepoint_list:
	
				# get global cell
				global_cell_id = self.get_timepoint(timepoint_id).get_cell(local_cell_id).global_id
				global_cell = self.cells[global_cell_id]

				# remove future cells from end cell and create new cell if needed for future
				future_cell_dict = global_cell.local_id_dict_from_timepoint(timepoint_id+1, direction='forward')
				global_cell.local_id_dict = global_cell.local_id_dict_from_timepoint(timepoint_id, direction='backward')

				if len(future_cell_dict) > 0:
					self.create_cell(future_cell_dict)
		

		# reset global ids
		self.reset_global_ids()

		# compute global cell colors
		self.compute_cell_colors()


		# reset progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()


	def reset_global_ids(self):

		'''
		reset global ids

		'''

		# get list of new global cell ids which are
		# all ids in proper range that are not accounted for already
		num_cells = self.num_cells()
		new_global_cell_ids = sorted(set(list(range(1, num_cells + 1))) - set(self.cell_ids()))
		idx = 0

		# iterate though global cells and change id
		for global_cell_id in list(self.cells):

			# get global cell
			global_cell = self.cells[global_cell_id]

			# ignore cell ids in range
			if 1 <= global_cell_id <= num_cells:
				continue

			# get new global cell id
			new_global_cell_id = new_global_cell_ids[idx]

			# change key in global cells dict
			self.cells[new_global_cell_id] = self.cells.pop(global_cell_id)

			# change local cell attributes
			self.cells[new_global_cell_id].update_global_id(new_global_cell_id)

			idx += 1


	def create_cell(self, local_id_dict):

		'''
		create cell

		'''

		# get next valid cell id
		global_id = self.next_valid_cell_id()

		# create cell object
		cell = GlobalCell(
			global_id=global_id,
			local_id_dict=local_id_dict,
			seg=self
		)

		# store cell object 
		self.cells[global_id] = cell

		return global_id


	def next_valid_cell_id(self):

		'''
		next valid cell id

		'''

		return 1 if len(self.cells) == 0 else max(self.cells.keys()) + 1




	def timepoint_width(self):

		'''
		gets timepoint width

		'''

		return self.get_timepoint(1).timepoint_width


	def timepoint_height(self):

		'''
		gets timepoint height

		'''

		return self.get_timepoint(1).timepoint_height

		
	def compute_tracking_vectors_for_timepoint(
		self, 
		timepoint_prev,
		timepoint_cur,
		timepoint_tracking_dict_prev_to_cur=None,
		save=False,
		mask=None,
		v_x=None,
		v_y=None,
	):

		'''
		compute tracking vectors from tracking arrays

		'''

		# FORCE GRID SIZE TO BE 1 UNTIL BUGS WORKED OUT
		grid_size = 1
		#grid_size = self.configs['tracking']['tracking_vector_grid_size'] if mask is None else 1


		# create numpy array vector field for timepoint
		tracking_vectors = np.zeros((
			2,
			self.timepoint_height(), 
			self.timepoint_width(), 
		
		)).astype(np.float32)

		# if vectors provided then just set them
		if v_x is not None and v_y is not None:
			tracking_vectors[0, :, :] = v_x
			tracking_vectors[1, :, :] = v_y

		else:

			# if mask is provided then use grid, otherwise just use mask
			# grid vectors is a 2d grid of lists of size 2 to store displacement in x and y
			grid_vectors =  [[[[], []] for _ in range(grid_size)] for _ in range(grid_size)]

			# create a 2d grid of indices
			h, w = self.timepoint_height(), self.timepoint_width()
			index_grid = np.zeros((h,w), dtype=int)

			# size of regions
			region_height, region_width = h // grid_size, w//grid_size

			# Fill in each region with an index from 0 to 99
			index = 0
			for i in range(grid_size):
				for j in range(grid_size):
					y_start = i * region_height
					y_end = (i + 1) * region_height if i < (grid_size-1) else h  
					x_start = j * region_width
					x_end = (j + 1) * region_width if j < (grid_size-1) else w 
					index_grid[y_start:y_end, x_start:x_end] = index
					index += 1

			# if no dict provided then make dict for cells
			if timepoint_tracking_dict_prev_to_cur is None:
				timepoint_tracking_dict_prev_to_cur = {}
				for local_cell_id in timepoint_prev.cell_ids():

					global_id = timepoint_prev.get_cell(local_cell_id).global_id
					if self.get_cell(global_id).exists_in_timepoint(timepoint_cur.id):
						timepoint_tracking_dict_prev_to_cur[local_cell_id] = self.get_cell(global_id).local_id(timepoint_cur.id)
	
			# iterate through tracking dict
			for prev_local_cell_id, cur_local_cell_id in timepoint_tracking_dict_prev_to_cur.items():

		
				# get cells
				prev_timepoint_cell = self.get_timepoint(timepoint_prev.id).get_cell(prev_local_cell_id)
				cur_timepoint_cell = self.get_timepoint(timepoint_cur.id).get_cell(cur_local_cell_id)

				# make sure cells are valid
				if prev_timepoint_cell is None or cur_timepoint_cell is None:
					continue

				# if mask is given and in selected timepoint then only use cells under mask
				if mask is not None:
					if not prev_timepoint_cell.any_pixel_in_mask(mask):
						continue

				# compute difference between centroid 
				prev_timepoint_centroid, cur_timepoint_centroid = prev_timepoint_cell.centroid(), cur_timepoint_cell.centroid()

				# compute displacement vector
				v_x = cur_timepoint_centroid[0] - prev_timepoint_centroid[0]
				v_y = cur_timepoint_centroid[1] - prev_timepoint_centroid[1]

				# append displacement in grid as long as prev timepoint cell has a pixel in mask
				indices = np.unique(index_grid[prev_timepoint_cell.coords[:,1], prev_timepoint_cell.coords[:,0]])
				for ind in indices:
					grid_vectors[ind // grid_size][ind % grid_size][0].append(v_x)
					grid_vectors[ind // grid_size][ind % grid_size][1].append(v_y)

		

			# set all pixels to displacement mean
			index = 0
			for i in range(grid_size):
				for j in range(grid_size):
					tracking_vectors[0, index_grid==index] = np.mean(grid_vectors[i][j][0]) if len(grid_vectors[i][j][0]) > 0 else 0
					tracking_vectors[1, index_grid==index] = np.mean(grid_vectors[i][j][1]) if len(grid_vectors[i][j][1]) > 0 else 0

					index += 1



		# save
		if save:
			self.tracking_vectors[timepoint_prev.id] = tracking_vectors
			self.save_tracking_vectors(timepoints=[timepoint_prev.id])

		return tracking_vectors


	def compute_tracking_vectors(
		self,
		mask=None, 
		timepoint_ids=None, 
		v_x=None, 
		v_y=None
	):

		'''
		for every timepoint gets the average displacement of cells

			- each timepoints displacement will be stored as a numpy array

			- if mask and timepoint ids are none then recompute for entire movie
			- otherwise only update for timepoint ids under mask

		'''


		print(f'Compute tracking vector field for timepoints: {"all" if timepoint_ids is None else timepoint_ids}')

		# dont process final timepoint
		if timepoint_ids is None:
			timepoint_ids_to_process = self.timepoint_ids()[:-1]
		else:
			timepoint_ids_to_process = [x for x in timepoint_ids if x != self.num_timepoints()]

		# iterate through all timepoints
		for timepoint_id in timepoint_ids_to_process:

			tracking_vectors =self.compute_tracking_vectors_for_timepoint(
				timepoint_prev=self.get_timepoint(timepoint_id),
				timepoint_cur=self.get_timepoint(timepoint_id + 1),
				mask=mask,
				v_x=v_x,
				v_y=v_y
			)
		
			# if mask is provided then only update under mask
			# otherwise reset entire field for timepoint
			if mask is not None:
				self.tracking_vectors[timepoint_id][:, mask] = tracking_vectors[:, mask]
			else:
				self.tracking_vectors[timepoint_id] = tracking_vectors

			# save tracking vector field
			self.save_tracking_vectors(timepoints=[timepoint_id])


	def global_ids_in_collection(self, collection_type, collection_name):

		'''
		returns the global ids in the collection
		(structures that arent tracked dont have a global id so are not included)

		'''

		# get collection
		collection_ids = self.collections[collection_type][collection_name]['ids']

		# global ids
		global_ids = set()

		# iterate through collection
		for timepoint_id, local_id_set in enumerate(collection_ids, start=1):
			timepoint = self.get_timepoint(timepoint_id)
			for local_id in local_id_set:
				global_id = timepoint.get_structure(collection_type, local_id).global_id
				if global_id is not None:
					global_ids.add(global_id)

		return sorted(global_ids)


	def save_cosine_similarity_thresholds(
		self,
		timepoints=None
	):

		'''
		saves cosine similarity thresholds
	
		'''

		print(f'save cosine similarity thresholds - timepoints: {timepoints if timepoints is not None else "all"}')

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if no timepoint ids then save all
		timepoints_to_save = self.timepoint_ids() if timepoints is None else timepoints
	
		# path to tracking vectors folder
		thresholds_path = join(
			self.configs['data_specs']['working_directory'], 
			'tracking',
			'cosine_similarity_thresholds'
		)

		# create directory if doesnt exist
		if not exists(thresholds_path):
			mkdir(thresholds_path)

		# iterate through timepoint ids
		for timepoint in timepoints_to_save:

			# path for timepoint vector field
			timepoint_thresholds_path = join(thresholds_path, f't{timepoint}')

			# dont save if doesnt exist
			if timepoint not in self.cosine_similarity_thresholds:
				continue

			# save thresholds
			np.save(
				timepoint_thresholds_path,
				self.cosine_similarity_thresholds[timepoint].astype(np.float32)
			)


	def save_tracking_vectors(self, timepoints=None):

		'''
		saves tracking vector field for specified timepoints
	
		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# if no timepoint ids then save all
		timepoints_to_save = self.timepoint_ids() if timepoints is None else timepoints
		
		# path to tracking vectors folder
		vector_field_path = join(
			self.configs['data_specs']['working_directory'],
			'tracking',
			'tracking_vectors'
		)

		# create directory if doesnt exist
		if not exists(vector_field_path):
			mkdir(vector_field_path)

		# iterate through timepoint ids
		for timepoint in timepoints_to_save:

			# ignore last timepoint
			if timepoint == self.num_timepoints():
				continue

			# path for timepoint vector field
			timepoint_vector_path = join(vector_field_path, f't{timepoint}')

			# dont save if doesnt exist
			if timepoint not in self.tracking_vectors:
				continue

			# save vector field
			np.save(
				timepoint_vector_path, 
				self.tracking_vectors[timepoint].astype(np.float32)
			)


	def local_ids_to_global_ids(self, timepoint_id, local_ids, structure):

		if structure == 'cell':
			if local_ids == 'all':
				return self.cell_ids()
			global_ids = self.local_cell_ids_to_global_cell_ids(timepoint_id, local_ids)
		elif structure == 'edge':
			if local_ids == 'all':
				return self.edge_ids()
			global_ids = self.local_edge_ids_to_global_edge_ids(timepoint_id, local_ids)
		elif structure == 'node':
			if local_ids == 'all':
				return self.node_ids()
			global_ids = self.local_node_ids_to_global_node_ids(timepoint_id, local_ids)

		return global_ids


	def global_ids_to_local_ids(self, timepoint_id, global_ids, structure):

		if structure == 'cell':
			if global_ids == 'all':
				return self.get_timepoint(timepoint_id).cell_ids()
			local_ids = self.global_cell_ids_to_local_cell_ids(timepoint_id, global_ids)
		elif structure == 'edge':
			if global_ids == 'all':
				return self.get_timepoint(timepoint_id).edge_ids()
			local_ids = self.global_edge_ids_to_local_edge_ids(timepoint_id, global_ids)
		elif structure == 'node':
			if global_ids == 'all':
				return self.get_timepoint(timepoint_id).node_ids()
			local_ids = self.global_node_ids_to_local_node_ids(timepoint_id, global_ids)
			
		return local_ids
	

	def local_id_to_global_id(self, timepoint_id, local_id, structure):

		if structure == 'cell':
			global_id = self.local_cell_id_to_global_cell_id(timepoint_id, local_id)
		elif structure == 'edge':
			global_id = self.local_edge_id_to_global_edge_id(timepoint_id, local_id)
		elif structure == 'node':
			global_id = self.local_node_id_to_global_node_id(timepoint_id, local_id)

		return global_id


	def global_id_to_local_id(self, timepoint_id, global_id, structure):

		if structure == 'cell':
			local_id = self.global_cell_id_to_local_cell_id(timepoint_id, global_id)
		elif structure == 'edge':
			local_id = self.global_edge_id_to_local_edge_id(timepoint_id, global_id)
		elif structure == 'node':
			local_id = self.global_node_id_to_local_node_id(timepoint_id, global_id)
			
		return local_id


	def structure_ids_is_all(self, structure, global_structure_ids):

		if structure == 'cell':
			return global_structure_ids == self.cell_ids()

		if structure == 'edge':
			return global_structure_ids == self.edge_ids()

		if structure == 'node':
			return global_structure_ids == self.node_ids()


	def global_structure_ids(self, structure):

		if structure == 'cell':
			return self.cell_ids()
		elif structure == 'edge':
			return self.edge_ids()
		elif structure == 'node':
			return self.node_ids()


	def local_structure_ids(self, timepoint_id, structure):

		if structure == 'cell':
			return self.get_timepoint(timepoint_id).cell_ids()
		elif structure == 'edge':
			return self.get_timepoint(timepoint_id).edge_ids()
		elif structure == 'node':
			return self.get_timepoint(timepoint_id).node_ids()


	def local_cell_ids_to_global_cell_ids(self, timepoint_id, local_cell_ids):

		'''
		for a given timepoint converts local cell ids to global cell ids

		- a cell that has never been tracked has a global id of None, which is
		not a global cell id, so it is dropped the same way the edge and node
		versions of this do

		'''

		timepoint = self.get_timepoint(timepoint_id)

		global_cell_ids = []
		for local_cell_id in local_cell_ids:

			if not timepoint.is_cell_id_valid(local_cell_id):
				continue

			global_cell_id = timepoint.get_cell(local_cell_id).global_id
			if global_cell_id is not None:
				global_cell_ids.append(global_cell_id)

		return global_cell_ids


	def local_edge_id_to_global_edge_id(self, timepoint_id, local_edge_id):

		'''
		given a timepoint and a local edge id return the global edge id

		'''

		# make sure edge tracking exists
		if not self.edge_tracking_exists():
			return None

		return self.get_timepoint(timepoint_id).get_edge(local_edge_id).global_id
	

	def local_node_id_to_global_node_id(self, timepoint_id, local_node_id):

		'''
		given a timepoint and a local node id return the global node id

		'''

		# make sure node tracking exists
		if not self.node_tracking_exists():
			return None

		return self.get_timepoint(timepoint_id).get_node(local_node_id).global_id

	
	

	def local_edge_ids_to_global_edge_ids(self, timepoint_id, local_edge_ids):

		global_edge_ids = []
		for local_edge_id in local_edge_ids:
			global_edge_id = self.local_edge_id_to_global_edge_id(timepoint_id, local_edge_id)
			if global_edge_id is not None:
				global_edge_ids.append(global_edge_id)

		return global_edge_ids
	

	def local_node_ids_to_global_node_ids(self, timepoint_id, local_node_ids):

		global_node_ids = []
		for local_node_id in local_node_ids:
			global_node_id = self.local_node_id_to_global_node_id(timepoint_id, local_node_id)
			if global_node_id is not None:
				global_node_ids.append(global_node_id)

		return global_node_ids



	def track_nodes(
		self,
		t_diff_thresh=3,
		progress_bar=False
	):

		'''
		tracks nodes across timepoints and store in dictionary
		
		'''

		print('track nodes...')

		# global_node_id -> {timepoint_id: local_node_id}
		nodes = {}

		# global_cell_ids tuple -> list of global node ids
		global_nodes_dict = defaultdict(list)

		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=1,
				max_val=len(self.timepoint_ids()),
				process='Tracking Nodes'
			)

		def node_dist(node_a, node_b):
			mp_a = np.array([node_a.x, node_a.y], dtype=float)
			mp_b = np.array([node_b.x, node_b.y], dtype=float)
			return float(np.linalg.norm(mp_a - mp_b))

		global_node_id = 1

		for timepoint in self.timepoints:

			# skip timepoints without node-edge (e.g. edited with node-edge mode off)
			if timepoint.nodes is None:
				continue

			# group local node by global cell ids
			timepoint_cell_ids_to_local_nodes_dict = defaultdict(list)
			for _, node in timepoint.nodes.items():

				global_cell_ids = self.local_cell_ids_to_global_cell_ids(
					timepoint.id,
					node.cell_ids()
				)

				global_cell_ids.sort()
				global_cell_ids = tuple(global_cell_ids)

				timepoint_cell_ids_to_local_nodes_dict[global_cell_ids].append(node)

			# process each cell-signature group
			for global_cell_ids, nodes_list in timepoint_cell_ids_to_local_nodes_dict.items():

				# new signature or degenerate case -> create new global nodes
				if global_cell_ids not in global_nodes_dict or len(global_cell_ids) <= 1:
					for node in nodes_list:
						global_nodes_dict[global_cell_ids].append(global_node_id)
						nodes[global_node_id] = {timepoint.id: node.id}
						global_node_id += 1
					continue

				# previous global node ids for this signature
				prev_global_node_ids = global_nodes_dict[global_cell_ids]

				# recover previous node objects from their latest timepoint
				prev_nodes_list = []
				for prev_global_node_id in prev_global_node_ids:
					max_t_id = max(nodes[prev_global_node_id].keys())
					max_t_node_id = nodes[prev_global_node_id][max_t_id]
					max_t_node = self.get_timepoint(max_t_id).get_node(max_t_node_id)
					prev_nodes_list.append((prev_global_node_id, max_t_id, max_t_node))

				cur_nodes_list = list(nodes_list)

				# ---------------- PASS 1 ----------------
				candidate_pairs = []
				for c_idx, cur_node in enumerate(cur_nodes_list):
					for p_idx, (_, prev_t_id, prev_node) in enumerate(prev_nodes_list):
						if (timepoint.id - prev_t_id) <= t_diff_thresh:
							d = node_dist(prev_node, cur_node)
							candidate_pairs.append((d, p_idx, c_idx))

				candidate_pairs.sort(key=lambda t: t[0])

				assigned_cur_node_idxs = set()
				assigned_prev_node_idxs = set()

				for _, p_idx, c_idx in candidate_pairs:
					if p_idx in assigned_prev_node_idxs or c_idx in assigned_cur_node_idxs:
						continue

					g_id, _, _ = prev_nodes_list[p_idx]
					nodes[g_id][timepoint.id] = cur_nodes_list[c_idx].id

					assigned_prev_node_idxs.add(p_idx)
					assigned_cur_node_idxs.add(c_idx)

				# leftovers after pass 1
				cur_nodes_left = [
					node for i, node in enumerate(cur_nodes_list)
					if i not in assigned_cur_node_idxs
				]
				prev_nodes_left = [
					item for i, item in enumerate(prev_nodes_list)
					if i not in assigned_prev_node_idxs
				]

				# ---------------- PASS 2 ----------------
				candidate_pairs = []
				for c_idx, cur_node in enumerate(cur_nodes_left):
					for p_idx, (_, _, prev_node) in enumerate(prev_nodes_left):
						d = node_dist(prev_node, cur_node)
						candidate_pairs.append((d, p_idx, c_idx))

				candidate_pairs.sort(key=lambda t: t[0])

				assigned_cur_node_idxs = set()
				assigned_prev_node_idxs = set()

				for _, p_idx, c_idx in candidate_pairs:
					if p_idx in assigned_prev_node_idxs or c_idx in assigned_cur_node_idxs:
						continue

					g_id, _, _ = prev_nodes_left[p_idx]
					nodes[g_id][timepoint.id] = cur_nodes_left[c_idx].id

					assigned_prev_node_idxs.add(p_idx)
					assigned_cur_node_idxs.add(c_idx)

				# leftovers become new global nodes
				cur_nodes_left = [
					node for i, node in enumerate(cur_nodes_left)
					if i not in assigned_cur_node_idxs
				]

				for node in cur_nodes_left:
					global_nodes_dict[global_cell_ids].append(global_node_id)
					nodes[global_node_id] = {timepoint.id: node.id}
					global_node_id += 1

			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint.id)

		# create edge objects and store
		self.nodes = {}
		for global_node_id, local_id_dict in nodes.items():
			node = GlobalNode(
				global_id=global_node_id,
				local_id_dict=local_id_dict,
				seg=self
			)
			self.nodes[global_node_id] = node

		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()


	def track_edges(
		self,
		t_diff_thresh=3,
		progress_bar=False
	):

		'''
		tracks edges across timepoints and store in dictionary
		'''

		print('track edges...')

		# global_edge_id -> {timepoint_id: local_edge_id}
		edges = {}

		# global_cell_ids tuple -> list of global edge ids
		global_edges_dict = defaultdict(list)

		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=1,
				max_val=len(self.timepoint_ids()),
				process='Tracking Edges'
			)

		def midpoint_dist(edge_a, edge_b):
			mp_a = np.array(edge_a.midpoint(), dtype=float)
			mp_b = np.array(edge_b.midpoint(), dtype=float)
			return float(np.linalg.norm(mp_a - mp_b))

		global_edge_id = 1

		for timepoint in self.timepoints:

			# skip timepoints without node-edge (e.g. edited with node-edge mode off)
			if timepoint.edges is None:
				continue

			# group local edges by global cell ids
			timepoint_cell_ids_to_local_edges_dict = defaultdict(list)
			for _, edge in timepoint.edges.items():

				global_cell_ids = self.local_cell_ids_to_global_cell_ids(
					timepoint.id,
					edge.cell_ids()
				)

				global_cell_ids.sort()
				global_cell_ids = tuple(global_cell_ids)

				timepoint_cell_ids_to_local_edges_dict[global_cell_ids].append(edge)

			# process each cell-signature group
			for global_cell_ids, edges_list in timepoint_cell_ids_to_local_edges_dict.items():

				# new signature or degenerate case -> create new global edges
				if global_cell_ids not in global_edges_dict or len(global_cell_ids) <= 1:
					for edge in edges_list:
						global_edges_dict[global_cell_ids].append(global_edge_id)
						edges[global_edge_id] = {timepoint.id: edge.id}
						global_edge_id += 1
					continue

				# previous global edge ids for this signature
				prev_global_edge_ids = global_edges_dict[global_cell_ids]

				# recover previous edge objects from their latest timepoint
				prev_edges_list = []
				for prev_global_edge_id in prev_global_edge_ids:
					max_t_id = max(edges[prev_global_edge_id].keys())
					max_t_edge_id = edges[prev_global_edge_id][max_t_id]
					max_t_edge = self.get_timepoint(max_t_id).get_edge(max_t_edge_id)
					prev_edges_list.append((prev_global_edge_id, max_t_id, max_t_edge))

				cur_edges_list = list(edges_list)

				# ---------------- PASS 1 ----------------
				candidate_pairs = []
				for c_idx, cur_edge in enumerate(cur_edges_list):
					for p_idx, (_, prev_t_id, prev_edge) in enumerate(prev_edges_list):
						if (timepoint.id - prev_t_id) <= t_diff_thresh:
							d = midpoint_dist(prev_edge, cur_edge)
							candidate_pairs.append((d, p_idx, c_idx))

				candidate_pairs.sort(key=lambda t: t[0])

				assigned_cur_edge_idxs = set()
				assigned_prev_edge_idxs = set()

				for _, p_idx, c_idx in candidate_pairs:
					if p_idx in assigned_prev_edge_idxs or c_idx in assigned_cur_edge_idxs:
						continue

					g_id, _, _ = prev_edges_list[p_idx]
					edges[g_id][timepoint.id] = cur_edges_list[c_idx].id

					assigned_prev_edge_idxs.add(p_idx)
					assigned_cur_edge_idxs.add(c_idx)

				# leftovers after pass 1
				cur_edges_left = [
					edge for i, edge in enumerate(cur_edges_list)
					if i not in assigned_cur_edge_idxs
				]
				prev_edges_left = [
					item for i, item in enumerate(prev_edges_list)
					if i not in assigned_prev_edge_idxs
				]

				# ---------------- PASS 2 ----------------
				candidate_pairs = []
				for c_idx, cur_edge in enumerate(cur_edges_left):
					for p_idx, (_, _, prev_edge) in enumerate(prev_edges_left):
						d = midpoint_dist(prev_edge, cur_edge)
						candidate_pairs.append((d, p_idx, c_idx))

				candidate_pairs.sort(key=lambda t: t[0])

				assigned_cur_edge_idxs = set()
				assigned_prev_edge_idxs = set()

				for _, p_idx, c_idx in candidate_pairs:
					if p_idx in assigned_prev_edge_idxs or c_idx in assigned_cur_edge_idxs:
						continue

					g_id, _, _ = prev_edges_left[p_idx]
					edges[g_id][timepoint.id] = cur_edges_left[c_idx].id

					assigned_prev_edge_idxs.add(p_idx)
					assigned_cur_edge_idxs.add(c_idx)

				# leftovers become new global edges
				cur_edges_left = [
					edge for i, edge in enumerate(cur_edges_left)
					if i not in assigned_cur_edge_idxs
				]

				for edge in cur_edges_left:
					global_edges_dict[global_cell_ids].append(global_edge_id)
					edges[global_edge_id] = {timepoint.id: edge.id}
					global_edge_id += 1

			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint.id)

		# create edge objects and store
		self.edges = {}
		for global_edge_id, local_id_dict in edges.items():
			edge = GlobalEdge(
				global_id=global_edge_id,
				local_id_dict=local_id_dict,
				seg=self
			)
			self.edges[global_edge_id] = edge

		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()


	def update_global_cell_ids(self):

		'''
		updates all cell objects with global cell id attribute

		'''

		# iterate through all timepoints
		for timepoint in self.timepoints:
			# iterate through all cells in timepoint
			for local_cell_id, cell in timepoint.cells.items():
				# get global cell id and update
				cell.global_id = self.local_cell_id_to_global_cell_id(timepoint.id, cell.id)


	def segmented_skeleton(self):

		skeleton_stack = []
		for timepoint in self.timepoints:
			skeleton_stack.append(timepoint.segmented_skeleton)

		return np.array(skeleton_stack)


	def compute_border_coords(self):

		'''
		computes border coordinates for all timepoints

		'''

		for timepoint in self.timepoints:
			timepoint.compute_border_coords()
			

	def compute_adjacent_cells(self):

		'''
		computes adjacent cells for all timepoints
		
		'''

		for timepoint in self.timepoints:
			timepoint.compute_adjacent_cells()

	def compute_neighbors(self, neighbors_min_adjacent_pixels=1):

		'''
		computes neighbor cells for all timepoints
		
		'''
	
		for timepoint in self.timepoints:
			timepoint.compute_cell_neighbors()


	def compute_cells_first_timepoint(self):
		
		'''
		computes the first timepoint appearance of each global cell
			- list indexed by global id, with -1 as placeholder in list[0]
		'''

		# add global cells to list if first appearance
		first_timepoints = [-1]
		first_timepoints += [None]*self.num_cells()

		for timepoint in self.timepoints:
			global_cells = timepoint.global_cell_ids()
			for global_cell_id in global_cells:
				if first_timepoints[global_cell_id] is None: first_timepoints[global_cell_id] = timepoint.id

		return first_timepoints
			

	def compute_cells_smallest_area(self, segmentation_type='instance'):		
		'''
		compute smallest area of each global cell id throughout movie
		'''

		# add global cells to list if first appearance
		smallest_area = [-1]
		smallest_area += [None]*self.num_cells()

		# look through all timepoints
		for timepoint in self.timepoints:
			local_cells = timepoint.cell_ids()

			# get area for all cells in timepoint
			for local_cell_id in local_cells:
				cell = timepoint.get_cell(local_cell_id)
				cell_area = cell.area(segmentation_type=segmentation_type, length_units=self.configs['metrics']['length_units'])

				global_cell_id = self.local_cell_id_to_global_cell_id(timepoint.id, local_cell_id)
				if smallest_area[global_cell_id] is None or cell_area < smallest_area[global_cell_id]:
					smallest_area[global_cell_id] = cell_area

		return smallest_area
		
	def compute_cells_largest_area(self, segmentation_type='instance'):
		'''
		compute largest area of each global cell id throughout movie
		'''

		# add global cells to list if first appearance
		largest_area = [-1]
		largest_area += [None]*self.num_cells()

		# look through all timepoints
		for timepoint in self.timepoints:
			global_cells = timepoint.global_cell_ids()

			# get area for all cells in timepoint
			for global_cell_id in global_cells:
				local_cell_id = self.global_cell_id_to_local_cell_id(timepoint.id, global_cell_id)
				cell = timepoint.get_cell(local_cell_id)
				cell_area = cell.area(segmentation_type=segmentation_type, length_units=self.configs['metrics']['length_units'])
				if largest_area[global_cell_id] is None or cell_area > largest_area[global_cell_id]: largest_area[global_cell_id] = cell_area

		return largest_area


	def num_cells(self):

		'''
		return number of global cells

		'''

		return len(self.cells)

	def num_edges(self):

		'''
		return number of global edges

		'''

		if self.edges is None:
			return 0


		return len(self.edges)

	def num_nodes(self):

		'''
		return number of global nodes

		'''


		if self.nodes is None:
			return 0

		return len(self.nodes)
	
	def num_structures(self, structure_type):

		'''
		returns number of global specified structure
		'''

		if structure_type == 'cell': return self.num_cells()
		if structure_type == 'edge': return self.num_edges()
		if structure_type == 'node': return self.num_nodes()


	def cell_in_timepoint(self, timepoint_id, global_cell_id):

		return global_cell_id in self.get_timepoint(timepoint_id).global_cell_ids()


	def structure_ids(self, structure_type):

		'''
		structure ids

		'''

		if structure_type == 'cell':
			return self.cell_ids()
		elif structure_type == 'edge':
			return self.edge_ids()
		elif structure_type == 'node':
			return self.node_ids()

	def cell_ids(self):

		'''
		list of all global cell ids

		'''

		return sorted(self.cells.keys())

	def edge_ids(self):

		'''
		list of all global edge ids

		'''

		return list(range(1, self.num_edges()+1))

	def node_ids(self):

		'''
		list of all global node ids

		'''

		return list(range(1, self.num_nodes()+1))


	def num_timepoints(self):

		'''
		returns number of timepoints
		
		'''

		return len(self.timepoints)


	def get_timepoint(self, timepoint_id):

		'''
		given a timepoint id return the segmented timepoint object

		'''

		if not self.is_timepoint_id_valid(timepoint_id):
			return None

		return self.timepoints[timepoint_id - 1]


	def raw_timepoint(self, channel, timepoint_id):

		'''
		returns the raw intensity image for a channel and timepoint

		- channel and timepoint id are both 1 based
		- returns None if there is no raw data or the channel/timepoint
		is out of range, which callers treat as an unmeasurable metric

		'''

		if self.raw_data is None:
			return None

		num_channels, num_raw_timepoints = self.raw_data.shape[0], self.raw_data.shape[1]

		if channel < 1 or channel > num_channels:
			return None

		if timepoint_id < 1 or timepoint_id > num_raw_timepoints:
			return None

		return self.raw_data[channel - 1][timepoint_id - 1]
	

	def get_timepoints(self, timepoint_ids):

		'''
		given timepoint ids return segmented timepoint objects in list
		'''

		return [self.get_timepoint(timepoint_id) for timepoint_id in timepoint_ids]


	def is_timepoint_id_valid(self, timepoint_id):

		'''
		checks if a cell id is valid

		'''

		timepoint_index = timepoint_id - 1

		return timepoint_index >= 0 and timepoint_index < self.num_timepoints()

	
	def structure_collection_ids(self, collection_name, structure):

		'''
		structure ids of collection in each timepoint as 2d list
		'''

		return self.collections[structure][collection_name]['ids']
	

	def global_structure_collection_ids(self, collection_name, structure, timepoint_ids=None):

		'''
		global structure ids in collection

		'''

		# get collection structure ids
		collection_structure_ids = self.structure_collection_ids(collection_name, structure)

		# create set for global structure ids
		global_structure_ids = set()

		# timepoint ids
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()

		# iterate through timepoints
		for timepoint_id in timepoint_ids:

			if not self.is_timepoint_id_valid(timepoint_id):
				continue

			# get local ids in timepoint
			local_ids = collection_structure_ids[timepoint_id-1]

			# convert local ids to global ids
			global_ids_in_timepoint = self.local_structure_ids_to_global_structure_ids(timepoint_id, structure, local_ids)

			# ignore if all are none
			if all(global_id is None for global_id in global_ids_in_timepoint):
				continue

			# update global structures ids set
			global_structure_ids.update(global_ids_in_timepoint)

		# convert to list and sort
		global_structure_ids = sorted(global_structure_ids)

		return global_structure_ids


	def local_structure_collection_ids(self, collection_name, structure):

		'''
		return dict that maps timepoint ids to list of local ids

		'''

		collection = self.collections[structure][collection_name]
		local_structure_ids_dict = {timepoint_id:sorted(local_ids) for timepoint_id, local_ids in enumerate(collection['ids'], start=1)}

		return local_structure_ids_dict



	def global_cell_ids_in_timepoint(self, timepoint_id):

		'''
		returns global cell ids in timepoint

		'''

		global_cell_ids = []
		for global_cell_id, global_cell in self.cells.items():
			if global_cell.exists_in_timepoint(timepoint_id):
				global_cell_ids.append(global_cell_id)

		return global_cell_ids


	def global_cell_ids_to_local_cell_ids(self, timepoint_id, global_cell_ids):

		'''
		for a given timepoint converts list of global cell ids to local cell ids

		'''

		if global_cell_ids == 'all':
			return 'all'

		local_cell_ids = []
		for global_cell_id in global_cell_ids:
			local_cell_id = self.cells[global_cell_id].local_id(timepoint_id)
			
			# append to list
			if local_cell_id is not None:
				local_cell_ids.append(local_cell_id)

		return local_cell_ids
	

	def global_edge_ids_to_local_edge_ids(self, timepoint_id, global_edge_ids):

		'''
		for a given timepoint converts list of global edge ids to local cell ids

		'''

		if global_edge_ids == 'all':
			return 'all'

		local_edge_ids = []
		for global_edge_id in global_edge_ids:
			local_edge_id = self.edges[global_edge_id].local_id(timepoint_id)
			
			# append to list
			if local_edge_id is not None:
				local_edge_ids.append(local_edge_id)

		return local_edge_ids
	

	def global_node_ids_to_local_node_ids(self, timepoint_id, global_node_ids):

		'''
		for a given timepoint converts list of global cell ids to local cell ids

		'''

		if global_node_ids == 'all':
			return 'all'

		local_node_ids = []
		for global_node_id in global_node_ids:
			local_node_id = self.nodes[global_node_id].local_id(timepoint_id)
			
			# append to list
			if local_node_id is not None:
				local_node_ids.append(local_node_id)

		return local_node_ids
	

	def timepoint_indices(self):

		'''
		gets timepoint indices

		'''

		return list(range(0, self.num_timepoints()))


	def forced_tracks_global_ids(self, track_type):

		'''
		returns list of global ids from forced tracks

		'''

		# iterate through forced tracks
		global_cell_ids = []
		for track_dict in self.forced_tracks[track_type]:

			# get random timepoint id 
			timepoint_id = [key for key in list(track_dict.keys()) if key != 'type'][0]
			local_cell_id = track_dict[timepoint_id]

			# get global cell id
			global_cell_id = self.local_cell_id_to_global_cell_id(timepoint_id, local_cell_id)

			# append to list
			global_cell_ids.append(global_cell_id)

		return global_cell_ids


	def timepoint_ids(self):

		'''
		list of all timepoint ids

		'''

		return list(range(1, self.num_timepoints() + 1))


	def local_structure_id_to_global_structure_id(self, timepoint_id, structure_type, structure_id):

		'''
		given a timepoint and structure return its global structure id

		'''

		if structure_type == 'cell':
			return self.local_cell_id_to_global_cell_id(timepoint_id, structure_id)
		elif structure_type == 'edge':
			return self.local_edge_id_to_global_edge_id(timepoint_id, structure_id)
		elif structure_type == 'node':
			return self.local_node_id_to_global_node_id(timepoint_id, structure_id)
		

	def local_structure_ids_to_global_structure_ids(self, timepoint_id, structure_type, structure_ids):

		'''
		given a timepoint and structures return their global structure ids

		'''

		if structure_type == 'cell':
			return self.local_cell_ids_to_global_cell_ids(timepoint_id, structure_ids)
		elif structure_type == 'edge':
			return self.local_edge_ids_to_global_edge_ids(timepoint_id, structure_ids)
		elif structure_type == 'node':
			return self.local_node_ids_to_global_node_ids(timepoint_id, structure_ids)


	def global_structure_id_to_local_structure_id(self, timepoint_id, structure_type, global_structure_id):

		'''
		given a timepoint and global structure return its local structure id

		'''

		if structure_type == 'cell':
			return self.global_cell_id_to_local_cell_id(timepoint_id, global_structure_id)
		elif structure_type == 'edge':
			return self.global_edge_id_to_local_edge_id(timepoint_id, global_structure_id)
		elif structure_type == 'node':
			return self.global_node_id_to_local_node_id(timepoint_id, global_structure_id)


	def global_structure_ids_to_local_structure_ids(self, timepoint_id, structure_type, structure_ids):

		'''
		given a timepoint and structures return their global structure ids

		'''

		if structure_type == 'cell':
			return self.global_cell_ids_to_local_cell_ids(timepoint_id, structure_ids)
		elif structure_type == 'edge':
			return self.global_edge_ids_to_local_edge_ids(timepoint_id, structure_ids)
		elif structure_type == 'node':
			return self.global_node_ids_to_local_node_ids(timepoint_id, structure_ids)


	def local_cell_id_to_global_cell_id(self, timepoint_id, cell_id):

		'''
		given a timepoint and cell return its global cell id

		'''

		return self.get_timepoint(timepoint_id).get_cell(cell_id).global_id


	def global_cell_id_to_local_cell_id(self, timepoint_id, global_cell_id):

		'''
		given a timepoint id and global cell id, returns local cell id in timepoint

		'''

		return self.cells[global_cell_id].local_id(timepoint_id)


	def global_structure_id_to_all_local_structure_ids(self, structure_type, global_structure_id):

		'''
		global to local

		'''

		if structure_type == 'cell':
			return self.global_cell_id_to_all_local_cell_ids(global_structure_id)
		elif structure_type == 'edge':
			return self.global_edge_id_to_all_local_edge_ids(global_structure_id)
		elif structure_type == 'node':
			return self.global_node_id_to_all_local_node_ids(global_structure_id)


	def global_cell_id_to_all_local_cell_ids(self, global_cell_id):

		'''
		returns a dictionary that maps timepoint ids to local ids

		'''

		return self.cells[global_cell_id].local_id_dict

	def global_edge_id_to_all_local_edge_ids(self, global_edge_id):

		'''
		returns a dictionary that maps timepoint ids to local ids

		'''

		return self.edges[global_edge_id].local_id_dict


	def global_node_id_to_all_local_node_ids(self, global_node_id):

		'''
		returns a dictionary that maps timepoint ids to local ids

		'''

		return self.nodes[global_node_id].local_id_dict

	
	def global_edge_id_to_local_edge_id(self, timepoint_id, global_edge_id):

		'''
		given a timepoint id and global cell id, returns local cell id in timepoint

		'''

		return self.edges[global_edge_id].local_id(timepoint_id)


	def global_node_id_to_local_node_id(self, timepoint_id, global_node_id):

		'''
		given a timepoint id and global cell id, returns local cell id in timepoint

		'''

		return self.nodes[global_node_id].local_id(timepoint_id)

	

	def global_id_to_local_id(self, timepoint_id, global_structure_id, structure):

		if structure == 'cell':
			return self.global_cell_id_to_local_cell_id(timepoint_id, global_structure_id)
		elif structure == 'edge':
			return self.global_edge_id_to_local_edge_id(timepoint_id, global_structure_id)
		elif structure == 'node':
			return self.global_node_id_to_local_node_id(timepoint_id, global_structure_id)
		


	def get_global_structure(self, structure_type, structure_id):

		'''
		gets global structure

		'''

		if structure_type == 'cell':
			return self.get_cell(structure_id)
		elif structure_type == 'edge':
			return self.get_edge(structure_id)
		elif structure_type == 'node':
			return self.get_node(structure_id)


	def get_local_cell(self, timepoint_id, global_cell_id):

		local_cell_id = self.global_cell_id_to_local_cell_id(timepoint_id, global_cell_id)

		cell = self.get_timepoint(timepoint_id).get_cell(local_cell_id)

		return cell


	def centroid_tracks_data(self, cell_ids=None):

		'''
		computes centroid

		'''

		if cell_ids is None:
			cell_ids = self.cell_ids()

		track_data = []

		for global_cell_id in cell_ids:
	
			cell_track_data = []
			for timepoint_id, local_cell_id in self.cells[global_cell_id].local_id_dict.items():
				cell = self.get_timepoint(timepoint_id).get_cell(local_cell_id)
				cx, cy = cell.centroid()
				cell_track_data.append([global_cell_id, timepoint_id-1, cy, cx])
			
			track_data += cell_track_data
	

		return track_data
	

	def tracks_image(self):

		
		tracks_image = []

		for timepoint in self.timepoints:

			timepoint_image = timepoint.to_standard_image(
				centroid_radius=self.num_timepoints() - timepoint.id + 1 ,
				centroids=True,
				display_global_ids=True,
				ignore_cell_pixels=True,
			)

			tracks_image.append(timepoint_image)

		tracks_image = np.array(tracks_image)


		max_project = tracks_image.max(axis=0)

		return max_project


	def compute_cell_colors(self):

		'''
		computes globalcell colors

		'''

		# make sure tracking has been computed
		if not self.tracking_exists():
			return 

		print('computing global cell colors...')

		for cell_id, cell in self.cells.items():
			cell.compute_color()


	def to_standard_image(
		self, 
		colorize=False,
		color='random',
		display_global_ids=True,
		timepoint_ids=None,
		cell_ids=[],
		cell_ids_type=None,
		adjacent_cells=False,
		binary=False,
		borders=False,
		centroid_radius=1,
		centroids=False,
		ignore_cell_pixels=False,
		ignore_cells_at_timepoint_edge=False,
		ignore_exterior_cells=False,
		long_axes=False,
		neighbors=False,
		out_path_full=None,
		save=False,
		short_axes=False,
		cell_neighbor_type='instance',
		to_skeletonize=False,
	):
		
		'''
		saves image of cells in time series
	
		'''

		# get timepoints
		if timepoint_ids is None:
			timepoints = self.timepoints
		else:
			timepoints = [self.get_timepoint(timepoint_id) for timepoint_id in timepoint_ids]

		# array to store time series image
		time_series_image = []

		# iterate through timepoints
		for timepoint in timepoints:

			# not valid timepoint obj
			if timepoint is None:	
				# create empty array
				if colorize:
					timepoint_image = np.zeros((self.timepoint_height(), self.timepoint_width(),3))	
				else:
					timepoint_image = np.zeros((self.timepoint_height(), self.timepoint_width()))
				timepoint_image = timepoint_image.astype(np.uint16)
			else:

				# if cell ids is 'all' then get all timepoint ids
				if cell_ids == 'all' or len(cell_ids) == 0:
					local_cell_ids = timepoint.cell_ids()
				else:
					if cell_ids_type == 'global':
						local_cell_ids = self.global_cell_ids_to_local_cell_ids(timepoint.id, cell_ids)
					else:
						local_cell_ids = cell_ids


				# create instance segmentation image for each timepoint
				timepoint_image = timepoint.to_standard_image(
					adjacent_cells=adjacent_cells,
					binary=binary,
					borders=borders,
					cell_ids=local_cell_ids, 
					centroid_radius=centroid_radius,
					centroids=centroids,
					colorize=colorize,
					color=color,
					display_global_ids=display_global_ids,
					ignore_cell_pixels=ignore_cell_pixels,
					ignore_cells_at_timepoint_edge=ignore_cells_at_timepoint_edge,
					ignore_exterior_cells=ignore_exterior_cells,
					long_axes=long_axes, 
					neighbors=neighbors,
					out_path_full=out_path_full,
					save=save,
					short_axes=short_axes,
					cell_neighbor_type=cell_neighbor_type,
					to_skeletonize=to_skeletonize,
				)

			# append timepoint image
			time_series_image.append(timepoint_image)


		# convert to numpy array
		time_series_image = np.array(time_series_image)

		# save
		if save:
			tif.imsave(
				out_path_full,
				time_series_image, 
				imagej=True, 
				metadata={'axes':'tYX'}
			)

		return time_series_image


	def compile_prev_state(
		self, 
		timepoint
	):

		'''
		compile state dict for timepoint

		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return

		# create state dictionary
		state_dict = {
			'binary segmentation': None,
			'instance segmentation': None,
			'node edge': None
		}


		# load binary segmentation
		binary_segmentation_path = join(self.configs['data_specs']['working_directory'], 'binary_segmentation', f't{timepoint}.tif')
		binary_segmentation = imread(binary_segmentation_path)
		binary_segmentation[binary_segmentation > 0] = 1
		state_dict['binary segmentation'] = binary_segmentation

		# load instance segmentation
		instance_segmentation_path = join(self.configs['data_specs']['working_directory'], 'instance_segmentation', f't{timepoint}.tif')
		instance_segmentation = imread(instance_segmentation_path)
		state_dict['instance segmentation'] = instance_segmentation


		# load node-edge
		if self.get_timepoint(timepoint).node_edge_exists():
			node_edge_path = join(
				self.configs['data_specs']['working_directory'], 
				'node_edge', 
				f't{timepoint}.pkl'
			)
			with open(node_edge_path, 'rb') as f:
				state_dict['node edge'] = pickle.load(f)


		return state_dict


	def update_from_binary_segmentation(
		self, 
		timepoints,
		binary_segmentation,
		track, 
		update_node_edge,
		compile_prev_state=True,
		progress_bar=False, 
		global_id_mode=False
	):

		'''
		updates from binary segmentation
	
		'''

		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Update cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return
		
		print(f'update from binary segmentation - timepoints: {timepoints}')

		# if not tracking but tracking exists then store timepoints
		if not track and self.tracking_exists():
			self.modified_timepoints['tracking'].update(timepoints)

		# if not updating node-edge but node-edge exists then store timepoints
		if not update_node_edge and self.node_edge_exists():
			self.modified_timepoints['node edge'].update(timepoints)

		# add prev states for undo feature
		if compile_prev_state:
			for timepoint in timepoints:
				prev_state = self.compile_prev_state(timepoint)
				self.undo_correction_dict[timepoint].append(('painted binary segmentation', prev_state))

		# add timepoint ids to timepoints modified for node-edge
		if not update_node_edge and self.node_edge_exists():
			self.modified_timepoints['node edge'].update(timepoints)


		# store prev cells
		prev_cells = {timepoint_id: self.get_timepoint(timepoint_id).cells for timepoint_id in timepoints}

		# reinitialize timepoint from binary segmentation
		# this creates the cell objects from the binary segmentation
		# and creates the instance segmentation
		new_cell_ids = self.recompute_instance_segmentation_from_binary_segmentation(
			timepoints=timepoints,
			updated_binary_segmentation=binary_segmentation
		)

		# re update binary segmentation from the instance segmentation
		# this is necessary because when making corrections the binary segmentation
		self.update_binary_segmentation(
			timepoint_ids=timepoints,
			to_skeletonize=True,
		)


		# re compute node-edge
		if update_node_edge:
			self.compute_node_edge_segmentation(
				timepoint_ids=timepoints,
				progress_bar=progress_bar
			)

		# remove forced tracks for timepoints
		forced_tracks_removed = []
		if self.tracking_exists():
			forced_tracks_removed = self.remove_forced_tracks_for_modified_timepoints(timepoint_ids=timepoints)



		# retrack cells
		# only retrack nodes and edges if they exist and flag is true
		if track:
			self.track(
				timepoints=timepoints, 
				track_nodes_and_edges=update_node_edge and self.node_edge_exists(),
				progress_bar=progress_bar
			)


		# update collections
		self.update_collections(
			timepoints=timepoints,
			new_cell_ids=new_cell_ids,
			global_id_mode=global_id_mode
		)

		return forced_tracks_removed


	def check_cell_collection(self, collection_name):

		'''
		check cell collection to see which global ids are in collection
		but not for all timepoints

		'''

		g_ids = set()
		for t_id, t_set in enumerate(self.collections['cell'][collection_name]['ids'], start=1):
			for c_id in t_set:
				# convert to global
				g_id = self.local_cell_id_to_global_cell_id(t_id, c_id)
				g_ids.add(g_id)

		for g_id in g_ids:
			l_cell_ids_dict = self.global_cell_id_to_all_local_cell_ids(g_id)

			# iterate through dict
			for tt_id, cc_id in l_cell_ids_dict.items():
				if cc_id not in self.collections['cell'][collection_name]['ids'][tt_id-1]:
					print(f'{g_id} missing cell in {tt_id}')



	def collection_metric_computed(self, collection_type, collection_name, metric_type, metric_name):

		'''
		true if collection metric computed

		'''

		return self.collection_metrics[collection_type][collection_name][metric_type][metric_name] is not None



	def compile_node_edge_collection_shape_colormap_dict(
		self,
		shape_data_dict,
		collection_type,
		collection_name,
		force_recompute_metric=False,
		reset_colormap_limits=False
	):

		'''
		compiles colormap dict

		'''

		# get collection info
		local_cell_ids =  self.collections[collection_type][collection_name]['ids']
		colormap_type = self.collections[collection_type][collection_name]['colormap type']
		colormap = self.collections[collection_type][collection_name]['colormap']
		
		# if metric colormap then compute the metric colormap
		# otherwise compute the specified non metric colormap

		if colormap_type == 'metric':
			colormap_dict = self.compile_metric_colormap_dict(
				collection_type=collection_type,
				collection_name=collection_name,
				force_recompute_metric=force_recompute_metric,
				reset_colormap_limits=reset_colormap_limits
			)
		else:

			# create colormap dict
			colormap_dict = {}

			# iterate through timepoints
			for t_id, timepoint_shape_data_dict in sorted(shape_data_dict.items()):

				# create timepoint dict
				colormap_dict[t_id] = {}

				# iterate through structures
				for local_structure_id in timepoint_shape_data_dict.keys():

					# compute color
					if colormap_type == 'random':
						if colormap == 'local':
							np.random.seed(local_structure_id * t_id)
							colormap_dict[t_id][local_structure_id] = np.random.rand(3)
						elif colormap == 'global':
							global_structure_id = self.local_structure_id_to_global_structure_id(t_id, collection_type, local_structure_id)
							np.random.seed(global_structure_id)
							colormap_dict[t_id][local_structure_id] = np.random.rand(3)
			
					elif colormap_type == 'grayscale':
						if colormap == 'local':
							colormap_dict[t_id][local_structure_id] = np.full(3, local_structure_id)
						elif colormap == 'global':
							global_structure_id = self.local_structure_id_to_global_structure_id(t_id, collection_type, local_structure_id)
							colormap_dict[t_id][local_structure_id] = np.full(3, global_structure_id)

					elif colormap_type == 'uniform':
 						colormap_dict[t_id][local_structure_id] = np.array(colors.to_rgba(colormap)[:3])


			# if grayscale colormap then normalize by all the values
			if colormap_type == 'grayscale':
				vals = [value[0] for t_id, t_id_dict in colormap_dict.items() for value in t_id_dict.values()]
				if len(vals) > 0:
					min_val, max_val = np.min(vals), np.max(vals)
					for t_id, t_id_dict in colormap_dict.items():
						for local_structure_id in t_id_dict:
							colormap_dict[t_id][local_structure_id] = (colormap_dict[t_id][local_structure_id] - min_val) / (max_val - min_val)

		return colormap_dict


	
	def compile_collection_node_edge_shape_data_dict(
		self,
		collection_type, 
		collection_name
	):

		'''
		compile shape data dict that maps timepoints to structure ids to shape data

		'''

		# get collection info
		local_structure_ids = self.collections[collection_type][collection_name]['ids']
		
		# get radius
		if collection_type == 'node':
			radius = self.collections[collection_type][collection_name]['radius']

		# maps timepoint ids to dictionaries that map
		# local structure ids to shape data
		shape_data_dict = {}

		# iterate through timepoints
		for timepoint_id, timepoint_structure_ids in enumerate(local_structure_ids, start=1):

			# create dictionary for timepoint data
			shape_data_dict[timepoint_id] = {}
			
			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# iterate through local structure ids
			for local_structure_id in timepoint_structure_ids:
		
				# create edge or node
				if collection_type == 'edge':
				
					edge = timepoint.get_edge(local_structure_id)
					local_structure_data = np.array([
						[timepoint_id-1, edge.node_a.y, edge.node_a.x], 
						[timepoint_id-1, edge.node_b.y, edge.node_b.x]
					])
				
				elif collection_type == 'node':
					
					node = timepoint.get_node(local_structure_id)
					local_structure_data = np.array([
						[timepoint_id-1, node.y - radius, node.x - radius],
						[timepoint_id-1, node.y - radius, node.x + radius],
						[timepoint_id-1, node.y + radius, node.x + radius],
						[timepoint_id-1, node.y + radius, node.x - radius]
					])
				
				# add data to dict
				shape_data_dict[timepoint_id][local_structure_id] = local_structure_data


		return shape_data_dict


	def compile_metric_colormap_dict(
		self, 
		collection_type,
		collection_name, 
		force_recompute_metric=False,
		reset_colormap_limits=False
	):

		'''
		compiles cell metric colormap

		'''

		# extract information from collection
		colormap_type = self.collections[collection_type][collection_name]['colormap type']
		colormap = self.collections[collection_type][collection_name]['colormap']
		metric_type = self.collections[collection_type][collection_name]['colormap metric type']
		metric = self.collections[collection_type][collection_name]['colormap metric']
		colormap_range_min = self.collections[collection_type][collection_name]['colormap range min']
		colormap_range_max = self.collections[collection_type][collection_name]['colormap range max']
		local_cell_ids = self.collections[collection_type][collection_name]['ids']
		metric_configs = self.collections[collection_type][collection_name]['metric configs']
		
		# check if metric was previously computed
		metric_previously_computed = self.collection_metric_computed(
			collection_type=collection_type,
			collection_name=collection_name,
			metric_type=metric_type,
			metric_name=metric
		)

		# compute the metric
		# if forced to recompute metric or it doesnt exist then compute the metric 
		# otherwise just use the precomputed metric values
		if force_recompute_metric or not metric_previously_computed:

			if metric_type == 'per timepoint':
				metric_dict = self.compile_per_timepoint_metric_dict(
					structure=collection_type,
					collection=collection_name,
					timepoint_ids='all',
					metric=metric,
					metric_configs={k:v['value'] for k,v in metric_configs.items()},
				)


			elif metric_type == 'per lifetime':
				metric_dict = self.compile_per_lifetime_metric_dict(
					structure=collection_type,
					collection=collection_name,
					metric=metric,
					metric_configs={k:v['value'] for k,v in metric_configs.items()}
				)

				# create local structure dict from metrics
				local_structure_metric_dict = {}
				for t_id, timepoint_local_structure_ids in enumerate(self.collections[collection_type][collection_name]['ids'], start=1):
					local_structure_metric_dict[t_id] = {}
					for local_id in timepoint_local_structure_ids:
						global_id = self.local_structure_id_to_global_structure_id(t_id, collection_type, local_id) 
						if global_id in metric_dict:
							local_structure_metric_dict[t_id][local_id] = metric_dict[global_id]
						else:
							local_structure_metric_dict[t_id][local_id] = np.nan
				metric_dict = local_structure_metric_dict


			# store the metric dict to be used later
			self.collection_metrics[collection_type][collection_name][metric_type][metric] = metric_dict

		else:

			metric_dict = self.collection_metrics[collection_type][collection_name][metric_type][metric]
	

		# compute colormap range by compiling all metric values
		# if no metric values then set range to 0 and 0
		all_metric_values = np.array([value for timepoint_metric_dict in metric_dict.values() for value in timepoint_metric_dict.values()])
		valid_metric_values = all_metric_values[~np.isnan(all_metric_values)]

		# if no metric values then set range min and max to 0
		# if min or max are none then compute min and max
		# if colormap type is percent
		if len(valid_metric_values) == 0:
			colormap_range_min, colormap_range_max = 0, 0
			self.collections[collection_type][collection_name]['colormap range min'] = colormap_range_min
			self.collections[collection_type][collection_name]['colormap range max'] = colormap_range_max
		elif colormap_range_min is None or colormap_range_max is None or reset_colormap_limits:
			colormap_range_min, colormap_range_max = np.min(valid_metric_values), np.max(valid_metric_values)
			self.collections[collection_type][collection_name]['colormap range min'] = colormap_range_min
			self.collections[collection_type][collection_name]['colormap range max'] = colormap_range_max
		elif 'colormap range type' in self.collections[collection_type][collection_name] and self.collections[collection_type][collection_name]['colormap range type'] == 'percentile':

			# convert from percentile to value
			percentile_vals = [self.collections[collection_type][collection_name]['colormap range min'], self.collections[collection_type][collection_name]['colormap range max']]
			colormap_range_min, colormap_range_max = np.percentile(valid_metric_values, percentile_vals)
	
		# convert the dictionary of metric values
		# to a dictionary of color values
		metric_colormap = self.metric_dict_to_colormap_dict(
			metric_dict=metric_dict,
			colormap=colormap,
			structure=collection_type,
			metric_type=metric_type,
			metric=metric,
			colormap_range_min=colormap_range_min,
			colormap_range_max=colormap_range_max
		)

		return metric_colormap



	def create_cell_collection_image(
		self, 
		collection_name, 
		force_recompute_metric=False, 
		timepoint_ids=None,
		reset_colormap_limits=False
	):

		'''
		creates cell collection image

		'''

		# get timepoint ids
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()

		# extract information from collection
		local_cell_ids =  self.collections['cell'][collection_name]['ids']
		colormap_type = self.collections['cell'][collection_name]['colormap type']
		colormap = self.collections['cell'][collection_name]['colormap']
		
	
		# if a metric colormap then need to compute metric colormap
		if colormap_type == 'metric':
			metric_colormap_dict = self.compile_metric_colormap_dict(
				collection_type='cell',
				collection_name=collection_name,
				force_recompute_metric=force_recompute_metric,
				reset_colormap_limits=reset_colormap_limits
			)

		# iterate through all timepoints
		# to create colormap images based on 
		# the colormap type
		collection_image = []
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			if colormap_type == 'random':
				timepoint_image = timepoint.to_standard_image(
					cell_ids=local_cell_ids[timepoint.id-1],
					colorize=True,
					color='random',
					display_global_ids= colormap=='global'
				)
			elif colormap_type == 'grayscale':
				timepoint_image = timepoint.to_standard_image(
					cell_ids=local_cell_ids[timepoint.id-1],
					colorize=False,
					color='random',
					display_global_ids= colormap=='global'
				)

			elif colormap_type == 'uniform':
				timepoint_image = timepoint.to_standard_image(
					cell_ids=local_cell_ids[timepoint.id-1],
					colorize=True,
					color=np.array(colors.to_rgba(colormap)[:3])*255,
					display_global_ids=False
				)

			elif colormap_type == 'metric':
				timepoint_image = timepoint.to_metrics_image(
					metric_colormap_dict=metric_colormap_dict[timepoint.id],
					colorize=colormap != 'Grayscale (Metric Value)'
				)

			collection_image.append(timepoint_image)

		# convert to numpy array
		collection_image = np.array(collection_image)

		return collection_image




	def update_collections(self, timepoints=None, new_cell_ids=None, global_id_mode=False):

		'''
		remove all ids from collections that dont exist

		'''


		# check if working directory exists
		if not self.working_directory_exists():
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Collection cannot be saved because dataset directory {self.configs["data_specs"]["working_directory"]} no longer exists! (Did you change the location of the dataset?)')
			msg.exec()
			return


		# all timepoints if none provided
		if timepoints is None:
			timepoints = self.timepoint_ids()

		# iterate through collection types
		for collection_type, collection_type_dict in self.collections.items():


			# iterate through collections
			for collection_name, collection in collection_type_dict.items():

				# iterate through timepoint ids and remove ids that dont exist
				for timepoint_id in timepoints:

					# get timepoint object
					timepoint = self.get_timepoint(timepoint_id)

					# if node-edge doesnt exist in timepoint dont do anything
					if collection_type in ['node', 'edge'] and (not timepoint.node_edge_exists()):
						continue

					# update collection
					collection['ids'][timepoint_id-1] = {local_structure_id for local_structure_id in collection['ids'][timepoint_id-1] if timepoint.is_structure_id_valid(collection_type, local_structure_id)}

					# if in global id mode
					if global_id_mode:
			
						# if new cells ids is not none then 
						# add tracking new cell to collection if global cell is in 
						# any other timepoint of collection
						if (collection_type == 'cell') and (new_cell_ids is not None) and (timepoint_id in new_cell_ids):

							# if not in tracking mode just ignore
							if timepoint_id in self.modified_timepoints['tracking']:
								continue

							# iterate through cells that were added to the collection
							for local_cell_id in new_cell_ids[timepoint_id]:
						
								# get global cell id
								global_id = self.local_cell_id_to_global_cell_id(
									timepoint_id=timepoint_id, 
									cell_id=local_cell_id
								)

								# ignore none global id
								if global_id is None:
									continue

								# get local cell id map for cell that was added to the collection
								cell_id_map = self.global_cell_id_to_all_local_cell_ids(global_cell_id=global_id)

								# check if any local cells are in collection
								any_local_cells_in_collection = False
								for t_id, l_cell_id in cell_id_map.items():
									if l_cell_id in collection['ids'][t_id-1]:
										any_local_cells_in_collection = True
										break

								# if any of the cells local timepoints are in the
								# collection then add all the local timepoints
								if any_local_cells_in_collection:
									for t_id, l_cell_id in cell_id_map.items():
										collection['ids'][t_id-1].add(l_cell_id)

			

		# populate "all" collections
		for structure in ['cell', 'node', 'edge']:
			self.populate_collection_with_all_structure_ids(
				collection_type=structure,
				collection_name=f'all {structure}s'
			)


		# save collections
		self.save_collections()


	def compile_per_lifetime_metric_dict(
		self,
		structure,
		collection,
		metric,
		metric_configs
	):

		''' 
		computes per lifetime metric dict which maps global structure id to a metric value

		'''


		# get global structure ids for collection
		global_structure_ids = self.global_structure_collection_ids(collection, structure)

		# reference point coordinate, only for metrics that use the reference point configuration
		ref_point = None
		if 'reference point' in metrics['per lifetime'][structure][metric]['configs']:
			ref_point = self.reference_point(metric_configs['reference point'])

		# dictionary to store metric
		metric_dict = {}

		# iterate through global structures and compute metric
		for global_structure_id in global_structure_ids:


			# get global structure
			global_structure = self.get_structure(
				structure_type=structure,
				structure_id=global_structure_id
			)

			# compute metric
			metric_value = global_structure.compute_metric(
				metric_name=metric,
				metric_configs=metric_configs,
				ref_angle=self.reference_axis_angle(metric_configs['reference axis']),
				ref_angle_projection=self.reference_axis_angle(metric_configs['reference axis - projection']),
				ref_point=ref_point
			)

	
			# store metric value
			metric_dict[global_structure_id] = metric_value

		return metric_dict

	def global_edge_ids_from_global_cell_ids(self, global_cell_id_a, global_cell_id_b):

		'''
		returns list of global edge ids between cells
	
		'''

		# global edge ids set
		global_edge_ids = set()

		# get global cell objects
		global_cell_a, global_cell_b = self.get_cell(global_cell_id_a), self.get_cell(global_cell_id_b)

		# iterate through common timepoints
		common_timepoint_ids = set(global_cell_a.timepoint_ids()).intersection(set(global_cell_b.timepoint_ids()))
		for t_id in common_timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(t_id)

			# get local cells
			local_cell_a, local_cell_b = global_cell_a.local_structure(t_id), global_cell_b.local_structure(t_id)

			# get common local edge ids
			common_local_edge_ids = set(local_cell_a.edge_ids()).intersection(set(local_cell_b.edge_ids()))

			# iterate though local edge ids
			# to get global edge id then update the set
			for local_edge_id in common_local_edge_ids:
				global_edge_id = timepoint.get_edge(local_edge_id).global_id
				global_edge_ids.add(global_edge_id)

		# sort
		global_edge_ids = sorted(global_edge_ids)

		return global_edge_ids 


	def compile_per_timepoint_metric_dict(
		self,
		structure,
		collection,
		timepoint_ids,
		metric,
		metric_configs
	):

		'''
		compiles local structure metric dict for a collection which maps timepoint ids to dicts that 
		map local structure ids to metric values
	
		'''

		# metric dict
		metric_dict = {}

		if timepoint_ids == 'all':
			timepoint_ids = self.timepoint_ids()

		# iterate through timepoint ids
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# get local structure ids from timepoints
			timepoint_structure_ids = sorted(self.collections[structure][collection]['ids'][timepoint_id-1])

			# compute per timepoint metric
			timepoint_metric_dict = timepoint.compute_structure_metric(
				structure=structure,
				local_structure_ids=timepoint_structure_ids,
				metric_name=metric,
				metric_configs=metric_configs
			)

			# store timepoint metric dict
			metric_dict[timepoint_id] = timepoint_metric_dict


		# compute rate of change
		if metric_configs['rate of change']:
			metric_dict = self.compute_rate_of_change_for_per_timepoint_metric_dict(
				metric_dict, 
				time_units=metric_configs['rate of change - time units'],
				window_size=metric_configs['rate of change - window size'],
				structure=structure
			)

	
		return metric_dict

	def compute_rate_of_change_for_per_timepoint_metric_dict(self, metric_dict, time_units, window_size, structure):

		'''
		compute rate of change
	
		'''

		# dictionary to store 
		rate_of_change_metric_dict = {timepoint_id:{} for timepoint_id in metric_dict.keys()}

		# iterate through timepoints
		for timepoint_id in sorted(metric_dict.keys()):

	
			# iterate through all the structures
			for local_structure_id, metric_val in metric_dict[timepoint_id].items():

				# ignore if doesnt contain relative timepoint based on window size
				if timepoint_id-window_size not in metric_dict or timepoint_id+window_size not in metric_dict:
					rate_of_change_metric_dict[timepoint_id][local_structure_id] = np.nan
					continue


				# get the global structure id
				global_structure_id = self.local_structure_id_to_global_structure_id(timepoint_id, structure_type=structure, structure_id=local_structure_id)

				# ignore if no global structure
				if global_structure_id is None:
					rate_of_change_metric_dict[timepoint_id][local_structure_id] = np.nan
					continue

				# get the global structure
				global_structure = self.get_structure(
					structure_type=structure,
					structure_id=global_structure_id
				)

				# ignore if doesnt exist in timepoint before and after
				if not global_structure.exists_in_timepoint(timepoint_id - window_size) or not global_structure.exists_in_timepoint(timepoint_id + window_size):
					rate_of_change_metric_dict[timepoint_id][local_structure_id] = np.nan
					continue


				# get the local structure ids in the timepoints before and after
				local_structure_id_prev, local_structure_id_next = global_structure.local_id(timepoint_id-window_size), global_structure.local_id(timepoint_id + window_size)

				# make sure prev and next exists in collection
				if local_structure_id_prev not in metric_dict[timepoint_id-window_size] or local_structure_id_next not in metric_dict[timepoint_id + window_size]:
					rate_of_change_metric_dict[timepoint_id][local_structure_id] = np.nan
					continue

				# get prev and next metric values
				metric_val_prev, metric_val_next = metric_dict[timepoint_id-window_size][local_structure_id_prev], metric_dict[timepoint_id+window_size][local_structure_id_next]

				# make sure both arent nan
				if np.isnan(metric_val_prev) or np.isnan(metric_val_next):
					rate_of_change_metric_dict[timepoint_id][local_structure_id] = np.nan
					continue

				# get time difference
				delta_t = utils.convert_timepoints_to_units(2*window_size, self.configs['data_specs']['t_res'], time_units)

				# compute central difference
				rate_of_change = (metric_val_next - metric_val_prev) / delta_t

				# add to dictionary
				rate_of_change_metric_dict[timepoint_id][local_structure_id] = rate_of_change

		return rate_of_change_metric_dict


	def compile_tissue_metric_dict(
		self,
		structure,
		collection,
		timepoint_ids,
		metric,
		metric_configs
	):

		'''
		compiles tissue metric dict
	
		'''

		# metric dict
		metric_dict = {}

		# iterate through timepoint ids
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			# get local structure ids from timepoints
			timepoint_structure_ids = sorted(self.collections[structure][collection]['ids'][timepoint_id-1])

			# compute tissue metric
			timepoint_metrics = timepoint.compute_tissue_metric(
				structure=structure,
				local_structure_ids=timepoint_structure_ids,
				metric_name=metric,
				metric_configs=metric_configs
			)

			# store timepoint metric dict
			metric_dict[timepoint_id] = timepoint_metrics

		return metric_dict

	
	def metric_dict_to_colormap_dict(
		self,
		metric_dict,
		colormap,
		structure,
		metric_type,
		metric,
		colormap_range_min,
		colormap_range_max
	):
		
		'''
		computes dictionary of metric val and color for collection ids in each timepoint

		'''

		# get colormap and normalize function
		if colormap in mpl.colormaps:
			norm = plt.Normalize(colormap_range_min, colormap_range_max)
			cmap = plt.get_cmap(colormap)

			# create in between cmap for continuous metrics used with discrete colormaps
			colors_array = cmap(np.arange(cmap.N))
			inbetween_colors = colors_array[1:-1]
			inbetween_cmap = mpl.colors.ListedColormap(inbetween_colors)
	


		# iterate through timepoint ids
		colormap_dict = {}
		for timepoint_id, timepoint_metric_dict in sorted(metric_dict.items()):

			# dictionary for timepoint
			timepoint_colormap_dict = {}

			# iterate through structures in timepoint
			for local_structure_id, metric_val in timepoint_metric_dict.items():

				# colormap type
				if colormap in custom_discrete_colormaps:

					# get colormap dict
					discrete_color_dict = custom_discrete_colormaps[colormap]

					# get bounds of colormap
					min_val = min(discrete_color_dict.keys())
					max_val = max(discrete_color_dict.keys())

					# compute color
					# black if nan
					if np.isnan(metric_val):
						color = np.array([np.nan, np.nan, np.nan])
					else:
						# convert metric value to integer
						valid_metric_val = int(np.round(metric_val))

						# clip metric value
						valid_metric_val = np.clip(valid_metric_val, min_val, max_val)

						# get color
						color = np.array(discrete_color_dict[valid_metric_val])

					# multiply by 255 if cell structure
					if structure == 'cell':
						color *= 255

					# set color in dictionary
					timepoint_colormap_dict[local_structure_id] = color


				elif colormap == 'Grayscale (Metric Value)':

					# use metric values so no need to do anything

					timepoint_colormap_dict = timepoint_metric_dict

				elif colormap in mpl.colormaps():

					# discrete colormap or continuous colormap
					if cmap.N < 256:

						# nan metric value
						if np.isnan(metric_val):
							color = np.array([np.nan, np.nan, np.nan])
						elif metric_val <= colormap_range_min:
							color = np.array(cmap(0))[:3]
						elif metric_val >= colormap_range_max:
							color = np.array(cmap(cmap.N-1))[:3]
						else:
							color = np.array(inbetween_cmap(norm(metric_val)))[:3]

					else:

						# compute color using cmap and norm
						# set black for nan
						if np.isnan(metric_val):
							color = np.array([np.nan, np.nan, np.nan])
						else:
							color = np.array(cmap(norm(metric_val))[:3])

					# multiply by 255 if cell structure
					if structure == 'cell':
						color *= 255

					# set color in dictionary
					timepoint_colormap_dict[local_structure_id] = color


			# store colormap dict
			colormap_dict[timepoint_id] = timepoint_colormap_dict

		return colormap_dict




	def metric_min_exists(
		self,
		structure_type,
		collection_name
	):
		
		'''
		collection has valid metric min
		'''

		collection_data = self.collections[structure_type][collection_name]
		return 'metric min' in collection_data and isinstance(collection_data['metric min'], (int,float))
	

	def metric_max_exists(
		self,
		structure_type,
		collection_name
	):
		
		'''
		collection has valid metric max
		'''

		collection_data = self.collections[structure_type][collection_name]
		return 'metric max' in collection_data and isinstance(collection_data['metric max'], (int,float))


	def reference_point(
		self,
		reference_point_name
	):

		'''
		compiles reference point coordinate in (x,y) in pixels

		'''

		# if reference point is center then use center of frame
		if reference_point_name == 'center':
			return ((self.timepoint_width()-1)/2, (self.timepoint_height()-1)/2)

		# get center of ellipse
		reference_point = self.annotations[reference_point_name]['data']

		# get center
		x_center, y_center = reference_point[:, 2].mean(), reference_point[:,1].mean()

		return (x_center, y_center)



	def reference_axis_angle(
		self, 
		ref_axis_name, 
		length_units='microns'
	):

		'''
		compile reference axis node and angle
		
		'''

		# if no reference axis provided
		if ref_axis_name == 'none':
			return None

		# default reference axis
		if ref_axis_name == 'horizontal':
			return 0

		if ref_axis_name == 'vertical':
			return 90


		# perpendicular axis
		perpendicular_axis = ref_axis_name.endswith(' (\u22A5)')
		if perpendicular_axis:
			ref_axis_name = ref_axis_name.removesuffix(' (\u22A5)')

		
		# get reference axis
		ref_axis = self.annotations[ref_axis_name]

		# get node endpoints 
		y1, x1 = ref_axis['data'][0][1:]
		y2, x2 = ref_axis['data'][1][1:]

		# flip y coordinates to align with axis
		y1, y2 = -y1, -y2

		# if computing in microns
		if length_units == 'microns':
			x1 *= self.configs['data_specs']['xy_res']
			x2 *= self.configs['data_specs']['xy_res']
			y1 *= self.configs['data_specs']['xy_res']
			y2 *= self.configs['data_specs']['xy_res']
	
		# compute the angle 
		ref_angle = utils.angle(x1, y1, x2, y2, angle_range='0 to 180', angle_units='degrees')

		# if perpendicular axis
		if perpendicular_axis:
			ref_angle = (ref_angle + 90) % 180

		return ref_angle


	def reference_axis_point(
		self,
		ref_axis_name
	):

		'''
		compile (x,y) coordinate in pixels of the first node of a drawn reference axis,
		which lies on the infinite line defined by the axis. only valid for drawn axes
		(not 'none', 'horizontal', 'vertical' or perpendicular axes)

		'''

		# first node of the axis
		y1, x1 = self.annotations[ref_axis_name]['data'][0][1:]

		return (x1, y1)


	def timepoint_ids_from_time_values(self, time_values, time_units):

		'''
		for time values and units, compute valid timepoint ids

			- times match a timepoint if they are the same when rounded to 2 decimals
			  (what the time display in the viewer shows), so timepoints arent dropped due to
			  rounding or floating point error

		'''

		# get number of timepoints per time unit
		t_res = self.configs['data_specs']['t_res']
		seconds_per_unit = {'seconds': 1, 'minutes': 60, 'hours': 60*60, 'days': 60*60*24}
		if time_units != 'timepoints':
			timepoints_per_unit = seconds_per_unit[time_units] / t_res

			# tolerance in timepoints, must be less than half a timepoint
			# so that a time cant match more than one timepoint
			tolerance = min(0.005*timepoints_per_unit + 1e-6, 0.49)

		# if time values is all then
		# use all timepoints
		if time_values == 'all':
			return self.timepoint_ids()

		# time values is list of inclusive ranges or single time values
		timepoint_ids = []
		for time_value in time_values:

			# single time value
			# convert to timepoint and keep if int
			if len(time_value) == 1:
				time = float(time_value[0])
				if time_units == 'timepoints':
					if time.is_integer():
						timepoint_ids.append(int(time))
				else:
					# find closest timepoint
					timepoint_id = time*timepoints_per_unit + 1
					closest_timepoint_id = int(np.round(timepoint_id))
					if abs(timepoint_id - closest_timepoint_id) <= tolerance:
						timepoint_ids.append(closest_timepoint_id)

			# if range provided then get all timepoint between range
			if len(time_value) == 2:

				# extract min and max value
				min_value, max_value = time_value

				if time_units == 'timepoints':
					timepoint_ids += list(range(int(min_value), int(max_value)+1))
				else:

					# convert min and max to timepoint id (can be decimal if not exact)
					min_value = min_value*timepoints_per_unit + 1 - tolerance
					max_value = max_value*timepoints_per_unit + 1 + tolerance

					# get all timepoints ids in between
					timepoint_ids += [timepoint_id for timepoint_id in self.timepoint_ids() if min_value <= timepoint_id <= max_value]

		# sort timepoints ids and remove duplicates
		timepoint_ids = sorted(set(timepoint_ids))

		# remove invalid timepoint ids
		timepoint_ids = [timepoint_id for timepoint_id in timepoint_ids if 1 <= timepoint_id <= self.num_timepoints()]

		return timepoint_ids



	def load_node_edge_segmentation(self, track=track, progress_bar=True, update_collections=True):

		'''
		load node-edge segmentation

		'''

		# node-edge path
		node_edge_path = join(
			self.configs['data_specs']['working_directory'],
			'node_edge'
		)

		# if doesnt exist then create and compute node-edge segmentation
		# otherwise load node-edge segmentation
		corrupted_timepoint_ids = []
		if not exists(node_edge_path):

			# make directory
			print('creating node-edge directory...')
			mkdir(node_edge_path)

			# compute node-edge segmentation
			# dont track because tracking will occur after
			self.compute_node_edge_segmentation(track=False, update_collections=update_collections)

		else:
			
			print('load node-edge segmentation...')

			# get timepoint ids
			timepoints = self.timepoint_ids()
		
			# iterate through timepoints
			for timepoint_id in timepoints:

				# get timepoint object
				timepoint = self.get_timepoint(timepoint_id)

				# load node-edge segmentation for timepoint
				flag = timepoint.load_node_edge_segmentation()

				# if corrupted then re compute for timepoints
				if not flag:
					corrupted_timepoint_ids.append(timepoint_id)
					timepoint.compute_node_edge_segmentation()


		# track nodes across timepoints
		if self.tracking_exists() and track: 
			self.track_nodes(progress_bar=progress_bar)
			self.track_edges(progress_bar=progress_bar)

		return corrupted_timepoint_ids



	def compute_node_edge_segmentation(
		self, 
		timepoint_ids=None,
		track=False,
		progress_bar=True,
		update_collections=True,
	):

		'''
		computed node-edge segmentation for timepoints

		'''

		# dont compute if no timepoints
		if timepoint_ids is not None and len(timepoint_ids) == 0:
			return


		print(f'compute node-edge segmentation - timepoints: {timepoint_ids if timepoint_ids is not None else "all"}')

		# if no timepoints provided use all
		if timepoint_ids is None:
			timepoint_ids = self.timepoint_ids()
	

		# progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.prepare(
				min_val=0,
				max_val=self.num_timepoints()+1,
				process=f'Compute Node-Edge Segmentation'
			)
	
		# iterate through timepoints
		for timepoint_id in timepoint_ids:

			# get timepoint
			timepoint = self.get_timepoint(timepoint_id)

			if timepoint is None: 
				continue

			# update progress bar
			if progress_bar and self.progress_bar_widget is not None:
				self.progress_bar_widget.set_value(timepoint_id)

			# compute node-edge segmentation for timepoint
			timepoint.compute_node_edge_segmentation()

			# remove timepoint from modified set
			if timepoint_id in self.modified_timepoints['node edge']:
				self.modified_timepoints['node edge'].remove(timepoint_id)
			

		# reset progress bar
		if progress_bar and self.progress_bar_widget is not None:
			self.progress_bar_widget.reset()

		# track nodes across timepoints
		if self.tracking_exists() and track: 
			self.track_nodes(progress_bar=progress_bar)
			self.track_edges(progress_bar=progress_bar)

		# update collections
		if update_collections:
			self.update_collections(timepoints=timepoint_ids)


	def get_consecutive_cells(self, start_timepoint, min_timepoints):

		'''
		get global ids of cells that meet min tracking requirement

		'''

		# get cells from list tracked for at least min timepoints after T0
		tracked_cells = []
		for global_cell_id, global_cell in self.cells.items():
			if global_cell.first_timepoint_id() >= start_timepoint and global_cell.num_timepoints() >= min_timepoints:
				tracked_cells.append(global_cell_id)

		return sorted(tracked_cells)


	def get_nodes_of_cells(self, global_ids):

		'''
		finds all nodes associated with cells in given set of global cell ids throughout entire movie
		'''

		node_ids = []
		# check every cell in every timepoint
		for global_id in global_ids:
			for timepoint_id in self.timepoint_ids():
				cell = self.get_cell(global_id).local_cell(timepoint_id)

				# add all global node ids for given cell in given timepoint
				if cell is not None:
					node_ids += self.local_node_ids_to_global_node_ids(timepoint_id, [node.id for node in cell.nodes])

		# keep only unique nodes
		node_ids = list(set(node_ids))

		# return list of global node ids
		return node_ids
	

	def __str__(self):

		s = 'Segmented Time Series:\n'
		s += f'\t# Timepoints: {self.num_timepoints()}\n'
		s += f'\tTime Resolution: {self.t_res} seconds\n'
		s += f'\tSpatial Resolution: {self.configs["data_specs"]["xy_res"]} microns\n'
		s += f'\tSegmentation Type: {self.segmentation_type}\n'
		s += f'\tInput Path: {self.in_path}\n'
		s += f'\tOutput Path: {self.out_path}\n'
		s += f'\tFilename: {self.filename}'

		return s
