import math
import numpy as np
import statistics

from bresenham import bresenham

from . import utils


class Edge:

	def __init__(
		self, 
		node_a, 
		node_b, 
		cells, 
		local_id, 
		timepoint, 
		configs
	):
		
		# store nodes
		self.node_a = node_a
		self.node_b = node_b

		# store local cells
		self.cells = cells

		# store local and global ids for edge
		# local id corresponds to position in edges array of timepoint
		self.id = local_id
		self.global_id = None

		self.timepoint = timepoint
		self.configs = configs


	def to_napari_shapes_data(self):

		'''
		array for napari shapes layer
	
		'''
	
		data = np.array([
			[self.timepoint.id-1, self.node_a.y, self.node_a.x], 
			[self.timepoint.id-1, self.node_b.y, self.node_b.x]
		])

		return data
				

	def is_homotypic(self, collection_type, collection_name):

		'''
		true if edge is homotypic to collection
			- for cell collection edges cells must be in collection
			- for node collection edges nodes must be in collection
		'''

		# get collection
		collection_ids = self.timepoint.time_series.collections[collection_type][collection_name]['ids'][self.timepoint.id - 1]

		# get incident structure ids
		if collection_type == 'cell':
			incident_structure_ids = set(self.cell_ids())
		elif collection_type == 'node':
			incident_structure_ids = set(self.node_ids())

		return incident_structure_ids.issubset(collection_ids)

	def node_ids(self):

		'''
		return node ids
	
		'''

		return [self.node_a.id, self.node_b.id]


	def num_cells(self):

		'''	
		number of cells

		'''

		return len(self.cells)



	def shared_cells(self, edge_other):

		'''
		shared cells between edges

		'''

		return set(self.cells).intersection(set(edge_other.cells))
	

	def shares_non_complete_node_edge_cell_with(self, edge_other):

		'''
		true if edges share a non-complete node-edge cell

		'''

		return any([not cell.is_complete_node_edge_cell() for cell in self.shared_cells(edge_other)])
	

	def is_complete_node_edge_structure(self):

		'''
		true if complete node-edge structure

		'''

		return not self.has_non_complete_node_edge_cell()

	def has_non_complete_node_edge_cell(self):

		'''
		returns true if any cell is a non-complete node-edge cell

		'''

		return any([not cell.is_complete_node_edge_cell() for cell in self.cells])
	

	def add_cell(self, cell):

		'''
		add cell

		'''

		self.cells.append(cell)


	def remove_cell(self, cell_to_remove):

		'''
		remove cell

		'''
		self.cells = [cell for cell in self.cells if cell != cell_to_remove]


	def has_node(self, node):

		return (node == self.node_a) or (node == self.node_b)
	

	def first_degree_edges(self):

		'''
		first degree edges are edges separated by one vertex

		'''

		# concatenate all the edges from both nodes
		first_degree_edges = self.node_a.edges + self.node_b.edges
			
		# remove self edge
		first_degree_edges = [edge for edge in first_degree_edges if edge.id != self.id]

		return first_degree_edges
	

	def first_degree_ids(self):

		'''
		first degree edges are edges separated by one vertex

		'''

		# concatenate all the edges from both nodes
		first_degree_edges = self.node_a.edges + self.node_b.edges
			
		# remove self edge
		first_degree_edge_ids = [edge.id for edge in first_degree_edges if edge.id != self.id]

		return first_degree_edge_ids


	def reduced_length_coords(self, r):

		'''
		given some radius of vertex at endpoints, computes
		new endpoints where each endpoint moves towards the
		endpoint by distance r

		'''

		x1, y1 = self.node_a.x, self.node_a.y
		x2, y2 = self.node_b.x, self.node_b.y

		l = self.length('pixels')

		if l == 0:
			l = 1

		x_a = x1 + (r / l)*(x2 - x1)
		y_a = y1 + (r / l)*(y2 - y1)
		x_b = x2 - (r / l)*(x2 - x1)
		y_b = y2 - (r / l)*(y2 - y1)

		return x_a, y_a, x_b, y_b

	def centroid_x(self, length_units):

		'''
		computes x coordinate of centroid

		'''

		centroid_x = self.centroid()[0]

		if length_units == 'microns':
			centroid_x *= self.configs['data_specs']['xy_res']
		elif length_units == 'pixels':
			centroid_x = np.floor(centroid_x).astype(int)

		return centroid_x

	def centroid_y(self, length_units):

		'''
		computes y coordinate of centroid

		'''

		centroid_y = self.centroid()[1]

		if length_units == 'microns':
			centroid_y *= self.configs['data_specs']['xy_res']
		elif length_units == 'pixels':
			centroid_y = np.floor(centroid_y).astype(int)

		return centroid_y

	def centroid(self):

		'''
		centroid is the midpoint

		'''

		return self.midpoint()


	def midpoint(self, ref_angle=None):

		'''
		computes midpoints of edge

		'''

		mid_x = .5*(self.node_a.x + self.node_b.x)
		mid_y = .5*(self.node_a.y + self.node_b.y)

		midpt = [mid_x, mid_y]

		if ref_angle is not None:
			theta = np.deg2rad(ref_angle)

			rot_x = midpt[0] * np.cos(theta) - midpt[1] * np.sin(theta)
			rot_y = midpt[0] * np.sin(theta) + midpt[1] * np.cos(theta)

			midpt = [rot_x, rot_y]

		return midpt
	

	def dist_to_center(self, img_width, img_height):

		'''
		distance from midpoint to center of (raw) image
		'''

		# get cell and image centers
		centroid_x, centroid_y = self.midpoint()
		center_x, center_y = img_width/2, img_height/2

		return utils.euclidean_distance(
			centroid_x, 
			centroid_y, 
			center_x, 
			center_y, 
			xy_res=self.configs['data_specs']['xy_res']
		)


	def corners(self, width):

		'''
		computes corners of line with given width

		'''

		# get vector connecting nodes
		v_x, v_y = self.node_a.x - self.node_b.x, self.node_a.y - self.node_b.y

		# perpendicular vector
		v_x, v_y = -v_y, v_x

		# scale vector so correct size
		mag = math.sqrt(v_x**2 + v_y**2)
		if mag == 0:
			mag = .001

		v_x, v_y = v_x  * (width/2) / mag,  v_y  * (width/2) / mag

		# get corners
		a = (self.node_a.x + v_x, self.node_a.y + v_y)
		b = (self.node_a.x - v_x, self.node_a.y - v_y)
		c = (self.node_b.x - v_x, self.node_b.y - v_y)
		d = (self.node_b.x + v_x, self.node_b.y + v_y)

		return a, b, c, d


	def is_horizontal(self):

		'''
		true if edge is horizontal

		'''

		return 0 <= self.angle('0 to 90', 'degrees') <= 45

	def is_vertical(self):

		'''
		true if edge is vertical

		'''

		return 45 < self.angle('0 to 90', 'degrees') <= 90


	def angle(self, angle_range, angle_units, ref_angle=None):
	
		'''
		computes the angle of the edge

		'''

		# get node coords (rotated if ref angle given)
		node_a = self.node_a.coords(ref_angle=ref_angle)
		node_b = self.node_b.coords(ref_angle=ref_angle)

		# get angle
		angle = utils.angle(
			node_a[0], 
			-1*node_a[1], 
			node_b[0], 
			-1*node_b[1], 
			angle_range, 
			angle_units
		)

		return angle


	def length(self, length_units):

		'''
		computes length of edge

		'''

		# compute x and y differences
		x_diff = self.node_a.x - self.node_b.x
		y_diff = self.node_a.y - self.node_b.y

		# scale for microns
		if length_units == 'microns':
			x_diff *= self.configs['data_specs']['xy_res']
			y_diff *= self.configs['data_specs']['xy_res']

		# compute edge length
		edge_length = math.sqrt(x_diff**2 + y_diff**2)

		return edge_length
	

	def pixel_coords(self):

		'''
		gets approximate pixels coords of edge

		'''
	
		x1, y1, x2, y2 = self.node_pixel_coords()

		# bressenhams line algorithm 
		edge_coords = list(bresenham(x1, y1, x2, y2))

		return edge_coords
	

	def node_pixel_coords(self):

		'''
		gets pixel coords of nodes

			-- this is necessary because nodes can have decimal 
			   coordinates and specifically the .5 coordinates need 
			   to be rounded up or down depending on the slope of the edge

		'''

		# left node is node furthest left
		# if same x coordinate then use furthest up
		if self.node_a.x < self.node_b.x:
			node_left, node_right = self.node_a, self.node_b
		elif self.node_a.x > self.node_b.x:
			node_left, node_right = self.node_b, self.node_a
		else:
			# x's are the same so use y
			if self.node_a.y < self.node_b.y:
				node_left, node_right = self.node_a, self.node_b
			else:
				node_left, node_right = self.node_b, self.node_a

		# get angle
		angle = self.angle('-90 to 90', 'degrees')
		
		# get x and y
		x1, y1 = node_left.x, node_left.y
		x2, y2 = node_right.x, node_right.y

		# logic to round properly
		if x1 % .5 == 0:
			x1 = math.ceil(x1)
		else:
			x1 = int(np.round(x1))

		if y1 % .5 == 0:
			if angle == 0 or angle in [90, -90]:
				y1 = math.ceil(y1)
			elif angle > 0:
				y1 = math.floor(y1)
			elif angle < 0:
				y1 = math.ceil(y1)
		else:
			y1 = int(np.round(y1))

		if x2 % .5 == 0:
			if angle in [90, -90]:
				x2 = math.ceil(x2)
			else:
				x2 = math.floor(x2)
		else:
			x2 = int(np.round(x2))

		if y2 %.5 == 0:
			if angle == 0 or angle in [90, -90]:
				y2 = math.floor(y2)
			elif angle > 0:
				y2 = math.ceil(y2)
			elif angle < 0:
				y2 = math.floor(y2)
		else:
			y2 = int(np.round(y2))


		return x1, y1, x2, y2




	def cell_ids(self):

		'''
		cell ids

		'''

		return sorted([cell.id for cell in self.cells])


	def __lt__(self, other):

		return self.id < other.id


	def __str__(self):

		'''
		string representation

		'''

		return f'ID: {self.id}, Node A: {self.node_a}, Node B: {self.node_b}, Cell Ids: {self.cell_ids()}'


