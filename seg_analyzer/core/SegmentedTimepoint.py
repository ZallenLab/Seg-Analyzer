from qtpy.QtWidgets import QMessageBox

import math
import numpy as np
import pandas as pd
import tifffile as tif
import itertools
import time
import pickle
import networkx as nx
import cv2
import time

from os import mkdir, rename
from os.path import join, exists
from sys import exit
from scipy.ndimage.measurements import label
from sklearn.metrics import pairwise_distances
from scipy.ndimage import binary_dilation
from collections import defaultdict, deque, Counter
from PIL import Image, ImageDraw
from scipy import ndimage, stats
from itertools import combinations
from bresenham import bresenham
from scipy.spatial import KDTree
import heapq
from math import dist
from skimage.morphology import skeletonize
from pprint import pprint

from .Cell import Cell
from .node import Node
from .edge import Edge
from .metrics import metrics

from . import utils


'''
A segmented timepoint will consist of a list of cells

'''


class SegmentedTimepoint:

	def __init__(
		self, 
		input_segmentation_type,
		segmented_timepoint_array,
		timepoint_id,
		time_series,
		configs,
		prev_cells=None,
		prev_labeled_image=None,
		prev_cell_colors=None,
		prev_nodes=None,
		prev_edges=None,
		compute_instance_seg=True
	):


		# store arguments
		self.input_segmentation_type = input_segmentation_type
		self.segmented_timepoint_array = segmented_timepoint_array
		self.id = timepoint_id
		self.time_series = time_series
		self.configs = configs
		self.compute_instance_seg=compute_instance_seg

		# info for re processing
		self.prev_cells = prev_cells
		self.prev_labeled_image = prev_labeled_image
		self.prev_cell_colors = prev_cell_colors

		# timepoint width and height
		self.timepoint_height, self.timepoint_width = segmented_timepoint_array.shape

		# after a binary segmentation update keep track of new cell ids
		# so that node-edge is only modified for these cells and those
		# adjacent to them, and keep track of prev nodes
		self.new_cell_ids_after_binary_segmentation_update = []
		self.prev_nodes, self.prev_edges = prev_nodes, prev_edges

		# keep track of local cell ids that were removed after correction
		# dict that maps local id to global id
		self.local_cell_ids_removed_after_correction = {}

		# binary segmentation used for recomputation
		self.binary_segmentation = None

		# parse segmentation depending on type
		if input_segmentation_type == 'instance':
			self.initialize_from_instance_segmentation()
		elif input_segmentation_type == 'binary':
			self.initialize_from_binary_segmentation()


		# initialize nodes and edges
		self.nodes = None
		self.edges = None

		# compute colors
		self.compute_colors()


	def assign_border_pixels(
		self,
		labeled
	):

		'''
		assigns border pixel in labeled image to cells

		'''

		# loop until all modes are a valid cell id
		# start with window size of 3
		# and only recompute on pixels that dont have valid mode
		window_size = 3
		while True:

			# create windows using strides
			# 0 pixels are membrane and -1 are background
			windows = utils.strided_windows(
				array=labeled,
				stride=1,
				window_size=window_size,
				padding_method='mode'
			)

			# mask for border pixels
			border_mask = (labeled == 0)

			# for each border pixel gets modes of 
			# window surrounding it
			modes, max_val = utils.mode_filter_vectorized(
				windows[border_mask]
			)

			# mask for border pixels with valid mode
			# mode is valid if its less than max value in labeled image
			# this is because mode filter function sets pixels to disqualify
			# with large modes
			valid_mask = (modes <= max_val)
			valid_modes = modes[valid_mask]
			
			# set valid pixels
			y, x = np.where(border_mask)
			y_valid, x_valid = y[valid_mask], x[valid_mask]
			labeled[y_valid, x_valid] = valid_modes

			# if all modes were valid then break
			if np.all(valid_mask):
				break

			# increment window size
			window_size += 2

		return labeled



	def initialize_from_binary_segmentation(self, new_cell_iou_threshold=0.5):

		'''
		initializes timepoint from binary cell border segmentation
			- assumes segmentation has 2 unique intensities
			- sets background to 0 and foreground to 1
			- connected component analysis on background to find preliminary cells
			- removes connected components that are too small and changes them to borders
			- assigns all border pixels to cells based on mode cell id in circular region around pixel
			- potentially ignores cells if adjacent to border
			- reorders cell ids by distance from origin
			- creates a labeled image for future use
			- pre-computes all cell neighbors

		'''

		# make sure image is binary with only two unique values
		unique_intensities = np.unique(self.segmented_timepoint_array)

		# copy segmented image so as not to modify
		segmented_timepoint_array = self.segmented_timepoint_array.copy()

		# if only one intensity initialize to all zeros or not computing
		if len(unique_intensities) == 1 or not self.compute_instance_seg:
			segmented_timepoint_array[:] = 0
			self.cells = {}
			self.labeled_image = np.zeros_like(segmented_timepoint_array)
			self.binary_segmentation = np.zeros_like(segmented_timepoint_array)
			return

	
		# dont allow more than two intensities
		if len(unique_intensities) > 2:
			msg = QMessageBox()
			msg.setIcon(QMessageBox.Warning)
			msg.setText(f'Binary segmentation has more than two unique intensity values: {unique_intensities.tolist()}! This could occur if you changed the label value when annotating, or this may just be the data that you loaded. If there is a previous segmentation, it will revert to that; otherwise, an empty binary segmentation will be created.')
			msg.exec()

			# reset to previous state if prev state provided otherwise
			# create an empty instance segmentation
			if self.prev_cells is not None:
				self.cells = self.prev_cells
				self.cell_ids_not_modified = set(self.cells.keys())
				self.labeled_image = self.prev_labeled_image
				self.binary_segmentation = self.compute_border_coords()
			else:
				self.cells = {}
				self.labeled_image = np.zeros_like(segmented_timepoint_array)
				self.binary_segmentation = np.zeros_like(segmented_timepoint_array)
			return



		# set background to 0 and foreground to 1
		bg_intensity, fg_intensity = segmented_timepoint_array.min(), segmented_timepoint_array.max()
		segmented_timepoint_array[segmented_timepoint_array == bg_intensity] = 0
		segmented_timepoint_array[segmented_timepoint_array == fg_intensity] = 1

		# structure element for detecting connected components
		structure = utils.pixel_connectivity_structure_element()
	
		# detect all connected components of zeros
		labeled, _ = label(
			segmented_timepoint_array == 0, 
			structure
		)

		# any connected component that is too small set to a border
		# so it will be reassigned to a different cell
		labeled = utils.remove_small_components(
			labeled, 
			self.configs['instance_segmentation']['min_cell_size']
		)

		# if any two corners have the same label set all pixels to -1
		# which indicates background
		corner_indices = [[0,0], [0,-1], [-1, -1], [-1,0]]
		corner_combinations = itertools.combinations(corner_indices, 2)
		for corner_pair in corner_combinations:
			r1, c1 = corner_pair[0]
			r2, c2 = corner_pair[1]

			# set to background if labeled values are the same 
			# and are not border pixels
			if (labeled[r1, c1] == labeled[r2, c2]) and labeled[r1, c1] != 0:
				labeled[labeled == labeled[r1, c1]] = -1


		# exclude cells that touch the border
		# loop through all component IDs
		labeled = utils.mask_border_labels(labeled)

		# save the labeled image here to be used for
		# recomputation of binary segmentation
		# set border to 1 and everything else to 0
		self.binary_segmentation = np.zeros_like(labeled)
		b_seg_mask = labeled == 0
		self.binary_segmentation[b_seg_mask] = 1
		self.binary_segmentation[~b_seg_mask] = 0

		# for every border pixel which has 0 value at this point
		# find mode in window region around pixel to find best
		# cell classification for pixel
		labeled = self.assign_border_pixels(
			labeled
		)

		# set boundary back to 0
		labeled[labeled == -1] = 0

		# get coords for all cells
		cell_coords = utils.coords_from_image_batch(labeled.astype(int))

		# get all unique labels
		unique_labels = np.unique(labeled)

		# cells will be stored in a dictionary
		# that map local id to global id
		self.cells = {}

		# start cell ids at 1
		cell_id = 1 

		# iterate through all unique labels in labeled image
		for label_val in unique_labels:
			
			# skip values of 0 (invalid cell)
			if label_val == 0:
				continue

			# reshape coords
			coords = np.hstack((
				cell_coords[label_val][1].reshape(-1,1),
				cell_coords[label_val][0].reshape(-1,1),
			))


			# create cell object and append to cells list
			cell = Cell(
				coords=coords,
				timepoint=self,
				configs=self.configs,
				local_id=cell_id
			)

			# append cell to dictionary
			self.cells[cell_id] = cell

			# increment cell id
			cell_id += 1

		# update labeled image 
		labeled = self.to_standard_image()

		# if there are previous cells due to reprocessing
		# then keep cell ids for cells that remain the same
		# and give new ids to new cells or cells that have been modified
		if self.prev_labeled_image is not None:

			# compute changed instances
			matched_pair_ids, unmatched_new_ids, unmatched_old_ids = utils.compute_changed_instances(
				self.prev_labeled_image, 
				labeled, 
				iou_threshold=new_cell_iou_threshold
			)

			print('# old cells removed:', len(unmatched_old_ids))
			print('# new cells:', len(unmatched_new_ids))
	

			# create cells dict to hold cell objects
			cells_dict = {}

			# cell ids that were not modified from correction
			self.cell_ids_not_modified = set()

			# iterate through matched pair ids
			for old_id, new_id in matched_pair_ids:

				# get new cell
				cell = self.cells[new_id]

				# change id to old id
				cell.id = old_id

				# add to non modified
				self.cell_ids_not_modified.add(cell.id)

				# keep local color from previous state
				cell.color = self.prev_cell_colors[cell.id]

				# keep cell global id
				cell.global_id = self.prev_cells[cell.id].global_id

				# add to dict
				cells_dict[cell.id] = cell

			# iterate through new cells
			# new cell id should start as one higher than previous
			new_cell_id = int(self.prev_labeled_image.max()) + 1

			# if that would go past the largest cell id then use unused ids instead
			unused_cell_ids = None
			if new_cell_id + len(unmatched_new_ids) - 1 > utils.MAX_CELL_ID:
				unused_cell_ids = np.setdiff1d(np.arange(1, utils.MAX_CELL_ID + 1), self.prev_labeled_image)

			for i, cell_id in enumerate(unmatched_new_ids):

				if unused_cell_ids is not None:
					new_cell_id = int(unused_cell_ids[i])

				# get new cell
				cell = self.cells[cell_id]

				# set cell id to new cell id so 
				# no conflicts with previous segmentation
				cell.id = new_cell_id

				# store new cell id
				self.new_cell_ids_after_binary_segmentation_update.append(new_cell_id)

				# add cell to dict
				cells_dict[new_cell_id] = cell

				# increment new cell id
				new_cell_id += 1

			# set cells
			self.cells = cells_dict

			# keep track of cell ids that were removed after correction
			self.local_cell_ids_removed_after_correction = {old_cell_id:self.prev_cells[old_cell_id].global_id for old_cell_id in unmatched_old_ids}


		# update labeled image 
		self.labeled_image = self.to_standard_image()

		# recompute border coords
		self.compute_border_coords()


	
	def cell_color_map(self):

		'''
		returns color map that maps cell id to color

		'''

		return {cell_id:cell.color for cell_id, cell in self.cells.items()}


	def cells_to_collapse_from_edge_orientation(self, node, edge_type):

		'''
		given node and edge type find two cells to create edge between

		'''

		# for all combinations of cells compute angle of line that
		# that connects centroids
		cell_combinations = list(combinations(node.cells, 2))
		angle_dict = {}
		for cell_a, cell_b in cell_combinations:

			# dont consider if they share an edge
			if cell_a.shares_edge(cell_b):
				continue

			# compute angle of perpendicular line between centroids
			x1, y1 = cell_a.centroid()
			x2, y2 = cell_b.centroid()
			angle = abs(math.degrees(math.atan((-x2 + x1)/ -(y2-y1))))

			# store in dict
			angle_dict[(cell_a,cell_b)] = angle 

		if edge_type == 'vertical':
			return max(angle_dict, key=angle_dict.get)

		elif edge_type == 'horizontal':
			return min(angle_dict, key=angle_dict.get)


	def expand_node_by_cells(self, cells):

		'''
		expand node into edge by selecting which cells to create edge between

		'''

		# can only have 2 cells
		if len(cells) != 2:
			return False, f'can only expand by 2 cells but {len(cells)} provided', None

		# get cells
		cell_a, cell_b = cells
	

		# make sure cells share a node 
		if not cell_a.shares_node(cell_b):
			return False, 'cells do not share a node', None

		# make sure cells dont share edge
		if cell_a.shares_edge(cell_b): 
			return False, 'cells share an edge', None

		# make sure both are complete node-edge cells
		if not cell_a.is_complete_node_edge_cell() or not cell_b.is_complete_node_edge_cell():
			return False, f'local cell {cell_a.id if not cell_a.is_complete_node_edge_cell() else cell_b.id} is not a complete node-edge cell', None


		# set node to remove as closest node
		node_to_remove = cell_a.common_nodes(cell_b)[0]
	
		# iterate around node to remove to get separate edges on
		# on separate sides of selected cells
		cells_visited = set()
		current_cell = cell_a
		cell_group_1, cell_group_2 = [], []
		group_1_flag = True
		while len(cells_visited) != len(set(node_to_remove.cells)):

			# add cell to group
			if current_cell not in [cell_a, cell_b]:
				if group_1_flag:
					cell_group_1.append(current_cell)
				else:
					cell_group_2.append(current_cell)

			# reached other cell so change flag
			if current_cell  == cell_b:
				group_1_flag = False

			cells_visited.add(current_cell)

			# get edges for cell that have node
			cell_edges = []
			for edge in current_cell.edges:
				if node_to_remove in [edge.node_a, edge.node_b]:
					cell_edges.append(edge)

			for edge in cell_edges:
				if edge.cells[0] not in cells_visited:
					current_cell = edge.cells[0]
					break

				# check other cell
				if len(edge.cells) > 1:
					if edge.cells[1] not in cells_visited:
						current_cell = edge.cells[1]
						break

		# choose cells (choose middle)
		cell_to_place_node_a = cell_group_1[len(cell_group_1)//2]
		cell_to_place_node_b = cell_group_2[len(cell_group_2)//2]

		# choose pixel in cell
		# choose closest thats not border
		new_node_a_coords = cell_to_place_node_a.closest_non_border_coord_to_point(node_to_remove.x, node_to_remove.y)
		new_node_b_coords = cell_to_place_node_b.closest_non_border_coord_to_point(node_to_remove.x, node_to_remove.y)

		# determine which node edges should connect to
		forced_edge_dict = {}

		# go around both ways until cell to create edge is found
	
		# get both edges
		edges_to_start = [edge for edge in cell_to_place_node_a.edges if node_to_remove in [edge.node_a, edge.node_b]]

		for edge in edges_to_start:

			cells_visited = set()
			current_edge = edge
			current_cell = cell_to_place_node_a

			while True:
			
				if current_edge in cell_a.edges or current_edge in cell_b.edges:
					forced_edge_dict[edge] = 'node a'
					break


				# get other of edge
				other_cell = [cell for cell in current_edge.cells if cell != current_cell][0]

				# get edges of other cell attached to node and not current edge
				for edge in other_cell.edges:
					if edge in node_to_remove.edges and edge != current_edge:
						current_edge = edge
						current_cell = other_cell
						break

		# assign other edges to node b
		for edge in cell_a.edges + cell_b.edges:

			if edge in node_to_remove.edges and edge not in forced_edge_dict:
				forced_edge_dict[edge] = 'node b'


		# call expand node code
		return self.expand_node(new_node_a_coords, new_node_b_coords, force_edge_dict=forced_edge_dict)


	def get_all_cell_pixel_coords(self):

		'''
		returns all cell pixel coords

		'''

		# get all coordinates where pixels belong to a cell
		y, x = np.where(self.labeled_image > 0)

		# stack into an array
		coords = np.hstack((
			x.reshape(-1,1),
			y.reshape(-1,1)
		))

		return coords


	def expand_node(
		self,
		new_node_a_coords,
		new_node_b_coords,
		force_edge_dict=None
	):

		# extract x and y for new nodes
		node_a_x, node_a_y = new_node_a_coords
		node_b_x, node_b_y = new_node_b_coords

		# dont expand if either node is outside the image bounds
		for x, y in [new_node_a_coords, new_node_b_coords]:
			if not self.is_coord_valid(int(np.round(x)), int(np.round(y))):
				return False, 'nodes chosen must be within image bounds', None

		# get cell ids of new nodes
		cell_id_a = self.labeled_image[int(np.round(node_a_y)), int(np.round(node_a_x))]
		cell_id_b = self.labeled_image[int(np.round(node_b_y)), int(np.round(node_b_x))]

		# dont expand if either node is on background
		if cell_id_a == 0 or cell_id_b == 0:
			return False, 'nodes chosen must be above valid cells', None

		# dont expand if same cell
		if cell_id_a == cell_id_b:
			return False, 'nodes chosen are in same cell', None

		# get cells
		cell_a, cell_b = self.get_cell(cell_id_a), self.get_cell(cell_id_b)

		# dont expand if cells share an edge
		common_edges =  set(cell_a.edges).intersection(set(cell_b.edges))
		if len(common_edges) > 0:
			return False, 'nodes chosen are in cells that share an edge', None

		# get common nodes between cells
		common_nodes = set(cell_a.nodes).intersection(set(cell_b.nodes))

		# dont expand if cells share no node
		if len(common_nodes) == 0:
			return False, 'nodes chosen are in cells that do not share a node', None

		# if more than one node find closest node
		closest_node = None
		min_dist = float('inf')
		for node in common_nodes:

			# compute distances to both nodes
			dist_a = np.sqrt((node.x-node_a_x)**2 + (node.y-node_a_y)**2 )
			dist_b = np.sqrt((node.x-node_b_x)**2 + (node.y-node_b_y)**2 )
			
			# total distance
			dist = dist_a + dist_b

			if dist < min_dist:
				min_dist = dist
				closest_node = node

		# set node to remove as closest node
		node_to_remove = closest_node

		# create new nodes and append to list
		# will still have to update the nodes cell ids and edges
		node_a = Node(
			x=node_a_x,
			y=node_a_y,
			cells=[],
			local_id=-1,
			timepoint=self,
			configs=self.configs
		)

		node_b = Node(
			x=node_b_x,
			y=node_b_y,
			cells=[],
			local_id=-1,
			timepoint=self,
			configs=self.configs
		)

		# get cell that nodes are in 
		node_a_cell = self.get_cell(self.labeled_image[int(np.round(node_a_y)), int(np.round(node_a_x))])
		node_b_cell = self.get_cell(self.labeled_image[int(np.round(node_b_y)), int(np.round(node_b_x))])


		# for each edge attached to node being removed have to decide
		# which of the new nodes to connect it to
		cells_a, cells_b = [], []

		# iterate through edges to update references
		for edge in node_to_remove.edges:

			# get other node
			if edge.node_a == node_to_remove:
				other_node = edge.node_b
			else:
				other_node = edge.node_a

			# get common cells between other node and node to remove
			common_cells = set(other_node.cells).intersection(node_to_remove.cells)

			# if force edge then handle here
			if force_edge_dict is not None and edge in force_edge_dict:
				node_to_connect = force_edge_dict[edge]
			else:
				# if node is in cell then always choose node with common cell
				# otherwise use distance
				if node_a_cell in other_node.cells:
					node_to_connect = 'node a'
				elif node_b_cell in other_node.cells:
					node_to_connect = 'node b'
				else:

					# find new node that is closest to other node
					dist_a = np.sqrt((other_node.x-node_a_x)**2 + (other_node.y-node_a_y)**2)
					dist_b = np.sqrt((other_node.x-node_b_x)**2 + (other_node.y-node_b_y)**2)

					node_to_connect = 'node a' if dist_a <= dist_b else 'node b'

			# modify references
			if node_to_connect == 'node b':
				cells_b += list(common_cells)
				if edge.node_a == node_to_remove:
					edge.node_a = node_b
				else:
					edge.node_b = node_b
				node_b.edges.append(edge)

			else:
				cells_a += list(common_cells)

				if edge.node_a == node_to_remove:
					edge.node_a = node_a
				else:
					edge.node_b = node_a
				node_a.edges.append(edge)

		# set cell ids
		node_a.cells = list(set(cells_a))
		node_b.cells = list(set(cells_b))

		# create new edge between nodes
		edge = Edge(
			node_a=node_a, 
			node_b=node_b, 
			cells=list(set(node_a.cells).intersection(set(node_b.cells))), 
			local_id=-1, 
			timepoint=self, 
			configs=self.configs
		)


		# add new edge to new nodes
		node_a.edges.append(edge)
		node_b.edges.append(edge)

		# update cells nodes
		for cell in node_to_remove.cells:

			# remove node being removed
			cell.nodes = [node for node in cell.nodes if node != node_to_remove]

			# add nodes
			if cell in node_a.cells:
				cell.nodes.append(node_a)

			if cell in node_b.cells:
				cell.nodes.append(node_b)

			if cell in edge.cells:
				cell.edges.append(edge)

		# add edge to timepoints edge list
		self.add_edge(edge)

		# add new nodes to timepoints nodes list
		self.add_node(node_a)
		self.add_node(node_b)

		# remove node
		self.remove_node(node_to_remove)


		# node-edge updated
		affected_cell_ids = list(set(node_a.cell_ids() + node_b.cell_ids()))

		return True, 'success', affected_cell_ids


	def create_edge(self, x1, y1, x2, y2):

		'''
		add edge

		'''

		node_dist_thresh = 2

		# make sure endpoints are above cells
		x1, y1 = int(np.round(x1)), int(np.round(y1))
		x2, y2 = int(np.round(x2)), int(np.round(y2))

		# make sure endpoints are within the image bounds
		if not self.is_coord_valid(x1, y1) or not self.is_coord_valid(x2, y2):
			return False, 'endpoints must be within image bounds'

		if self.labeled_image[y1, x1]  == 0 or self.labeled_image[y2, x2]  == 0:
			return False, 'endpoints must be above valid cells'

		# first check if either point is close to a node
		node_1, node_2 = None, None
		for _, node in self.nodes.items():

			dist_1 = np.sqrt((x1 - node.x)**2 + (y1 - node.y)**2)
			dist_2 = np.sqrt((x2 - node.x)**2 + (y2 - node.y)**2)

			if dist_1 < node_dist_thresh:
				node_1 = node

			if dist_2 < node_dist_thresh:
				node_2 = node

		# edge should be created across two nodes
		if (node_1 is not None) and (node_2 is not None):

			# dont allow if both nodes share a non-complete node-edge cells
			if node_1.shares_non_complete_node_edge_cell_with(node_2):
				return False, 'both nodes share a non-complete node-edge cell'

			return self.add_edge_between_nodes(node_1, node_2)
			

		# case where one node is selected
		if (node_1 is not None) or (node_2 is not None):

			# set node
			node = node_1 if node_1 is not None else node_2
			other_x, other_y = (x1,y1) if node_1 is None else (x2,y2)
			
			return self.add_edge_between_node_and_point(node, (other_x, other_y))
	
		
		# reaches here if no nodes are selected
		# check which edges it crosses
		return self.add_edges_between_two_points(x1, y1, x2, y2)


	def add_node_collapsing_edge(self, x, y):

		'''
		adds a node and collapses closest edge into two edges

		'''

		# for first point find closest edge
		cell_id = self.labeled_image[int(np.round(y)), int(np.round(x))]
		candidate_edges = self.get_cell(cell_id).edges
		closest_edge, min_dist = None, float('Inf')
		for edge in candidate_edges:
			dist = utils.distance_from_point_to_line_segment(
				x, y,
				edge.node_a.x, edge.node_a.y,
				edge.node_b.x, edge.node_b.y,
			)
			if dist < min_dist:
				min_dist = dist
				closest_edge = edge

			# cells will be two cells on edge



		# create node at intersection point
		new_node = Node(
			x=x, 
			y=y, 
			cells=[cell for cell in closest_edge.cells], 
			local_id=-1,
			timepoint=self,
			configs=self.configs
		)

		self.add_node(new_node)


		# create two new edges that split up node
		edge_a = Edge(
			node_a=closest_edge.node_a, 
			node_b=new_node, 
			cells=[cell for cell in closest_edge.cells],
			local_id=-1, 
			timepoint=self, 
			configs=self.configs
		)
		self.add_edge(edge_a)

		edge_b = Edge(
			node_a=closest_edge.node_b, 
			node_b=new_node, 
			cells=[cell for cell in closest_edge.cells],
			local_id=-1, 
			timepoint=self, 
			configs=self.configs
		)
		self.add_edge(edge_b)

		# add edges to new node
		new_node.add_edges([edge_a, edge_b])

		# remove old edge from edges
		self.remove_edge(closest_edge)


		# cell modifications

		# remove edges from cells and add both new edges
		# also add new node to both cells
		for cell in closest_edge.cells:
		
		
			# remove edge to remove from cells
			cell.remove_edge(closest_edge)

			# add new edges to cells
			cell.add_edges([edge_a, edge_b])

			# add new node to cells
			cell.add_node(new_node)

		# node modifications

		# remove old edge from both nodes
		closest_edge.node_a.remove_edge(closest_edge)
		closest_edge.node_a.add_edge(edge_a)

		closest_edge.node_b.remove_edge(closest_edge)
		closest_edge.node_b.add_edge(edge_b)


		self.cells_modified()

		# update instance segmentation
		self.update_instance_segmentation_from_node_edge([cell.id for cell in closest_edge.cells])

		return new_node


	def closest_edge_to_point(self, x, y):

		'''
		given an x, y point finds closets edge

		'''

		# convert to pixel coordinates
		x, y = int(np.round(x)), int(np.round(y))

		# get cell id
		cell_id = self.labeled_image[y, x]

		# get all candidate edges which are edge of cell
		candidate_edges = self.get_cell(cell_id).edges

		# loop through candidate edges
		closest_edge, min_dist = None, float('Inf')
		for edge in candidate_edges:
			
			# compute distance between point and line segment
			dist = utils.distance_from_point_to_line_segment(
				x, y,
				edge.node_a.x, edge.node_a.y,
				edge.node_b.x, edge.node_b.y,
			)

			if dist < min_dist:
				min_dist = dist
				closest_edge = edge

		return closest_edge


	def add_edges_between_two_points(self, x1, y1, x2, y2):

		'''
		adds edges between two points

		'''


		# get edges that will be collapsed
		edge_a = self.closest_edge_to_point(x1, y1)
		edge_b = self.closest_edge_to_point(x2, y2)

		# cells without edges (e.g. isolated cells) dont have a closest edge
		if edge_a is None or edge_b is None:
			return False, 'endpoint is above a cell that has no edges'

		# dont collapse if edges are the same
		if edge_a == edge_b:
			return False,  'closest edge to both endpoints is the same',

		# make sure edges contain common cell
		common_cells = set(edge_a.cells).intersection(set(edge_b.cells))
		if len(common_cells) == 0:
			return False, 'closest edges do not share a common cell'

		# dont add edge if either have incomplete node-edge cells
		if edge_a.has_non_complete_node_edge_cell() or edge_b.has_non_complete_node_edge_cell():
			return False, 'either edge has incomplete node-edge cell'

		# both edges must have at least two cells
		if len(edge_a.cells) < 2 or len(edge_b.cells) < 2:
			return False, 'both edges must have at least 2 cells'

		# add node collapsing an edge for both points
		node_a = self.add_node_collapsing_edge(x1, y1)
		node_b = self.add_node_collapsing_edge(x2, y2)

		# add edge between nodes
		return self.add_edge_between_nodes(node_a, node_b)


	def add_edge_between_node_and_point(self, node, point):

		'''
		
		adds edge between node and point

		'''

		# dont add edge if closest edge to point is an
		# edge of the node
		x, y = point
		closest_edge = self.closest_edge_to_point(x,y)

		# cells without edges (e.g. isolated cells) dont have a closest edge
		if closest_edge is None:
			return False, 'endpoint is above a cell that has no edges'

		if closest_edge in node.edges:
			return False, 'endpoint of added edge too close to node'

		# make sure node and closest and closest edge share a common cell
		common_cells = set(node.cells).intersection(closest_edge.cells)
		if len(common_cells) == 0:
			return False, 'Node and closest edge do not share a common cell'

		# if edge has any non complete node-edge cell
		if closest_edge.has_non_complete_node_edge_cell():
			return False, 'edge has a non-complete node-edge cell'

		if node.has_non_complete_node_edge_cell():
			return False, 'node has a non-complete node-edge cell'

		# add node collapsing an edge
		new_node = self.add_node_collapsing_edge(x, y)
		
		# now run code to make edge between nodes
		return self.add_edge_between_nodes(node, new_node)


	def add_edge_between_nodes(self, node_a, node_b):

		'''
		creates edge between nodes

		'''

		# if nodes share an edge then dont add edge
		if node_a.shares_edge_with_node(node_b):
			return False, 'nodes already share an edge'

		# if nodes dont share a common cell than dont create edge
		common_cells = set(node_a.cells).intersection(set(node_b.cells))
		if len(common_cells) == 0:
			return False, 'nodes do not share a common cell'

		# get common cell
		common_cell = list(common_cells)[0]
		common_cell_id = common_cell.id

		# iterate around nodes to determine which nodes are in new cells
		nodes_in_order = common_cell.nodes_in_order()

		# need to start at node_a
		node_a_idx = nodes_in_order.index(node_a)
		idx = node_a_idx
		cell_a_nodes, cell_b_nodes = [], []
		state = 0
		for _ in nodes_in_order:

			node = nodes_in_order[idx]

			# update state to add nodes to cell b
			if node == node_b:
				state = 1
				cell_a_nodes.append(node_b)

			if state == 0:
				cell_a_nodes.append(node)
			else:
				cell_b_nodes.append(node)

			if idx == (len(nodes_in_order)-1):
				idx = 0
			else:
				idx += 1

		cell_b_nodes.append(node_a)

		# create new edge
		edge = Edge(
			node_a=node_a, 
			node_b=node_b, 
			cells=[], 
			local_id=-1, 
			timepoint=self, 
			configs=self.configs
		)

		# append new edge to timepoints edges
		self.add_edge(edge)

	
		# create two new cells
		cell_a = Cell(
			coords=None,
			timepoint=self,
			configs=self.configs,
			local_id=-1
		)

		cell_b = Cell(
			coords=None,
			timepoint=self,
			configs=self.configs,
			local_id=-2,
		)


		# modify node attributes

		# for the two nodes used to make the edge add the new edge
		node_a.edges.append(edge)
		node_b.edges.append(edge)

		# for all the nodes remove the common cell and add the new cell
		for node in cell_a_nodes:
			node.cells = [cell for cell in node.cells if cell != common_cell]
			node.cells.append(cell_a)

	
		for node in cell_b_nodes:
			node.cells = [cell for cell in node.cells if cell != common_cell]
			node.cells.append(cell_b)

		# modify edge attributes

		#set edges cells
		edge.cells = [cell_a, cell_b]


		# modify cell attributes

		# set cells nodes 
		cell_a.nodes = cell_a_nodes
		cell_b.nodes = cell_b_nodes

		# new edge is a part of both cells
		cell_a.edges.append(edge)
		cell_b.edges.append(edge)

		# iterate through all old edges and place in correct cell
		for edge in common_cell.edges:
			if edge.node_a in cell_a.nodes and edge.node_b in cell_a.nodes:
				cell_a.edges.append(edge)
			else:
				cell_b.edges.append(edge)

			# remove old cell from edge
			edge.remove_cell(common_cell)

			# add new cell to edge
			if (edge.node_a in cell_a.nodes) and (edge.node_b in cell_a.nodes):
				edge.add_cell(cell_a)
			else:
				edge.add_cell(cell_b)


		# get all pixels that were part of old cell
		modified_cells_mask = self.to_standard_image(cell_ids=[common_cell_id], binary=True).astype(bool)
		
		# get pixel mask for cell a
		cell_a_mask = cell_a.polygon_pixel_mask()

		# get masks and coords for cells
		cell_a_mask = cell_a_mask & modified_cells_mask
		cell_b_mask = ~cell_a_mask & modified_cells_mask

		# largest component in cell b mask and only assign that
		# component to cell b
		labels, _= label(cell_b_mask, structure=np.ones((3,3)))
		largest_component_id, largest_component_size = -1, -1
		for i in range(1, labels.max()+1):
			component_size = np.sum(labels == i)
			if component_size > largest_component_size:
				largest_component_id = i
				largest_component_size = component_size
		cell_b_mask = (labels == largest_component_id)

		# pick up extra pixels for cell a mask
		cell_a_mask = ~cell_b_mask & modified_cells_mask

		cell_a_coords = utils.coords_from_image(cell_a_mask)
		cell_b_coords = utils.coords_from_image(cell_b_mask)

		# set coords for cells
		cell_a.coords = cell_a_coords
		cell_b.coords = cell_b_coords

		# remove old cell and add new cells
		self.remove_cell(common_cell)
		self.add_cell(cell_a)
		self.add_cell(cell_b)

		# call modified
		self.cells_modified()

		# just compute colors for new cells
		cell_a.compute_color()
		cell_b.compute_color()

		return True, 'success'


	def save_node_edge_segmentation(self):

		'''
		saves node-edge dictionary 

		'''

		print(f'save node-edge segmentation - timepoint {self.id}')

		# get node-edge directory
		node_edge_dir = join(
			self.configs['data_specs']['working_directory'], 
			'node_edge'
		)

		# create directory
		if not exists(node_edge_dir):
			mkdir(node_edge_dir)

		
		# save node centroids and cell ids
		cell_ids, node_centroids, node_ids = [], [], []
		for node_id, node in self.nodes.items():
			node_ids.append(node_id)
			cell_ids.append(node.cell_ids())
			node_centroids.append([node.x, node.y])

		node_dict = {
			'node ids': node_ids,
			'cell ids': cell_ids, 
			'node centroids': node_centroids
		}

		# save edges
		edge_cell_ids, edge_node_ids, edge_ids = [], [], []
		for edge_id, edge in self.edges.items():
			edge_cell_ids.append(edge.cell_ids())
			edge_node_ids.append([edge.node_a.id, edge.node_b.id])
			edge_ids.append(edge_id)

		edge_dict = {'cell ids': edge_cell_ids, 'edge node ids': edge_node_ids, 'edge ids': edge_ids}

		# create output dictionary
		out_dict = {
			'nodes': node_dict,
			'edges': edge_dict
		}

		# save dictionary to directory
		# get directory 
		node_edge_dir = join(self.configs['data_specs']['working_directory'], 'node_edge')
		with open(join(node_edge_dir, f't{self.id}.pkl'), 'wb') as f:
			pickle.dump(out_dict, f)

		
	def save_instance_segmentation(self, path):

		'''
		saves instance segmentation

		'''

		print(f'save instance segmentation - timepoints {self.id}')

		# get full path
		full_path = join(
			path,
			f't{self.id}.tif'
		)

		# save
		tif.imwrite(
			full_path,
			self.labeled_image.astype(np.uint16),
			imagej=True
		)


	def update_instance_and_binary_segmentation_after_node_edge_correction(self, cell_ids):

		'''
		update instance and binary segmentation
	
		'''

			
		# update instance segmentation from the node-edge segmentation
		self.update_instance_segmentation_from_node_edge(
			cell_ids=cell_ids
		)

		# cells are modified so restore cell coordinates
		self.cells_modified()

		# save instance segmentation
		self.save_instance_segmentation(
			path=join(self.configs['data_specs']['working_directory'], 'instance_segmentation')
		)

		# update binary segmentation from instance segmentation
		self.update_binary_segmentation(
			to_skeletonize=True,
			affected_cell_ids=cell_ids
		)


	def update_instance_segmentation_from_node_edge(self, cell_ids):

		'''
		updates instance segmentation from node-edge for certain cells

		'''

		print(f'update instance segmentation from node-edge segmentation - timepoint {self.id}')
	
		# create mask for pixels in cell ids
		modified_cells_mask = self.to_standard_image(cell_ids=cell_ids, binary=True).astype(bool)
		interior_cells_polygon_mask = np.zeros_like(self.labeled_image).astype(bool)
		interior_cell_areas_before, interior_cell_areas_after = [], []

		# iterate through modified cells to modify instance segmentation
		for cell_id in cell_ids:

			# get cell
			cell = self.get_cell(cell_id)

			# if not full node-edge then continue
			if not cell.is_complete_node_edge_cell():
				continue

			# append areas
			interior_cell_areas_before.append(cell.area('instance', 'pixels'))

			# get nodes/vertices of cell in CCW/CW order
			vertices = cell.nodes_in_order()

			# get create np apply of all vertices
			vertices = [(np.round(node.x), np.round(node.y)) for node in vertices]

			# create mask for polygon of cell
			img = Image.new('L', (self.timepoint_width, self.timepoint_height), 0)
			ImageDraw.Draw(img).polygon(vertices, outline=1, fill=1)
			cell_mask = np.array(img) > 0
			
			# only change pixels in both cell mask and previously a part of cells
			cell_mask = cell_mask & modified_cells_mask
			interior_cells_polygon_mask = interior_cells_polygon_mask | cell_mask
			interior_cell_areas_after.append(np.sum(cell_mask))

			# set mask to cell id
			self.labeled_image[cell_mask] = cell_id

		# update all cell coords and border coords
		self.update_cell_coords_and_border_coords()

		# fix for if there are any exterior cells
		exterior_cell_ids = [cell_id for cell_id in cell_ids if self.get_cell(cell_id).is_exterior_cell()]
		#interior_cell_size_decreased = np.any(np.array(interior_cell_areas_after) < np.array(interior_cell_areas_before))

		# only do this if interior cells got smaller
		if len(exterior_cell_ids) > 0:

			# get all pixels that are not inside new interior cell polygons and not in non modified cell
			# but are in part of an interior cell in the labeled image
			interior_cell_ids = set(cell_ids).difference(set(exterior_cell_ids))
			interior_cells_labeled_mask = self.to_standard_image(cell_ids=interior_cell_ids, binary=True).astype(bool)

			pixels_to_fill_mask = ~interior_cells_polygon_mask & interior_cells_labeled_mask
	
			# might be more than one connected component so get largest
			labels, _= label(pixels_to_fill_mask, structure=np.ones((3,3)))
			largest_component_id, largest_component_size = -1, -1
			for i in range(1, labels.max()+1):
				component_size = np.sum(labels == i)
				if component_size > largest_component_size:
					largest_component_id = i
					largest_component_size = component_size

			if largest_component_size > 1:
				# get largest component
				pixels_to_fill_mask = (labels == largest_component_id)

				# compute distances to all border pixels in exterior cells
				pixels_to_fill = utils.coords_from_image(pixels_to_fill_mask)

				# make sure at least one pixel in component is adjacent
				flag = False
				for pixel in pixels_to_fill:
					x, y = pixel
					local_flag = np.any(np.in1d(self.labeled_image[y-1:y+2, x-1:x+2], exterior_cell_ids))
					if local_flag:
						flag=True
						break

				if flag:
					# create exterior cells border coords
					border_coords = np.empty(shape=(0,2))
					border_coord_ids = []
					for exterior_cell_id in exterior_cell_ids:
						border_coords = np.vstack((border_coords, self.get_cell(exterior_cell_id).border_coords))
						border_coord_ids += [exterior_cell_id] * len(self.get_cell(exterior_cell_id).border_coords)

					# iterate through all pixels to fill and find closest exterior cell
					for pixel_to_fill in pixels_to_fill:
						pairwise = pairwise_distances(pixel_to_fill.reshape(1, -1),  border_coords)
						min_idx = np.argmin(pairwise)
						self.labeled_image[pixel_to_fill[1], pixel_to_fill[0]] = border_coord_ids[min_idx]

					# update all cell coords and border coords
					self.update_cell_coords_and_border_coords()


	def remove_cell(self, cell):

		'''
		remove cell

		'''

		# make sure cell exists
		if cell.id not in self.cells:
			return

		del self.cells[cell.id]

	def remove_edge(self, edge):

		'''
		remove edge

		'''

		# make sure edge exists
		if edge.id not in self.edges:
			return

		del self.edges[edge.id]

		# remove from cells
		for cell in edge.cells:
			cell.remove_edge(edge)

	def remove_node(self, node):

		'''
		remove node

		'''

		# make sure node exists
		if node.id not in self.nodes:
			return

		# delete node from timepoint list
		del self.nodes[node.id]

		# remove from cells
		for cell in node.cells:
			cell.remove_node(node)


	def remove_edges(self, edges):

		'''
		remove edges

		'''

		for edge in edges:
			self.remove_edge(edge)

	def remove_nodes(self, nodes):

		'''
		remove edges

		'''

		for node in nodes:
			self.remove_node(node)


	def add_cell(self, cell):

		'''
		add cell

		'''

		# get next cell id
		cell_id = self.next_availale_cell_id()

		# set cell id
		cell.id = cell_id

		# add cell to dict
		self.cells[cell_id] = cell


	def add_edge(self, edge):

		'''
		add edge

		'''

		# get next edge id
		edge_id = self.next_availale_edge_id()

		# set edge id
		edge.id = edge_id

		# add edge
		self.edges[edge_id] = edge


	def add_node(self, node):

		'''
		add node

		'''

		# get next node id
		node_id = self.next_availale_node_id()

		# set node id
		node.id = node_id

		# add nodes to dict
		self.nodes[node_id] = node
		


	def next_availale_cell_id(self):

		'''
		next available cell id

		'''

		return max(self.cells.keys()) + 1


	def next_availale_edge_id(self):

		'''
		next available node id

		'''

		return max(self.edges.keys()) + 1


	def next_availale_node_id(self):

		'''
		next available node id

		'''

		return max(self.nodes.keys()) + 1


	def delete_extra_node(self, node_id):

		'''
		remove node

		'''

		# get node
		node_to_delete = self.get_node(node_id)

		# only allow removing nodes with exactly 2 edges
		if node_to_delete.num_edges() != 2:
			return False, f'Node must have exactly 2 edges but has {node_to_delete.num_edges()}!'


		# remove node from timepoint
		self.remove_node(node_to_delete)

		# remove all nodes edges from timepoint
		self.remove_edges(node_to_delete.edges)

		# make sure edges removed are not part of any node
		for edge in node_to_delete.edges:
			edge.node_a.remove_edge(edge)
			edge.node_b.remove_edge(edge)

		# save node dict 
		self.save_node_edge_segmentation()

		return True, 'successful'




	def delete_edge(self, edge_id):

		'''
		removes an edge

		'''

		# dont allow deletion of

		# get edge
		edge_to_delete = self.get_edge(edge_id)

		# dont allow edge to be deleted if any of its
		# cells are not complete
		for cell in edge_to_delete.cells:
			if not cell.is_complete_node_edge_cell():
				return False, f'edge has adjacent local cell {cell.id} with incomplete node-edge representation.'

		# case where edge only has one cell
		if len(edge_to_delete.cells) == 1:
			return False, 'Edge only has one cell.'

		# remove edge from timepoint
		self.remove_edge(edge_to_delete)

		# remove cell
		cell_a, cell_b = edge_to_delete.cells
		
		# create new cell
		cell_new = Cell(
			coords=None,
			timepoint=self,
			configs=self.configs
		)

		# add new cell
		self.add_cell(cell_new)

		# get nodes of edge
		node_a, node_b = edge_to_delete.node_a, edge_to_delete.node_b


		# add nodes to new cell
		new_cell_nodes = list(set(cell_a.nodes + cell_b.nodes))
		cell_new.add_nodes(new_cell_nodes)

		# add edges to new cell
		new_cell_edges = cell_a.edges + cell_b.edges
		new_cell_edges = list(set([edge for edge in new_cell_edges if edge != edge_to_delete]))
		cell_new.add_edges(new_cell_edges)

		# modified cell ids to update instance segmentation
		modified_cells = []

		# for both nodes remove node and create edge
		for node in [node_a, node_b]:

			# dont do anything if not tri cellular node
			if not node.is_tri_cellular_node():
				continue

			# dont do anything if node only has two cells
			if len(node.cells) < 3:
				continue

			# remove the node
			self.remove_node(node)

			# remove incident edges from node a
			incident_edges = [e for e in node.edges if e != edge_to_delete]
			edge_a, edge_b = incident_edges
			self.remove_edges(incident_edges)

			# get other nodes of edges removed
			node1 = edge_a.node_a if edge_a.node_a != node else edge_a.node_b
			node2 = edge_b.node_a if edge_b.node_a != node else edge_b.node_b


			# get other cell
			common_cells = set(edge_a.cells).intersection(set(edge_b.cells))

			cell_c = list(common_cells)[0]

			# append to modified cells
			modified_cells.append(cell_c)

			# create new edge
			edge_new = Edge(
				node_a=node1, 
				node_b=node2, 
				cells=[cell_new, cell_c], 
				local_id=-1, 
				timepoint=self, 
				configs=self.configs
			)

			# add edge to timepoint
			self.add_edge(edge_new)

			# add new edge to nodes and remove old edge
			node1.remove_edge(edge_a)
			node2.remove_edge(edge_b)
			node1.add_edge(edge_new)
			node2.add_edge(edge_new)

			# remove old cells from nodes
			node1.remove_cell(cell_a)
			node2.remove_cell(cell_b)

			# add new cell to nodes
			node1.add_cell(cell_new)
			node2.add_cell(cell_new)

			# remove node, edges, and cells from other cell
			cell_c.remove_node(node)
			cell_c.remove_edge(edge_a)
			cell_c.remove_edge(edge_b)
	
			# add edge and new cell to other cell
			if edge_new not in cell_c.edges:
				cell_c.add_edge(edge_new)

			# add nodes and edges to new cells
			if edge_new not in cell_new.edges:
				cell_new.add_edge(edge_new)

			# remove edges from new cell
			cell_new.remove_edge(edge_a)
			cell_new.remove_edge(edge_b)

			# remove node from new cell
			cell_new.remove_node(node)

			# remove edge from node
			node.remove_edge(edge_to_delete)

		# remove edges from nodes
		node_a.remove_edge(edge_to_delete)
		node_b.remove_edge(edge_to_delete)

		# if both are not tri cellular
		if len(modified_cells) == 0:
			cell_new.coords = np.vstack((cell_a.coords, cell_b.coords))

		else:

			# update instance segmentation
			for idx, modified_cell in enumerate(modified_cells):

				# get other modified cell
				cell_other = modified_cell

				# get all pixels that were part of affected cells

				if idx == 0:
					modified_cells_mask = self.to_standard_image(
						cell_ids=[cell_a.id, cell_b.id, cell_other.id], 
						binary=True
					).astype(bool)
				else:
					modified_cells_mask = self.to_standard_image(
						cell_ids=[cell_new.id, cell_other.id], 
						binary=True
					).astype(bool)

				# get pixel mask for the new cell
				cell_new_mask = cell_new.polygon_pixel_mask()

				# get masks and coords for 
				cell_new_mask = cell_new_mask & modified_cells_mask
				cell_other_mask = ~cell_new_mask & modified_cells_mask

				# get largest connected component in cell c mask
				cell_other_mask = utils.connected_component_mask(
					mask=cell_other_mask,
					structure=None,
					largest_component_only=True
				)

				# pick up extra pixels for cell a mask
				cell_new_mask = ~cell_other_mask & modified_cells_mask

				cell_new_coords = utils.coords_from_image(cell_new_mask)
				cell_other_coords = utils.coords_from_image(cell_other_mask)

				# set coords for cells
				cell_new.coords = cell_new_coords
				cell_other.coords = cell_other_coords

		# all edges of a cell need to add cell and remove old cell
		for edge in cell_new.edges:
			edge.remove_cell(cell_a)
			edge.remove_cell(cell_b)
			if cell_new not in edge.cells:
				edge.add_cell(cell_new)


		# all nodes of cell need to add cell and remove old cell
		for node in cell_new.nodes:
			node.remove_cell(cell_a)
			node.remove_cell(cell_b)
			if cell_new not in node.cells:
				node.add_cell(cell_new)


		# remove cells to delete
		# this needs to happen once regardless
		# of whether node is collapsed
		self.remove_cell(cell_a)
		self.remove_cell(cell_b)

		# cells modified
		self.cells_modified()

		# compute color
		cell_new.compute_color()

		# update all cell coords and border coords
		self.update_cell_coords_and_border_coords()

		return True, 'successful'


	def collapse_edge(
		self, 
		edge_id, 
		x, 
		y,
	):

		'''
		collapses edge into node, and return

		'''

		# get edge
		edge = self.get_edge(edge_id)

		# dont allow collapsed edge if only one cell
		if edge.num_cells() != 2:
			return False, f'edge must have 2 cells but has {edge.num_cells()}', None

		# if edge contains a cell that has 3 edges then
		# don't allow collapse
		for cell in edge.cells:
			if len(cell.edges) == 3:
				return False, f'edge contains local cell {cell.id} which has exactly 3 edges', None

		# dont collapse edge if one cells is not complete node-edge cell
		for cell in edge.cells:
			if not cell.is_complete_node_edge_cell():
				return False, f'edge contains local cell {cell.id} with incomplete node-edge segmentation', None

		# get nodes of edge to be removed
		node_a, node_b = edge.node_a, edge.node_b

		# dont allow collapse if either node has any non complete cell
		if node_a.has_non_complete_node_edge_cell() or node_b.has_non_complete_node_edge_cell():
			return False, f'edge has local node {node_a.id if node_a.has_non_complete_node_edge_cell() else node_b.id} with incomplete node-edge cell', None

		# dont collapse if either node only has 2 cells
		if node_a.num_cells() == 2 or node_b.num_cells() == 2:
			return False, f'edge has local node {node_a.id if node_a.num_cells() == 2 else node_b.id} with only 2 cells', None

		# create new node at point (x,y)
		# cells will just be union of two cell sets
		# local id can be set to -1 and will be modified later
		node_mid = Node(
			x=x,
			y=y,
			cells=list(set(node_a.cells + node_b.cells)),
			local_id=-1,
			timepoint=self,
			configs=self.configs
		)

		# iterate through all of nodes cells
		for cell in node_mid.cells:

			# remove both node from this cells nodes list
			cell.nodes = [node for node in cell.nodes if node not in [node_a, node_b]]

			# add new node to this cells node list
			cell.nodes.append(node_mid)

			# remove edge from cells edge list
			cell.edges = [e for e in cell.edges if e != edge]

			# change all cells edge references to new node if needed
			# also add edges to new nodes edges
			for e in cell.edges:
				if e.node_a in [node_a, node_b]:
					e.node_a = node_mid
					node_mid.edges.append(e)

				if e.node_b in [node_a , node_b]:
					e.node_b = node_mid
					node_mid.edges.append(e)

		# remove edge from timepoint
		self.remove_edge(edge)

		# remove nodes
		self.remove_node(node_a)
		self.remove_node(node_b)
	
		# add new node
		self.add_node(node_mid)

		return True, 'success', node_mid.cell_ids()



	def cells_modified(self):

		'''
		when cells dict is modified need to recompute things

		'''

		self.labeled_image = self.to_standard_image()
		self.compute_border_coords()


	def move_node(self, node_id, new_x, new_y):

		'''
		node was moved so update node

		'''

		# get node
		node = self.get_node(node_id)

		# dont allow node to move if only one edge
		if len(node.edges) == 1:
			return False, 'node has only one edge', None

		# dont move if only one cell
		if len(node.cells) == 1:
			return False, f'node has only one cell: local cell {node.cells[0].id}', None

		# dont alow if three cell vertex and two cells arent complete
		if len(node.cells) == 3 and sum([not cell.is_complete_node_edge_cell() for cell in node.cells]) >= 2:
			return False, f'node has 3 cells, and local cells {[cell.id for cell in node.cells if not cell.is_complete_node_edge_cell()]} do not have complete node-edge representation', None

		if len(node.cells) == 2:
			return False, f'node has only 2 cells: local cells {[cell.id for cell in node.cells]}', None

		# dont allow if any cell is not complete
		if sum([not cell.is_complete_node_edge_cell() for cell in node.cells]) > 0:
			return False, f'node has local cell(s) {[cell.id for cell in node.cells if not cell.is_complete_node_edge_cell()]} that do not have a complete node-edge representation', None

		# make sure node is within bounds of image
		row, col = int(np.round(new_y)), int(np.round(new_x))

		# dont allow node to move outside the image bounds
		height, width = self.labeled_image.shape
		if not (0 <= row < height and 0 <= col < width):
		    return False, 'node moved outside of image bounds', None


		# dont move if moved to a cell that doesnt share node
		cell_id = self.labeled_image[int(np.round(new_y)), int(np.round(new_x))]

		# dont allow node to move onto background
		if cell_id == 0:
			return False, 'node is moving onto background', None

		cell = self.get_cell(cell_id)
		if cell not in node.cells:
			return False, f'node is moving to local cell {cell.id} that is not in the original node\'s local cells {[cell.id for cell in node.cells]}', None

		# change position of node
		node.x = new_x
		node.y = new_y

		# get affected cell ids
		affected_cell_ids = node.cell_ids()

		return True, 'success', affected_cell_ids


	def compute_border_coords(self):

		'''
		computes border pixels of all cells in timepoint
		using vectorized operations

		'''

		# create windows using strides
		# this creates an array that is (row, col, 3, 3)
		# where for each pixel in the image we have the 3x3 window 
		window_size = 3
		windows = utils.strided_windows(
			array=self.labeled_image,
			stride=1,
			window_size=window_size,
			padding_method='zeros'
		)
	
		# computes border mask
		border_mask = utils.compute_border_mask(windows, self.labeled_image)

		# iterate through all cells
		# and extract border coords
		for cell_id, cell in self.cells.items():

			# get all cell coordinates
			x, y = cell.coords[:,0], cell.coords[:,1]

			# get mask for border coords
			cell_border_mask = border_mask[y, x]

			# get border coords
			cell.border_coords = cell.coords[cell_border_mask].copy()


	def initialize_from_instance_segmentation(self):

		'''
		initializes cells from instance segmentation

		'''

		# labeled image is just the segmented timepoint array
		self.labeled_image = self.segmented_timepoint_array.copy()

		# dictionary to hold cells
		self.cells = {}

		# get coords for all cells
		cell_coords = utils.coords_from_image_batch(self.labeled_image)

		# iterate through unique labels
		for cell_id in np.unique(self.labeled_image):

			# skip values of 0 (background)
			if cell_id == 0:
				continue
		
			# reshape coords
			coords = np.hstack((
				cell_coords[cell_id][1].reshape(-1,1),
				cell_coords[cell_id][0].reshape(-1,1),
			))

			# create cell object and append to cells list
			cell = Cell(
				coords=coords,
				timepoint=self,
				configs=self.configs,
				local_id=int(cell_id)
			)
				
			# append cells to dictionary
			self.cells[int(cell_id)] = cell

		# recompute border coords
		self.compute_border_coords()


	def update_binary_segmentation(
		self,
		affected_cell_ids=None,
		ignore_previous_binary_segmentation=False,
		to_skeletonize=False
	):

		'''
		update binary segmentation after correction

		'''

		print(f'update binary segmentation - timepoint {self.id}')

		# Compute 2-pixel thick binary segmentation from the
		# cell boundaries. This will be 2-pixel thick where cells meet
		# and one pixel thick where cells are bordered by background
		cell_borders_binary_segmentation = self.to_standard_image(
			binary=True,
			borders=True,
			display_global_ids=False,
			to_skeletonize=False
		)

		# if for affected cells then create a mask for them
		# from the node-edge segmentation
		if affected_cell_ids is not None:
			
			# created affected cells binary segmentation from node-edge
			affected_cells_borders_binary_segmentation = self.node_edge_segmentation_to_binary_segmentation(
				cell_ids=affected_cell_ids
			)

			# convert to mask
			affected_cells_borders_binary_segmentation_mask = affected_cells_borders_binary_segmentation > 0


		# dont just replace the binary segmentation
		# take the current binary segmentation and just remove pixels
		# in the current binary segmentation that are not in the 
		# if no binary segmentation is provided then just use the
		# cell borders binary segmentation
		if self.binary_segmentation is None or ignore_previous_binary_segmentation:
			updated_binary_segmentation = cell_borders_binary_segmentation
		else:

			# get binary segmentation for timepoint
			binary_segmentation_timepoint = self.binary_segmentation.copy()

			# if affected cells, include them in the binary segmentation
			if affected_cell_ids is not None:
				binary_segmentation_timepoint[affected_cells_borders_binary_segmentation_mask] = 1

			# create mask for pixels in two pixel thick binary segmentation
			cell_borders_binary_segmentation_mask = cell_borders_binary_segmentation > 0

			# remove any pixels in binary segmentation that are not in mask
			# this ensure that binary segmentation still aligns to cell boundaries
			# removing random pixels, but keeping the drawn binary segmentation
			binary_segmentation_timepoint[~cell_borders_binary_segmentation_mask] = 0

			# use as the updated binary segmentation
			updated_binary_segmentation = binary_segmentation_timepoint


		# skeletonize
		if to_skeletonize:
			updated_binary_segmentation = skeletonize(updated_binary_segmentation)

		# store the binary segmentation in timepoint object
		self.binary_segmentation = updated_binary_segmentation.copy().astype(bool)

		# store the binary segmentation in time series object
		self.time_series.binary_segmentation[self.id-1] = updated_binary_segmentation.copy().astype(bool)

		# save the binary segmentation
		self.save_binary_segmentation()



	def save_binary_segmentation(self):

		'''
		save binary segmentation

		'''

		print(f'save binary segmentation - timepoint {self.id}')


		# create output directory 
		out_dir_path = join(
			self.configs['data_specs']['working_directory'], 
			'binary_segmentation'
		)

		if not exists(out_dir_path):
			mkdir(out_dir_path)

		# get binary segmentation and copy
		binary_seg_timepoint = self.binary_segmentation.copy().astype(np.uint8)

		# make sure has value 255 for display
		binary_seg_timepoint[binary_seg_timepoint > 0] = 255

		# get binary segmentation path
		binary_segmentation_path = join(
			out_dir_path,
			f't{self.id}.tif'
		)
	
		# save binary segmentation
		tif.imwrite(
			binary_segmentation_path, 
			binary_seg_timepoint, 
			imagej=True
		)


	
	def update_cell_coords_from_instance_segmentation(self):

		'''
		updates each cells stored coordinates from the instance segmentation (labeled)

		'''

		# update cell coordinates
		h, w = self.labeled_image.shape

		# flatten image
		flattened_instance_seg = self.labeled_image.ravel()

		# get array of all the possible coordinates
		coords = np.column_stack(np.unravel_index(np.arange(h*w), (h, w)))

		# get the index order for increasing instance seg values
		# then sort both the flattened instance segmentation and
		# the coordinates by this order of increasing cell id
		order = np.argsort(flattened_instance_seg)
		flattened_instance_seg_sorted = flattened_instance_seg[order]
		coords_sorted = coords[order]

		# get all possible unique cell ids in instance seg
		# and also return the first index of each in the sorted 
		unique_labels, start_indices = np.unique(flattened_instance_seg_sorted, return_index=True)

		# get the end indices
		end_indices = np.append(start_indices[1:], len(flattened_instance_seg_sorted))

		# iterate through unique cells
		for cell_id, start_index, end_index in zip(unique_labels, start_indices, end_indices):

			# ignore invalid cell ids
			if cell_id not in self.cells:
				continue

			# get coords and swap columns so x, y
			cell_coords = coords_sorted[start_index:end_index]
			cell_coords = cell_coords[:, [1,0]]

			# store the coordinates
			self.cells[cell_id].coords = cell_coords



	def update_cell_coords_and_border_coords(self):

		'''
		re updates coords and border coords from labeled image

		'''

		# update cell coords from instance segmentation
		self.update_cell_coords_from_instance_segmentation()

		# compute border coords
		self.compute_border_coords()




	def iou_matrix(self, timepoint_other, all_pairwise=True):

		'''
		computes matrix of all pairwise ious between this timepoint 
		and another timepoint

		'''

		# create matrix to store iou values
		# nrows and ncols will be one greater than number of cells
		# initialize with all -1
		iou_matrix = np.full((self.num_cells()+1, timepoint_other.num_cells()+1), -1).astype(float)

		# compute all pairwise ious 
		for cell_id, cell in self.cells.items():

			if all_pairwise:
				timepoint_other_cells = timepoint_other.cells
			else:

				# dont compute iou with all other cells which takes too long 
				# only compute with adjacent of cell with same location

				# get all adjacent cell ids, including current cell
				cur_adj_ids = [cell.id] + cell.adjacent_cell_ids
		
				# get all coordinates
				cur_adj_coords = [self.get_cell(cell_id).coords for cell_id in cur_adj_ids]

				# get ids in other image labeled image
				timepoint_other_ids = [np.unique(timepoint_other.labeled_image[coords[:,1], coords[:,0]]) for coords in cur_adj_coords]
				timepoint_other_ids = np.unique(np.concatenate(timepoint_other_ids))
				timepoint_other_ids = timepoint_other_ids[timepoint_other_ids != 0]
				timepoint_other_cells = [timepoint_other.get_cell(id_) for id_ in timepoint_other_ids]

			for cell_other in timepoint_other_cells:
				iou_matrix[cell.id, cell_other.id] = cell.iou(cell_other)

		return iou_matrix

	def get_edge_cell_ids(self):

		'''
		returns ids of all edge cells

		'''

		return [cell_id for cell_id, cell in self.cells.items() if cell.is_adjacent_to_timepoint_edge()]

	def get_edges(self, edge_ids=None):

		'''
		gets edges from local ids

		'''

		# no node-edge computed for timepoint
		if self.edges is None:
			return []

		# if none then get all edges
		if edge_ids is None:
			return sorted(list(self.edges.values()), key=lambda edge: edge.id)

		# get edges
		edges = [self.get_edge(edge_id) for edge_id in sorted(edge_ids)]

		return edges

	def get_nodes(self, node_ids=None):

		'''
		gets nodes from local ids

		'''
		
		# no node-edge computed for timepoint
		if self.nodes is None:
			return []

		# if none then get all nodes
		if node_ids is None:
			return sorted(list(self.nodes.values()), key=lambda node: node.id)

		# get edges
		nodes = [self.get_node(node_id) for node_id in node_ids]

		return nodes



	def get_cells(self, cell_ids=None):

		'''
		gets cells from local ids

		'''
		
		# if none then get all cells
		if cell_ids is None:
			return sorted(list(self.cells.values()), key=lambda cell: cell.id)

		# get cells
		cells = [self.get_cell(cell_id) for cell_id in cell_ids]

		return cells


	def num_cells(self):

		'''
		returns number of cells in segmented timepoint

		'''

		return len(self.cells)

	def num_edges(self):

		'''
		returns number of edges in segmented timepoint

		'''

		return len(self.edges) if self.edges is not None else 0

	def num_nodes(self):

		'''
		returns number of nodes in segmented timepoint

		'''

		return len(self.nodes) if self.nodes is not None else 0


	
	def num_structures(self, structure_type):

		'''
		returns number of global specified structure
		'''

		if structure_type == 'cell': return self.num_cells()
		if structure_type == 'edge': return self.num_edges()
		if structure_type == 'node': return self.num_nodes()


	def get_cell(self, cell_id):

		'''
		- given a cell id return the corresponding cell object
		- cell id will be equal to the index in the cell array plus one
			- this is so the first cell will have an id of 1 
		'''

		if cell_id not in self.cells:
			return None

		return self.cells[cell_id]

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
	

	def is_structure_id_valid(self, structure_type, structure_id):

		'''
		checks if structure is valid

		'''


		if structure_type == 'cell':
			return structure_id in self.cells
		elif structure_type == 'edge':
			return (self.edges is not None) and (structure_id in self.edges)
		elif structure_type == 'node':
			return (self.nodes is not None) and (structure_id in self.nodes)


	def is_cell_id_valid(self, cell_id):

		'''
		checks if a cell id is valid

		'''

		return cell_id in self.cells
	

	def is_coord_valid(self, x, y):

		return (0 <= x < self.timepoint_width) and (0 <= y < self.timepoint_height)
	
	
	def global_cell_ids(self):

		'''
		return global ids of all cells in timepoint
		'''

		# get local cell ids
		cell_ids = self.cell_ids()

		# for every local cell id get global id
		global_ids = [self.get_cell(cell_id).global_id for cell_id in cell_ids]

		return global_ids


	def add_path(self, node_start, node_end, path_vertices):

		'''
		add path

		'''

		# get common cells of node
		common_cells = set(node_start.cells).intersection(set(node_end.cells))

		if len(common_cells) > 1:
			return False, f'more than 1 common cell: local cells {[cell.id for cell in common_cells]}'

		if len(common_cells) == 0:
			return False, 'no common cells between end points'

		# get common cell
		common_cell = list(common_cells)[0]

		# if cell is already completed then donly allow
		if common_cell.is_complete_node_edge_cell():
			return False, f'local cell {common_cell.id} is already a complete node-edge cell'

		# loop through path vertices and create edges and nodes
		node_a = node_start
		for i in range(len(path_vertices) + 1):

			# create node
			if i == len(path_vertices):
				node_b = node_end
			else:
				node_b = Node(
					x=path_vertices[i][0], 
					y=path_vertices[i][1], 
					cells=[common_cell], 
					local_id=-1,
					timepoint=self,
					configs=self.configs
				)

				# add node
				self.add_node(node_b)
				common_cell.add_node(node_b)

			# create edge
			edge = Edge(
				node_a=node_a, 
				node_b=node_b, 
				cells=[common_cell], 
				local_id=-1, 
				timepoint=self, 
				configs=self.configs
			)

			# add edge
			self.add_edge(edge)
			common_cell.add_edge(edge)

			# add edges to node
			node_a.add_edge(edge)
			node_b.add_edge(edge)

			# advance node a
			node_a = node_b

		# get prev cell coords
		cell_coords_before = common_cell.coords.copy()

		# update instance segmentation for cell
		vertices = common_cell.nodes_in_order()
		vertices = [(np.round(node.x), np.round(node.y)) for node in vertices]
		img = Image.new('L', (self.timepoint_width, self.timepoint_height), 0)
		ImageDraw.Draw(img).polygon(vertices, outline=1, fill=1)
		cell_mask = np.array(img) > 0


		# set mask to cell id
		common_cell.coords = utils.coords_from_image(cell_mask)
		self.labeled_image[self.labeled_image == common_cell.id] = 0
		self.labeled_image[cell_mask] = common_cell.id

		# iterate through pixels from old cells mask
		# and if they are now a zero see if you should change them
		# because they are bordering another cell
		labeled_image_copy = self.labeled_image.copy()
		for coord in cell_coords_before:
			x, y = coord

			# if didnt become zero dont process
			if labeled_image_copy[y, x] != 0:
				continue

			# get pixels in kernel around it
			pixels = labeled_image_copy[y-1:y+2, x-1:x+2]

			# remove 0 
			pixels = pixels[pixels != 0]

			if len(pixels) == 0:
				continue

			if np.all(pixels == common_cell.id):
				continue

			# assign to mode
			mode = np.argmax(np.bincount(pixels))
			self.labeled_image[y,x] = mode



		# update all cell coords and border coords
		self.update_cell_coords_and_border_coords()

		self.cells_modified()

		# save instance segmentation
		self.time_series.save_instance_segmentation()

	
		# save nodes
		self.save_node_edge_segmentation()

		return True, 'success'




	def num_adjacent_cells(self):

		num_adjacent_cells = [cell.num_adjacent_cells() for cell_id, cell in self.cells.items()]

		return num_adjacent_cells
	

	def compute_colors(self, color_diff_threshold=200):

		'''
		compute local color for all cells

		'''

		# iterate through all cells and compute color
		for cell_id, cell in self.cells.items():	

			# dont recompute colors for cells that have changed
			if self.prev_labeled_image is not None and cell_id in self.cell_ids_not_modified:
				continue

			# compute color for cell
			cell.compute_color(color_diff_threshold=color_diff_threshold)


	def compute_node_colors(
		self, 
		node_ids,
		color_diff_threshold=200, 
		iteration_limit=50
	):

		'''
		computes node colors based on local id

		'''

		# node color map that maps node ids to colors
		node_color_map = {}

		# iterate through edges
		for node_id in node_ids:

			# set random seed to id
			np.random.seed(node_id)

			# get node
			node = self.get_node(node_id)
		
			# get colors for all other incident edges
			adjacent_colors = []
			for edge in node.edges:
				for node in [edge.node_a, edge.node_b]:
					if node.id in node_color_map:
						adjacent_colors.append(node_color_map[node.id])


			# generate random color
			color = np.random.randint(low=0, high=256, size=3)

			# if no adjacent cells then just set color
			if len(adjacent_colors) == 0:
				node_color_map[node_id] = color
				continue


			# compute how different color is to adjacent colors
			is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
			iters=0

			# iterate until colors are different
			while not is_color_diff:

				# compute color
				color = np.random.randint(low=0, high=256, size=3)
				is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
				
				iters += 1
				
				# dont want to get stuck
				if iters > iteration_limit:
					break

			node_color_map[node_id] = color

		# normalize
		node_color_map = {local_id:color/255 for local_id, color in node_color_map.items()}

		return node_color_map



	def compute_exterior_cells(self):

		'''
		computes exterior cells which are cells that are either surrounded by 
		at least one background or image boundary pixel

		'''

		# background mask
		background = self.labeled_image <= 0

		# 8-connectivity structure
		structure = np.ones((3,3), dtype=bool)

		# dilate background
		dilated_bg = ndimage.binary_dilation(background, structure=structure)

		# pixels that are adjacent to background
		border_pixels = dilated_bg & (self.labeled_image > 0)

		# get labels touching background
		exterior_cells = set(np.unique(self.labeled_image[border_pixels]))

		# also include cells touching image edge
		border_labels = np.unique(np.concatenate([
			self.labeled_image[0,:],
			self.labeled_image[-1,:],
			self.labeled_image[:,0],
			self.labeled_image[:,-1]
		]))

		exterior_cells.update(border_labels[border_labels > 0])

		return exterior_cells


	def valid_image_bounds(self):

		'''
		first row, last row, first column and last column of the image that
		contain image data

		- registered images can be padded with rows and columns of zeros, which
		are not part of the image. a row or column is padding if it is zero in
		every channel and is outside of all rows or columns with data. zero
		rows or columns in the interior of the image are not padding
		- the bounds only depend on the raw image so are computed once
		- if there is no raw data, the bounds are the edges of the array

		'''

		bounds = getattr(self, '_valid_image_bounds', None)

		if bounds is not None:
			return bounds

		height, width = self.labeled_image.shape
		bounds = (0, height - 1, 0, width - 1)

		raw_data = self.time_series.raw_data

		if raw_data is not None:

			has_data = np.zeros((height, width), dtype=bool)

			for channel in range(1, raw_data.shape[0] + 1):

				raw_timepoint = self.raw_timepoint(channel=channel)

				if raw_timepoint is None or raw_timepoint.shape != has_data.shape:
					continue

				has_data |= (np.asarray(raw_timepoint) != 0)

			rows_with_data = np.flatnonzero(has_data.any(axis=1))
			columns_with_data = np.flatnonzero(has_data.any(axis=0))

			if len(rows_with_data) > 0 and len(columns_with_data) > 0:
				bounds = (rows_with_data[0], rows_with_data[-1], columns_with_data[0], columns_with_data[-1])

		self._valid_image_bounds = bounds

		return bounds


	def compute_image_border_cell_ids(self):

		'''
		ids of cells with at least one pixel on the image border, which is
		the first or last row or column of the image data, so rows and
		columns of zeros padding a registered image are not part of the image

		- unlike compute_exterior_cells, does not include cells that are
		only adjacent to background pixels

		'''

		first_row, last_row, first_column, last_column = self.valid_image_bounds()

		border_labels = np.unique(np.concatenate([
			self.labeled_image[first_row,:],
			self.labeled_image[last_row,:],
			self.labeled_image[:,first_column],
			self.labeled_image[:,last_column]
		]))

		return set(border_labels[border_labels > 0])


	def compute_exterior_node_ids(self, exterior_cell_ids=None):

		'''
		computes exterior node ids which are nodes with at least one exterior cell

		'''

		if exterior_cell_ids is None:
			exterior_cell_ids = self.compute_exterior_cells()

		exterior_cell_ids = set(exterior_cell_ids)

		return {
			node_id for node_id in self.node_ids()
			if not exterior_cell_ids.isdisjoint(self.get_node(node_id).cell_ids())
		}


	def compute_exterior_edge_ids(self, exterior_cell_ids=None):

		'''
		computes exterior edge ids which are edges with at least one exterior cell

		'''

		if exterior_cell_ids is None:
			exterior_cell_ids = self.compute_exterior_cells()

		exterior_cell_ids = set(exterior_cell_ids)

		return {
			edge_id for edge_id in self.edge_ids()
			if not exterior_cell_ids.isdisjoint(self.get_edge(edge_id).cell_ids())
		}


	def compute_edge_colors(
		self, 
		edge_ids,
		color_diff_threshold=200, 
		iteration_limit=50
	):

		'''
		computes edge colors based on local id

		'''

		# edge color map that maps edge ids to colors
		edge_color_map = {}


		# iterate through edges
		for edge_id in edge_ids:

			# set random seed to id
			np.random.seed(edge_id)

			# get edge
			edge = self.get_edge(edge_id)
		
			# get colors for all other incident edges
			adjacent_colors = []
			for node in [edge.node_a, edge.node_b]:
				for edge in node.edges:
					if edge.id in edge_color_map:
						adjacent_colors.append(edge_color_map[edge.id])


			# generate random color
			color = np.random.randint(low=0, high=256, size=3)

			# if no adjacent cells then just set color
			if len(adjacent_colors) == 0:
				edge_color_map[edge_id] = color
				continue


			# compute how different color is to adjacent colors
			is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
			iters=0

			# iterate until colors are different
			while not is_color_diff:

				# compute color
				color = np.random.randint(low=0, high=256, size=3)
				is_color_diff = np.all(np.abs(adjacent_colors - color).sum(axis=1)>color_diff_threshold) 
				
				iters += 1
				
				# dont want to get stuck
				if iters > iteration_limit:
					break

			edge_color_map[edge_id] = color

		# normalize
		edge_color_map = {local_id:color/255 for local_id, color in edge_color_map.items()}


		return edge_color_map


	def global_group_id_to_local_group_id(
		self,
		group_type, 
		group_size,
		global_group_id
	):

		''' 
		gets local group id

		'''

		local_group_id = self.time_series.global_group_id_to_local_group_id(
			group_type=group_type,
			timepoint_id=self.id, 
			global_group_id=global_group_id,
			group_size=group_size
		)

		if local_group_id == 0:
			return None

		return local_group_id

	def node_edge_segmentation_to_binary_segmentation(
		self,
		cell_ids
	):

		'''
		converts node-edge segmentation to binary segmentation

		'''

		# get empty timepoint of correct shape/type
		timepoint_image, im_type = self.make_timepoint_img(
			colorize=False, 
			dtype=np.uint16
		)

		# iterate through cell ids
		for cell_id in cell_ids:

			# get cell
			cell = self.get_cell(cell_id)

			# iterate through nodes
			for node in cell.nodes:
     		
     			# mark the node in the image
 				timepoint_image[int(np.round(node.y)), int(np.round(node.x))] = 1
			
			# iterate though edges
			for edge in cell.edges:

				# draw line
				cv2.line(
					timepoint_image, 
					(int(np.round(edge.node_a.x)), int(np.round(edge.node_a.y))), # start coords
					(int(np.round(edge.node_b.x)), int(np.round(edge.node_b.y))), # end coords
					1, # value 
					1 # thickness
				) 
			

		return timepoint_image





	def to_standard_image(
		self, 
		adjacent_cells=False,
		binary=False,
		borders=False,
		cell_ids='all', 
		centroid_radius=1,
		centroids=False,
		color='random',
		colorize=False,
		crop=False,
		display_global_ids=False,
		ignore_cell_pixels=False,
		ignore_cells_at_timepoint_edge=False,
		ignore_exterior_cells=False,
		increment_intensities=False,
		long_axes=False,
		neighbors=False,
		out_path_full=None,
		save=False,
		short_axes=False,
		dtype=None,
		cell_color=None,
		border_color=None,
		cell_neighbor_type='instance',
		to_skeletonize=False,
	):

		'''
		creates a segmented cell image from cell ids
			- cell ids should always be local timepoint cell ids 
		
		'''


		# get empty timepoint of correct shape/type
		timepoint_image, im_type = self.make_timepoint_img(colorize, dtype)

		# if cell ids is all then get all cell ids
		if isinstance(cell_ids, str) and cell_ids == 'all':
			cell_ids = self.cell_ids()

		# if cell ids is an integer then convert to set
		if isinstance(cell_ids, int):
			cell_ids = set([cell_ids])
			cell_id_type = 'local'

		# add neighbors to cell ids
		if neighbors:
			neighbor_cell_ids = set()
			for cell_id in cell_ids:
				cell = self.get_cell(cell_id)
				neighbor_cell_ids.add(cell_id)
				neighbor_cell_ids = neighbor_cell_ids.union(
					set(
						cell.compute_neighbor_cell_ids(
							source=cell_neighbor_type, 
							neighbors_min_adjacent_pixels=self.configs['instance_segmentation']['neighbors_min_adjacent_pixels']
						)
					)
				)
			cell_ids  = neighbor_cell_ids

		# add adjacent cell ids
		if adjacent_cells:
			adjacent_cell_ids = set()
			for cell_id in cell_ids:
				cell = self.get_cell(cell_id)
				adjacent_cell_ids.add(cell_id)
				adjacent_cell_ids = adjacent_cell_ids.union(set(cell.compute_adjacent_cell_ids()))
			cell_ids = adjacent_cell_ids

		# number of cells
		num_cells = self.time_series.num_cells() if self.time_series.tracking_exists() else self.num_cells()

		# for all cell ids to display
		for idx, cell_id in enumerate(cell_ids):
			
			# intensity multiplier for visualization
			intensity_multiplier = 0
		
			# make sure cell id is valid
			if not self.is_cell_id_valid(cell_id):
				continue

			# get cell
			cell = self.get_cell(cell_id)

			# ignore cells at timepoint edge
			if ignore_cells_at_timepoint_edge and cell.is_adjacent_to_timepoint_edge():
				continue

			# ignore exterior cells
			if ignore_exterior_cells and cell.is_exterior_cell():
				continue

			# get coordinates to display
			if borders:	
				x, y = cell.border_coords[:,0], cell.border_coords[:,1]	
			else:
				x, y = cell.coords[:,0], cell.coords[:,1]
				if hasattr(cell, 'border_coords'):
					x_border, y_border = cell.border_coords[:,0], cell.border_coords[:,1]	


			# set intensity to cell_id
			if not ignore_cell_pixels:
				# global ids selected
				if display_global_ids:

					if colorize:
						# random color
						if isinstance(color, str) and color == 'random':
							# check if global is valid
							# it may not be until tracking is re computed
							global_id = self.get_cell(cell_id).global_id
							if global_id in self.time_series.cells and self.time_series.cells[global_id].color is not None:
								timepoint_image[y,x] = self.time_series.cells[global_id].color
							# local color
							else:
								timepoint_image[y,x] = cell.color
						else:
							# specified color (rgb array)
							timepoint_image[y,x] = color
				
					else:
						if cell.global_id is not None:
							timepoint_image[y,x] = cell.global_id + (intensity_multiplier)*num_cells
						else: 
							timepoint_image[y,x] = (intensity_multiplier)*num_cells
				
				# local ids selected
				else:
					if colorize:
								
						# random by assigned color
						if isinstance(color, str) and color == 'random':
							if cell_color is not None:
								timepoint_image[y,x] = cell_color
							elif hasattr(cell, 'color'):
								timepoint_image[y,x] = cell.color
							else:
								timepoint_image[y,x] = cell.id

							if border_color is not None: 
								timepoint_image[y_border, x_border] = border_color

						# specified color (rgb array)
						else:
							timepoint_image[y,x] = color

					else:
						timepoint_image[y,x] = cell.id + (intensity_multiplier)*num_cells
				
				intensity_multiplier += 1

			# compute long axis coords and then use bresenham to
			# get entire long axis
			if long_axes:

				long_axis = cell.long_short_axis(
					segmentation_type=self.configs['instance_segmentation']['long_short_axes_segmentation_type'],
					axis='long',
					metric='endpoints'
				)
			
				# long axis is nan
				if isinstance(long_axis, float) and np.isnan(long_axis):
					continue

				cell_long_axis_coords = np.array(list(bresenham(*long_axis[0], *long_axis[1])))
		
				la_x, la_y = cell_long_axis_coords[:,0], cell_long_axis_coords[:,1]

				# get rid of pixels outside image bounds
				bounding_mask = (la_x < self.timepoint_width) & (la_x >= 0) & (la_y < self.timepoint_height) & (la_y >= 0)
				la_x = la_x[bounding_mask]
				la_y = la_y[bounding_mask]

				# magenta
				if colorize:
					timepoint_image[la_y, la_x] = np.array([255,0,255])
				else:
					timepoint_image[la_y, la_x] = cell_id + (intensity_multiplier)*num_cells
					intensity_multiplier += 1

			# compute short axis
			if short_axes:

				short_axis = cell.long_short_axis(
					segmentation_type=self.configs['instance_segmentation']['long_short_axes_segmentation_type'],
					axis='short',
					metric='endpoints'
				)

				# short axis is nan
				if isinstance(short_axis, float) and np.isnan(short_axis):
					continue

				cell_short_axis_coords = np.array(list(bresenham(*short_axis[0], *short_axis[1])))
				sa_x, sa_y = cell_short_axis_coords[:,0], cell_short_axis_coords[:,1]

				# get rid of pixels outside image bounds
				bounding_mask = (sa_x < self.timepoint_width) & (sa_x >= 0) & (sa_y < self.timepoint_height) & (sa_y >= 0)
				sa_x = sa_x[bounding_mask]
				sa_y = sa_y[bounding_mask]

				# lime
				if colorize:
					timepoint_image[sa_y, sa_x] = np.array([0,255,0])
				else:
					timepoint_image[sa_y, sa_x] = cell_id + (intensity_multiplier)*num_cells
					intensity_multiplier += 1

			# centroid
			if centroids:
				cx, cy = cell.centroid(pixel_coords=True)
				centroid_coords = utils.pixel_circle_coordinates(cx, cy, centroid_radius-1, self.timepoint_width, self.timepoint_height, method='custom')
				
				# display as white pixel
				if colorize:
					timepoint_image[centroid_coords[:,1], centroid_coords[:,0]] = np.array([255,255,255])
				else:
					timepoint_image[centroid_coords[:,1], centroid_coords[:,0]] = 2**16 - 1

		# array post-processing steps
		timepoint_image = self.extra_img_checks(timepoint_image, im_type, binary=binary, crop=crop, increment_intensities=increment_intensities, save=save, out_path_full=out_path_full)

		if to_skeletonize:
			timepoint_image = skeletonize(timepoint_image)

		return timepoint_image


	def to_metrics_image(
		self,
		metric_colormap_dict,
		colorize=False
	):

		'''
		creates a metric colormap image

		'''

		# create image
		if colorize:
			timepoint_image = np.full((self.timepoint_height, self.timepoint_width,3), np.nan)
		else:
			timepoint_image = np.full(self.segmented_timepoint_array.shape, np.nan)

		# iterate through cells
		for local_cell_id, color in metric_colormap_dict.items():
			
			# get cell
			local_cell = self.get_cell(local_cell_id)

			# get cell coordinates
			x, y = local_cell.coords[:,0], local_cell.coords[:,1]

			# assign color from color dictionary
			timepoint_image[y,x] = metric_colormap_dict[local_cell_id]

		return timepoint_image
	

	def compute_structure_colors(self, structure_type, structure_ids):

		'''
		compute structure colors

		'''

		if structure_type == 'edge':
			color_map = self.compute_edge_colors(edge_ids=structure_ids)
		elif structure_type == 'node':
			color_map = self.compute_node_colors(node_ids=structure_ids)

		return color_map


	def get_structure_colors(
		self,
		structure_type,
		structure_ids,
		colormap
	):

		'''
		gets structure colors

		'''

		# color dictionary that maps ids to colors
		color_dict = {}

		# color by metrics val dict
		if colormap == 'random':
			color_dict = self.compute_structure_colors(structure_type=structure_type, structure_ids=structure_ids)
		elif colormap ==  'grayscale':
			min_id, max_id = min(structure_ids), max(structure_ids)
			id_range = max_id - min_id + 1
			color_dict = {structure_id:np.full(3, (structure_id - min_id)/(id_range)) for structure_id in structure_ids}
		else:
			color_dict = {structure_id:color for structure_id in structure_ids}

		return color_dict


	def make_timepoint_img(self, colorize=True, dtype=None):

		'''
		makes empty array to store instance segmentation
		'''
		
		if colorize:
			timepoint_image = np.zeros((self.timepoint_height, self.timepoint_width,3))	
		else:
			timepoint_image = np.zeros(self.segmented_timepoint_array.shape)

		# compute image bit type and max val for image
		if dtype is None: im_type = np.uint16
		else: im_type = dtype
		timepoint_image = timepoint_image.astype(im_type)

		return timepoint_image, im_type
	

	def extra_img_checks(
		self, 
		timepoint_image,
		im_type=None,
		binary=False, 
		crop=False, 
		increment_intensities=False, 
		save=False,
		out_path_full=None
	):
		'''
		final processing steps for instance segmentation
		'''

		# make all signal 1
		if binary:
			timepoint_image = (timepoint_image > 0).astype(np.uint8)
			
		# crop to minimum size
		if crop:
			y, x = np.where(timepoint_image)
			timepoint_image = timepoint_image[y.min():y.max()+1,x.min():x.max()+1]

		# increment intensities from 1 -> ...
		if increment_intensities:
			timepoint_image_incremental = np.zeros_like(timepoint_image)
			unique_intensities = np.unique(timepoint_image)
			unique_intensities = unique_intensities[unique_intensities > 0]
			for i, val in enumerate(unique_intensities, start=1):
				timepoint_image_incremental[timepoint_image == val] = i
			timepoint_image = timepoint_image_incremental

		# save image
		if save:
			tif.imsave(
				out_path_full,
				timepoint_image.astype(im_type), 
				imagej=True
			)

		return timepoint_image

	def has_one_cell_edge(self):

		'''
		true if any edges has one cell

		'''

		if self.edges is None:
			return False


		return any([self.num_cells == 1 for edge_id, edge in self.edges.items()])



	def adjacent_cell_ids(self):

		return [cell.adjacent_cell_ids for cell_id, cell in self.cells.items()]
		

	def centroids(self, units):

		'''
		centroids for all cells

		'''

		return np.array([cell.centroid(units=units).tolist() for cell_id, cell in self.cells.items()]).round()
	

	def centroids_x(self, units):

		'''
		x coordinates of centroids

		'''
	
		return np.array(self.centroids(units=units))[:,0]
	

	def centroids_y(self, units):

		'''
		y coordinates of centroids

		'''

		return np.array(self.centroids(units=units))[:,1]
	

	def is_mutually_adjacent(self, cell_group):
	
		for i in range(len(cell_group)-1):
			for j in range(i+1, len(cell_group)):

				cell_id_i, cell_id_j = cell_group[i], cell_group[j]
				if cell_id_i not in self.get_cell(cell_id_j).adjacent_cell_ids:
					return False
		return True

	def is_mutually_neighbors(self, cell_group):
	
		for i in range(len(cell_group)-1):
			for j in range(i+1, len(cell_group)):

				cell_id_i, cell_id_j = cell_group[i], cell_group[j]
				if cell_id_i not in self.get_cell(cell_id_j).neighbor_ids():
					return False
		return True
	


	def num_clusters(
		self, 
		local_cell_ids, 
		cluster_pixel_connectivity=4, 
		min_cells_per_cluster=1
	):

		'''
		computes number of connected components for given cell ids

		'''

		# create grayscale image object of local cell ids
		image = self.to_standard_image(
			cell_ids=local_cell_ids
		)

		# structure element for detecting connected components
		structure = utils.pixel_connectivity_structure_element(connectivity=cluster_pixel_connectivity)

		# detect all connected components of non-zeros
		labeled, _ = label(
			image > 0, 
			structure
		)

		# count of number components
		num_components = 0
		for label_value in np.unique(labeled):

			# ignore background
			if label_value == 0:
				continue

			# get list of cell ids in current component
			cells_in_comp = list(set(image[labeled==label_value]))

			# only keep connected component if above size threshold
			if len(cells_in_comp) >= min_cells_per_cluster:
				num_components += 1

		return num_components
	
	
	def cluster_areas(
		self,
		local_cell_ids,
		cluster_pixel_connectivity=4,
		min_cells_per_cluster=1,
		length_units='microns'
	):

		'''
		computes the area of each connected component of the given cell ids, ordered from
		largest to smallest

			- clusters are computed the same way as in num_clusters
			- the area of a cluster is the sum of the areas of its cells

		'''

		# create grayscale image object of local cell ids
		image = self.to_standard_image(
			cell_ids=local_cell_ids
		)

		# structure element for detecting connected components
		structure = utils.pixel_connectivity_structure_element(connectivity=cluster_pixel_connectivity)

		# detect all connected components of non-zeros
		labeled, _ = label(
			image > 0, 
			structure
		)

		cluster_areas = []
		for label_value in np.unique(labeled):

			# ignore background
			if label_value == 0:
				continue

			# get list of cell ids in current component
			cells_in_comp = list(set(image[labeled==label_value]))

			# only keep connected component if above size threshold
			if len(cells_in_comp) >= min_cells_per_cluster:
				cluster_areas.append(self.area(cells_in_comp, length_units))

		return sorted(cluster_areas, reverse=True)


	def tissue_span(
		self,					
		calc,
		local_cell_ids,
		length_units='microns',
		ref_angle=None
	):
		
		'''
		calculates span of group of cells relative to a reference axis
			- computes span parallel to and perpendicular to axis
			- also can return ratio

		'''

		# get ref angle in radians
		if ref_angle is not None:
			ref_angle_radians = math.radians(ref_angle)

		# get coordinates of all cells 
		x_coords , y_coords = [], []
		for cell_id in local_cell_ids:
			cell = self.get_cell(cell_id)
			x_coords += cell.coords[:,0].tolist()
			y_coords += cell.coords[:,1].tolist()

		# if no coords
		if len(x_coords) == 0 or len(y_coords) == 0:
			return np.nan

		# convert to numpy array
		x_coords, y_coords = np.array(x_coords), np.array(y_coords)

		# rotate all coords by ref angle
		if ref_angle is not None:
			x_coords_rotated = x_coords * math.cos(ref_angle_radians) - y_coords * math.sin(ref_angle_radians)
			y_coords_rotated = x_coords * math.sin(ref_angle_radians) + y_coords * math.cos(ref_angle_radians)
			x_coords, y_coords = x_coords_rotated, y_coords_rotated

		# calc x and y spans
		x_span = np.max(x_coords) - np.min(x_coords) + 1
		y_span = np.max(y_coords) - np.min(y_coords) + 1

		# convert to microns
		if length_units == 'microns':
			x_span *= self.configs['data_specs']['xy_res']
			y_span *= self.configs['data_specs']['xy_res']

		if calc == 'parallel':
			return float(x_span)

		if calc == 'perpendicular':
			return float(y_span)

		if calc == 'ratio':

			# edge case
			if y_span == 0:
				y_span = 1e-6
		

			return float(x_span) / float(y_span)


	def tissue_length(
		self,
		calc,
		local_cell_ids,
		length_units='microns',
		ref_angle=None,
		num_lines=1
	):

		'''
		calculates horizontal line(s) across a group of cells
			- all cells are rasterized into a single labeled image which is then
			  rotated so that the reference axis is horizontal
			- every row of the rotated image is measured from its first to its last
			  cell pixel
			- the widest line calcs measure only the widest row, so the number of cells
			  is the number of cells on that row and not the largest number of cells
			  on any row
			- the average calcs measure equally spaced rows spanning the cells instead,
			  and ignore rows that contain no cells
			- returns either the length of the line(s) or the number of cells they pass through

		'''

		# get ref angle in radians
		ref_angle_radians = math.radians(ref_angle) if ref_angle is not None else 0

		# rasterize cells into a labeled image where each pixel is set to its cell id
		labeled_image = np.zeros((self.timepoint_height, self.timepoint_width), dtype=np.float32)
		for cell_id in local_cell_ids:
			cell = self.get_cell(cell_id)
			labeled_image[cell.coords[:,1], cell.coords[:,0]] = cell_id

		# if no cell pixels
		if not np.any(labeled_image > 0):
			return np.nan

		# rotate labeled image so that the reference axis is horizontal
		# same rotation convention as tissue span, with nearest neighbor
		# interpolation so that cell ids are preserved
		if ref_angle is not None:

			cos_angle, sin_angle = math.cos(ref_angle_radians), math.sin(ref_angle_radians)

			# rotate image corners to size the rotated image
			corners_x = np.array([0, self.timepoint_width-1, 0, self.timepoint_width-1])
			corners_y = np.array([0, 0, self.timepoint_height-1, self.timepoint_height-1])
			corners_x_rotated = corners_x * cos_angle - corners_y * sin_angle
			corners_y_rotated = corners_x * sin_angle + corners_y * cos_angle

			rotated_width = int(np.ceil(np.max(corners_x_rotated) - np.min(corners_x_rotated))) + 1
			rotated_height = int(np.ceil(np.max(corners_y_rotated) - np.min(corners_y_rotated))) + 1

			# translation keeps all rotated pixels within the rotated image
			rotation_matrix = np.array([
				[cos_angle, -sin_angle, -np.min(corners_x_rotated)],
				[sin_angle, cos_angle, -np.min(corners_y_rotated)]
			])

			labeled_image = cv2.warpAffine(
				labeled_image,
				rotation_matrix,
				(rotated_width, rotated_height),
				flags=cv2.INTER_NEAREST,
				borderValue=0
			)


		# find first and last cell pixel of every row
		cell_pixels = labeled_image > 0
		rows_with_cells = np.any(cell_pixels, axis=1)
		first_cell_pixels = np.argmax(cell_pixels, axis=1)
		last_cell_pixels = cell_pixels.shape[1] - 1 - np.argmax(cell_pixels[:,::-1], axis=1)

		# width of every row
		row_widths = np.where(rows_with_cells, last_cell_pixels - first_cell_pixels + 1, 0)

		# rows to measure
		if calc in ['widest line length', 'widest line number of cells']:

			# only the widest row
			rows = [np.argmax(row_widths)]

		else:

			# split the rows that contain cells into equally sized bands and
			# measure the middle row of each band
			# bands are used instead of evenly spaced endpoints so that lines are
			# never placed on the first and last row, which are the least
			# representative rows of the cells
			cell_rows = np.flatnonzero(rows_with_cells)
			band_edges = np.linspace(cell_rows[0], cell_rows[-1] + 1, num_lines + 1)
			rows = (band_edges[:-1] + band_edges[1:]) / 2 - .5
			rows = np.unique(np.round(rows).astype(int))

			# ignore rows that contain no cells
			rows = [row for row in rows if rows_with_cells[row]]

		# length of the line(s)
		if calc in ['widest line length', 'average length']:

			width = float(np.mean(row_widths[rows]))

			# convert to microns
			if length_units == 'microns':
				width *= self.configs['data_specs']['xy_res']

			return width

		# number of cells the line(s) pass through
		if calc in ['widest line number of cells', 'average number of cells']:

			num_cells = [
				np.sum(np.unique(labeled_image[row, first_cell_pixels[row]:last_cell_pixels[row]+1]) > 0)
				for row in rows
			]

			return float(np.mean(num_cells))



	def is_contiguous(
		self,
		local_cell_ids
	):
		
		'''
		check if cells are contiguous

		'''

		# build graph from cell ids with edges as bordering cells
		# and check if graph is connected
		G = nx.Graph()
		G.add_nodes_from(local_cell_ids)

		# iterate through cells
		for cell_id in local_cell_ids:

			# get adjacent cells
			adjacent_cell_ids = self.get_cell(cell_id).compute_adjacent_cell_ids()
			for adjacent_cell_id in adjacent_cell_ids:
				# add edge from cell to adjacent cell if both in group
				if adjacent_cell_id in local_cell_ids:
					G.add_edge(cell_id, adjacent_cell_id)

		# check whether graph is connected (i.e. contiguous)
		return nx.is_connected(G)


	def is_cells_eligible_for_group(self, cell_ids):

		'''
		checks if cells are eligible for group (collapsed into node)

		'''

		# get cells
		cells = set([self.get_cell(cell_id) for cell_id in cell_ids])

		# compile all edges
		edges = []
		for cell in cells:
			edges += cell.edges
		edges = set(edges)

		# collapse edge where for both nodes, 
		# all cells are in the group
		# if more than one option then dont allow
		edges_to_collapse = []
		for edge in edges:

			# get node of edge
			node_a, node_b = edge.node_a, edge.node_b

			# get all cell of nodes
			node_cells = set(node_a.cells + node_b.cells)

			# if node cells are the same as group cells
			if node_cells == cells:
				edges_to_collapse.append(edge)

		# dont collapse if more than one edge
		if len(edges_to_collapse) != 1:
			return False, '2', None

		# get edge
		edge = edges_to_collapse[0]

		# if edge contains a cell that has 3 edges then
		# don't allow collapse
		for cell in edge.cells:
			if len(cell.edges) == 3:
				return False, '3', edge

		# dont collapse edge if one cells is not complete node-edge cell
		for cell in edge.cells:
			if not cell.is_complete_node_edge_cell():
				return False, '4', edge

		# get nodes of edge to be removed
		node_a, node_b = edge.node_a, edge.node_b

		# dont allow collapse if either node has any non complete cell
		if node_a.has_non_complete_node_edge_cell() or node_b.has_non_complete_node_edge_cell():
			return False, '5', edge

		return True, 'success', edge
	

	def check_expand_node_by_cells(self, cells):

		'''
		check if node can be expanded into edge by cells
		'''

		# can only have 2 cells
		if len(cells) != 2:
			return False, f'can only expand by 2 cells but {len(cells)} provided'

		# get cells
		cell_a, cell_b = cells
	

		# make sure cells share a node 
		if not cell_a.shares_node(cell_b):
			return False, 'cells do not share a node'

		# make sure cells dont share edge
		if cell_a.shares_edge(cell_b): 
			return False, 'cells share an edge'

		# make sure both are complete node-edge cells
		if not cell_a.is_complete_node_edge_cell() or not cell_b.is_complete_node_edge_cell():
			return False, f'local cell {cell_a.id if not cell_a.is_complete_node_edge_cell() else cell_b.id} is not a complete node-edge cell'

		return True, 'probably success'
	

	def node_edge_exists(self):

		'''
		return true if node-edge exists

		'''

		return (self.nodes is not None) and (self.edges is not None)




	def collapse_small_edges(
		self, 
		minimum_edge_length, 
		length_unit='microns'
	):

		'''
		collapse small edges 

		'''

		# iterate through all edges from smallest to largest
		# but any time an edge is collapsed need to start over
		# since collapsing an edge creates a new node

		# sort edges by length
		sorted_edges = sorted(self.edges.values(), key=lambda edge: edge.length(length_unit))

		# iterate through edges
		idx = 0
		num_edges = len(sorted_edges)
		while idx < num_edges:

			# get edge
			edge = sorted_edges[idx]
	
			# if edge too large to collapse then break and we're done
			# because all subsequent edges are larger
			if edge.length(length_unit) >= minimum_edge_length:
				break

			# collapse edge
			# dont update segmentation now but do it after
			flag, _, _ = self.collapse_edge(
				edge.id,
				x=(edge.node_a.x + edge.node_b.x)/2,
				y=(edge.node_a.y + edge.node_b.y)/2
			)

			# if collapse edge was a success then reset
			if flag:
	
				# re sort edges
				sorted_edges = sorted(self.edges.values(), key=lambda edge: edge.length(length_unit))

				# reset index
				idx = 0
				num_edges = len(sorted_edges)
			else:
				idx += 1
	

	def load_nodes_and_edges(self, from_state_dict=None):

		'''
		loads nodes and edges

		'''

		# if loading from state dict then just
		# use data from state dict
		# otherwise load from node-edge directory
		if from_state_dict is not None:
			node_edge_dict = from_state_dict
		else:

			# get directory for node-edge and if doesnt exist then make it
			node_edge_dir = join(self.configs['data_specs']['working_directory'], 'node_edge')
			if not exists(node_edge_dir): mkdir(node_edge_dir)

			# rename if needed from old version
			if exists(join(node_edge_dir,f'frame_{self.id}.pkl')):
				rename(join(node_edge_dir,f'frame_{self.id}.pkl'), join(node_edge_dir,f't{self.id}.pkl'))

			# get path for node-edge file
			node_edge_timepoint_path = join(node_edge_dir,f't{self.id}.pkl')

			# return nodes and edges as empty dicts if path doesnt exist
			if not exists(node_edge_timepoint_path):
				return {}, {}

			# open node-edge pkl file
			with open(node_edge_timepoint_path, 'rb') as f:
				node_edge_dict = pickle.load(f)

		# extract info
		node_dict, edge_dict = node_edge_dict['nodes'], node_edge_dict['edges']

		node_cell_ids = node_dict['cell ids']
		node_centroids = node_dict['node centroids']
		node_ids = node_dict['node ids']
		

		# store nodes in a dictionary by id
		nodes = {}
		for node_id, unique_cell_ids, node_centroid in zip(node_ids, node_cell_ids, node_centroids):

			# create new node object
			node = Node(
				x=node_centroid[0],
				y=node_centroid[1],
				cells=self.get_cells(unique_cell_ids),
				local_id=node_id,
				timepoint=self,
				configs=self.configs
			)
		
			# store node in dictionary
			nodes[node_id] = node

		# create edges
		edge_cell_ids = edge_dict['cell ids']
		edge_node_ids = edge_dict['edge node ids']

		# if no edge ids saved
		if 'edge ids' not in edge_dict:
			edge_ids = list(range(1, len(edge_cell_ids)+1))
		else:
			edge_ids = edge_dict['edge ids']
	
		# store edges in a dictionary
		edges = {}
		for edge_id, cell_ids, node_ids in zip(edge_ids, edge_cell_ids, edge_node_ids):

			# get node ids
			node_id_a, node_id_b = node_ids
			node_a, node_b = nodes[node_id_a], nodes[node_id_b]

			# create edge object
			edge = Edge( 
				node_a=node_a, 
				node_b=node_b, 
				cells=self.get_cells(cell_ids), 
				local_id=edge_id, 
				timepoint=self, 
				configs=self.configs
			)

			# store edge in dictionary
			edges[edge_id] = edge

			# node should know its edges
			node_a.edges.append(edge)
			node_b.edges.append(edge)

		return nodes, edges



	def debug_node_edge(self):

		'''
		debug checks for node-edge

		'''

		# make sure node edges dont have any duplicates
		for _, node in self.nodes.item():
			if len(node.cells) != len(set(node.cells)):
				print(f'Timepoint {self.id}: node {node.id} has duplicate cell ids {[x.id for x in node.cells]}')


	def load_node_edge_segmentation(self, from_state_dict=None):

		'''
		load node-edge segmentation

		'''

		# load nodes and edges
		self.nodes, self.edges = self.load_nodes_and_edges(from_state_dict=from_state_dict)

		# store node-edge info in cells
		# can possibly be corrupted from closing
		# out program incorrectly 
		try:
			self.store_node_edge_info_in_cells()
		except:
			return False

		return True


	def compute_node_edge_segmentation(self):

		'''
		computes node-edge segmentation from instance segmentation

		'''

		# find candidate nodes using a sliding window
		node_coords_to_cell_ids_dict, node_image = self.compute_node_edge_segmentation_find_nodes()


		# merge nodes that are in connected components
		# and that have cell ids that are subsets
		# nodes merges is a list of tuples where first
		# element is cell ids and second element is merged node coordinate
		nodes_merged = self.compute_node_edge_segmentation_merge_nodes(
			node_coords_to_cell_ids_dict=node_coords_to_cell_ids_dict,
			node_image=node_image
		)

		# dictionary to store node objects
		nodes = {}

		# create dict that maps cell id to number of nodes
		cell_id_to_nodes = defaultdict(list)

		# iterate through the merged nodes to create nodes object
		for node_id, (cell_ids, node_coords) in enumerate(nodes_merged, start=1):

			# get valid cell ids
			# remove zero valid cell id for background
			# also update dictionary that maps cell id
			# to the nodes
			valid_cells = []
			for cell_id in cell_ids:
				if cell_id == 0:
					continue
				cell_id_to_nodes[cell_id].append(node_id)
				valid_cells.append(self.get_cell(cell_id))
		
			# create new node object
			node = Node(
				x=node_coords[0],
				y=node_coords[1],
				cells=valid_cells,
				local_id=node_id,
				timepoint=self,
				configs=self.configs
			)
		
			# add node to dictionary
			nodes[node_id] = node


		# find candidate pairs of nodes to be connected
		# these are only for cells that have at least 2 nodes
		candidate_pairs = set()
		for node_list in cell_id_to_nodes.values():

			# cell must have two nodes
			if len(node_list) < 2:
				continue

			for i in range(len(node_list)):
				for j in range(i + 1, len(node_list)):
					candidate_pairs.add((node_list[i], node_list[j]))

		# create cache for masks
		mask_cache = {}

		# keep track of edge made between nodes to avoid duplicated
		edges_made = set()

		# connect nodes that share two cell ids
		edges, edge_id = {}, 1
		for node_id_a, node_id_b in candidate_pairs:

			# ignore if edge already made
			edge_key = tuple(sorted([node_id_a, node_id_b]))
			if edge_key in edges_made:
				continue

			# get cell ids from each pair of nodes
			cell_ids_a = nodes[node_id_a].cell_ids()
			cell_ids_b = nodes[node_id_b].cell_ids()

			# get common cell ids
			common_cell_ids = list(set(cell_ids_a) & set(cell_ids_b))

			# ignore id not equal to 2 shared cells
			if len(common_cell_ids) != 2:
				continue


			# make sure that both nodes are in the same
			# contour components
			nodes_in_boundary_contour, mask_cache = self.nodes_in_boundary_contour_of_cells(
				node_a=nodes[node_id_a], 
				node_b=nodes[node_id_b], 
				cell_id_a=common_cell_ids[0], 
				cell_id_b=common_cell_ids[1],
				mask_cache=mask_cache
			)

			if not nodes_in_boundary_contour:
				continue

			# create edge object
			edge = Edge(
				node_a=nodes[node_id_a], 
				node_b=nodes[node_id_b], 
				cells=self.get_cells(common_cell_ids),
				local_id=edge_id,
				timepoint=self,
				configs=self.configs
			)

			# store edge in dictionary
			edges[edge_id] = edge

			# store edge in nodes
			nodes[node_id_a].edges.append(edge)
			nodes[node_id_b].edges.append(edge)

			# increment edge id
			edge_id += 1

			# add to made edges
			edges_made.add(edge_key)

		
		# create two edges for two sided cells
		for cell_id, node_list in cell_id_to_nodes.items():

			# only care if two sided cell
			if len(node_list) != 2:
				continue

			# get node ids and node
			node_id_a, node_id_b = node_list
			node_a = nodes[node_id_a]
			node_b = nodes[node_id_b]

			# ignore if edge already made
			# previously
			edge_key = tuple(sorted([node_id_a, node_id_b]))
			if edge_key in edges_made:
				continue

			# get common cell ids
			common_cell_ids = list(set(node_a.cell_ids()) & set(node_b.cell_ids()))

	
			# if only three cells and only one cell has two nodes
			# then make two edges, otherwise just make one edge
			if len(common_cell_ids) == 3:
				other_cell_ids = [c_id for c_id in common_cell_ids if c_id != cell_id]
				common_cell_ids_list = [[cell_id, other_cell_ids[0]], [cell_id, other_cell_ids[1]]]
			else:
				common_cell_ids_list = [common_cell_ids]

			
			# create edges
			for common_cell_ids_pair in common_cell_ids_list:

				# create edge between nodes
				edge = Edge(
					node_a=node_a, 
					node_b=node_b, 
					cells=self.get_cells(common_cell_ids_pair),
					local_id=edge_id,
					timepoint=self,
					configs=self.configs
				)

				# store edge in dictionary
				edges[edge_id] = edge

				# store edge in nodes
				node_a.edges.append(edge)
				node_b.edges.append(edge)

				# increment edge id
				edge_id += 1

			# add edge maybe
			edges_made.add(edge_key)
	
		# store node-edge info in cells
		self.nodes, self.edges = nodes, edges
		
		# store node and edge information in cells
		self.store_node_edge_info_in_cells()

		# collapse small edges
		minimum_edge_length = float(self.configs['node_edge_segmentation']['minimum_edge_length'])
		if minimum_edge_length > 0:
			self.collapse_small_edges(
				minimum_edge_length=minimum_edge_length
			)

		# save node-edge segmentation
		self.save_node_edge_segmentation()



	def compute_node_edge_segmentation_remove_spurrious_one_sided_cell_edges(
		self,
		cell_id_to_nodes_dict,
		nodes,
		edges,
	):


		'''
		remove extra edges that sometimes form for small one sided cells
		when both nodes in the one sided cell go to the same external node

		'''
    
		# keep track of edges to remove set
		edges_to_remove = set()

		# iterate through cells
		for cell_id, node_list in cell_id_to_nodes_dict.items():
		
			# only care about two sided cells
			if len(node_list) != 2:
				continue

			# extract node info
			node_id_a, node_id_b = node_list
			node_a = nodes[node_id_a]
			node_b = nodes[node_id_b]

			# iterate through edges of a
			for edge_a in node_a.edges:

				# get the other node of edge 
				other_a = edge_a.node_b if edge_a.node_a == node_a else edge_a.node_a

				# skip if this is the internal edge
				if other_a.id == node_id_b:
					continue

				# iterate through edges of b
				for edge_b in node_b.edges:

					# get the other node of edge
					other_b = edge_b.node_b if edge_b.node_a == node_b else edge_b.node_a

					# skip if internal edge
					if other_b.id == node_id_a:
						continue

					# check if nodes are the same
					if other_a.id == other_b.id:

						# get the external node
						node_c = other_a

						# compute the two edge lengths
						ac_len = edge_a.length(length_units='microns')
						bc_len = edge_b.length(length_units='microns')

						# remove the longer one
						if ac_len > bc_len:
							edges_to_remove.add(edge_a.id)
						else:
							edges_to_remove.add(edge_b.id)

						break  # done for this pair

		# remove edges
		for edge_id in edges_to_remove:
			
			# remove if not in edges
			if edge_id not in edges:
				continue

			# get the edge object
			edge = edges[edge_id]

			if edge in edge.node_a.edges:
				edge.node_a.edges.remove(edge)
			if edge in edge.node_b.edges:
				edge.node_b.edges.remove(edge)

			# the edge
			del edges[edge_id]


		# update edge ids
		new_edges = {}
		new_id = 1
		for edge in edges.values():
		    edge.id = new_id
		    new_edges[new_id] = edge
		    new_id += 1
		edges = new_edges


		return nodes, edges


	def compute_node_edge_segmentation_find_nodes(
		self, 
		window_size=3, 
		window_stride=1
	):

		'''
		finds candidate nodes using a sliding window
			- returns a dictionary that maps node coordinates to the cell ids of that node
			- returns a binary image where pixels with nodes are marked as true

		'''

		# create copy of instance segmentation
		instance_seg = self.labeled_image.copy()
		binary_segmentation = self.binary_segmentation.copy()

	
		# window radius
		window_radius = window_size // 2

		# candidate nodes are only those on border of cell
		# this only speeds up computation since not even considering
		# the pixels not on the cell borders
		rows, cols = np.where(binary_segmentation > 0)

		# dictionary that maps node coords to cell ids
		node_coords_to_cell_ids_dict = {}
		
		# slide 3x3 window across instance segmentation to compute initial set of nodes
		# and create node image
		node_image = np.zeros((self.timepoint_height, self.timepoint_width)).astype(bool)
		for r, c in zip(rows, cols):
		
			# get pixels below window
			window = instance_seg[r-window_radius:r+window_radius+1, c-window_radius:c+window_radius+1]

			# get unique cell ids under window
			unique_cell_ids = [int(x) for x in np.unique(window)]

			# ignore if less than 3 unique cell ids
			if len(unique_cell_ids) < 3:
				continue

			# get node coordinates
			node_coordinates = (int(c), int(r))

			# append to nodes list
			node_coords_to_cell_ids_dict[node_coordinates] = unique_cell_ids

			# set pixel in node image
			node_image[int(r), int(c)] = True

		return node_coords_to_cell_ids_dict, node_image


	def compute_node_edge_segmentation_merge_nodes(
		self,
		node_coords_to_cell_ids_dict,
		node_image
	):

		'''
		- merge nodes that are pixel connected to each other
		and that have cell id subsets
		- also merge if share at least 3 cell ids

		'''

		# connected component labeling on node image
		# using 8 pixel connectivity
		labeled, _ = label(
			node_image, 
			structure=np.ones((3,3))
		)

		# iterate through connected node components
		# to merge nodes that are pixel connected
		nodes_merged = []
		for component_id in np.unique(labeled):

			# ignore 0
			if component_id == 0:
				continue

			# get the connected pixels which represent nodes
			ys, xs = np.where(labeled == component_id)

			# compile the nodes and their ids in a list
			component_nodes = []
			for y, x in zip(ys, xs):
				x_coord, y_coord = int(x), int(y)
				cell_ids = node_coords_to_cell_ids_dict[(x_coord, y_coord)]
				component_nodes.append((set(cell_ids), [x_coord, y_coord]))

			# sort by size (critical for stable merging)	
			component_nodes.sort(key=lambda x: -len(x[0]))

			# iterate through the nodes
			groups = []
			for cell_set, coord in component_nodes:
				placed = False

				# iterate through the groups
				for group in groups:
					group_set = group["cell_set"]

					# if cell set is a subset of the groups 
					# the add to the group
					num_common_cells = len(cell_set & group_set)
					if cell_set.issubset(group_set) or num_common_cells >= 3:
					    group["coords"].append(coord)
					    group["cell_set"] = group_set.union(cell_set)
					    placed = True
					    break

				# if no cell set is not merged with a group
				# then create another group
				if not placed:
					groups.append({
						"coords": [coord],
						"cell_set": set(cell_set)
					})


			# iterate through the groups to merge
			# the nodes into one node
			for group in groups:
				coords = group["coords"]
				cell_ids = sorted(group["cell_set"])

				xs = [c[0] for c in coords]
				ys = [c[1] for c in coords]

				# get average coordinate
				avg = (float(np.mean(xs)), float(np.mean(ys)))

				# append to merged nodes
				nodes_merged.append((cell_ids, avg))

		return nodes_merged


	def nodes_in_boundary_contour_of_cells(
		self,
		node_a,
		node_b,
		cell_id_a,
		cell_id_b,
		mask_cache,
		num_boundary_dilations=3,
		pad=3
	):
	
		'''
		returns true if both nodes are in a boundary contour
		between the cells

		'''

		# get or compute masks for cells
		if cell_id_a in mask_cache:
			mask_a, mask_a_dilated = mask_cache[cell_id_a]
		else:
			mask_a = (self.labeled_image == cell_id_a)
			mask_a_dilated = binary_dilation(mask_a)
			mask_cache[cell_id_a] = (mask_a, mask_a_dilated)
 
		if cell_id_b in mask_cache:
			mask_b, mask_b_dilated = mask_cache[cell_id_b]
		else:
			mask_b = (self.labeled_image == cell_id_b)
			mask_b_dilated = binary_dilation(mask_b)
			mask_cache[cell_id_b] = (mask_b, mask_b_dilated)


		# compute bounding box
		coords_a = self.get_cell(cell_id_a).coords
		coords_b = self.get_cell(cell_id_b).coords

		xs = np.concatenate([coords_a[:, 0], coords_b[:, 0]])
		ys = np.concatenate([coords_a[:, 1], coords_b[:, 1]])

	
		min_x = max(xs.min() - pad, 0)
		min_y = max(ys.min() - pad, 0)
		max_x = min(xs.max() + pad, self.timepoint_width-1)
		max_y = min(ys.max() + pad, self.timepoint_height-1)

		# crop the masks
		mask_a_crop = mask_a[min_y:max_y+1, min_x:max_x+1]
		mask_b_crop = mask_b[min_y:max_y+1, min_x:max_x+1]
		mask_a_dilated_crop = mask_a_dilated[min_y:max_y+1, min_x:max_x+1]
		mask_b_dilated_crop = mask_b_dilated[min_y:max_y+1, min_x:max_x+1]

		# compute boundary in cropped region
		boundary = (
			(mask_a_crop & mask_b_dilated_crop) |
			(mask_b_crop & mask_a_dilated_crop)
		)


		# connected component labeling for dilated boundary
		labeled, _ = label(
			boundary, 
			structure=np.ones((3,3))
		)


		# adjust node coords from cropping
		ax = int(node_a.x - min_x)
		ay = int(node_a.y - min_y)

		bx = int(node_b.x - min_x)
		by = int(node_b.y - min_y)


		# dilate each connected component
		# and check separately 
		for c_id in np.unique(labeled):

			if c_id == 0:
				continue

			# dilate the boundary
			boundary_dilated = binary_dilation(
				labeled == c_id, 
				iterations=num_boundary_dilations
			)
	

			# get component labels
			component_label_a = boundary_dilated[ay, ax] 
			component_label_b = boundary_dilated[by, bx]

			if component_label_a and component_label_b:
				return True, mask_cache

		return False, mask_cache





	def store_node_edge_info_in_cells(self):

		'''
		store nodes and edges in cells

		'''


		# for each cell store a list 
		for cell_id, cell in self.cells.items():
			cell.nodes, cell.edges = [], []
	
		# store nodes in cells
		for _, node in self.nodes.items():
			for cell in node.cells:
				cell.nodes.append(node)

		# store edges in cells
		for _, edge in self.edges.items():
			for cell in edge.cells:
				cell.edges.append(edge)



	def structure_ids(self, structure_type):

		'''
		gets structure ids

		'''

		if structure_type == 'cell':
			return sorted(list(self.cells.keys()))
		elif structure_type == 'edge':
			if self.edges is None:
				return []
			return sorted(list(self.edges.keys()))
		elif structure_type == 'node':
			if self.edges is None:
				return []
			return sorted(list(self.nodes.keys()))
		

	def edge_ids(self):

		'''
		returns edge ids

		'''

		return sorted(list(self.edges.keys())) if self.edges is not None else []
	

	def node_ids(self):

		'''
		returns node ids

		'''

		return sorted(list(self.nodes.keys())) if self.nodes is not None else []
	

	def cell_ids(self):

		'''
		returns cell ids

		'''

		return sorted(list(self.cells.keys()))

			
	def get_node(self, node_id):

		'''
		return node from node id

		'''

		if self.nodes is None or node_id not in self.nodes:
			return None

		return self.nodes[node_id]


	def get_edge(self, edge_id):

		'''
		return edge from edge id

		'''

		if self.edges is None or edge_id not in self.edges:
			return None

		return self.edges[edge_id]


	def raw_timepoint(self, channel):

		'''
		returns the raw intensity image for this timepoint and a channel

		'''

		return self.time_series.raw_timepoint(
			channel=channel,
			timepoint_id=self.id
		)
	

	def shares_edge(self, cell_one_id, cell_two_id):

		'''
		cells share edge in timepoint
		'''

		return self.get_cell(cell_one_id).shares_edge(self.get_cell(cell_two_id))


	def local_node_ids(self):

		'''
		returns local ids of all nodes

		'''

		return sorted(list(self.nodes.keys())) if self.nodes is not None else []
	

	def get_cell_node_ids(self, cell_ids):

		'''
		given list of local cell ids return local node ids for those cells

		'''

		all_node_ids = []
		for cell_id in cell_ids:
			cell = self.get_cell(cell_id)
			if cell is not None:
				node_ids = [node.id for node in cell.nodes]
				all_node_ids += node_ids

		# remove duplicates
		all_node_ids = list(set(all_node_ids))

		return all_node_ids


	def get_cell_nodes(self, cell_ids):

		'''
		given list of local cell ids return nodes for those cells

		'''

		all_node_ids = self.get_cell_node_ids(cell_ids)

		# create list of nodes
		nodes = []
		for node_id in all_node_ids:
			nodes.append(self.get_node(node_id))

		return nodes
	

	def get_cell_edge_ids(self, cell_ids):

		'''
		given list of local cell ids return local edge ids for those cells

		'''

		all_edge_ids = []
		for cell_id in cell_ids:
			cell = self.get_cell(cell_id)
			if cell is not None:
				edge_ids = [edge.id for edge in cell.edges]
				all_edge_ids += edge_ids

		# remove duplicates
		all_edge_ids = list(set(all_edge_ids))

		return all_edge_ids
	

	def get_cell_edges(self, cell_ids):


		'''
		given list of local cell ids return edges for those cells

		'''

		# remove duplicates
		all_edge_ids = self.get_cell_edge_ids(cell_ids)

		# create list of edges
		edges = []
		for edge_id in all_edge_ids:
			edges.append(self.get_edge(edge_id))

		return edges
	

	def structure_collection_ids(self, collection_name, structure):

		'''
		local structure ids of collection
		'''

		return self.time_series.collections[structure][collection_name]['ids'][self.id-1]



	def compute_edge_metric(
		self,
		metric_name,
		metric_configs,
		local_edge_ids='all'
	):

		'''
		computes edge metric for edges

		'''

		# get local edge ids
		if local_edge_ids == 'all':
			local_edge_ids = self.edge_ids()

		# exclude exterior edge ids
		exterior_edge_ids=None
		if metric_configs['exclude exterior structures']:
			exterior_edge_ids = self.compute_exterior_edge_ids()

		# array for metrics
		metric_list = []

		for edge_id in sorted(local_edge_ids):

			# check valid in timepoint
			if not self.is_structure_id_valid('edge', edge_id):
				metric_list.append(np.nan)
				continue

			# get cell
			edge = self.get_edge(edge_id)

			# don't compute if edge doesn't have all complete node-edge cells
			if metric_configs['exclude incomplete node-edge structures']:
				if edge.has_non_complete_node_edge_cell():
					metric_list.append(np.nan)
					continue

			# don't compute if edge is exterior
			if metric_configs['exclude exterior structures'] and edge_id in exterior_edge_ids:
				metric_list.append(np.nan)
				continue

			# compute metric
			if metric_name == 'angle':
				metric = edge.angle(
					angle_range=metric_configs['angle range'],
					angle_units=metric_configs['angle units'],
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)
			elif metric_name == 'length':
				metric = edge.length(
					length_units=metric_configs['length units']
				)
			elif metric_name == 'centroid x':
				metric = edge.centroid_x(
					length_units=metric_configs['length units']
				)
			elif metric_name == 'centroid y':
				metric = edge.centroid_y(
					length_units=metric_configs['length units']
				)
			else:
				metric = np.nan

			metric_list.append(metric)

		metric_list = np.array(metric_list, dtype=float)

		return metric_list


	def compute_node_metric(
		self,
		metric_name,
		metric_configs,
		local_node_ids='all'
	):

		'''
		computes node metric

		'''

		# get node ids
		if local_node_ids == 'all':
			local_node_ids = self.node_ids()

		# exclude exterior node ids
		exterior_node_ids=None
		if metric_configs['exclude exterior structures']:
			exterior_node_ids = self.compute_exterior_node_ids()

		# list to store metrics
		metric_list = []

		# iterate through nodes
		for node_id in sorted(local_node_ids):

			# check valid in timepoint
			if not self.is_structure_id_valid('node', node_id):
				metric_list.append(np.nan)
				continue

			# get cell
			node = self.get_node(node_id)

			# don't compute if node doesn't have all complete node-edge cells
			if metric_configs['exclude incomplete node-edge structures']:
				if node.has_non_complete_node_edge_cell():
					metric_list.append(np.nan)
					continue

			# don't compute if node is exterior
			if metric_configs['exclude exterior structures'] and node_id in exterior_node_ids:
				metric_list.append(np.nan)
				continue

			# compute metric
			if metric_name == 'node order':
				metric = node.node_order()
			elif metric_name == 'centroid x':
				metric = node.centroid_x(
					length_units=metric_configs['length units']
				)
			elif metric_name == 'centroid y':
				metric = node.centroid_y(
					length_units=metric_configs['length units']
				)
			else:
				metric = np.nan

			metric_list.append(metric)

		metric_list = np.array(metric_list, dtype=float)

		return metric_list


	def compute_cell_metric(
		self, 
 		metric_name,
 		metric_configs,
 		local_cell_ids='all',
	):


		# array to store metrics
		metric_list = []

		if local_cell_ids == 'all':
			local_cell_ids = self.cell_ids()

		# precompute
		exterior_cell_ids=None
		if metric_name in ['alignment index'] or metric_configs['exclude exterior structures']:
			exterior_cell_ids = self.compute_exterior_cells()


		# iterate through all cell ids
		for cell_id in sorted(local_cell_ids):
		
			# check valid in timepoint
			if not self.is_cell_id_valid(cell_id):
				metric_list.append(np.nan)
				continue

			# get cell
			cell = self.get_cell(cell_id)

			# dont compute if node-edge representation doesnt exist
			if metric_configs['exclude incomplete node-edge structures']:
				if not cell.is_complete_node_edge_cell():
					metric_list.append(np.nan)
					continue

			if cell is None:
				metric_list.append(np.nan)
				continue

			if metric_configs['exclude exterior structures'] and cell_id in exterior_cell_ids:
				metric_list.append(np.nan)
				continue

			if metric_name == 'alignment index':
				metric = cell.alignment_index(
					exterior_cell_ids=exterior_cell_ids,
					aspect_ratio_weighting=metric_configs['aspect ratio weighting'],
					aspect_ratio_weighting_factor=metric_configs['aspect ratio weighting factor']
				)
			elif metric_name == 'area':
				metric = cell.area(
					length_units=metric_configs['length units'],
					segmentation_type=metric_configs['segmentation type'], 
				)
			elif metric_name == 'aspect ratio':
				metric = cell.long_short_axis(
					segmentation_type=metric_configs['segmentation type'],
					metric='ratio'
				)
			elif metric_name == 'centroid x':
				metric = cell.centroid_x(
					length_units=metric_configs['length units'],
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)
			elif metric_name == 'centroid y':
				metric = cell.centroid_y(
					length_units=metric_configs['length units'],
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)
			elif metric_name == 'long axis angle':
				metric = cell.long_short_axis(
					angle_range=metric_configs['angle range'],
					angle_units=metric_configs['angle units'],
					axis='long',
					metric='angle',
					segmentation_type=metric_configs['segmentation type'], 
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)
			elif metric_name == 'long axis length':
				metric = cell.long_short_axis(
					axis='long',
					length_units=metric_configs['length units'],
					metric='length',
					segmentation_type=metric_configs['segmentation type'], 
				)
			elif metric_name == 'average neighbor number of neighbors':
				metric = cell.average_neighbor_num_neighbors(
					neighbors_min_adjacent_pixels=metric_configs['neighbors min adjacent pixels'],
					segmentation_type=metric_configs['segmentation type'],
					exclude_incomplete=metric_configs['exclude incomplete node-edge structures'],
					exterior_cell_ids=exterior_cell_ids if metric_configs['exclude exterior structures'] else None
				)
			elif metric_name == 'number of neighbors':
				metric = cell.num_neighbors(
					neighbors_min_adjacent_pixels=metric_configs['neighbors min adjacent pixels'],
					segmentation_type=metric_configs['segmentation type'], 
				)
			elif metric_name == 'number of edges':
				metric = cell.num_edges() if cell.is_complete_node_edge_cell() else np.nan
			elif metric_name == 'perimeter':
				metric = cell.perimeter(
					length_units=metric_configs['length units'],
					segmentation_type=metric_configs['segmentation type'],
				)
			elif metric_name == 'shape index':
				metric = cell.shape_index(
					length_units='pixels',
					segmentation_type=metric_configs['segmentation type'],
				)
			elif metric_name == 'short axis angle':
				metric = cell.long_short_axis(
					angle_range=metric_configs['angle range'],
					angle_units=metric_configs['angle units'],
					axis='short',
					metric='angle',
					segmentation_type=metric_configs['segmentation type'], 
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)
			elif metric_name == 'short axis length':
				metric = cell.long_short_axis(
					axis='short',
					length_units=metric_configs['length units'],
					metric='length',
					segmentation_type=metric_configs['segmentation type'], 
				)
			elif metric_name == 'span':
				metric = cell.span(
					length_units=metric_configs['length units'],
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis']),
					segmentation_type=metric_configs['segmentation type']
				)
			elif metric_name == 'span ratio':
				metric = cell.axis_span(
					length_units='pixels',
					segmentation_type=metric_configs['segmentation type'], 
					ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
				)['ratio']
			# append metric
			metric_list.append(metric)

		# convert to numpy array
		metric_list = np.array(metric_list, dtype=float)

		return metric_list


	def compute_structure_metric(
		self, 
		structure,
		local_structure_ids,
		metric_name,
		metric_configs,
	):


		'''
		compute structure metric

		'''

		# sort local structure ids
		local_structure_ids = sorted(local_structure_ids)


		if structure == 'cell':
			metrics_list = self.compute_cell_metric(
				metric_name,
				metric_configs=metric_configs,
				local_cell_ids=local_structure_ids
			)
		elif structure == 'edge':
			metrics_list = self.compute_edge_metric(
				metric_name,
				metric_configs=metric_configs,
				local_edge_ids=local_structure_ids
			)
		elif structure == 'node':
			metrics_list = self.compute_node_metric(
				metric_name,
				metric_configs=metric_configs,
				local_node_ids=local_structure_ids
			)

		# round to 5 decimals
		metrics_list = np.round(metrics_list, 5)

		# store in dictionary
		metrics_dict = dict(zip(local_structure_ids, metrics_list))


		return metrics_dict

	def mitotic_index(self, local_cell_ids):

		'''
		number of divisions divided by number of cells in collection
		
		'''

		# if no cells then return nan
		if len(local_cell_ids) == 0:
			return np.nan

		# compute number of divisions
		num_divisions = self.num_divisions(local_cell_ids)

		# normalize by number of cells
		mitotic_index = num_divisions / len(local_cell_ids)

		return mitotic_index


	def num_divisions(self, local_cell_ids):

		'''
		number of divisions

		'''

		# initialize count
		num_divisions = 0

		# no divisions if tracking doesnt exist (single timepoint)
		if self.time_series.forced_tracks is None:
			return num_divisions

		# iterate through the local cell ids and check 
		# if corresponds to a division
		for local_cell_id in local_cell_ids:
			if local_cell_id in self.time_series.forced_tracks['divide'][self.id]:
				num_divisions += 1


		return num_divisions



	def area(self, local_cell_ids, length_units):

		'''
		sums area of all cells

		'''

		area = 0
		for local_cell_id in local_cell_ids:
			area += self.get_cell(local_cell_id).area(
				length_units=length_units, 
				segmentation_type='instance'
			)



		return area


	def compute_tissue_metric(
		self, 
		structure,
		local_structure_ids,
		metric_name,
		metric_configs,
	):


		'''
		compute structure metric

		'''

		# sort local structure ids
		local_structure_ids = sorted(local_structure_ids)

		# compute metric
		if metric_name == 'area':
			metric_list = self.area(
				local_cell_ids=local_structure_ids,
				length_units=metric_configs['length units'],
			)
		elif metric_name == 'cluster area':
			metric_list = self.cluster_areas(
				local_cell_ids=local_structure_ids,
				cluster_pixel_connectivity=int(metric_configs['cluster pixel connectivity']),
				min_cells_per_cluster=metric_configs['min cells per cluster'],
				length_units=metric_configs['length units']
			)
		elif metric_name == 'mitotic index':
			metric_list = self.mitotic_index(
				local_cell_ids=local_structure_ids
			)
		elif metric_name == 'number of clusters':

			metric_list = self.num_clusters(
				local_cell_ids=local_structure_ids,
				cluster_pixel_connectivity=int(metric_configs['cluster pixel connectivity']),
				min_cells_per_cluster=metric_configs['min cells per cluster']
			)


		elif metric_name in ['number of cells', 'number of edges', 'number of nodes']:

			metric_list = len(local_structure_ids)

		elif metric_name == 'number of divisions':

			metric_list = self.num_divisions(
				local_cell_ids=local_structure_ids
			)

		elif metric_name == 'tissue span':

			metric_list = self.tissue_span(
				calc='parallel',
				local_cell_ids=local_structure_ids,
				length_units=metric_configs['length units'],
				ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
			)
		

		elif metric_name == 'tissue span ratio':

			metric_list = self.tissue_span(
				calc='ratio',
				local_cell_ids=local_structure_ids,
				length_units='pixels',
				ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis'])
			)


		elif metric_name == 'tissue length':

			metric_list = self.tissue_length(
				calc=metric_configs['tissue length measurement'],
				local_cell_ids=local_structure_ids,
				length_units=metric_configs['length units'],
				ref_angle=self.time_series.reference_axis_angle(metric_configs['reference axis']),
				num_lines=int(metric_configs['tissue length number of lines'])
			)


		# single metrics
		if metrics['per timepoint']['tissue'][metric_name]['time series type'] == 'single measurement':
			metric_list = [metric_list]

		# round
		metric_list = np.round(metric_list, 5)


		return metric_list
	



	def __str__(self):

		s = 'Segmented Timepoint:\n'
		s += f'\tTimepoint ID: {self.id}\n'
		s += f'\tSpatial Resolution: {self.configs["data_specs"]["xy_res"]} microns\n'
		s += f'\tSegmentation Type: {self.segmentation_type}\n'
		s += f'\t# Cells: {self.num_cells()}'

		return s
