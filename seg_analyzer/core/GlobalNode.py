import random
import numpy as np

from . import utils
from .GlobalStructure import GlobalStructure

class GlobalNode(GlobalStructure):

	def __init__(
		self,
		global_id,
		local_id_dict,
		seg
	):

		# call global structure constructor
		super().__init__(
			global_id=global_id,
			local_id_dict=local_id_dict,
			structure_type='node',
			seg=seg

		)


	def compute_metric(
		self,
		metric_name,
		metric_configs,
		ref_angle=None,
		ref_angle_projection=None,
		anchor_point=None,
		ref_point=None
	):

		'''
		computes metric

		'''

		# timepoint id
		if metric_configs['use data specs t0 and t_final']:
			timepoint_id_range_a = self.seg.configs['data_specs']['t0']
			timepoint_id_range_b = self.seg.configs['data_specs']['t_final']
		else:
			timepoint_id_range_a = metric_configs['timepoint ID first']
			timepoint_id_range_b = metric_configs['timepoint ID last']

		# exclude cells that arent there for entire range
		if metric_configs['complete tracks only']:
			if not set(range(timepoint_id_range_a, timepoint_id_range_b + 1)).issubset(set(self.timepoint_ids())):
				return np.nan

		# exclude cells that dont exist for a minimum number of timepoints within the range
		if self.num_timepoints_within_timepoint_id_range(timepoint_id_range_a, timepoint_id_range_b) < metric_configs['min timepoints']:
			return np.nan

		# compute first and last timepoint id valid timepoint ids
		# of the cell within the provided timepoint id range
		first_timepoint_id, last_timepoint_id = max(self.first_timepoint_id(), timepoint_id_range_a), min(self.last_timepoint_id(), timepoint_id_range_b)
		if first_timepoint_id > last_timepoint_id:
			return np.nan
			
		# compute metric
		if metric_name == 'lifetime':
			metric = self.lifetime(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				time_units=metric_configs['time units']
			)
		elif metric_name == 'time of appearance':
			metric = self.time_of_appearance(
				time_units=metric_configs['time units'],
				ignore_structures_in_first_timepoint=metric_configs['ignore structures in first timepoint']
			)
		elif metric_name == 'time of disappearance':
			metric = self.time_of_disappearance(
				time_units=metric_configs['time units'],
				ignore_structures_in_last_timepoint=metric_configs['ignore structures in last timepoint']
			)

		# round
		metric = utils.round_metric(metric)


		return metric

	def distance_to_reference_point_at_last_timepoint(
		self,
		timepoint_id,
		reference_point
	):

		'''
		distance to reference at last timepoint

		'''

		# get local node centroid
		local_node = self.local_structure(timepoint_id)
		local_node_centroid_x, local_node_centroid_y = local_node.centroid()
		
		# extract reference point
		reference_point_x, reference_point_y = reference_point

		# compute distance
		dist = utils.euclidean_distance(
			x1=local_node_centroid_x, 
			y1=local_node_centroid_y, 
			x2=reference_point_x, 
			y2=reference_point_y, 
			xy_res=self.seg.configs['data_specs']['xy_res']
		)


		return dist


