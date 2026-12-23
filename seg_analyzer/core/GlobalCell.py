import random
import numpy as np
import math

from . import utils
from .GlobalStructure import GlobalStructure

class GlobalCell(GlobalStructure):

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
			structure_type='cell',
			seg=seg

		)

	def divides(self):

		'''
		true if cell divides

		'''

		# get first timepoint id
		last_timepoint_id = self.last_timepoint_id()

		# if in last timepoint then didnt divide
		if last_timepoint_id == self.seg.num_timepoints():
			return False

		# get local cell id
		last_timepoint_local_structure_id = self.local_id(last_timepoint_id)

		# return true if local structure id in divide forced tracks for its timepoint
		divides = last_timepoint_local_structure_id in self.seg.forced_tracks['divide'][last_timepoint_id]

		return divides



	def is_from_division(self):

		'''
		true if cell resulted from a division

		'''

		# get first timepoint id
		first_timepoint_id = self.first_timepoint_id()

		# if in first timepoint then didnt arise from division
		if first_timepoint_id == 1:
			return False

		# get local cell id
		first_timepoint_local_structure_id = self.local_id(first_timepoint_id)

		# iterate through divide forced tracks for the previous timepoint
		for prev_local_cell_id, next_local_cell_ids in self.seg.forced_tracks['divide'][first_timepoint_id-1].items():
			if first_timepoint_local_structure_id in next_local_cell_ids:
				return True

		return False


	def local_cell(self, timepoint_id):

		'''
		return local cell

		'''

		return self.local_structure(timepoint_id)

	def global_edge_ids(self):

		'''
		gets the global edge ids

		'''

		# list to store global edge ids
		global_edge_ids = set()


		# iterate through timepoint ids
		for t_id in self.timepoint_ids():

			# get local cell 
			local_cell = self.local_structure(t_id)

			# add global edge ids
			global_edge_ids.update([local_edge.global_id for local_edge in local_cell.edges if local_edge.global_id is not None])

		return sorted(global_edge_ids)


	def time_of_division(self, timepoint_id_first, timepoint_id_last, time_units):

		'''
		time of division
		
		'''

		# ignore if not dividing cell
		if not self.divides():
			return np.nan

		# get last timepoint id
		division_timepoint_id = self.last_timepoint_id()

		# if not within specified timepoint ids
		if not (timepoint_id_first <= division_timepoint_id <= timepoint_id_last):
			return np.nan

		# if time units are timepoints then just return the timepoint id,
		# the same as time of appearance and time of disappearance do
		if time_units == 'timepoints':
			return division_timepoint_id

		# convert time units
		division_time = utils.compute_total_time(
			timepoint_id_a=1, 
			timepoint_id_b=division_timepoint_id, 
			t_res=self.seg.configs['data_specs']['t_res'],
			time_units=time_units
		)

		return division_time

	def time_of_division_emergence(self, timepoint_id_first, timepoint_id_last, time_units):

		'''
		time of division emergence
		
		'''

		# ignore if not dividing cell
		if not self.is_from_division():
			return np.nan

		# get first timepoint id
		division_timepoint_id = self.first_timepoint_id()

		# if not within specified timepoint ids
		if not (timepoint_id_first <= division_timepoint_id <= timepoint_id_last):
			return np.nan

		# if time units are timepoints then just return the timepoint id,
		# the same as time of appearance and time of disappearance do
		if time_units == 'timepoints':
			return division_timepoint_id

		# convert time units
		division_time = utils.compute_total_time(
			timepoint_id_a=1, 
			timepoint_id_b=division_timepoint_id, 
			t_res=self.seg.configs['data_specs']['t_res'],
			time_units=time_units
		)

		return division_time

			


	def compute_metric(
		self,
		metric_name,
		metric_configs,
		ref_angle,
		ref_angle_projection,
		ref_point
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

		# compute first and last valid timepoint ids
		# of the cell within the provided timepoint id range
		first_timepoint_id, last_timepoint_id = max(self.first_timepoint_id(), timepoint_id_range_a), min(self.last_timepoint_id(), timepoint_id_range_b)
		if first_timepoint_id > last_timepoint_id:
			return np.nan

		# timepoint at which distance metrics are computed
		distance_timepoint = metric_configs.get('distance timepoint', 'tfinal')
		if distance_timepoint == 't0':
			distance_timepoint_id = timepoint_id_range_a
		elif distance_timepoint == 'cell first':
			distance_timepoint_id = first_timepoint_id
		elif distance_timepoint == 'cell last':
			distance_timepoint_id = last_timepoint_id
		else:
			distance_timepoint_id = timepoint_id_range_b

		# compute metric
		if metric_name == 'distance to reference point':

			# only cells present at the final timepoint of the range
			if distance_timepoint_id not in self.timepoint_ids():
				return np.nan

			metric = self.distance_to_reference_point_at_last_timepoint(
				timepoint_id=distance_timepoint_id,
				reference_point=ref_point,
				length_units=metric_configs['length units'],
			)
		elif metric_name == 'distance to line through reference point':

			# only cells present at the final timepoint of the range
			if distance_timepoint_id not in self.timepoint_ids():
				return np.nan

			# line through the reference point, parallel to the reference axis
			metric = self.distance_to_line_at_last_timepoint(
				timepoint_id=distance_timepoint_id,
				line_point=ref_point,
				line_angle=ref_angle,
				length_units=metric_configs['length units'],
			)
		elif metric_name == 'distance to reference axis':

			# only cells present at the final timepoint of the range
			if distance_timepoint_id not in self.timepoint_ids():
				return np.nan

			# no drawn axis chosen
			axis_name = metric_configs['reference axis - line']
			if axis_name == '':
				return np.nan

			# line defined by the drawn axis
			metric = self.distance_to_line_at_last_timepoint(
				timepoint_id=distance_timepoint_id,
				line_point=self.seg.reference_axis_point(axis_name),
				line_angle=self.seg.reference_axis_angle(axis_name),
				length_units=metric_configs['length units'],
			)
		elif metric_name == 'never contacts image border':
			metric = self.stays_in_field_of_view(
				timepoint_id_first=first_timepoint_id,
				timepoint_id_last=last_timepoint_id
			)
		elif metric_name == 'always complete node-edge cell':
			metric = self.stays_complete_node_edge_cell(
				timepoint_id_first=first_timepoint_id,
				timepoint_id_last=last_timepoint_id
			)
		elif metric_name == 'never contacts image border or background':
			metric = self.stays_interior_cell(
				timepoint_id_first=first_timepoint_id,
				timepoint_id_last=last_timepoint_id
			)
		elif metric_name == 'time of division':
			metric = self.time_of_division(
				timepoint_id_first=first_timepoint_id,
				timepoint_id_last=last_timepoint_id,
				time_units=metric_configs['time units']
			)
		elif metric_name == 'time of appearance from division':
			metric = self.time_of_division_emergence(
				timepoint_id_first=first_timepoint_id,
				timepoint_id_last=last_timepoint_id,
				time_units=metric_configs['time units']
			)
		elif metric_name == 'lifetime':
			metric = self.lifetime(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				time_units=metric_configs['time units']
			)
		elif metric_name == 'time of appearance':
			metric = self.time_of_appearance(
				time_units=metric_configs['time units'],
				ignore_divisions=metric_configs['ignore divisions'],
				ignore_structures_in_first_timepoint=metric_configs['ignore structures in first timepoint'],
				interior_cell_criteria=metric_configs['interior cell criteria'],
			)
		elif metric_name == 'time of disappearance':
			metric = self.time_of_disappearance(
				time_units=metric_configs['time units'],
				ignore_divisions=metric_configs['ignore divisions'],
				ignore_structures_in_last_timepoint=metric_configs['ignore structures in last timepoint'],
				interior_cell_criteria=metric_configs['interior cell criteria'],
			)
		elif metric_name == 'track speed':
			metric = self.track_average_speed(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				length_units=metric_configs['length units'],
				time_units=metric_configs['time units'],
			)
		elif metric_name == 'track velocity':
			metric = self.track_average_velocity_magnitude(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				length_units=metric_configs['length units'],
				time_units=metric_configs['time units'],
				ref_angle=ref_angle_projection
			)
		elif metric_name == 'track extension velocity':

			# line position: a drawn axis uses its own position unless the reference point is requested.
			# horizontal, vertical and perpendicular axes always pass through the reference point
			axis_name = metric_configs['reference axis']
			drawn_axis = axis_name not in ['horizontal', 'vertical'] and not axis_name.endswith(' (⊥)')
			if drawn_axis and not metric_configs['use reference point']:
				try:
					line_point = self.seg.reference_axis_point(axis_name)
				except (KeyError, IndexError):
					return np.nan
			else:
				line_point = ref_point

			metric = self.track_extension_velocity(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				line_point=line_point,
				line_angle=ref_angle,
				length_units=metric_configs['length units'],
				time_units=metric_configs['time units']
			)
		elif metric_name == 'track angle':
			metric = self.track_displacement_angle(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				angle_range=metric_configs['angle range'],
				angle_units=metric_configs['angle units'],
				ref_angle=ref_angle
			)
		elif metric_name == 'track displacement':
			metric = self.track_displacement_magnitude(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				length_units=metric_configs['length units'],
				ref_angle=ref_angle_projection
			)
		elif metric_name == 'track distance':
			metric = self.track_distance(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				length_units=metric_configs['length units'],
			)
		elif metric_name == 'track straightness':
			metric = self.track_straightness(
				timepoint_id_a=first_timepoint_id,
				timepoint_id_b=last_timepoint_id,
				length_units='pixels',
			)


		# round
		metric = utils.round_metric(metric)


		return metric


	def distance_to_reference_point_at_last_timepoint(
		self,
		timepoint_id,
		reference_point,
		length_units='microns'
	):

		'''
		distance to reference at last timepoint

		'''

		# get resolution if computing in microns
		xy_res = 1
		if length_units == 'microns':
			xy_res = self.seg.configs['data_specs']['xy_res']

		# get local cell centroid
		local_cell = self.local_structure(timepoint_id)
		local_cell_centroid_x, local_cell_centroid_y = local_cell.centroid()
		
		# extract reference point
		reference_point_x, reference_point_y = reference_point

		# compute distance
		dist = utils.euclidean_distance(
			x1=local_cell_centroid_x, 
			y1=local_cell_centroid_y, 
			x2=reference_point_x, 
			y2=reference_point_y, 
			xy_res=xy_res
		)


		return dist


	def distance_to_line_at_last_timepoint(
		self,
		timepoint_id,
		line_point,
		line_angle,
		length_units='microns'
	):

		'''
		distance from the cell centroid to the infinite line through line_point
		with direction line_angle (degrees) at last timepoint

			- distance is always non-negative (absolute value)

		'''

		# get resolution if computing in microns
		xy_res = 1
		if length_units == 'microns':
			xy_res = self.seg.configs['data_specs']['xy_res']

		# get local cell centroid
		x, y = self.local_structure(timepoint_id).centroid()

		# vector from line point to cell centroid
		# need to flip the dy component
		line_point_x, line_point_y = line_point
		dx, dy = xy_res*(x - line_point_x), -xy_res*(y - line_point_y)

		# unit vector along the line
		line_angle_radians = math.radians(line_angle)
		line_x, line_y = math.cos(line_angle_radians), math.sin(line_angle_radians)

		# perpendicular distance is the absolute value of the cross product of the line direction and the vector
		return abs(line_x*dy - line_y*dx)


	def stays_in_field_of_view(self, timepoint_id_first, timepoint_id_last):

		'''
		1 if the cell never touches the image border in any timepoint it
		exists in between timepoint_id_first and timepoint_id_last, 0 otherwise

			- only the image border is checked, not adjacency to background

		'''

		for timepoint_id in self.timepoint_ids():

			if timepoint_id < timepoint_id_first or timepoint_id > timepoint_id_last:
				continue

			timepoint = self.seg.get_timepoint(timepoint_id)

			if self.local_id(timepoint_id) in timepoint.compute_image_border_cell_ids():
				return 0

		return 1


	def stays_complete_node_edge_cell(self, timepoint_id_first, timepoint_id_last):

		'''
		1 if the cell is a complete node-edge cell in every timepoint it
		exists in between timepoint_id_first and timepoint_id_last, 0 if it
		is an incomplete node-edge cell in at least one such timepoint

		'''

		for timepoint_id in self.timepoint_ids():

			if timepoint_id < timepoint_id_first or timepoint_id > timepoint_id_last:
				continue

			local_cell = self.local_structure(timepoint_id)

			if not local_cell.is_complete_node_edge_cell():
				return 0

		return 1


	def stays_interior_cell(self, timepoint_id_first, timepoint_id_last):

		'''
		1 if the cell is an interior cell (using the instance segmentation)
		in every timepoint it exists in between timepoint_id_first and
		timepoint_id_last, 0 if it is an exterior cell in at least one such
		timepoint

		'''

		for timepoint_id in self.timepoint_ids():

			if timepoint_id < timepoint_id_first or timepoint_id > timepoint_id_last:
				continue

			local_cell = self.local_structure(timepoint_id)

			if local_cell.is_exterior_cell():
				return 0

		return 1


	def track_distance(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns'
	):

		'''

		distance of track
	
		'''



		# get resolution if computing in microns	
		xy_res = 1
		if length_units == 'microns':
			xy_res = self.seg.configs['data_specs']['xy_res']

		# compute centroids
		centroids = []
		for t_id in range(timepoint_id_a, timepoint_id_b + 1):

			# get local structure
			local_cell = self.local_structure(t_id)

			# append centroid
			centroids.append(local_cell.centroid())


		# iterate through the timepoints and compute
		# distances between centroids
		distance = 0
		for i in range(len(centroids)-1):

			# get centroids
			centroid_a, centroid_b = centroids[i], centroids[i+1]

			# compute distance
			curr_dist = utils.euclidean_distance(
				centroid_a[0], 
				centroid_a[1], 
				centroid_b[0],
				centroid_b[1],
				xy_res
			)
			
			# add distance to total
			distance += curr_dist

		return distance


	def track_straightness(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns'
	):

		'''

		track straightness (displacement divided by distance)
	
		'''

		
		# compute track displacement
		displacement = self.track_displacement_magnitude(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			length_units=length_units,
		)


		# compute track distance
		distance = self.track_distance(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			length_units=length_units
		)


		# if didnt move return nan
		if distance == 0:
			return np.nan


		# compute track straightness
		track_straightness = displacement / distance


		return track_straightness


	def track_average_speed(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns',
		time_units='seconds',
	):

		'''

		distance of track
	
		'''

		# return nan if just one timepoint
		if timepoint_id_a == timepoint_id_b:
			return np.nan

		# compute track distance
		track_distance = self.track_distance(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			length_units=length_units
		)


		# get total time
		total_time = utils.compute_total_time(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			t_res=self.seg.configs['data_specs']['t_res'],
			time_units=time_units
		)


		# compute average speed
		average_speed = track_distance / total_time

		return average_speed


	def track_average_velocity_magnitude(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns', 
		time_units='seconds',
		ref_angle=None
	):

		'''
		magnitude of average velocity

		'''	

		# return nan if just one timepoint
		if timepoint_id_a == timepoint_id_b:
			return np.nan

		# compute magnitude of displacement
		displacement = self.track_displacement_magnitude(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			length_units=length_units,
			ref_angle=ref_angle
		)


		# get total time
		total_time = utils.compute_total_time(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			t_res=self.seg.configs['data_specs']['t_res'],
			time_units=time_units
		)


		# divide the displacement by time
		average_velocity_magnitude = displacement / total_time
		
		return average_velocity_magnitude


	def track_extension_velocity(
		self,
		timepoint_id_a,
		timepoint_id_b,
		line_point,
		line_angle,
		length_units='microns',
		time_units='seconds'
	):

		'''
		rate of change of the perpendicular distance between the cell centroid
		and the infinite line through line_point with direction line_angle (degrees)

			- positive if the cell moved away from the line
			- negative if the cell moved toward the line
			- distance is unsigned, so cells that cross the line may give misleading values

		'''

		# return nan if just one timepoint or no line
		if timepoint_id_a == timepoint_id_b or line_point is None or line_angle is None:
			return np.nan

		# distance to line at each timepoint
		dist_a = self.distance_to_line_at_last_timepoint(
			timepoint_id=timepoint_id_a,
			line_point=line_point,
			line_angle=line_angle,
			length_units=length_units
		)
		dist_b = self.distance_to_line_at_last_timepoint(
			timepoint_id=timepoint_id_b,
			line_point=line_point,
			line_angle=line_angle,
			length_units=length_units
		)

		# get total time
		total_time = utils.compute_total_time(
			timepoint_id_a=timepoint_id_a,
			timepoint_id_b=timepoint_id_b,
			t_res=self.seg.configs['data_specs']['t_res'],
			time_units=time_units
		)

		return (dist_b - dist_a) / total_time


	def track_displacement_vector(
		self,
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns', 
	):

		'''
		computes track displacement vector

		'''

		# get resolution if computing in microns	
		xy_res = 1
		if length_units == 'microns':
			xy_res = self.seg.configs['data_specs']['xy_res']

		# get local cells
		local_cell_a, local_cell_b = self.local_structure(timepoint_id_a), self.local_structure(timepoint_id_b)

		# compute the centroids
		x1, y1 = local_cell_a.centroid()
		x2, y2 = local_cell_b.centroid()


		# compute vector components of displacement
		# need to flip the dy component
		dx, dy = xy_res*(x2 - x1), -xy_res*(y2 - y1)

		return [dx, dy]

	def track_displacement_magnitude(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		length_units='microns', 
		ref_angle=None
	):

		'''
		magnitude of displacement of cell between timepoints

		'''

		# compute displacement vector
		dx, dy = self.track_displacement_vector(
			timepoint_id_a=timepoint_id_a, 
			timepoint_id_b=timepoint_id_b, 
			length_units=length_units, 
		)

		# if no reference angle provided then compute distance between points
		# otherwise project the vector onto the unit vector defined by the angle
		if ref_angle is None:
			displacement = np.sqrt(dx**2 + dy**2)
		else:
			ref_angle_radians = math.radians(ref_angle)
			ref_x, ref_y = math.cos(ref_angle_radians), math.sin(ref_angle_radians)
			displacement = abs(dx*ref_x + dy*ref_y)
		
		return displacement


	def track_displacement_angle(
		self, 
		timepoint_id_a, 
		timepoint_id_b, 
		angle_range='0 to 180',
		angle_units='degrees',
		ref_angle=None
	):

		'''
		angle of track displacement vector

		'''

		# no angle if only in one timepoint
		if timepoint_id_a == timepoint_id_b:
			return np.nan

		# get local cells
		local_cell_a, local_cell_b = self.local_structure(timepoint_id_a), self.local_structure(timepoint_id_b)

		# no angle if cell didnt move
		if local_cell_a.centroid() == local_cell_b.centroid():
			return np.nan

		# compute the centroids
		x1, y1 = local_cell_a.centroid(ref_angle=ref_angle)
		x2, y2 = local_cell_b.centroid(ref_angle=ref_angle)

		# compute angle
		angle = utils.angle(x1, -y1, x2, -y2, angle_range, angle_units)
		
		return angle


	def compute_color(
		self, 
		color_diff_threshold=200, 
		brightness_threshold=100
	):

		'''
		computes global color of cell

		'''

		# set random seed
		random.seed(self.id)

		# get first timepoint cell is in
		first_timepoint_id = self.first_timepoint_id()
		timepoint = self.seg.get_timepoint(first_timepoint_id)

		# get adjacent cells in that timepoint
		local_cell_id = self.local_id_dict[first_timepoint_id]
		adjacent_cell_ids = timepoint.get_cell(local_cell_id).compute_adjacent_cell_ids()

		# get global ids of adjacent cells
		adjacent_global_ids = [self.seg.local_cell_id_to_global_cell_id(first_timepoint_id, x) for x in adjacent_cell_ids]

		# get colors
		adjacent_colors = [self.seg.cells[global_cell_id].color for global_cell_id in adjacent_global_ids if self.seg.cells[global_cell_id].color is not None]

		# generate random color
		color = np.array([random.random()*256, random.random()*256, random.random()*256])
		
		if len(adjacent_colors):
			is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
			is_bright = (.299*color[0] + .587*color[1] + .114*color[2]) > brightness_threshold
			iters=0
			while not is_color_diff or not is_bright:
				color = np.array([random.random()*256, random.random()*256, random.random()*256])
				is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
				is_bright = (.299*color[0] + .587*color[1] + .114*color[2]) > brightness_threshold
				iters += 1
				
				# dont want to get stuck
				if iters > 100: break
		
		# store color
		self.color = color
