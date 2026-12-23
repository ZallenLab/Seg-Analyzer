import math
import numpy as np
import statistics
import tifffile as tif
import cv2
import matplotlib.pyplot as plt
import time


from collections import defaultdict
from bresenham import bresenham
from scipy import ndimage
from scipy.spatial import ConvexHull
from scipy.spatial import distance_matrix
from PIL import Image, ImageDraw



from . import utils

class Cell:

	def __init__(
		self,
		coords,
		timepoint,
		configs,
		local_id=None,
	):

		# store arguments
		self.coords = coords
		self.timepoint = timepoint
		self.configs = configs

		# nodes and edges are initially set to empty
		# but can later be computed
		self.nodes = []
		self.edges = []

		# local id
		self.id = local_id

		# global id for tracking
		self.global_id = None


	





	def adjacency_mask(self, cell_other, num_dilations=0):
	
		'''
		computed adjacency mask between two cells
	
		'''

		# get masks for each
		mask_a = self.to_image(binary=True)
		mask_b = cell_other.to_image(binary=True)

		# dilate A slightly
		kernel = np.ones((3, 3), np.uint8)
		dilated_a = cv2.dilate(mask_a.astype(np.uint8), kernel, iterations=1)

		# adjacency = where dilated A touches B
		adj = (dilated_a > 0) & mask_b

		return adj.astype(bool)


	def is_homotypic(self, collection_type, collection_name):

		'''
		true if edge is homotypic to collection
		'''

		# get collection
		collection_ids = self.timepoint.time_series.collections[collection_type][collection_name]['ids'][self.timepoint.id - 1]

		# get incident structure ids
		if collection_type == 'edge':
			incident_structure_ids = set(self.edge_ids())
		elif collection_type == 'node':
			incident_structure_ids = set(self.node_ids())

		return incident_structure_ids.issubset(collection_ids)



	def common_nodes(self, cell_other):

		'''
		return list of common nodes between cells

		'''
		return list(set(self.nodes).intersection(set(cell_other.nodes)))


	def shares_node(self, cell_other):

		'''
		true if cells share a node

		'''

		return len(self.common_nodes(cell_other)) > 0


	def common_edges(self, cell_other):

		'''
		returns list of common edges

		'''

		return len(set(self.edges).intersection(set(cell_other.edges)))


	def shares_edge(self, cell_other):

		'''
		true if cells share an edge

		'''

		return self.common_edges(cell_other) > 0


	def edge_ids(self):

		'''
		returns edge ids

		'''

		return [edge.id for edge in self.edges]


	def node_ids(self):

		'''
		returns node ids

		'''

		return [node.id for node in self.nodes]


	def pixel_in_cell(self, x, y):

		'''
		true if pixel is in cell coords

		'''

		return np.all(self.coords == [x,y], axis=1).any()
	

	def any_pixel_in_mask(self, mask):

		'''
		true if any pixel is in mask

		'''

		return np.any(mask[self.coords[:,1], self.coords[:, 0]])

	def is_complete_node_edge_structure(self):

		'''
		true if complete node-edge structure

		'''

		return self.is_complete_node_edge_cell()

	
	def is_complete_node_edge_cell(self):

		'''
		true if complete node-edge cell (same amount of nodes and edges, at least 3)

		'''

		return len(self.edges) == len(self.nodes) and len(self.edges) >= 3


	def closest_non_border_coord_to_point(self, x, y):

		'''
		finds non border coord closest to point

		'''

		# iterate through all coords
		min_dist = float('Inf')
		min_coord = None
		for coord in self.coords:

			if coord.tolist() in self.border_coords.tolist():
				continue

			dist = (x - coord[0])**2 + (y - coord[1])**2

			if dist < min_dist:
				min_dist = dist
				min_coord = coord

		return min_coord


	def nodes_in_order(self):

		'''
		returns nodes center in sorted polygon order using depth first search

		'''
		
		# start with node
		visited_nodes = []

		if len(self.nodes) == 0:
			return visited_nodes
		
		stack = [self.nodes[0]]

		while len(stack) > 0:

			node = stack.pop(0)
			visited_nodes.append(node)

			# get list of adjacent nodes
			for edge in node.edges:

				if edge in self.edges:
					if edge.node_a not in visited_nodes and edge.node_a not in stack:
						stack.insert(0, edge.node_a)
					if edge.node_b not in visited_nodes and edge.node_b not in stack:
						stack.insert(0, edge.node_b)

		return visited_nodes


	def node_loops(self):

		'''
		returns list of closed loops, where each loop is a list of nodes
		in order around the cell by following the edges

			- returns None if edges dont form closed loops
			  (not every node has exactly 2 of the cells edges)

		'''

		# get edges attached to each node
		node_edges = {node: [] for node in self.nodes}
		for edge in self.edges:
			for node in [edge.node_a, edge.node_b]:
				if node not in node_edges:
					return None
				node_edges[node].append(edge)

		# every node must have exactly 2 edges
		if any(len(edges) != 2 for edges in node_edges.values()):
			return None

		# follow edges around each loop until returning to start
		loops = []
		visited_nodes = set()
		for start_node in self.nodes:

			if start_node in visited_nodes:
				continue

			loop = []
			node, edge = start_node, node_edges[start_node][0]
			while node not in visited_nodes:

				visited_nodes.add(node)
				loop.append(node)

				# move across edge to next node
				node = edge.node_b if edge.node_a == node else edge.node_a

				# leave next node from its other edge
				edges = node_edges[node]
				edge = edges[1] if edges[0] == edge else edges[0]

			loops.append(loop)

		return loops


	def polygon_pixel_mask(self):

		'''
		pixel mask underneath polygon

		'''

		# get list of nodes in CCW/CW order
		nodes_in_order = self.nodes_in_order()

		# return empty array if no nodes
		if len(nodes_in_order) == 0:
			return np.zeros((self.timepoint.timepoint_width, self.timepoint.timepoint_height)).astype(bool)

		# create numpy array of vertices
		vertices = [(np.round(node.x), np.round(node.y)) for node in nodes_in_order]

		# get pixels under cell a polygon
		img = Image.new('L', (self.timepoint.timepoint_width, self.timepoint.timepoint_height), 0)
		ImageDraw.Draw(img).polygon(vertices, outline=1, fill=1)

		# mask of cell pixels
		return np.array(img)


	def compute_adjacent_cell_ids(self):

		'''
		computes cells adjacent cell ids

		'''

		# get instance segmentation
		timepoint_instance_segmentation = self.timepoint.labeled_image
		image_height, image_width = timepoint_instance_segmentation.shape

		# extract x and y coords
		x_coords, y_coords = self.coords[:, 0], self.coords[:, 1]

		# bounding box + padding of 1 pixel, clamp to image size
		x0, x1 = max(x_coords.min() - 1, 0), min(x_coords.max() + 1, image_width - 1)
		y0, y1 = max(y_coords.min() - 1, 0), min(y_coords.max() + 1, image_height - 1)

		# crop instance map to bounding box
		cropped_map = timepoint_instance_segmentation[y0:y1+1, x0:x1+1]

		# create binary mask of the cell inside the cropped region
		# shift coords so they are relative to cropped_map
		rel_x_coords, rel_y_coords = x_coords - x0, y_coords - y0
		cropped_mask = np.zeros_like(cropped_map, dtype=bool)
		cropped_mask[rel_y_coords, rel_x_coords] = True

		# dilate the mask
		struct = np.ones((3, 3), dtype=bool)
		dilated_mask = ndimage.binary_dilation(cropped_mask, structure=struct)

		# find unique adjacent IDs excluding background and cell id
		adjacent_cell_ids = np.unique(cropped_map[dilated_mask])
		adjacent_cell_ids = adjacent_cell_ids[(adjacent_cell_ids != 0) & (adjacent_cell_ids != self.id)]
		adjacent_cell_ids = [int(x) for x in adjacent_cell_ids.flatten()]

		return adjacent_cell_ids
	

	def compute_neighbor_cell_ids(
		self, 
		source='instance',
		neighbors_min_adjacent_pixels=1
	):

		'''
		computes cells neighbor cell ids
			- this is similar to adjacent cell ids, however
			  enforcing a minimum number of connected pixels
			  between cells

		'''

		if source == 'instance':
			
			# get instance segmentation
			label_img = self.timepoint.labeled_image
			image_height, image_width = label_img.shape

			# extract x and y coords
			x_coords, y_coords = self.coords[:, 0], self.coords[:, 1]

			# bounding box with 1-pixel padding, clamped to image size
			x0, x1 = max(x_coords.min() - 1, 0), min(x_coords.max() + 1, image_width - 1)
			y0, y1 = max(y_coords.min() - 1, 0), min(y_coords.max() + 1, image_height - 1)

			# crop instance map to bounding box
			cropped_map = label_img[y0:y1+1, x0:x1+1]

			# create binary mask of the current cell inside the cropped region
			rel_x_coords, rel_y_coords = x_coords - x0, y_coords - y0
			cell_mask = np.zeros_like(cropped_map, dtype=bool)
			cell_mask[rel_y_coords, rel_x_coords] = True

			# dilate the mask to find adjacent areas
			struct = np.ones((3, 3), dtype=bool)
			dilated_mask = ndimage.binary_dilation(cell_mask, structure=struct)

			# boundary region = dilated - original
			boundary_mask = dilated_mask & ~cell_mask

			# labels in the boundary region
			boundary_labels = cropped_map[boundary_mask]

			# Count pixels for each adjacent label
			label_counts = defaultdict(int)
			for lbl in boundary_labels:
				if lbl != 0 and lbl != self.id:
					label_counts[int(lbl)] += 1

			# keep only labels with enough shared pixels
			neighbor_cell_ids = [label for label, count in label_counts.items() if count >= neighbors_min_adjacent_pixels]

		elif source == 'node-edge':

			neighbor_cell_ids = set()

			# iterate through cells edges
			for edge in self.edges:

				# ensure edge has two cells
				if len(edge.cells) != 2:
					continue
				
				cell_a, cell_b = edge.cells
				if cell_a.id != self.id:
					neighbor_cell_ids.add(cell_a.id)
				if cell_b.id != self.id:
					neighbor_cell_ids.add(cell_b.id)
		
		# sort and convert to list
		neighbor_cell_ids = sorted(neighbor_cell_ids)

		return neighbor_cell_ids


	def compute_color(
		self, 
		color_diff_threshold=200, 
		brightness_threshold=100,
		iteration_limit=50
	):

		'''
		computes cell local color

		'''

		# set random seed to id
		np.random.seed(self.id)

		# get adjacent cell ids
		adjacent_cell_ids = self.compute_adjacent_cell_ids()

		# get colors for all adjacent cells
		adjacent_cell_colors = []
		for adjacent_cell_id in adjacent_cell_ids:

			# get adjacent cell object
			adjacent_cell = self.timepoint.get_cell(adjacent_cell_id)
			
			# make sure adjacent cell has color
			if not hasattr(adjacent_cell, 'color'):
				continue

			# append color
			adjacent_cell_colors.append(adjacent_cell.color)


		# generate random color
		color = np.random.randint(low=0, high=256, size=3)

		# if no adjacent cells then just set color
		if len(adjacent_cell_colors) == 0:
			self.color = color
			return 

		# compute how different color is to adjacent colors
		is_color_diff = np.all(np.abs(adjacent_cell_colors - color).sum(axis=1)>color_diff_threshold) 
		is_bright = (.299*color[0] + .587*color[1] + .114*color[2]) > brightness_threshold
		iters=0

		# iterate until colors are different and bright
		while not is_color_diff or not is_bright:

			# compute color
			color = np.random.randint(low=0, high=256, size=3)
			is_color_diff = np.all(np.abs(adjacent_cell_colors - color).sum(axis=1)>color_diff_threshold) 
			is_bright = (.299*color[0] + .587*color[1] + .114*color[2]) > brightness_threshold
			iters += 1
			
			# dont want to get stuck
			if iters > iteration_limit:
				break
		
		# set cells color attribute
		self.color = color

	
	def add_edge(self, edge):

		'''
		add edge

		'''

		self.edges.append(edge)


	def add_edges(self, edges):

		'''
		add edges

		'''

		self.edges += edges


	def node_edge_exists(self):
		
		return len(self.nodes) > 0


	def remove_edge(self, edge_to_remove):

		'''
		remove edge

		'''

		self.edges = [edge for edge in self.edges if edge != edge_to_remove]


	def add_node(self, node):

		'''
		add node

		'''

		self.nodes.append(node)


	def add_nodes(self, nodes):

		'''
		add nodes

		'''

		self.nodes += nodes


	def remove_node(self, node_to_remove):

		'''
		removes node

		'''

		self.nodes = [node for node in self.nodes if node != node_to_remove]


	def area(self, length_units, segmentation_type):

		"""
		computes area of cell

		Parameters
		----------
		method: str {'instance', 'node-edge'}
		units : str {'pixels', 'microns'}

		Returns
		-------
		area of cell: int/float
			 

		"""



		# different computation for instance seg and node-edge
		if segmentation_type == 'instance':
	
			# pixel area is just number of pixels
			pixel_area = len(self.coords)

			if length_units == 'pixels':
				return pixel_area

			return pixel_area * self.configs['data_specs']['xy_res'] ** 2
		
		elif segmentation_type == 'node-edge':

			# cant compute area if incomplete cell
			if not self.is_complete_node_edge_cell():
				return np.nan

			# get closed loops of nodes by following the edges
			node_loops = self.node_loops()

			if node_loops is not None:

				# most cells have one loop, but edges can also form separate loops
				# if cell is pinched (add areas) or has a hole (subtract area)
				area = utils.loops_area([[[node.x, node.y] for node in loop] for loop in node_loops])

			else:

				# edges dont form closed loops so order nodes by angle around centroid
				clockwise_positions = utils.clockwise(
					self.centroid(), 
					[[node.x, node.y] for node in self.nodes]
				)

				# compute area using shoelace method
				area = utils.shoelace_area(clockwise_positions)

			# convert to microns
			if length_units == 'microns':
				area *= self.configs['data_specs']['xy_res'] ** 2

			return area

	def centroid_x(self, length_units, ref_angle=None):

		'''
		computes x coordinate of centroid

		'''

		centroid_x = self.centroid(ref_angle=ref_angle)[0]

		if length_units == 'microns':
			centroid_x *= self.configs['data_specs']['xy_res']
		elif length_units == 'pixels':
			centroid_x = np.floor(centroid_x).astype(int)

		return centroid_x

	def centroid_y(self, length_units, ref_angle):

		'''
		computes y coordinate of centroid

		'''

		centroid_y = self.centroid(ref_angle=ref_angle)[1]

		if length_units == 'microns':
			centroid_y *= self.configs['data_specs']['xy_res']
		elif length_units == 'pixels':
			centroid_y = np.floor(centroid_y).astype(int)

		return centroid_y


	def centroid(
		self, 
		pixel_coords=False, 
		ref_angle=None
	):

		"""
		computes centroid of cell in pixels coordinates

		"""


		# compute mean of coordinates
		centroid = self.coords.mean(axis=0)

		# convert to pixel coordinates
		if pixel_coords:
			centroid = np.floor(centroid).astype(int)
		
		# convert to list
		centroid_list = centroid.tolist()

		# rotate by the reference angle
		if ref_angle is not None:

			# convert angle to radians
			theta = np.deg2rad(ref_angle)

			# rotate the centroid
			rot_x = centroid_list[0] * np.cos(theta) - centroid_list[1] * np.sin(theta)
			rot_y = centroid_list[0] * np.sin(theta) + centroid_list[1] * np.cos(theta)

			centroid_list = [rot_x, rot_y]

		return centroid_list
	

	def dist_to_center(self, img_width, img_height, segmentation_type='instance'):

		'''
		distance from centroid to center of (raw) image
		'''

		# get cell and image centers
		centroid_x, centroid_y = self.centroid()
		center_x, center_y = img_width/2, img_height/2

		return utils.euclidean_distance(
			centroid_x, 
			centroid_y, 
			center_x, 
			center_y, 
			xy_res=self.configs['data_specs']['xy_res']
		)


	def num_edges(self):

		"""
		computes number of edges of cell

		"""

		return len(self.edges)




	def perimeter(self,  length_units, segmentation_type):

		'''
		cell perimeter

		'''

		if segmentation_type == 'instance':


			# create mask
			border_coords_x_shifted = self.border_coords[:,0] - self.border_coords[:,0].min()
			border_coords_y_shifted = self.border_coords[:,1] - self.border_coords[:,1].min()
			cell_mask = np.zeros(shape=(border_coords_y_shifted.max()+1, border_coords_x_shifted.max()+1)).astype(bool)
			cell_mask[border_coords_y_shifted, border_coords_x_shifted] = True
		
			# compute perimeter
			contours, _ = cv2.findContours(cell_mask.astype(np.uint8), cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
			perimeter = cv2.arcLength(contours[0], True)

			# account for resolution
			if length_units == 'microns':
				perimeter *= self.configs['data_specs']['xy_res']

		elif segmentation_type == 'node-edge':

			# cant compute perimeter if not complete node-edge cell
			if not self.is_complete_node_edge_cell():
				return np.nan

			# add up all edges
			perimeter = sum([edge.length(length_units) for edge in self.edges])
		
		return perimeter


	def shape_index(self, length_units, segmentation_type):

		'''
		shape index is perimeter divided by square root of area

		'''

		perimeter = self.perimeter(
			length_units=length_units,
			segmentation_type=segmentation_type,
		)

		area = self.area(
			length_units=length_units,
			segmentation_type=segmentation_type,
		)

		if area == 0: 
			area = 1e-6

		return perimeter / np.sqrt(area)


	def span(self, length_units, segmentation_type, ref_angle=None):

		'''
		parallel span

		'''

		parallel_span = self.axis_span(
			length_units=length_units,
			segmentation_type=segmentation_type,
			ref_angle=ref_angle
			
		)['x']

		return parallel_span


	def axis_span(self, length_units, segmentation_type, ref_angle=None):

		"""
		computes span of cell in axis dimensions

		"""

		# get ref angle in radians
		if ref_angle is not None:
			ref_angle_radians = math.radians(ref_angle)

		if segmentation_type == 'instance':

			x_coords, y_coords = self.coords[:,0], self.coords[:,1]

			# rotate by ref angle
			if ref_angle is not None:
				x_coords_rotated = x_coords * math.cos(ref_angle_radians) - y_coords * math.sin(ref_angle_radians)
				y_coords_rotated = x_coords * math.sin(ref_angle_radians) + y_coords * math.cos(ref_angle_radians)
				x_coords = x_coords_rotated
				y_coords = y_coords_rotated

			x_span = np.max(x_coords) - np.min(x_coords) + 1
			y_span = np.max(y_coords) - np.min(y_coords) + 1

		elif segmentation_type == 'node-edge':

			# cant compute area if incomplete cell
			if not self.is_complete_node_edge_cell():
				return {'x':None, 'y':None, 'ratio':None}
			
			# get node positions
			node_positions = [[node.x, node.y] for node in self.nodes]
			node_positions = np.array(node_positions)

			x_coords, y_coords = node_positions[:,0], node_positions[:,1]

			# rotate by ref angle
			if ref_angle is not None:
				x_coords_rotated = x_coords * math.cos(ref_angle_radians) - y_coords * math.sin(ref_angle_radians)
				y_coords_rotated = x_coords * math.sin(ref_angle_radians) + y_coords * math.cos(ref_angle_radians)
				x_coords = x_coords_rotated
				y_coords = y_coords_rotated

			# distance between max and min x and y-coords of all nodes
			x_span = np.max(x_coords) - np.min(x_coords)
			y_span = np.max(y_coords) - np.min(y_coords)

		# convert to microns
		if length_units == 'microns':
			x_span *= self.configs['data_specs']['xy_res']
			y_span *= self.configs['data_specs']['xy_res']
				
		# compute ratio
		if y_span == 0:
			y_span = 1e-6
		ratio = float(x_span) / float(y_span)

		span_dict = {
			'x': x_span,
			'y': y_span,
			'ratio': ratio
		}
					
		return span_dict
	

	def dimension_length(self, segmentation_type, length_units):

		'''
		computes length of longest horizontal or vertical line of cell
		'''

		if segmentation_type == 'instance':

			cell_image = self.to_image(
				binary=True,
				crop=True
			)

			x_span = cell_image.sum(axis=1).max()
			y_span = cell_image.sum(axis=0).max()

		elif segmentation_type == 'node-edge':

			# cant compute area if incomplete cell
			if not self.is_complete_node_edge_cell():
				return {'x': None, 'y': None, 'ratio': None}
			
			# get centroid
			centroid = self.centroid()

			# get node positions
			node_positions = [[node.x, node.y] for node in self.nodes]
			
			# vertical span of cell
			y_span = utils.max_vertical_distance(centroid, node_positions)
			
			# rotate centroid and vertices
			rotated_centroid = utils.rotate_axis(math.pi/2, [centroid])[0]
			rotated_vertices = utils.rotate_axis(math.pi/2, node_positions)

			# get horizontal span of cell
			x_span = utils.max_vertical_distance(rotated_centroid, rotated_vertices)

		
		# convert to microns
		if length_units == 'microns':
			x_span *= self.configs['data_specs']['xy_res']
			y_span *= self.configs['data_specs']['xy_res']
				
		# compute ratio
		ratio = x_span/y_span

		span_dict = {
			'x': x_span,
			'y': y_span,
			'ratio': ratio
		}
					
		return span_dict


	


	def long_short_axis(
		self, 
		segmentation_type,
		metric,
		axis='long',
		length_units='microns', 
		angle_units='degrees', 
		angle_range='0 to 90',
		ref_angle=None
	):
		
		'''
		computes long and short axis by fitting ellipse to cell
		'''

		# get cell outline from border coords
		if segmentation_type == 'instance':
			cell_outline = self.border_coords.copy()

			# flip so y=0 at bottom
			cell_outline[:,1] *= -1

		elif segmentation_type == 'node-edge':

			# incomplete cell
			if not self.is_complete_node_edge_cell():
				return np.nan

			# get binary mask of pixels under polygon
			cell_mask = self.polygon_pixel_mask().astype(np.uint8) * 255

			# find cell outline
			contours, hierarchy = cv2.findContours(cell_mask, cv2.RETR_TREE,cv2.CHAIN_APPROX_NONE)

			# no contours found
			if len(contours) == 0:
				return np.nan

			cell_outline = contours[0]

			# flip so y=0 at bottom
			cell_outline[:,:,1] *= -1

		if len(cell_outline) < 5:
			return np.nan

		# fit ellipse to cell outline
		(centroid_x, centroid_y), (minor_length, major_length), minor_angle = cv2.fitEllipse(cell_outline)

		# get major angle
		if minor_angle >= 90:
			major_angle = minor_angle - 90
		else: 
			major_angle = minor_angle + 90

		# endpoint coords
		if metric == 'endpoints':
			# get axis half of length and angle
			if axis == 'long':
				radius = major_length / 2
				angle = major_angle
				
			elif axis == 'short':
				radius = minor_length / 2
				angle = minor_angle

			# convert angle to radians
			angle_rad = np.radians(angle)
			axis_x_offset = radius * np.cos(angle_rad)
			axis_y_offset = radius * np.sin(angle_rad)

			# calculate endpoints from centroid, radius and angle offset (flip y back)
			endpt_1 = (int(centroid_x - axis_x_offset), -1*int(centroid_y - axis_y_offset))
			endpt_2 = (int(centroid_x + axis_x_offset), -1*int(centroid_y + axis_y_offset))

			return endpt_1, endpt_2

		# long to short length ratio
		elif metric == 'ratio':

			# return nan if minor length axis is 0
			if minor_length == 0.0:
				return np.nan

			return major_length / minor_length
		
		# length
		elif metric == 'length':
			# major axis
			if axis == 'long':
				if length_units == 'microns':
					return major_length * self.configs['data_specs']['xy_res']
				elif length_units == 'pixels':
					return major_length
			# minor axis
			elif axis == 'short':
				if length_units == 'microns':
					return minor_length * self.configs['data_specs']['xy_res']
				elif length_units == 'pixels':
					return minor_length

		# angle
		elif metric == 'angle':

			if ref_angle is not None:
				minor_angle -= ref_angle
				major_angle -= ref_angle

			# minor axis
			if axis == 'short':
				return utils.convert_angle_for_configs(minor_angle, angle_range, angle_units)
			
			# major axis
			elif axis == 'long':
				return utils.convert_angle_for_configs(major_angle, angle_range, angle_units)

	def alignment_index(
		self,
		exterior_cell_ids,
		aspect_ratio_weighting,
		aspect_ratio_weighting_factor
	):

		'''
		alignment index
		
		'''

	
		# ignore if cell is an exterior cell
		if self.id in exterior_cell_ids:
			return np.nan

		# compute adjacent cells
		# ignore if there are less than 2 adjacent cells
		adjacent_cell_ids = self.compute_adjacent_cell_ids()
		if len(adjacent_cell_ids) < 2:
			return np.nan

		# compute long axis angle for cell
		theta_cell = self.long_short_axis(
			segmentation_type='instance',
			metric='angle',
			axis='long',
			angle_units='radians',
			angle_range='0 to 180'
		)


		# list to store the alignment values
		alignment_vals = []

		# iterate through adjacent cells
		for adjacent_cell_id in adjacent_cell_ids:

			# get the adjacent cell
			adjacent_cell = self.timepoint.get_cell(adjacent_cell_id)

			# exclude cells that have any adjacent cells that are in excluded collection
			if 'excluded' in self.timepoint.time_series.collections['cell']:
				if adjacent_cell_id in self.timepoint.time_series.collections['cell']['excluded']['ids'][self.timepoint.id - 1]:
					return np.nan

			# exclude cell if any adjacent cell is adjacent to timepoint edge
			if adjacent_cell.is_adjacent_to_timepoint_edge():
				return np.nan

			# compute long axis angle of adjacent cell
			theta_adjacent_cell = adjacent_cell.long_short_axis(
				segmentation_type='instance',
				metric='angle',
				axis='long',
				angle_units='radians',
				angle_range='0 to 180'
			)

			# compute difference in angle and compute alignment score
			# which is between -1 and 1
			delta = theta_adjacent_cell - theta_cell
			alignment = np.cos(2 * delta)

			# weight by aspect ratio weighting
			if aspect_ratio_weighting:

				# compute aspect ratio
				aspect_ratio = adjacent_cell.long_short_axis(
					segmentation_type='instance',
					metric='ratio'
				)

				# compute weight
				w = self.compute_aspect_ratio_weighting(
					aspect_ratio, 
					aspect_ratio_weighting_factor
				)
					
				# apply aspect ratio weighting to alignment
				alignment *= w
			
			# append alignment score
			alignment_vals.append(alignment)

		# if no alignment values
		if len(alignment_vals) == 0:
			return np.nan

		# compute mean of alignment vals
		alignment_index = np.mean(alignment_vals)

		# weight by aspect ratio of cell
		if aspect_ratio_weighting:

			# compute aspect ratio
			aspect_ratio = self.long_short_axis(
				segmentation_type='instance',
				metric='ratio',
			)

			# compute weight
			w_cell = self.compute_aspect_ratio_weighting(
				aspect_ratio, 
				aspect_ratio_weighting_factor
			)

			# weight the alignment index
			alignment_index *= w_cell


		return alignment_index


	def compute_aspect_ratio_weighting(
		self,
		aspect_ratio,
		aspect_ratio_weighting_factor
	):

		'''
		weights aspect ratio between 0 and 1 where the aspect ratio weight factor is the aspect ratio
		that will yield a weighting of .99
	
		'''

		# make sure not <= 1 
		aspect_ratio_weighting_factor = max(aspect_ratio_weighting_factor, 1.000001)

		# compute weighting factor for exponential
		factor = np.log(.01) / (aspect_ratio_weighting_factor - 1)

		# compute aspect ratio weight
		w = 1 - np.exp(factor * (aspect_ratio - 1))

		# make sure w isn't below 0
		w = max(0.0, w)

		return w
	def augment_cell_inner_border(self):

		cell_image = self.to_image(
			binary=True,
			crop=True,
		)
	
		# erode once 
		eroded_once = ndimage.binary_erosion(
			cell_image > 0, 
			structure=utils.pixel_connectivity_structure_element(),
			iterations=1
		).astype(np.uint8)

		# erode twice
		eroded_twice = ndimage.binary_erosion(
			eroded_once, 
			structure=utils.pixel_connectivity_structure_element(),
			iterations=1
		).astype(np.uint8)

		# subtract to get inner border
		inner_border = (eroded_once - eroded_twice).astype(bool)
		inner_border_coords = utils.coords_from_image(inner_border)

		# add offsets
		inner_border_coords += self.coords.min(axis=0)

		# append to border
		augmented_cell_border_array = np.vstack((
			self.border_coords, 
			inner_border_coords
		))
	
		return augmented_cell_border_array


	def augment_cell_inner_border_slow(self):

		"""
		augments cell border on inner edge so border is 2 pixels thick


		Returns
		-------
		ndarray
			n x 2 pixel coordinates array

		"""

		# get cell image
		cell_image = self.to_image(
			binary=True
		)

		# erode once 
		eroded_once = ndimage.binary_erosion(
			cell_image > 0, 
			structure=utils.pixel_connectivity_structure_element(),
			iterations=1
		).astype(np.uint8)

		# erode twice
		eroded_twice = ndimage.binary_erosion(
			eroded_once, 
			structure=utils.pixel_connectivity_structure_element(),
			iterations=1
		).astype(np.uint8)

		# subtract to get inner border
		inner_border = (eroded_once - eroded_twice).astype(bool)
		inner_border_coords = utils.coords_from_image(inner_border)

		# append to border
		augmented_cell_border_array = np.vstack((
			self.border_coords, 
			inner_border_coords
		))

		return augmented_cell_border_array
	

	def compute_border_coords(self):
		
		"""
		computes all the border pixels of cell
			- border pixels must be adjacent

		Returns
		-------
		ndarray: 
			n x 2 pixel coordinates array

		"""

		# create cell image mask
		cell_image = self.to_image(
			binary=True
		)

		# get structuring kernel
		structure = utils.pixel_connectivity_structure_element(4)

		# erode image
		eroded_image = ndimage.binary_erosion(
			cell_image,
			structure=structure
		)

		# subtract to get border mask
		border_mask = (cell_image - eroded_image).astype(bool)

		# get border coords
		border_coords = utils.coords_from_image(border_mask)
	

		return border_coords
	

	def distance_from_origin(self, units, segmentation_type='instance'):

		"""
		distance between cell centroid and origin

		Parameters
		----------
		units : str {'pixels', 'microns'}
			units for distance 

		Returns
		-------
		float: 
			distance from cell centroid to origin

		"""

		centroid = self.centroid(segmentation_type='instance')

		return utils.distance(centroid, (0,0))


	def intersection(self, cell_other):

		'''
		computes coordinates array of intersection coords

		'''
		intersection_coords = utils.coords_array_intersection(
			self.coords, 
			cell_other.coords
		)


		return intersection_coords


	def iou(self, cell_other):

		'''
		computes iou (intersection over union) between this cell and another

		'''

		intersection = len(self.intersection(cell_other))
		union = len(self.union(cell_other))

		iou = intersection / union

		return iou


	def is_adjacent_to_timepoint_edge(self):

		'''
		cell that has at least 1 pixel at timepoint edge

		'''

		is_adjacent_to_timepoint_edge = utils.any_pixel_adjacent_to_timepoint_edge(
			self.coords,
			self.timepoint.timepoint_width, 
			self.timepoint.timepoint_height
		)

		return is_adjacent_to_timepoint_edge

	def is_exterior_cell(self):

		'''
		cell that has at least 1 pixel adjacent to pixel that has no cell assignment 
		or adjacent to timepoint edge

		'''

		# pixel connectivity used for adjacent cells
		adjacent_cell_pixel_connectivity = 8

		# create binary image of cell
		cell_image_mask = self.to_image(binary=True)

		# structure element
		structure = utils.pixel_connectivity_structure_element(
			adjacent_cell_pixel_connectivity
		)

		# dilate image
		dilated = ndimage.binary_dilation(
			cell_image_mask, 
			structure=structure
		)

		# outer edge pixels
		outer_edge_mask = (dilated - cell_image_mask).astype(bool)

		# get labels from timepoint
		outer_edge_labels = self.timepoint.labeled_image[outer_edge_mask]

		return (outer_edge_labels <= 0).any() or self.is_adjacent_to_timepoint_edge()


	def long_axis(self):

		'''
		computes long axis of cell using convex hull
			- long axis is returned as pair of (x,y ) pixel coordinates

		'''

		# get border coords
		coords = self.border_coords

		# perform convex hull
		if coords.shape[0] > 3:
			hull = ConvexHull(coords)
			hull_coords = coords[hull.vertices]
		else:
			hull_coords = coords

		# compute distance 
		dist = distance_matrix(hull_coords, hull_coords)

		# get two points with maximum distance
		i, j = np.unravel_index(np.argmax(dist), dist.shape)
		pt1 = hull_coords[i].tolist()
		pt2 = hull_coords[j].tolist()

		return pt1, pt2


	def short_axis(self, long_axis=None, angle_thresh_deg=2):

		'''		
		computes short axis based off of long axis
		
		'''

		if long_axis is None:
			long_axis = self.long_axis()

		border_coords = self.border_coords
   
		pt1 = np.array(long_axis[0])
		pt2 = np.array(long_axis[1])
		long_vec = pt2 - pt1
		long_angle = np.arctan2(long_vec[1], long_vec[0])

		perp_angles = np.array([long_angle + np.pi/2, long_angle - np.pi/2])
		thresh_rad = np.deg2rad(angle_thresh_deg)

		n = border_coords.shape[0]
		idx_i, idx_j = np.triu_indices(n, k=1)

		vecs = border_coords[idx_j] - border_coords[idx_i]
		angles = np.arctan2(vecs[:, 1], vecs[:, 0])

		# Vectorized implementation of your diff calculation:
		def mod_angle_diff(angle, target_angle):
			raw_diff = np.abs(angle - target_angle)
			mod_diff = np.mod(raw_diff, 2*np.pi)
			return np.minimum(mod_diff, 2*np.pi - mod_diff)

		diff0 = mod_angle_diff(angles, perp_angles[0])
		diff1 = mod_angle_diff(angles, perp_angles[1])
		min_diff = np.minimum(diff0, diff1)

		valid_mask = min_diff <= thresh_rad

		if not np.any(valid_mask):
			min_idx = np.argmin(min_diff)
			return tuple(border_coords[idx_i[min_idx]]), tuple(border_coords[idx_j[min_idx]])

		dists = np.linalg.norm(vecs[valid_mask], axis=1)
		max_idx = np.argmax(dists)

		i = idx_i[valid_mask][max_idx]
		j = idx_j[valid_mask][max_idx]

		return tuple(border_coords[i]), tuple(border_coords[j])


	def neighbor_cell_ids(
		self, 
		segmentation_type='instance',
		neighbors_min_adjacent_pixels=1
	):

		'''
		neighbor ids

		'''

		# compute neighbor cell ids
		neighbor_cell_ids = self.compute_neighbor_cell_ids(
			source=segmentation_type,
			neighbors_min_adjacent_pixels=neighbors_min_adjacent_pixels
		)

		return neighbor_cell_ids


	def num_adjacent_cells(self):

		'''
		return number of adjacent cells

		'''	

		# compute adjacent cell ids
		adjacent_cell_ids = self.compute_adjacent_cell_ids()

		return len(adjacent_cell_ids)
	

	def num_neighbors(
		self, 
		segmentation_type='instance',
		neighbors_min_adjacent_pixels=1
	):

		'''
		return number of neighbors

		'''

		# compute neighbor cell ids
		neighbor_cell_ids = self.compute_neighbor_cell_ids(
			source=segmentation_type,
			neighbors_min_adjacent_pixels=neighbors_min_adjacent_pixels
		)

		return len(neighbor_cell_ids)


	def average_neighbor_num_neighbors(
		self,
		segmentation_type='instance',
		neighbors_min_adjacent_pixels=1,
		exclude_incomplete=False,
		exterior_cell_ids=None
	):

		'''
		average number of neighbors of the neighbors of this cell

			- the number of neighbors of each neighbor includes this cell
			- nan if the cell has no neighbors
			- if exclude_incomplete then nan if any neighbor is an incomplete node-edge cell
			- if exterior_cell_ids is provided then nan if any neighbor is in it

		'''

		# compute neighbor cell ids
		neighbor_cell_ids = self.compute_neighbor_cell_ids(
			source=segmentation_type,
			neighbors_min_adjacent_pixels=neighbors_min_adjacent_pixels
		)

		# number of neighbors of each neighbor
		neighbor_num_neighbors = []
		for neighbor_cell_id in neighbor_cell_ids:

			# get neighbor cell
			neighbor_cell = self.timepoint.get_cell(neighbor_cell_id)
			if neighbor_cell is None:
				continue

			# exclude if neighbor is incomplete node-edge cell
			if exclude_incomplete and not neighbor_cell.is_complete_node_edge_cell():
				return np.nan

			# exclude if neighbor is exterior
			if exterior_cell_ids is not None and neighbor_cell_id in exterior_cell_ids:
				return np.nan

			neighbor_num_neighbors.append(
				neighbor_cell.num_neighbors(
					segmentation_type=segmentation_type,
					neighbors_min_adjacent_pixels=neighbors_min_adjacent_pixels
				)
			)

		# no neighbors
		if len(neighbor_num_neighbors) == 0:
			return np.nan

		return float(np.mean(neighbor_num_neighbors))


	def to_image(
		self,
		binary=False,
		border=False,
		border_coords=None,
		centroid=False,
		crop=False,
		display_global_id=False,
		long_axis=False,
		long_axis_coords=None,
		increment_intensities=False,
		neighbors=False,
		out_path_full=None,
		save=False,
		short_axis=False,
		short_axis_coords=None,
	):

		'''
		creates image array of cell

		'''

		# call function from timepoint class
		cell_image = self.timepoint.to_standard_image(
			binary=binary,
			borders=border,
			cell_ids=[self.id],
			centroids=centroid,
			crop=crop,
			display_global_ids=display_global_id,
			increment_intensities=increment_intensities,
			neighbors=neighbors,
			long_axes=long_axis,
			short_axes=short_axis
		)

		# save image
		if save:
			tif.imwrite(
				out_path_full,
				cell_image, 
				imagej=True
			)

		return cell_image


	def union(self, cell_other):

		'''
		computes coordinates array of union coords

		'''

		union_coords = utils.coords_array_union(
			self.coords, 
			cell_other.coords
		)

		return union_coords


	def __lt__(self, cell_other):

		'''
		to allow comparison of cells use id

		'''

		return self.id < cell_other.id


	def __str__(self):

		centroid = self.centroid(segmentation_type='instance')

		s = f'Cell ID: {self.id}\n'
		s += f'  Centroid: ({centroid[0]},{centroid[1]})\n'
		s += f'  Is Adjacent to Edge: {self.is_adjacent_to_timepoint_edge()}'

		return s
