import random
import numpy as np
from . import utils

class GlobalStructure:

	def __init__(
		self,
		global_id,
		local_id_dict,
		structure_type,
		seg
	):

		# id is global id of structure
		self.id = global_id

		# dict that maps timepoint id to local id
		self.local_id_dict = local_id_dict 

		# structure type
		self.structure_type = structure_type

		# store seg time series
		self.seg = seg

		# color
		self.color = None

		# update local ids
		self.update_local_structure_global_ids()

	def lifetime(
		self,
		timepoint_id_a,
		timepoint_id_b,
		time_units
	):

		'''
		computes amount of time structure exists within timepoint ids provided (inclusively)
			- computed as number of timepoints * time resolution (not by number of intervals)

		'''

		# compute number of timepoints (edges and nodes may not be contiguous)
		num_timepoints = self.num_timepoints_within_timepoint_id_range(timepoint_id_a, timepoint_id_b)

		# convert to time
		lifetime = utils.convert_timepoints_to_units(
			timepoint_vals=num_timepoints, 
			t_res=self.seg.configs['data_specs']['t_res'], 
			time_units=time_units
		)


		return lifetime

	def time_of_appearance(
		self,
		time_units,
		ignore_structures_in_first_timepoint,
		ignore_divisions=False,
		interior_cell_criteria=0,
	):

		'''
		the time of first occurrence

		'''

	
		# get first timepoint structure exists
		timepoint_id_of_appearance = self.first_timepoint_id()

		# ignore structures that appear in first timepoint
		if ignore_structures_in_first_timepoint and timepoint_id_of_appearance == 1:
			return np.nan

		# ignore structure that appear due to a division for cell 
		if self.structure_type == 'cell' and ignore_divisions and self.is_from_division():
			return np.nan

		# ignore structures that arent interior cells for consecutive number
		# of timepoints in beginning of lifetime
		if self.structure_type == 'cell' and interior_cell_criteria > 0:
			
			# ignore if number of timepoints doesnt meet criteria
			if self.num_timepoints() < interior_cell_criteria:
				return np.nan

			# iterate through local cells to ensure interior cell
			for t_id in self.timepoint_ids()[:interior_cell_criteria]:

				# get local structure
				local_structure = self.local_structure(t_id)

				# if exterior cell ignore
				if local_structure.is_exterior_cell():
					return np.nan

		

		# if time units are timepoints then just return timepoint id
		if time_units == 'timepoints':
			return timepoint_id_of_appearance

		# if units are not timepoints subtract 1
		# so that 0 corresponds to first timepoint
		timepoint_id_of_appearance -= 1

		# convert to time units
		time_of_appearance = utils.convert_timepoints_to_units(
			timepoint_vals=timepoint_id_of_appearance, 
			t_res=self.seg.configs['data_specs']['t_res'], 
			time_units=time_units
		)


		return time_of_appearance


	def time_of_disappearance(
		self,
		time_units,
		ignore_structures_in_last_timepoint,
		ignore_divisions=False,
		interior_cell_criteria=0,
	):

		'''
		the time of last occurrence

		'''


		# get last timepoint the structure exists
		timepoint_id_of_disappearance = self.last_timepoint_id()

		# ignore structures that exist in last timepoint of dataset
		if ignore_structures_in_last_timepoint and timepoint_id_of_disappearance == self.seg.num_timepoints():
			return np.nan

		# ignore structure that disappear due to division
		if self.structure_type == 'cell' and ignore_divisions and self.divides():
			return np.nan


		# ignore structures that arent interior cells for consecutive number
		# of timepoints at end of
		if self.structure_type == 'cell' and interior_cell_criteria > 0:
			
			# ignore if number of timepoints doesnt meet criteria
			if self.num_timepoints() < interior_cell_criteria:
				return np.nan

			# iterate through local cells to ensure interior cell
			for t_id in self.timepoint_ids()[-interior_cell_criteria:]:

				# get local structure
				local_structure = self.local_structure(t_id)

				# if exterior cell ignore
				if local_structure.is_exterior_cell():
					return np.nan
					

		# if time units are timepoints then just return timepoint id
		if time_units == 'timepoints':
			return timepoint_id_of_disappearance


		# if units are not timepoints subtract 1
		# so that 0 corresponds to first timepoint
		timepoint_id_of_disappearance -= 1

		# convert to time units
		time_of_disappearance = utils.convert_timepoints_to_units(
			timepoint_vals=timepoint_id_of_disappearance, 
			t_res=self.seg.configs['data_specs']['t_res'], 
			time_units=time_units
		)

		return time_of_disappearance


	def num_timepoints_within_timepoint_id_range(self, timepoint_id_a, timepoint_id_b):

		'''
		the number of timepoints that cell exists within timepoint range

		'''

		timepoint_ids_within_range = [timepoint_id for timepoint_id in range(timepoint_id_a, timepoint_id_b + 1) if timepoint_id in self.timepoint_ids()]

		return len(timepoint_ids_within_range)


	def previous_local_structure(self, timepoint_id, exclude_incomplete_node_edge_structures=False):

		'''
		gets timepoint id and structure id of previous

		'''

		# initialize 
		prev_timepoint_id, prev_local_structure_id = None, None

		# get first timepoint id
		first_timepoint_id = self.first_timepoint_id()

		# iterate backwards
		t_id = timepoint_id -1
		while t_id >= first_timepoint_id:
			if self.exists_in_timepoint(t_id) and (not exclude_incomplete_node_edge_structures or self.local_structure(t_id).is_complete_node_edge_structure()):
				prev_timepoint_id = t_id
				prev_local_structure_id = self.local_id(t_id)
				break
			t_id -= 1

		return prev_timepoint_id, prev_local_structure_id


	def is_complete_node_edge_structure(self):

		'''
		true if complete node-edge structure

		'''

		pass


	def next_local_structure(self, timepoint_id, exclude_incomplete_node_edge_structures=False):

		'''
		gets timepoint id and structure id of next

		'''

		# initialize 
		next_timepoint_id, next_local_structure_id = None, None

		# get last timepoint id
		last_timepoint_id = self.last_timepoint_id()

		# iterate forwards
		t_id = timepoint_id + 1
		while t_id <= last_timepoint_id:
			if self.exists_in_timepoint(t_id) and (not exclude_incomplete_node_edge_structures or self.local_structure(t_id).is_complete_node_edge_structure()):
				next_timepoint_id = t_id
				next_local_structure_id = self.local_id(t_id)
				break
			t_id += 1

		return next_timepoint_id, next_local_structure_id


	def update_global_id(self, global_id):

		'''
		update global id

		'''

		# update global id 
		self.id = global_id

		# update local cell global ids
		self.update_local_structure_global_ids()


	def all_local_ids_invalid(self):

		'''
		true if all local ids invalid
	
		'''

		return all([local_id in self.seg.get_timepoint(t_id).structure_ids(self.structure_type) for t_id, local_id in self.local_id_dict.items()])


	def update(self, local_id_dict):

		'''
		update local cell dict

		'''

		self.local_id_dict.update(local_id_dict)

		for t_id, local_id in local_id_dict.items():


			# do nothing if cell id isn't valid
			if not self.seg.get_timepoint(t_id).is_structure_id_valid(self.structure_type, local_id):
				continue
			
			self.seg.get_timepoint(t_id).get_structure(self.structure_type, local_id).global_id = self.id


	def update_local_structure_global_ids(self):

		'''
		update local structure global ids

		'''

		for t_id, local_id in self.local_id_dict.items():

			# do nothing if cell id isn't valid
			if not self.seg.get_timepoint(t_id).is_structure_id_valid(self.structure_type, local_id):
				continue

			self.seg.get_timepoint(t_id).get_structure(self.structure_type, local_id).global_id = self.id

	def local_id_dict_from_timepoint(self, timepoint_id, direction):

		'''
		get local cell dict from timepoint
		
		'''

		if direction == 'forward':
			return {t_id:local_id for t_id, local_id in self.local_id_dict.items() if t_id >= timepoint_id}

		if direction == 'backward':
			return {t_id:local_id for t_id, local_id in self.local_id_dict.items() if t_id <= timepoint_id}


	def last_timepoint_id(self):

		'''
		gets last timepoint id
	
		'''

		return max(self.local_id_dict.keys())


	def first_timepoint_id(self):

		'''
		gets first timepoint id
	
		'''

		return min(self.local_id_dict.keys())




	def add_timepoint(self, timepoint, local_id):

		'''
		adds timepoints

		'''

		self.local_id_dict[timepoint] = local_id

	def num_timepoints(self):

		'''
		number of timepoints

		'''

		return len(self.local_id_dict)

	def segments(self):

		'''
		segments

		'''

		# get timepoint ids
		t_ids = self.timepoint_ids()

		segments = []
		start = end = t_ids[0]

		for x in t_ids[1:]:
			if x == end + 1:
				end = x
			else:
				segments.append((start, end))
				start = end = x

		segments.append((start, end))
		return segments



	def timepoint_ids(self):

		'''
		timepoint ids

		'''

		return sorted(list(self.local_id_dict.keys()))


	def local_structure(self, timepoint_id):

		'''
		gets local structure for timepoint

		'''

		# if timepoint doesnt exist return node
		if not self.exists_in_timepoint(timepoint_id):
			return None

		return self.seg.get_timepoint(timepoint_id).get_structure(self.structure_type, self.local_id(timepoint_id))


	def local_id(self, timepoint_id):

		'''
		returns local id for given timepoint id

		'''

		# if timepoint doesnt exist return node
		if not self.exists_in_timepoint(timepoint_id):
			return None

		return self.local_id_dict[timepoint_id]


	def exists_in_timepoint(self, timepoint_id):

		'''
		true if cell exists in timepoint

		'''

		return timepoint_id in self.local_id_dict

