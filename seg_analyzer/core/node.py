import numpy as np
import math

from . import utils

class Node:

	def __init__(
		self, 
		x, 
		y, 
		cells, 
		local_id,
		timepoint,
		configs
	):
		
		# store node coordinates
		self.x = x
		self.y = y

		# cells
		self.cells = cells

		# store local and global ids for node
		self.id = local_id
		self.global_id = None

		self.timepoint = timepoint
		self.configs = configs

		# node should store its edges
		self.edges = []


	def to_napari_shapes_data(self, radius):

		'''
		array for napari shapes layer
	
		'''

		data = np.array([
			[self.timepoint.id - 1, self.y - radius, self.x - radius],
			[self.timepoint.id - 1, self.y - radius, self.x + radius],
			[self.timepoint.id - 1, self.y + radius, self.x + radius],
			[self.timepoint.id - 1, self.y + radius, self.x - radius],

		])

		return data


	def has_incomplete_node_edge_cell(self):

		'''
		returns true if has one incomplete node-edge cell

		'''

		# loop through cells
		for cell in self.cells:
			if not cell.is_complete_node_edge_cell():
				return True

		return False


	def is_homotypic(self, collection_type, collection_name):

		'''
		true if edge is homotypic to collection
		'''

		# get collection
		collection_ids = self.timepoint.time_series.collections[collection_type][collection_name]['ids'][self.timepoint.id - 1]

		# get incident structure ids
		if collection_type == 'edge':
			incident_structure_ids = set(self.edge_ids())
		elif collection_type == 'cell':
			incident_structure_ids = set(self.cell_ids())

		return incident_structure_ids.issubset(collection_ids)

	def num_edges(self):

		return len(self.edges)

	def num_cells(self):

		'''
		number of cells

		'''

		return len(self.cells)



	def shared_cells(self, node_other):

		'''
		shared cells between nodes

		'''

		return list(set(self.cells).intersection(set(node_other.cells)))
	

	def shared_cells_with_edge(self, edge):

		'''
		shared cells between node and edge

		'''

		return list(set(self.cells).intersection(set(edge.cells)))


	def shares_non_complete_node_edge_cell_with(self, node_other):

		'''
		return true if nodes share a non-complete node-edge cell

		'''

		return any([not cell.is_complete_node_edge_cell() for cell in self.shared_cells(node_other)])
	

	def shares_non_complete_node_edge_cell_with_edge(self, edge):

		'''
		true if node and edge share a non-complete node-edge cell

		'''

		return any([not cell.is_complete_node_edge_cell() for cell in self.shared_cells_with_edge(edge)])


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

	def edge_ids(self):

		'''
		returns edge ids

		'''

		return [edge.id for edge in self.edges]
	

	def shares_edge_with_node(self, node_other):

		'''
		true if nodes share an edge

		'''

		# iterate through all nodes edges
		for edge in self.edges:

			if node_other in [edge.node_a, edge.node_b]:
				return True

		return False
	

	def get_shared_edge(self, node_other):

		'''
		returns shared edge between two nodes
		'''

		for edge in self.edges:
			if node_other in [edge.node_a, edge.node_b]:
				return edge
		
		return None
	

	def first_degree_ids(self):

		'''
		first degree nodes are nodes of incident edges

		'''

		# get other nodes of incident edges
		first_degree_node_ids = []
		for edge in self.edges:
			if edge.node_a.id != self.id:
				first_degree_node_ids.append(edge.node_a.id)
			else:
				first_degree_node_ids.append(edge.node_b.id)

		return first_degree_node_ids
	

	def remove_cell(self, cell_to_remove):

		'''
		remove cell

		'''

		self.cells = [cell for cell in self.cells if cell != cell_to_remove]


	def add_cell(self, cell):

		'''
		add cell

		'''

		self.cells.append(cell)


	def remove_edge(self, edge_to_remove):

		'''
		removes an edge

		'''

		self.edges = [edge for edge in self.edges if edge != edge_to_remove]

	def add_edge(self, edge):

		'''
		add edge

		'''

		if edge not in self.edges:
			self.edges.append(edge)


	def add_edges(self, edges):

		'''
		add edge

		'''

		for edge in edges:
			self.add_edge(edge)



	def coords(self, ref_angle=None):
		
		'''
		returns coordinates as tuple

		'''

		coords = (self.x, self.y)

		if ref_angle is not None:
			theta = math.radians(ref_angle)

			rot_x = coords[0] * np.cos(theta) - coords[1] * np.sin(theta)
			rot_y = coords[0] * np.sin(theta) + coords[1] * np.cos(theta)

			coords = (rot_x, rot_y)

		return coords


	def pixel_coords(self):
		
		'''
		returns coordinates as tuple

		'''

		x = int(np.round(self.x))
		y = int(np.round(self.y))

		return (x,y)
	

	def dist_to_center(self, img_width, img_height):

		'''
		distance from node to center of (raw) image
		'''

		# get cell and image centers
		centroid_x, centroid_y = self.coords()
		center_x, center_y = img_width/2, img_height/2

		return utils.euclidean_distance(
			centroid_x, 
			centroid_y, 
			center_x, 
			center_y, 
			xy_res=self.configs['data_specs']['xy_res']
		)


	def num_incident_edges(self):

		'''
		number of edges coming out of node

		'''

		return self.num_edges()
	

	def node_order(self):

		'''
		number of edges incident to node
		'''

		return self.num_incident_edges()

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
		centroid
	
		'''

		return [self.x, self.y]


	def cell_ids(self):

		'''
		cell ids

		'''

		return sorted([cell.id for cell in self.cells])


	def is_tri_cellular_node(self):

		'''
		return true if tri-cellular node

		'''

		return len(self.edges) == 3


	def __lt__(self, other):

		return self.id < other.id


	def __str__(self):

		'''
		string representation

		'''

		return f'ID: {self.id}, Position: ({self.x}, {self.y}), Cell Ids: {self.cell_ids()}'
